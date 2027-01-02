"""하루에 쓸 AI 비용의 끝 (2027-01-02 카티 결정).

packages/extractor/client.py가 AI를 부를 때마다 먼저 hold로 어림한 금액을 잡아 두고, 답이 오면 settle로 실제 금액으로 고쳐요.
그래서 가이드 읽기, 글 설계, 초안, 점검, 사진이 모두 여기서 같이 세져요. 사용량을 모르고 끝난 것은 어림한 금액 그대로 둬요.

- 금액은 환경 변수(server.py의 AI_DAY_KRW)로만 정해요. 0이면 멈추지 않고, 켜질 때 알려요.
- 파일에는 한국 날짜와 금액만 적어요. 서버를 다시 켜도 이어 세요. 읽거나 쓰지 못하면 멈추지 않고 알려요.
- 알림은 상태 이름만 남겨요 (금액은 기록에도 알림에도 없어요). 하루에 한 번씩이에요.
ponytail: 서버 한 대, 프로그램 하나의 메모리로 세요. 여러 개를 띄우면 각자 세서 한도가 그만큼 늘어요. 그때는 공용 저장소로 옮겨요.
"""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

from .events import log_event

NEAR = 0.8           # 이만큼 쓰면 미리 알려요


class Purse:
    def __init__(self, limit: int, folder: Path, clock=time.time):
        self.limit, self.file, self.clock = limit, Path(folder) / "ai-day.json", clock
        self.lock, self.told = threading.Lock(), set()
        self.day, self.spent, self.held = self.today(), 0.0, 0.0
        if not limit:
            return self.tell("no_limit")
        try:
            kept = json.loads(self.file.read_text(encoding="utf-8"))
            day, krw = kept["day"], kept["krw"]
            if not isinstance(day, str) or type(krw) not in (int, float) or not 0 <= krw < float("inf"):
                raise ValueError
            if day == self.day:
                self.spent = krw
                self.told = {name for name, at in self.marks() if krw >= at}      # 다시 켜기 전에 이미 알렸어요
        except FileNotFoundError:
            pass
        except (OSError, ValueError, KeyError, TypeError, RecursionError):
            self.tell("no_file")
        self.write()                                # 쓸 수 없는 폴더면 켜질 때 바로 알게

    def today(self) -> str:
        return time.strftime("%Y-%m-%d", time.gmtime(self.clock() + 9 * 3600))      # 한국 날짜

    def marks(self):
        return ("near", self.limit * NEAR), ("full", self.limit)

    def tell(self, state: str) -> None:
        if state not in self.told:
            self.told.add(state)
            log_event("ai_day", state=state)

    def turn(self) -> None:
        if self.day != self.today():
            self.day, self.spent = self.today(), 0.0
            self.told.clear()

    def write(self) -> None:
        """부르는 중인 것도 더해서 적어요. 그 사이 서버가 꺼져도 빠지지 않게요."""
        try:
            self.file.parent.mkdir(parents=True, exist_ok=True)
            part = self.file.with_suffix(".tmp")
            part.write_text(json.dumps({"day": self.day, "krw": round(self.spent + self.held, 3)}), encoding="utf-8")
            os.replace(part, self.file)
        except OSError:
            self.tell("no_file")

    def hold(self, guess: float) -> bool:
        """불러도 되면 어림한 금액을 잡아 두고 True. 부르는 중인 것까지 더해서 봐서, 여럿이 같이 와도 크게 넘지 않아요."""
        if not self.limit:
            return True
        with self.lock:
            self.turn()
            if self.spent + self.held >= self.limit:
                return False
            self.held += guess
            self.write()
            return True

    def settle(self, guess: float, real: float) -> None:
        if not self.limit:
            return
        with self.lock:
            self.turn()
            self.held = max(0.0, self.held - guess)
            self.spent += real
            self.write()
            for name, at in self.marks():
                if self.spent >= at:
                    self.tell(name)
