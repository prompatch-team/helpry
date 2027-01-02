"""이상하면 팀 디스코드로 알려요 (2027-01-01 카티 결정).

서버 기록(events.log_event)에 남는 일 가운데 사람이 봐야 하는 것만 골라서 보내요. 하루에 한 번 어제의 수도 보내요.

- 보내는 것: 일의 종류, 기능 이름, 횟수, 시각, 걸린 시간뿐이에요. 글은 모두 아래 표(KINDS, FEATURES)의 문장이고, 기록에서는 정해 둔 칸만 읽어요.
  모르는 종류는 보내지 않고, 모르는 기능은 "기타"예요. 받은 글, 오류 문장, 비용, IP는 이 파일로 와도 쓰는 곳이 없어요.
- 블로거의 요청은 기다리지 않아요: 기록할 때 줄에 넣기만 하고, 뒤쪽 스레드 하나가 보내요. 줄이 차거나 디스코드가 느리거나 꺼져 있으면 버려요.
- 같은 알림은 EVERY초에 한 번만 보내고, 그동안 쌓인 횟수를 다음에 적어요.
- 주소는 환경 변수에서만 읽고 기록에 남기지 않아요. 비었거나 디스코드 웹훅 주소가 아니면 보내지 않아요. 보내지 않아도 무슨 일이 있었는지는 기록(event: alert)에 남아요.
ponytail: 횟수는 메모리에만 있어요. 서버가 다시 켜지면 그 전의 수는 사라지고(요약에 언제부터 셌는지 적어요), 서버를 여러 개 띄우면 따로 세요.
"""
from __future__ import annotations

import collections
import json
import os
import queue
import statistics
import threading
import time
import urllib.error
import urllib.request

from . import events

WEBHOOK_ENV = "PROMPATCH_ALERT_WEBHOOK"
PREFIX = "https://discord.com/api/webhooks/"
SECONDS = 5          # 디스코드를 기다리는 시간
EVERY = 600          # 같은 알림을 묶는 시간 (초)
TICK = 20            # 일이 없어도 묶음과 날짜를 보는 사이 (초)
IN_A_ROW = 3         # AI가 이만큼 이어서 실패하면 알려요 (우리 기준)

# 일의 종류: (제목, 무슨 뜻인지)
KINDS = {
    "no_key": ("AI 키가 없어요", "서버에 AI 키가 없어서 AI 기능이 모두 멈췄어요. 서버 설정을 확인해 주세요."),
    "blocked": ("AI가 우리 요청을 받지 않아요", "AI 키가 막혔거나 남은 금액이 없거나 너무 많이 불렀을 수 있어요. AI 회사의 관리 화면을 확인해 주세요."),
    "ai_down": ("AI가 이어서 실패하고 있어요", "잠깐이면 저절로 풀려요. 알림이 계속 오면 AI 회사의 상태 화면을 봐 주세요."),
    "crash": ("서버에서 오류가 났어요", "블로거의 요청 하나가 실패했어요. 서버 기록에서 같은 시각의 줄을 봐 주세요."),
    "cut": ("시간이 다 돼서 끊겼어요", "AI가 제시간에 답하지 않아서 결과를 주지 못했어요."),
    "no_title": ("제목이 없는 초안이 나갔어요", "블로거가 제목을 직접 적어야 해요."),
    "empty": ("본문이 빈 초안이 나갔어요", "블로거가 쓸 글이 없는 초안을 받았어요."),
    "no_notice": ("협찬 표시가 빠진 초안이 나갔어요", "공정위 문구가 글 맨 앞에 없어요. 바로 살펴봐 주세요."),
    "near": ("오늘 쓸 AI 금액의 80%를 썼어요", "다 쓰면 밤 12시까지 AI 기능이 멈춰요."),
    "full": ("오늘 쓸 AI 금액을 다 써서 AI를 멈췄어요", "가이드 읽기, 글 설계, 초안, AI로 확인하기가 밤 12시까지 멈춰요. 코드로 하는 점검은 그대로 돼요."),
    "no_limit": ("하루 금액 한도가 정해지지 않았어요", "AI를 많이 써도 멈추지 않아요. 서버 설정에 하루 금액을 적어 주세요."),
    "no_file": ("오늘 쓴 AI 금액을 적는 파일을 읽거나 쓰지 못했어요", "AI는 멈추지 않았어요. 서버를 다시 켜면 그 전에 쓴 금액이 빠질 수 있으니 폴더를 확인해 주세요."),
    "day_full": ("오늘 쓸 수 있는 횟수를 모두 썼어요", "지금은 아무도 이 기능을 쓸 수 없어요. 밤 12시에 다시 열려요."),
}
WHOLE = ("near", "full", "no_limit", "no_file")      # 기능 하나가 아니라 서버 전체의 일 (apps/api/spending.py)
# 바로 보내지 않고 하루 요약에만 넣는 일 (2027-01-01 카티 결정: 자주 생길 수 있어요)
DAILY = {"no_titles": "추천 제목이 모두 버려졌어요", "short": "초안이 가이드의 최소 글자 수보다 짧아요", "keyword": "꼭 넣을 키워드가 모자란 초안이 나갔어요"}
# 기능 이름: 기록의 route, 또는 주소 /api/ 뒤의 말
FEATURES = {"draft": "초안 만들기", "reader": "글 설계", "extract": "가이드 읽기", "rules": "가이드 읽기", "recorded": "가이드 읽기", "conditions": "가이드 항목 바로잡기",
            "check": "점검", "judge": "점검", "judge_ai": "AI로 확인하기", "photos": "사진 확인", "title_check": "제목 다시 보기", "feedback": "결과가 이상해요", "extension": "확장 프로그램 받기"}
