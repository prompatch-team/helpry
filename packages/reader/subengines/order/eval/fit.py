"""엔진 5가 낸 차례가 코드 검사에 걸린 곳을 세요: python -m packages.reader.subengines.order.eval.fit [--answers 폴더]

AI를 부르지 않아요. 코드가 맞추기 전의 AI 답을 봐요 (지시를 고친 효과를 보려고요). 정답지와 견주지 않아요.
2026-12-13 (#292): 엔진 5는 글 꼴의 칸 차례만 정해요. 걸리면 글 꼴 기본 차례를 써요 (packages/reader/promreader.py의 arrange).
엔진 5가 빠뜨린 칸은 코드가 끼워 넣어요. 겪은 차례가 바뀌면 기본 차례예요.
맨 끝 한 줄: 가이드가 차례를 정하지 않은 사례 수, 엔진 5 차례를 쓴 사례, 기본 차례와 다른 사례, 끼워 넣은 칸 수(사례 하나에 평균·가장 많이), 겪은 차례가 바뀐 사례.
"""
import argparse
import sys
from pathlib import Path

from .... import reader
from ...__main__ import SAMPLES, cases
from .. import checks


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m packages.reader.subengines.order.eval.fit")
    parser.add_argument("--answers", type=Path, default=SAMPLES / "answers")
    rows = []
    for stem, guide, conditions, data in cases(parser.parse_args(argv).answers):
        got = checks.measure(data, reader.Ctx(conditions, {"guide_text": guide}))
        if got is None:
            print(f"{stem}: 가이드가 차례를 정했어요")
            continue
        rows.append(got)
        print(f"{stem}: 끼워 넣은 칸 {got['inserted']} · 기본 차례와 {'다름' if got['changed'] else '같음'} · {', '.join(got['problems']) or '걸린 곳 없음'}")
    n = len(rows)
    ins = [r["inserted"] for r in rows]
    print(f"order 맞춤(AI 답 그대로): 사례 {n}개 · 엔진 5 차례를 씀 {sum(not r['problems'] for r in rows)}/{n} · 기본 차례와 다름 {sum(r['changed'] for r in rows)}/{n}"
          f" · 끼워 넣은 칸 {sum(ins)}개 (평균 {sum(ins) / n if n else 0:.1f}, 가장 많이 {max(ins, default=0)}) · 겪은 차례가 바뀜 {sum(bool(r['problems']) for r in rows)}/{n}")
    return 0 if n else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
