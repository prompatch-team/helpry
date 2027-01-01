"""다 채운 초안에서 사진을 그 이야기 옆에 두고, 소제목을 넣고, [예시]에 되풀이한 낱말을 덜어요 (2026-12-31 카티 결정).

문장의 차례는 바꾸지 않아요. 고치는 글자는 [예시]의 되풀이한 낱말뿐이에요.
"""

from __future__ import annotations

import re

from packages.checker import engine as rules
from packages.draft import own


def _base():
    from packages.draft import draft as base              # 서로 부르는 사이라 쓸 때 불러요
    return base


def _real(b: dict) -> str:
    """그 문단의 적은 답과 가이드 사실. 채운 [예시]는 빼요."""
    return " ".join(p["text"] for p in b["parts"] if not p.get("example"))


# ── 사진 ──────────────────────────────────────────────

SCENE_NOISE = {"모습", "사진", "장면", "가까", "다른", "각도", "전체", "가운", "넣을", "대표", "위에", "위에서", "보이", "둘레", "함께", "근처", "옆에", "앞에"}
CLOSE_PHOTOS = 2           # 한 문단 뒤에 잇달아 두는 사진 수의 끝 (우리 기준)


def _said_of(scene: str, text: str) -> int:
    keys = {w[:2] for w in re.findall(r"[가-힣A-Za-z0-9]{2,}", scene)} - SCENE_NOISE
    return sum(k in text for k in keys)


def photos_home(draft: dict, conditions: dict, table: tuple) -> int:
    """앞뒤 문단이 그 이야기를 하지 않는 사진을, 그 이야기를 한 문단 뒤로 옮겨요. 사진 수와 이름은 그대로고 번호만 다시 붙여요. 옮긴 수를 돌려줘요.
    첫 사진(대표)과 가이드가 말한 사진은 그대로예요. table: 그 업종의 칸 (slots.of). 이름이 글에 없으면("주차 자리") 그 칸 이야기 옆이에요.
    옮길 곳은 적은 답과 가이드 사실로만 골라요: 채운 [예시]의 낱말로 고르면 딴 이야기 옆에 서요."""
    from packages.reader import slots
    base, n, blocks = _base(), 0, draft["blocks"]
    subjects, quotes = [], []
    for c in conditions.get("conditions") or []:
        params = c.get("params") or {}
        if c.get("type") == "photo_count" and isinstance(params.get("subject"), str) and params["subject"].strip():
            subjects.append(params["subject"])
        if c.get("type") == "photo_count" or params.get("about") == "photo":
            quotes += [(q or {}).get("text") or "" for q in [c.get("guide_quote"), *(c.get("extra_quotes") or [])]]
    asked = lambda scene: any(base.shows_subject(scene, s) for s in subjects) or any(base.shows_subject(q, scene) for q in quotes)
    text = lambda b: b.get("kind") == "text" and not b.get("fixed") and not base.is_head_block(b)
    for ph in [b for b in blocks if b.get("kind") == "photo"][1:]:
        scene = ((base.PHOTO_AT.match(ph["text"].strip()) or re.match("", "")).groups() or [None])[0] or ""
        if not scene or scene == base.MORE_PHOTO or re.search(base.COVER_WORD, scene) or asked(scene):
            continue
        slot = next((s.name for s in table if any(x in s.shots for x in re.split(r"[와과] ", scene))), None)
        near = lambda said: _said_of(scene, said) + (slot is not None and slots.heard(slot, said) is not None)
        i = next(k for k, b in enumerate(blocks) if b is ph)
        if any(near(b["text"]) for side in (reversed(blocks[:i]), blocks[i + 1:]) for b in [next((b for b in side if text(b)), None)] if b):
            continue
        room = lambda k: next((m for m, b in enumerate(blocks[k + 1:]) if b.get("kind") != "photo"), len(blocks) - k - 1) < CLOSE_PHOTOS
        first = next(k for k, b in enumerate(blocks) if b.get("kind") == "photo")      # 옮긴 사진이 대표 사진보다 앞에 서지 않게
        fit, _, to = max(((near(_real(b)), -abs(k - i), k) for k, b in enumerate(blocks) if k > first and text(b) and room(k)), default=(0, 0, 0))
        if not fit:
            continue
        target = blocks[to]
        blocks.pop(i)
        at = next(k for k, b in enumerate(blocks) if b is target) + 1
        while at < len(blocks) and blocks[at].get("kind") == "photo":
            at += 1
        blocks.insert(at, ph)
        n += 1
    for k, b in enumerate((b for b in blocks if b.get("kind") == "photo"), 1):
        b["text"] = re.sub(r"^\[사진(?: \d+)?", f"[사진 {k}", b["text"])
    return n


# ── 소제목 ─────────────────────────────────────────────

HEADS_MOST = 3
DOOR = re.compile(r"외관|입구|위치|가는|찾아|주차|건물")      # 가게 앞에서 시작하는 첫 칸
# 가이드의 글 순서에 적은 칸이 어디서 시작하는지: 그 말이 글에 없어도 알아보는 낱말
ITEM_SAYS = ((re.compile(r"음료|커피"), re.compile(r"라[떼테]|에이드|커피|아메리카노|주스|스무디|(?<!주)차(?:를|는|가|도) |음료")),
             (re.compile(r"내부|실내|매장|공간|인테리어"), re.compile(r"1층|천장|안쪽|안으로|들어가|들어서|문을 열")),
             (re.compile(r"메뉴|음식|요리|맛"), re.compile(r"주문|시켰|메뉴|먹었")))


