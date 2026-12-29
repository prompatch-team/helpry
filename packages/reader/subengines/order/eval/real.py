"""실제 가이드로 O1(가이드가 정한 자리를 지켰는지)을 재요 (개발용, #359). 실행은 저장소 맨 위 폴더에서:

  python -m packages.reader.subengines.order.eval.real                       저장한 AI 답으로 다시 채점해요. AI를 부르지 않아요.
  python -m packages.reader.subengines.order.eval.real --call 001            그 가이드만 AI를 불러 답을 저장하고 채점해요.
  python -m packages.reader.subengines.order.eval.real --call all --max-calls 40

- 실제 가이드·정답지·AI 답은 .env의 PROMPATCH_PRIVATE_DATA 폴더 안 reader/에서만 읽고 써요. 저장소에 올리지 않아요.
  reader/guides/<번호>.txt (가이드 글), reader/answer-keys/order.json (정답지), reader/responses/<번호>.json (이 도구가 저장한 AI 답)
- 화면에는 번호, 칸 이름, 자리, 숫자만 써요 (가이드 글과 AI가 쓴 글은 안 써요).
- 정답지의 where: present(있으면 맞음), first(맨 앞), last(맨 끝), top(앞 절반), bottom(뒤 절반). 칸 수가 홀수면 가운데 칸은 bottom이에요 (2026-12-21 감자 결정).
- 정답지의 칸 이름은 글 꼴(promreader)의 칸 이름으로 바꿔서 찾아요 (PART_NAMES). 글 꼴에 그 칸이 없으면 못 지킨 것으로 세요.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from packages.extractor import extract as ai_extract
from .... import reader

ENV = "PROMPATCH_PRIVATE_DATA"
NO_DATA = "비공개 자료가 없어요. .env의 PROMPATCH_PRIVATE_DATA 폴더 안에 reader/answer-keys/order.json이 있어야 해요."
LIMIT = 60                  # --max-calls를 크게 줘도 이 수를 넘지 않아요 (가이드 하나에 2~3번: 조건 뽑기 1번 + 독자 엔진 1~2번)

# 정답지 칸 이름 → 글 꼴의 칸 이름 (packages/reader/promreader.py의 HEAD_FIXED·TAIL_FIXED)
PART_NAMES = {
    "협찬 문구": ("협찬 문구",),
    "지도": ("지도",),
    "링크": ("링크",),
    "해시태그": ("마무리 · 태그",),
    "대표 사진": ("대표 사진",),
    "첫 문단": ("가이드가 정한 첫 문단",),
    "동영상": ("동영상",),     # 글 꼴 끝 칸 (2026-12-22, #359에서 생김)
}


# ── 비공개 폴더 ──────────────────────────────────────────────────────────

def private_dir() -> Path | None:
    ai_extract.load_env()
    value = os.environ.get(ENV, "").strip()
    base = Path(value) / "reader" if value else None
    return base if base and (base / "answer-keys" / "order.json").is_file() else None


# ── 채점 ─────────────────────────────────────────────────────────────────

def where_of(parts: list[str], name: str) -> int | None:
    """정답지 칸 이름이 글 차례의 몇 번째 칸인지 (0부터). 없으면 None."""
    names = PART_NAMES.get(name, (name,))
    return next((i for i, p in enumerate(parts) if p in names), None)


def kept(parts: list[str], spot: dict) -> bool:
    """정답지 한 칸을 지켰는지. parts는 글 차례의 칸 이름 목록이에요."""
    at, n = where_of(parts, spot["part"]), len(parts)
    if at is None:
        return False
    return {"present": True,
            "first": at == 0,
            "last": at == n - 1,
            "top": at < n // 2,           # 앞 절반 (12칸이면 0~5번째)
            "bottom": at >= n // 2}[spot["where"]]


def layout_parts(made: dict) -> list[str]:
    """독자 엔진 결과에서 글 차례(글 꼴 layout)의 칸 이름만 꺼내요."""
    return [b["part"] for b in (made.get("promreader") or {}).get("layout") or []]


# ── AI 답 저장과 다시 쓰기 ─────────────────────────────────────────────────

def run_reader(conditions: dict, guide: str, answers: list[dict] | None) -> tuple[dict, list[dict]]:
    """독자 엔진을 돌려요. answers가 있으면 AI 대신 그 답을 차례로 넣고(subengines/__main__.py의 replay와 같아요), 없으면 실제로 불러요.
    돌려주는 것: (독자 엔진 결과, 이번에 쓴 AI 답 목록)."""
    real, used = reader.call_llm, []

    def fake(request):
        data = answers[min(len(used), len(answers) - 1)]
        used.append(data)
        return data, None

    def record(request):
        data, usage = real(request)
        used.append(data)
        return data, usage

    reader.call_llm = fake if answers else record
    try:
        made = reader.make({"suggested_chars": ai_extract.CHARS_DEFAULT, **conditions}, {"version": "0.8", "guide_text": guide})
    finally:
        reader.call_llm = real
    return made, used


def call_one(base: Path, name: str, guide: str) -> tuple[dict, int]:
    """AI를 불러 조건 목록과 독자 엔진 답을 responses/<번호>.json에 저장해요. 돌려주는 것: (저장한 것, 부른 횟수)."""
    conditions, _ = ai_extract.extract(guide)
    usage = ai_extract.last_call.usage or {}
    _, answers = run_reader(conditions, guide, None)
    saved = {"model": reader.last_call.model, "conditions": conditions, "reader_answers": answers,
             "tokens": {"extract": usage, "reader": reader.last_call.usage}}
    out = base / "responses" / f"{name}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(saved, ensure_ascii=False, indent=1), encoding="utf-8")
    return saved, 1 + len(answers)


# ── 실행 ─────────────────────────────────────────────────────────────────

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m packages.reader.subengines.order.eval.real")
    parser.add_argument("--call", help="AI를 부를 가이드 번호 (예: 001), 또는 all")
    parser.add_argument("--max-calls", type=int, default=3, help="이번 실행에서 AI를 부를 수 있는 횟수 (기본 3, 가장 많이 60)")
    args = parser.parse_args(argv)
    base = private_dir()
    if not base:
        print(NO_DATA)
        return 1
    spec = json.loads((base / "answer-keys" / "order.json").read_text(encoding="utf-8"))["guides"]
    budget, total, good = min(args.max_calls, LIMIT), 0, 0
    for name, g in spec.items():
        guide = (base / "guides" / g["file"]).read_text(encoding="utf-8").replace("\r\n", "\n")
        path = base / "responses" / f"{name}.json"
        if args.call in (name, "all") and not path.exists():
            if budget < 3:
                print(f"{name}: 부를 수 있는 횟수가 모자라서 건너뛰어요")
                continue
            saved, used = call_one(base, name, guide)
            budget -= used
            t = saved["tokens"]
            print(f"{name}: AI {used}번 · 토큰 조건 뽑기 {t['extract']} · 독자 엔진 {t['reader']}")
        if not path.exists():
            continue
        saved = json.loads(path.read_text(encoding="utf-8"))
        made, _ = run_reader(saved["conditions"], guide, saved["reader_answers"])
        parts = layout_parts(made)
        if not parts:
            print(f"{name}: 가이드가 글 차례를 정해서 빼요 (글 꼴 차례가 비어 있어요)")
            continue
        marks = [(s, kept(parts, s)) for s in g["spots"]]
        total, good = total + len(marks), good + sum(ok for _, ok in marks)
        missed = [f"{s['part']}:{s['where']}" for s, ok in marks if not ok]
        print(f"{name}: 칸 {len(parts)}개 · 지킴 {sum(ok for _, ok in marks)}/{len(marks)}" + (f" · 못 지킴 {', '.join(missed)}" if missed else ""))
    if not total:
        print("저장한 AI 답이 없어요. --call 001처럼 먼저 불러 주세요.")
        return 1
    print(f"O1 가이드가 정한 자리 지킴: {good}/{total} ({good / total:.0%})")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