IN_DRAFT = ("no_title", "short", "keyword", "empty", "no_notice")      # 초안 기록(event: draft)에 참으로 적히는 칸


def clock_text(at: float) -> str:
    t = time.gmtime(at + 9 * 3600)
    return f"{t.tm_mon}월 {t.tm_mday}일 {t.tm_hour:02d}:{t.tm_min:02d}"


def alert_text(kind: str, feature: str | None, at: float, more: int = 0, ai_ms: int | None = None) -> str:
    """알림 글. more가 있으면 앞 알림 뒤로 쌓인 횟수를 적은 글이에요."""
    title, means = KINDS[kind]
    lines = [f"⚠️ **{title}**", means, *([] if kind in WHOLE else [f"기능: {FEATURES.get(feature, '기타')}"]), f"{'마지막 시각' if more else '시각'}: {clock_text(at)}"]
    if more:
        lines.append(f"앞 알림 뒤로 {more}번 더 있었어요.")
    if ai_ms is not None:
        lines.append(f"걸린 시간: {round(ai_ms / 1000)}초")
    return "\n".join(lines)


def count_of(value) -> int | None:
    return round(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def kinds_of(record: dict) -> list[str]:
    """기록 한 줄이 어떤 알림인지. 이어서 실패한 것은 세어야 알아서 Desk가 봐요."""
    event, code = record.get("event"), record.get("code")
    if event == "ai_day":
        return [record["state"]] if record.get("state") in WHOLE else []
    if event in ("limited", "photos_error") and record.get("day") is True:
        return ["day_full"]
    if event in ("ai_error", "photos_error"):
        return ["no_key"] if code == "AI_NO_KEY" else ["blocked"] if code == "AI_4XX" else ["cut"] if code == "AI_TIMEOUT" and record.get("route") in ("draft", "reader") else []
    if event == "error" and record.get("kind") != "FEEDBACK_FULL" or event == "bad_shape" and str(record.get("what")).endswith("-result"):
        return ["crash"]
    if event == "draft":
        return [k for k in IN_DRAFT if record.get(k) is True]
    return ["no_titles"] if event == "reader" and record.get("no_titles") is True else []


def feature_of(record: dict) -> str | None:
    """기능의 이름표 (FEATURES의 키). 모르면 None이에요."""
    said = record.get("route") or str(record.get("path") or "").removeprefix("/api/") or str(record.get("what") or "").removesuffix("-result") or record.get("event")
    key = {"photos_error": "photos", "photo": "photos"}.get(said, str(said).replace("-", "_"))
    return key if key in FEATURES else None


class Desk:
    """기록을 받아 알림으로 바꿔요. 뒤쪽 스레드 하나만 써서 잠그지 않아요. post(글)는 (보냈는지, 까닭)을 돌려줘요."""

    def __init__(self, post, clock=time.time):
        self.post, self.clock = post, clock
        self.open: dict[tuple, list] = {}      # (종류, 기능) → [보낸 때, 그 뒤로 쌓인 횟수, 마지막 때]
        self.row = 0                           # AI가 이어서 실패한 수
        self.since = clock()
        self.new_day()

    def new_day(self) -> None:
        self.day = time.gmtime(self.clock() + 9 * 3600)[:3]      # 한국 날짜
        self.made, self.failed, self.took, self.seen = 0, 0, [], collections.Counter()

    def send(self, kind: str, text: str, **fields) -> None:
        sent, why = self.post(text)
        events.log_event("alert", kind=kind, sent=sent, why=why, **fields)      # 주소와 오류 문장은 남기지 않아요

    def hello(self) -> None:
        self.send("start", f"✅ **헬프리 서버가 켜졌어요**\n시각: {clock_text(self.clock())}")

    def tick(self) -> None:
        now = self.clock()
        for (kind, feature), slot in list(self.open.items()):
            if now - slot[0] >= EVERY:
                if slot[1]:
                    self.send(kind, alert_text(kind, feature, slot[2], slot[1]), route=feature, count=slot[1])
                    self.open[kind, feature] = [now, 0, now]
                else:
                    del self.open[kind, feature]
        if time.gmtime(now + 9 * 3600)[:3] != self.day:
            if self.made or self.failed or self.seen:
                self.send("day", self.summary(), made=self.made, failed=self.failed, count=sum(self.seen.values()))
            self.new_day()

    def summary(self) -> str:
        _, month, day = self.day
        lines = [f"📋 **어제({month}월 {day}일) 헬프리**", f"만든 초안: {self.made}개", f"실패한 초안: {self.failed}개"]
        if self.took:
            lines.append(f"초안에 걸린 시간(가운데값): {round(statistics.median(self.took) / 1000)}초")
        lines += [f"- {DAILY.get(k) or KINDS[k][0]}: {n}번" for k, n in self.seen.most_common()] or ["이상한 일은 없었어요."]
        if time.gmtime(self.since + 9 * 3600)[:3] == self.day:
            lines.append(f"서버가 {clock_text(self.since)}에 켜져서 그 뒤의 일만 셌어요.")
        return "\n".join(lines)

    def take(self, record: dict) -> None:
        self.tick()
        event, code, ai_ms = record.get("event"), record.get("code"), count_of(record.get("ai_ms"))
        found, feature = kinds_of(record), feature_of(record)
        if event in ("extract", "judge", "photos", "draft", "reader") and record.get("asked") != 0:      # 물을 것이 없던 점검은 AI를 안 불렀어요
            self.row = 0
        elif event in ("ai_error", "photos_error") and (str(code).startswith("AI_") or event == "ai_error") and code != "AI_REFUSAL":      # 거절은 AI가 글을 보고 답한 것이에요
            self.row += 1
            if self.row >= IN_A_ROW and not found:
                found = ["ai_down"]
        if event == "draft" and not record.get("fixing"):
            self.made += 1
            self.took += [ai_ms] if ai_ms is not None else []
        if feature == "draft" and (event == "ai_error" or "crash" in found):
            self.failed += 1
        for kind in found:
            self.alert(kind, feature, ai_ms if kind == "cut" or event == "draft" else None)

    def alert(self, kind: str, feature: str | None, ai_ms: int | None) -> None:
        now = self.clock()
        self.seen[kind] += 1
        if kind in DAILY:
            return
        if slot := self.open.get((kind, feature)):
            slot[1:] = [slot[1] + 1, now]
            return
        self.open[kind, feature] = [now, 0, now]
        self.send(kind, alert_text(kind, feature, now, ai_ms=ai_ms), route=feature, count=1)


class _Stay(urllib.request.HTTPRedirectHandler):
    """다른 주소로 보내는 답은 따라가지 않아요."""

    def redirect_request(self, *args, **kwargs):
        return None


def poster(address: str):
    """디스코드로 보내는 함수. 오류는 종류와 상태 숫자만 돌려줘요 (오류 문장에는 주소가 섞일 수 있어요)."""
    opener = urllib.request.build_opener(_Stay)

    def post(text: str) -> tuple[bool, str | None]:
        if not address.startswith(PREFIX):
            return False, "BAD_ADDRESS" if address else "OFF"
        try:
            data = json.dumps({"content": text, "allowed_mentions": {"parse": []}}).encode()
            # 디스코드는 파이썬의 기본 이름으로 온 요청을 막을 수 있어서 이름을 적어요
            with opener.open(urllib.request.Request(address, data, {"Content-Type": "application/json", "User-Agent": "DiscordBot (webhook, 1.0)"}), timeout=SECONDS):
                return True, None
        except urllib.error.HTTPError as why:
            why.close()
            return False, f"HTTP_{why.code}"
        except Exception as why:
            return False, type(why).__name__
    return post


_inbox: queue.Queue | None = None


def _hear(record: dict) -> None:
    """기록이 남을 때마다 불려요 (events.listener). 줄에 넣기만 하고 기다리지 않아요."""
    inbox = _inbox
    if inbox is not None and record.get("event") != "alert":      # 알림을 남긴 기록이 다시 알림이 되지 않게
        try:
            inbox.put_nowait(record)
        except queue.Full:
            pass


def _run(inbox: queue.Queue, post) -> None:
    desk = None
    while _inbox is inbox:
        try:
            if desk is None:
                desk = Desk(post)
                desk.hello()
            try:
                record = inbox.get(timeout=TICK)
            except queue.Empty:
                record = None
            desk.take(record) if record else desk.tick()
        except Exception as why:      # 알림이 고장 나도 서버와 다음 알림은 그대로예요
            events.log_event("alert", kind="broken", sent=False, why=type(why).__name__)


def start() -> None:
    """서버가 켜질 때 한 번 (server.py). 주소는 여기서 읽어요. .env를 읽은 뒤예요."""
    global _inbox
    if _inbox is not None:
        return
    _inbox = queue.Queue(maxsize=1000)
    events.listener = _hear
    threading.Thread(target=_run, args=(_inbox, poster(os.environ.get(WEBHOOK_ENV, "").strip())), name="alerts", daemon=True).start()


def stop() -> None:
    global _inbox
    inbox, _inbox, events.listener = _inbox, None, None
    if inbox is not None:
        try:
            inbox.put_nowait(None)      # 기다리던 스레드를 깨워 끝내요
        except queue.Full:
            pass