def _items_at(items: list[str], bodies: list[dict]) -> list[tuple[int, str]]:
    """가이드의 글 순서에 적은 칸마다 시작하는 문단. 앞 칸보다 앞에 있으면 빼요."""
    out, after = [], 1
    for n, x in enumerate(items):
        said = next((rx for name, rx in ITEM_SAYS if name.search(x)), None)
        k = 1 if not n and DOOR.search(x) else next((k for k in range(after, len(bodies)) if x in _real(bodies[k]) or said and said.search(_real(bodies[k]))), None)
        if k is not None:
            out.append((k, x))
            after = k + 1
    return out


def heads(draft: dict, conditions: dict, guide: str) -> int:
    """소제목이 없는 긴 글에, 가이드가 정한 글 순서의 이름으로 2~3개를 넣어요. 넣은 수를 돌려줘요. 가이드가 소제목을 말했거나 이미 있으면 그대로예요.
    글 순서를 정하지 않은 가이드에는 넣지 않아요: 낱말로 나눈 소제목은 아래 이야기와 달라질 때가 있고, 다른 소제목은 없는 것보다 나빠요."""
    base = _base()
    blocks, bodies = draft["blocks"], own._bodies(draft)
    if (any(base.is_head_block(b) for b in blocks) or rules.guide_says(conditions.get("conditions") or [], rules.GUIDE_HEADS) or rules.GUIDE_HEADS.search(guide)
            or sum(len(re.sub(r"\s", "", b["text"])) for b in bodies) < rules.HEADS_FROM or len(bodies) < 4):
        return 0
    starts = _items_at(base.order_items(conditions), bodies)
    size = lambda i: sum(len(b["text"]) for b in bodies[starts[i][0]:starts[i + 1][0] if i + 1 < len(starts) else len(bodies)])
    while len(starts) > HEADS_MOST:                      # 가장 짧은 이웃 둘을 하나로
        i = min(range(len(starts) - 1), key=lambda i: size(i) + size(i + 1))
        a, b = starts[i][1], starts[i + 1][1]
        both = f"{a}{own.josa(a, '와')} {b}" if " " not in a + b else a if size(i) >= size(i + 1) else b
        starts[i:i + 2] = [(starts[i][0], both)]
    if len(starts) < 2:
        return 0
    for k, name in reversed(starts):
        at = next(i for i, b in enumerate(blocks) if b is bodies[k])
        blocks.insert(at, {"kind": "text", "text": name, "parts": [{"text": name, "from": ["head"], "example": False}]})
    return len(starts)


# ── 되풀이 ─────────────────────────────────────────────

# 빼도 문장이 되는 자리만: 뒤에 "더, 씩, 걸리다, 뒤"가 오면 그대로 둬요
THIN = {"조금": r"(?!더|덜|씩|만|뒤|후|전|지나|있|남|모자|부족|이라|이면|걸)", "천천히": r"(?!요|하|해|있|마[시셨셔]|먹|흐|흘|가[ 는]|갔)",
        "한참": r"(?!을|이|은|동안|뒤|후|전|지나|걸|있|만|더|떨어|멀)", "생각보다": r"(?!는|도|더|덜)"}


# "~다는 생각이 들었어요"를 같은 뜻의 짧은 말로: 앞말에 맞는 것만. 맞는 것이 없으면 그대로 둬요 (2027-01-01 카티 결정)
THOUGHT = re.compile(r"생각[이도] (?:들[었어]|듭|듦|든)")
THOUGHT_TO = ((re.compile(r"싶다는 생각이 들(?=었|어서)"), "싶"), (re.compile(r"것 같다는 생각이 들었"), "것 같았"), (re.compile(r"것 같다는 생각이 들어서"), "것 같아서"),
              (re.compile(r"(?<=[다자])는 생각이 들(?=었|어서)"), " 싶"), (re.compile(r"(?<=까) 하는 생각이 들(?=었|어서)"), " 싶"), (re.compile(r"(?<=이라)는 생각이 들었"), "고 생각했"))


def one_thought(draft: dict, fits) -> int:
    """[예시]의 "생각이 들었다"를 글에 한 번만 남겨요. 적은 답에 있으면 [예시]에는 남기지 않아요."""
    n, parts = 0, [p for b in own._bodies(draft) for p in b["parts"]]
    seen = any(THOUGHT.search(p["text"]) for p in parts if not p.get("example"))
    for p in (p for p in parts if p.get("example") and THOUGHT.search(p["text"])):
        old = p["text"]
        new = next((to.sub(by, old, count=1) for to, by in THOUGHT_TO if to.search(old)), old) if seen else old
        seen = True
        if new != old:
            p["text"] = new
            own._sync(draft)
            if fits():
                n += 1
            else:
                p["text"] = old
                own._sync(draft)
    return n


def thin(draft: dict, fits) -> int:
    """[예시]의 "조금, 천천히, 한참, 생각보다"를 글에 한 번만 남겨요. 적은 답과 가이드 문장은 그대로 두고 세기만 해요. fits: 빼도 가이드 글자 수가 맞는지."""
    base, n = _base(), 0
    parts = [p for b in own._bodies(draft) for p in b["parts"]]
    for word, rest in THIN.items():
        here = re.compile(rf"(?<![가-힣]){word}(?![가-힣])")
        spare = re.compile(rf"(?<![가-힣]){word}\s{rest}(?=[가-힣])")
        seen = any(here.search(p["text"]) for p in parts if not p.get("example"))
        for p in (p for p in parts if p.get("example") and here.search(p["text"])):
            m, old = spare.search(p["text"]), p["text"]
            if seen and m:
                p["text"] = old[:m.start()] + old[m.end():]
                own._sync(draft)
                if len(base.unmark(p["text"]).split()) > 1 and fits():
                    n += 1
                    continue
                p["text"] = old
                own._sync(draft)
            seen = True
    return n
