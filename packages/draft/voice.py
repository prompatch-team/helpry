"""다 만든 초안을 말투 카드의 문단 길이, 끝맺음, 이모지에 맞춰요 (2026-12-30 카티 결정). 카드가 없으면 아무것도 하지 않아요.

AI에 카드의 숫자를 알려 줘도 문장이 모두 "~어요"로 왔어요. 끝맺음만 바꾸고 나머지 글자는 그대로 둬서, 숫자·"안/못"·누가 했는지는 달라지지 않아요.
"""

from __future__ import annotations

import re
import zlib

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


# 질문 창의 "누구에게 추천하고 싶나요?" 단추 (apps/web-legacy/draft.js의 fans와 같아요. 테스트가 대조해요)
FANS = ("혼자 쉬고 싶은 사람", "사진 찍기 좋아하는 사람", "데이트 장소 찾는 사람", "아이와 갈 곳 찾는 사람", "처음 써 보는 사람", "선물을 고르는 사람", "간편한 것을 찾는 사람",
        "가족과 같이 쓸 사람", "처음 배우는 사람", "혼자 공부하는 사람", "퇴근 뒤에 배우는 사람", "짧게 듣고 싶은 사람", "조용히 쉬고 싶은 사람", "연인과 갈 곳 찾는 사람",
        "혼자 먹는 사람", "간식을 찾는 사람", "가족과 같이 먹을 사람", "혼자 배우고 싶은 사람", "친구와 같이 배울 사람", "아이와 배울 곳 찾는 사람", "처음 키우는 사람",
        "여럿을 키우는 사람", "뛰어놀 곳을 찾는 사람", "같이 쉬고 싶은 사람")
CHOSEN = re.compile(rf"^((?:{'|'.join(FANS)})에게 (?:[^.!?]{{1,40}}[을를] )?)추천(해요|합니다|함|한다)(?![가-힣])")
WHOM_ENDS = {"해요": ("추천해요", "추천하고 싶어요", "권하고 싶어요"), "합니다": ("추천합니다", "추천하고 싶습니다", "권하고 싶습니다"),
             "함": ("추천함", "추천하고 싶음", "권하고 싶음"), "한다": ("추천한다", "추천하고 싶다", "권하고 싶다")}


def whom(draft: dict, memo: str | None, product: str | None, fixed: list[str], fits=lambda: True) -> None:
    """단추로 고른 추천할 사람 문장의 끝말을 셋으로 나눠요 (2027-01-01 카티 결정). 직접 적은 문장은 그대로 둬요. 같은 답이면 늘 같은 끝말이에요."""
    lines, at = [ln.strip() for ln in (memo or "").splitlines()], zlib.crc32(f"{product or ''}\n{memo or ''}".encode())
    for p in [p for b in own._bodies(draft) for p in b["parts"]]:
        m = CHOSEN.match(p["text"]) if p.get("from") == ["memo"] and not p.get("example") else None
        if not m or m.group(1).split("에게 ")[0] + "에게 추천해요" not in lines:
            continue
        text = m.group(1) + WHOM_ENDS[m.group(2)][at % 3] + p["text"][m.end():]
        if text == p["text"] or not any(w in p["text"] and w not in text for w in fixed) and _swap(draft, p, text, fits):      # 키워드 "○○ 추천"을 깨지 않게
            at += 1


# 때와 사람을 말하는 문장의 꼴 (2027-01-01 카티 결정: 글마다 "주말 오전에 친구와 같이 다녀왔어요"로 열려서 나란히 놓으면 똑같았어요). 뜻은 모두 같고, 새 사실이나 느낌은 없어요
TAIL = r"(어요|습니다|음|다)(?![가-힣])"
BE = {"어요": ("이에요", "예요"), "습니다": ("입니다", "입니다"), "음": ("임", "임"), "다": ("이다", "다")}
WHEN_VERB = r"(?P<verb>써 봤|먹어 봤|썼|먹었|들었)"
NOUN_OF = {"써 봤": "써 본", "먹어 봤": "먹어 본", "썼": "쓴", "먹었": "먹은", "들었": "들은", "다녀왔": "다녀온", "묵었": "묵은"}
START_OF = {"써 봤": "써 보기", "먹어 봤": "먹어 보기", "썼": "쓰기", "먹었": "먹기", "들었": "듣기"}


