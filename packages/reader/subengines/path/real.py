"""실제 가이드로 path P3·P4를 재요 (개발용, #359). 실행은 저장소 맨 위 폴더에서:

  python -m packages.reader.subengines.path.real            저장한 AI 답으로 재요. AI를 부르지 않아요.
  python -m packages.reader.subengines.path.real --show     이어지지 않은 검색어도 보여 줘요 (내 화면에서만 보고, PR·이슈에는 숫자만 적어요)

- AI 답은 order 도구(packages/reader/subengines/order/eval/real.py --call)가 저장한 PROMPATCH_PRIVATE_DATA/reader/responses/를 그대로 써요.
  path는 코드만으로 정해서 정답지가 필요 없어요 (measure.py처럼 코드로 셀 수 있는 것만 세요).
- P3 독자와 이어진 검색어: checks.ties가 읽을 사람과 이은 검색어 수 / 전체 검색어 수 (높일 것).
- P4 억지로 이은 것: 이었는데 겹치는 낱말이 없는 것 (0을 지킬 것).
- 짝으로 이어진 것: 같은 낱말은 없고 뜻이 같은 짝(checks.PAIRS, 예: 베이커리 ↔ 빵)으로 이어진 것 (2026-12-22).
- 업종 말로만 이어진 것: 겹친 낱말이 모두 업종·장소 종류 말(checks.known_words)뿐인 것. 붙여 쓴 검색어를 나눈 뒤(2026-12-22) 늘었는지 따로 봐요.
"""
from __future__ import annotations

import argparse
import json
import sys

from ..order.eval import real as order_real
from . import checks


def measure(show: bool = False) -> list[str] | None:
    base = order_real.private_dir()
    if not base:
        return None
    spec = json.loads((base / "answer-keys" / "order.json").read_text(encoding="utf-8"))["guides"]
    lines, total, linked, forced, by_guide, kind_only, by_pair = [], 0, 0, 0, 0, 0, 0
    known = set(checks.known_words())
    for name, g in spec.items():
        path = base / "responses" / f"{name}.json"
        if not path.exists():
            continue
        guide = (base / "guides" / g["file"]).read_text(encoding="utf-8").replace("\r\n", "\n")
        saved = json.loads(path.read_text(encoding="utf-8"))
        made, _ = order_real.run_reader(saved["conditions"], guide, saved["reader_answers"])
        ts = checks.ties(made, guide)
        tied = [t for t in ts if t["reader"] is not None]
        total, linked = total + len(ts), linked + len(tied)
        forced += sum(1 for t in tied if not t["shared"])
        by_guide += sum(1 for t in tied if t["reader_by"] == "guide")
        kind_only += sum(1 for t in tied if t["shared"] and not t["by_pair"] and set(t["shared"]) <= known)
        by_pair += sum(1 for t in tied if t["by_pair"])
        loose = [t["word"] for t in ts if t["reader"] is None]
        lines.append(f"{name}: 검색어 {len(ts)}개 · 이어짐 {len(tied)}" + (f" · 못 이음 {', '.join(loose)}" if show and loose else ""))
    if not total:
        return []
    lines.append(f"P3 독자와 이어진 검색어: {linked}/{total} ({linked / total:.0%}) · 그중 가이드 근거 {by_guide}개")
    lines.append(f"P4 억지로 이은 것(겹치는 낱말 없이 이음): {forced}개 · 업종 말로만 이어진 것 {kind_only}개 · 짝으로 이어진 것 {by_pair}개")
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m packages.reader.subengines.path.real")
    parser.add_argument("--show", action="store_true", help="이어지지 않은 검색어도 보여 줘요 (내 화면에서만)")
    lines = measure(parser.parse_args(argv).show)
    if lines is None:
        print(order_real.NO_DATA)
        return 1
    print("\n".join(lines) if lines else "저장한 AI 답이 없어요. order 도구로 --call 001처럼 먼저 불러 주세요.")
    return 0 if lines else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
