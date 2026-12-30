"""다 만든 초안을 말투 카드의 문단 길이, 끝맺음, 이모지에 맞춰요 (2026-12-30 카티 결정). 카드가 없으면 아무것도 하지 않아요.

AI에 카드의 숫자를 알려 줘도 문장이 모두 "~어요"로 왔어요. 끝맺음만 바꾸고 나머지 글자는 그대로 둬서, 숫자·"안/못"·누가 했는지는 달라지지 않아요.
"""

from __future__ import annotations

import re

from packages.draft import own, short
from packages.draft.own import M, _coda

NOT_LINE = re.compile(r"[☀-➿‼⁉⬀-⯿]️?")      # ✔, ‼처럼 줄머리나 강조에 쓰는 기호. 문장 끝에 붙이지 않아요
HAPPY = re.compile(r"좋|맛있|예쁘|예뻐|예뻤|귀엽|귀여|만족|마음에 들|반했|고마|반가|편했|편해|편하|기뻤|신났|신나")      # 이모지를 붙여도 어색하지 않은 문장 (우리 기준 낱말)


def _kind(p: dict) -> str:
    """적은 답, 가이드의 사실, [예시]. 인사와 마무리, 소제목은 빈 글자예요."""
    return "example" if p.get("example") else p["from"][0] if p.get("from") in (["memo"], ["guide"]) else ""


def paragraphs(draft: dict, card: dict) -> None:
    """한 문단의 문장 수를 카드에 맞춰요. 같은 종류의 이웃한 짧은 문단만 붙이고, 긴 문단은 draft.split_paragraphs가 나눠요."""
    from packages.draft import draft as base
    want = (card.get("paragraph") or {}).get("sentences_median")
    if not isinstance(want, int) or want < 1:
        return
    body, out = {id(b) for b in own._bodies(draft) if not base.is_head_block(b)}, []
    for b in draft["blocks"]:
        last = out[-1] if out else None
        if last is not None and id(b) in body and id(last) in body and len(last["parts"]) + len(b["parts"]) <= min(want, base.PARAGRAPH_MAX) and {_kind(p) for p in last["parts"]} == {_kind(p) for p in b["parts"]} != {"memo"}:
            last["parts"] += b["parts"]
        else:
            out.append(b)
    draft["blocks"] = out
    base.split_paragraphs(draft, card)


def _swap(draft: dict, p: dict, text: str, fits) -> bool:
    """문장을 바꾸고, 가이드 글자 수를 벗어나면 되돌려요 (2026-12-30 카티 결정: "~습니다"와 이모지는 글을 늘려요)."""
    old, p["text"] = p["text"], text
    own._sync(draft)
    if fits():
        return True
    p["text"] = old
    own._sync(draft)
    return False


def endings(draft: dict, card: dict, fixed: list[str], fits=lambda: True) -> None:
    """끝맺음을 섞어 쓰는 카드면 "~니다"나 "~음"이 카드의 비율에 가까워지게 문장 끝을 바꿔요. 고르게 흩어 놓고, 표에 없는 끝은 그대로 둬요."""
    if own.card_kind(card):                              # 한 말투로 쓰는 카드는 own.match_ends가 모두 바꿨어요
        return
    parts = [p for b in own._bodies(draft) for p in b["parts"] if p.get("from") not in (["style"], ["head"])]
    share = own.card_mix(card)
    for kind in ("니다", "음"):
        done = lambda p: own._ends(p["text"]) == "다" and "니다" in p["text"][-9:] if kind == "니다" else _coda(own._ends(p["text"]) or "가") == M
        need, owed = round(share[kind] * len(parts)) - sum(bool(done(p)) for p in parts), 0.0
        free = [p for p in parts if not done(p) and re.search(r"요[^가-힣?!]*$", p["text"]) and own.card_end(p["text"], kind) != p["text"]
                and not any(w in p["text"] and w not in own.card_end(p["text"], kind) for w in (f.rstrip(" .!") for f in fixed))]
        for p in free if need > 0 else []:
            owed += need / len(free)
            if owed >= 0.999 and _swap(draft, p, own.card_end(p["text"], kind), fits):
                owed -= 1


def emoji(draft: dict, card: dict, fixed: list[str], fits=lambda: True) -> None:
    """본문 이모지가 카드보다 적으면 좋았다고 적은 문장의 끝에 카드의 이모지를 붙여요. 가게 정보, 협찬 문구, 꼭 넣을 문구, 제목에는 붙이지 않아요."""
    from packages.draft import draft as base
    had = card.get("marks") or {}
    ours = [e for e in had.get("favorite_emoji") or [] if not NOT_LINE.fullmatch(e)]
    parts = [p for b in own._bodies(draft) for p in b["parts"] if p.get("from") not in (["style"], ["head"])]
    room = round((had.get("emoji_body_per_100") or 0) * len(parts) / 100) - sum(bool(base.EMOJI.search(p["text"])) for p in parts)
    good = [p for p in parts if _kind(p) in ("memo", "example") and HAPPY.search(p["text"]) and base.leaning(p["text"]) != "down" and not short.DENY.search(p["text"])
            and not base.EMOJI.search(p["text"]) and not any(w in p["text"] for w in fixed if len(w) > 15)]
    if not ours or room <= 0 or not good:
        return
    good.sort(key=lambda p: _kind(p) != "memo")
    for k, p in enumerate(good[:room]):
        if not _swap(draft, p, f"{p['text'].rstrip()} {ours[k % len(ours)]}", fits):
            break


def follow(draft: dict, card: dict | None, fixed: list[str], fits=lambda: True) -> None:
    """말투 카드의 문단 → 끝맺음 → 이모지 차례로 맞춰요. 글을 다 만든 뒤에 한 번만 불러요. fits: 글자 수가 가이드에 맞는지."""
    if card:
        paragraphs(draft, card)
        endings(draft, card, fixed, fits)
        emoji(draft, card, fixed, fits)
        own._sync(draft)