def _trip_shapes(line: str, who: str, text: str) -> tuple[str, list[str]] | None:
    """(문장에서 바꿀 앞부분, 같은 뜻의 꼴들). line은 때를 말한 답 한 줄, who는 같이 간 사람 ("친구와 같이", "혼자"). 꼴의 첫째는 지금 그대로예요."""
    batchim = lambda w: bool(_coda(w[-1]))
    if (m := re.fullmatch(r"(.+)에 (다녀왔|묵었)어요[.]?", line)) and who:
        at, verb = m.groups()
        side = re.escape(re.sub(r" (?:같이|함께)$", "", who))
        if not (t := re.match(rf"({re.escape(at)}에 ({side}(?: 같이| 함께)?) {verb}){TAIL}", text)):
            return None
        whom_, end = t.group(2), t.group(3)
        return t.group(0), [t.group(0), f"{whom_} {at}에 {verb}{end}", *([f"{at}, {whom_} {verb}{end}"] if " " in at else []),
                            f"{whom_} {NOUN_OF[verb]} 건 {at}{'이었' if batchim(at) else '였'}{end}"]
    if not (t := re.match(rf"{re.escape(re.sub('어요[.]?$', '', line))}{TAIL}", text)):
        return None
    end, be = t.group(1), lambda w: w + BE[t.group(1)][not batchim(w)]
    if m := re.fullmatch(rf"(.+)부터 {WHEN_VERB}어요[.]?", line):
        made = [f"{NOUN_OF[m['verb']]} 건 {be(m.group(1) + '부터')}", f"{START_OF[m['verb']]} 시작한 건 {be(m.group(1))}"]
    elif m := re.fullmatch(r"(.+) 안에 (쓰기|듣기) 시작했어요[.]?", line):
        made = [f"{m.group(2)} 시작한 지 {m.group(1)}{'이' if batchim(m.group(1)) else '가'} 안 됐{end}"]
    elif m := re.fullmatch(rf"오늘 처음 {WHEN_VERB}어요[.]?", line):
        made = [f"{NOUN_OF[m['verb']]} 건 오늘이 {be('처음')}"]
    elif m := re.fullmatch(rf"한 달 넘게 {WHEN_VERB}어요[.]?", line):
        made = [f"{NOUN_OF[m['verb']]} 지 한 달이 넘었{end}"]
    else:
        return None
    return t.group(0), [t.group(0), *made]


def reshaped(said: str, texts: list[str]) -> bool:
    """때를 말한 답이 다른 꼴로 글에 있는지 ("한 달 안에 쓰기 시작했어요" → "쓰기 시작한 지 한 달이 안 됐어요"). 넣은 답을 못 넣었다고 알리지 않게요."""
    return any(shape in t for end in BE if (got := _trip_shapes(said, "", re.sub("어요[.]?$", end, said))) for shape in got[1] for t in texts)


def trip(draft: dict, memo: str | None, product: str | None, fixed: list[str], fits=lambda: True) -> None:
    """때와 사람을 말하는 문장을 몇 가지 꼴로 나눠요. 질문 창이 만든 문장과 글자가 같은 답 한 줄일 때만이고, 같은 답이면 늘 같은 꼴이에요.
    앞 단계가 이 문장을 보고 사진 이름과 문단을 정해서, 맨 마지막에 불러요."""
    lines = [r["said"] for r in own.rows_of(memo, False) if r["pick"]]
    who = next((m.group(1) for ln in lines if (m := re.fullmatch(r"(\S[^.!?]*(?:같이|함께)|혼자) 갔어요[.]?", ln))), "")
    for p in [p for b in own._bodies(draft) for p in b["parts"] if p.get("from") == ["memo"] and not p.get("example")]:
        if got := next((g for ln in lines if (g := _trip_shapes(ln, who, p["text"]))), None):
            old, shapes = got
            text = shapes[zlib.crc32(f"{memo}\n{product or ''}".encode()) % len(shapes)] + p["text"][len(old):]
            if text != p["text"] and not any(w in p["text"] and w not in text for w in fixed):
                _swap(draft, p, text, fits)
            return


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


def follow(draft: dict, card: dict | None, fixed: list[str], fits=lambda: True, memo: str | None = None, product: str | None = None) -> None:
    """추천하는 문장의 끝말을 나누고, 말투 카드의 문단 → 끝맺음 → 이모지 차례로 맞춰요. 글을 다 만든 뒤에 한 번만 불러요. fits: 글자 수가 가이드에 맞는지."""
    whom(draft, memo, product, fixed, fits)
    if card:
        paragraphs(draft, card)
        endings(draft, card, fixed, fits)
        emoji(draft, card, fixed, fits)
        own._sync(draft)
