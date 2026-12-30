"""끝까지 읽기(단계 코드 order: 글 구성)의 코드 검사와 결과 조각. 2026-12-05에 packages/reader/reader.py에서 옮겼어요.

공통 함수와 낱말 목록은 common(packages/reader/reader.py)에 있어요. 다른 단계도 쓰는 것이라 고칠 때는 공통 담당과 먼저 얘기해요.
2026-12-13 (#292, 카티 결정): 글 차례는 하나예요. 글 꼴(PromReader)이 칸 목록을 정하고, 엔진 5(이 단계의 AI 답)는 그 칸들의 차례만 정해요.
- 엔진 5는 AI에 미리 준 칸 이름(promreader.candidates)으로만 차례를 내요.
- 엔진 5가 빠뜨린 칸은 코드가 기본 차례의 바로 앞 칸 뒤에 끼워 넣어요. 겪은 차례 칸끼리 차례가 바뀌면 글 꼴 기본 차례예요 (promreader.arrange).
- 앞뒤 고정 칸(협찬 문구, 총평, 대표 사진, 지도, 링크, 마무리)과 가이드가 정한 자리는 코드가 둬요. 가이드가 글 차례를 정했으면 가이드가 먼저예요 (빈 목록).
- 결과의 read_to_end는 글 꼴 차례를 그대로 옮긴 것이에요. 그래서 초안과 화면이 같은 차례를 봐요. 엔진 5의 why는 같은 칸의 까닭으로만 써요.
"""
from __future__ import annotations

import re

from packages.draft import draft
from ... import promreader
from ... import reader as common

# 가이드가 정한 자리 (글 차례). 잠그는 일은 common.locks가 해요
# ponytail: 가이드 줄의 낱말로만 봐요 (우리 기준). 돌려 말한 가이드는 놓쳐서 잠그지 못할 수 있어요. 놓치면 낱말을 늘려요
# 소제목·목차는 낱말만으로 잠그지 않아요 (2026-12-13): "목차 사진", "소제목 3개"는 차례를 정한 말이 아니에요. 무엇을 쓸지 가리키거나 늘어놓을 때만이에요.
ORDER_LOCK = re.compile(r"(?:글|포스팅|본문|원고|리뷰)\s*(?:순서|구성|흐름|차례)|순서\s*(?:대로|로|는|:)(?!\s*(?:진행|참여|신청))"
                        r"|(?:아래|다음)[^.\n]{0,15}(?:소제목|목차)|(?:소제목|목차)[^.\n]{0,15}(?:아래|다음|대로|맞춰|맞추|따라)"
                        r"|^[\W\d]*(?:소제목|목차)(?:\s*(?:구성|순서|안내))?\W*$"
                        r"|(?:소제목|목차)\s*(?:은|는|을|를|[:：(])(?!\s*\d)(?:[^,/→>|·\n]+[,/→>|·]){2}")
DISCLOSURE_PART = {"part": "협찬 표시", "why": "공정위는 첫 부분에 두라고 안내해요"}
SHOWN_MAX = 16          # 화면에 보이는 차례 칸의 끝 (packages/contracts/reader-result.schema.json의 maxItems와 같아요)


def given(data: dict, ctx: common.Ctx) -> list[dict]:
    """AI 답의 차례 (part, why). 안쪽 말을 쉬운 말로 바꾸기 전의 답에서 읽어요 (칸 이름에는 "한눈에 정리"처럼 안쪽 말이 있어요).
    화면에 보일 수 있는 것은 why뿐이라 why만 걸러요: 해요체가 아니거나, 걸리는 말·안쪽 말이 있으면 비워요."""
    if ctx.locked["order"]:
        return []
    out, cons = [], draft.asks_cons(ctx.conditions, ctx.guide)
    for o in data.get("order") or []:
        part, why = common.cut((o or {}).get("part"), 60), ctx.blank(common.cut((o or {}).get("why"), 80))
        if not part or draft.SPONSOR_WORDS.search(part) or (not cons and draft.CONS_HEAD.search(part)):
            continue
        if not common.haeyo(why) or common.bad_words(why, ctx) or common.find_inner(why, ctx.known):
            why = ""
        out.append({"part": part, "why": why})
    return out


def build(ctx: common.Ctx, typed: dict | None, parts: list[dict]) -> dict:
    """결과의 read_to_end. typed["layout"]을 엔진 5 차례(parts)로 바꾸고(검사를 통과하면) 그 차례를 그대로 옮겨요. 맨 앞은 늘 협찬 표시예요."""
    read_to_end = {"order": [], "locked": bool(ctx.locked["order"]), "note": ctx.locked["order"]}
    if ctx.locked["order"] or not typed:
        return read_to_end
    promreader.arrange(typed, [p["part"] for p in parts], promreader.told_order(ctx.conditions, ctx.guide, ctx.memo))
    why = {}
    for p in parts:
        if p["why"]:
            why.setdefault(promreader.part_key(p["part"]), p["why"])
    for b in typed.get("layout") or []:
        if b["part"] == "협찬 문구":
            read_to_end["order"].append(DISCLOSURE_PART)
            continue
        keys = [promreader.part_key(b["part"]), *(promreader.part_key(k) for k in b["part"].split("·"))]
        read_to_end["order"].append({"part": b["part"][:60], "why": next((why[k] for k in keys if k in why), "")})
    read_to_end["order"] = read_to_end["order"][:SHOWN_MAX]
    return read_to_end


def measure(data: dict, ctx: common.Ctx) -> dict | None:
    """AI 답 그대로의 차례를 글 꼴 기본 차례에 대 본 결과 (promreader.arrange의 problems·inserted·changed). 가이드가 차례를 정했으면 None.
    독자 엔진의 글 꼴을 기본 차례로 다시 만들어서 대 봐요 (결과의 layout은 이미 엔진 5 차례라서요)."""
    if ctx.locked["order"]:
        return None
    out = common.build(data, ctx, [], "")
    typed = common.typed_for(ctx, out["readers"], out["reasons"], out["click"], common.axes_of(data, ctx))
    return promreader.arrange(typed, [p["part"] for p in given(data, ctx)], promreader.told_order(ctx.conditions, ctx.guide, ctx.memo))


def misfits(data: dict, ctx: common.Ctx) -> list[str]:
    """AI 답 그대로의 차례가 검사에 걸린 까닭 (평가 묶음에서 세요). 통과했거나 잠겼으면 빈 목록이에요. 빠진 칸은 코드가 끼워 넣어서 까닭이 아니에요."""
    got = measure(data, ctx)
    return got["problems"] if got else []
