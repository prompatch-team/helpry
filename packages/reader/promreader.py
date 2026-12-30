"""PromReader(독자 유형)와 글 꼴 조립 (2026-12-05). 독자 엔진(packages/reader/reader.py)이 AI 답을 검사한 뒤 불러요. AI를 따로 부르지 않아요.

네 축을 정하는 주체가 달라요 (docs/plan/2026-12-04-reader-engine-v0.md):
- 읽는 법(훑기·끝까지): 코드. 찾는 때와 가이드 글자 수로 정해요.
- 찾는 때(지금·저장): 코드가 기본값. AI는 가이드 문장을 댈 때만 뒤집어요 (문장이 가이드에 있는지는 reader가 확인해요).
- 고르는 기준(실속·특별함): 코드. 고를 이유의 낱말로 정해요.
- 글 꼴(겪어 본 듯이·기준별로): AI가 골라요. 기자단이면 기준별로 고정이에요. 업종 참고값과 다르면 가이드 문장을 대야 해요.

조립: 업종 칸 표(slots.py) + 축 규칙. 업종과 만나는 방법은 조건 목록의 값 하나만 써요 (packages/extractor/industry.py. 2026-12-30 카티 결정). 가이드가 정한 자리(첫 문단, 대표 사진, 글 차례, 글자 수, 사진 수)는 가이드대로 두고 빈자리만 채워요.
숫자와 낱말 목록은 모두 우리 기준이에요 (근거 없음). 이름은 packages/reader/promreader_names.py 한 곳에 있어요.
"""
from __future__ import annotations

import re

from packages.checker import engine as rules
from packages.draft import clinic, draft, own
from packages.extractor import industry

from . import promreader_names as names
from . import slots

# 차례 하나 (#292, 2026-12-13 카티 결정): 글 꼴은 칸 목록만 정하고 엔진 5(order)가 칸의 차례를 정해요. 코드가 검사해서 통과하면 그 차례를
# 초안과 화면에 같이 쓰고, 안 되면 글 꼴 기본 차례예요. 앞뒤 고정 칸은 코드가 두고 엔진 5는 그 사이 칸만 옮겨요 (arrange)
HEAD_FIXED = ("협찬 문구", "가이드가 정한 첫 문단", "총평", "대표 사진")
TAIL_FIXED = ("동영상", "지도", "링크", "마무리 · 태그")
# 가서 쓰는 음식점·카페 글의 실용 정보 자리 (#292, 2026-12-13 카티 결정: 직접 확인할 것에는 나오는데 글 꼴에 자리가 없었어요).
# 바로 갈 곳을 찾는 사람이면 업종 칸보다 앞에, 아니면 위치 앞에 둬요 (2026-12-30 카티 결정). 가이드에 없는 값은 초안이 빈칸(○○)으로 둬요 (draft.FACTS_RULE)
PRACTICAL = "가격·메뉴판·영업시간·주차"
PRACTICAL_KINDS = ("음식점", "카페·디저트")
COMMON_PARTS = ("위치 한 줄", "한눈에 정리", "아쉬운 점", "정리", PRACTICAL, "위치", "가는 길", "구하는 길")
SAVE_KINDS = ("숙박·여행", "교육·도서", "병원")            # 미리 알아보는 업종 (우리 기준)
BODY_KINDS = ("뷰티·관리", "식품", "병원")       # 몸에 쓰거나 먹는 것, 몸에 받는 것
BODY_WORDS = re.compile(r"효능|병명|의약|피부|다이어트|체중|운동|필라테스|요가|시술|건강")      # 애매하면 몸 쪽이에요 (우리 기준)
MEAL = re.compile(r"점심|저녁|아침|브런치|맛집|밥|백반|국밥|식당|카페|커피|디저트|빵|술집|야식|혼밥")
DEFAULT_CHARS, DEFAULT_PHOTOS, OVER = 600, 5, 50   # 가이드에도 조건 목록에도 없을 때의 글자 수·사진 수, 가이드보다 조금 넘게 (우리 기준)
SHARE = {"lead": 8, "middle": 12, "detail": 60, "cons": 8, "end": 12}   # 블록 묶음별 글자 비율 % (우리 기준)


def mins(conditions: dict, kind: str) -> int | None:
    vals = [(c.get("params") or {}).get("min") for c in conditions.get("conditions") or [] if c.get("type") == kind]
    vals = [v for v in vals if isinstance(v, int) and v > 0]
    return max(vals) if vals else None


def has(conditions: dict, kind: str) -> list[dict]:
    return [c.get("params") or {} for c in conditions.get("conditions") or [] if c.get("type") == kind]

def wants_video(conditions: dict) -> bool:
    """동영상을 넣으라는 조건이 있는지 (2026-12-22, #359): 동영상 개수, 또는 "움짤 or 동영상"처럼 움짤 개수에 동영상을 같이 센 것(include_video).
    움짤만 말한 조건(gif)은 동영상 칸을 두지 않아요."""
    return bool(has(conditions, "video_count")) or any(p.get("include_video") is True for p in has(conditions, "photo_count"))

# 넣지 말라는 사진 조건과 주의 줄 (우리 기준). "나오지 않게·찍히지 않도록"도 넣지 말라는 말이에요 (2026-12-10). "빠지지 않게"는 넣으라는 말이라 빼요
DONT = re.compile(r"넣지|금지|말아|마세요|말\s*것|제외|안\s*돼|안\s*됩|노출하지|찍지|올리지|삼가|주의|(?:나오|보이|비치|찍히|담기|드러나)지\s*않")

COVER_ASK = re.compile(draft.COVER_WORD)


def photo_rules(conditions: dict) -> list[dict]:
    """사진을 봐야 아는 조건 (judgment의 about: photo). 장수 없이 어떤 장면을 넣으라거나 넣지 말라는 것이에요."""
    return [c for c in conditions.get("conditions") or [] if c.get("type") == "judgment" and (c.get("params") or {}).get("about") == "photo"]


def rows_of(conditions: dict, guide: str, memo: str) -> list[dict]:
    """질문 창에 적은 답을 겪은 때와 함께 (own.rows_of). 칸의 종류와 차례를 정할 때 봐요."""
    return own.rows_of(memo, not draft.asks_cons(conditions, guide), draft.told_kind(conditions, "", guide, memo), clinic.on(conditions)) if memo else []


def told_order(conditions: dict, guide: str, memo: str) -> bool:
    """이 글의 칸 차례를 블로거가 적은 일에서 가져왔는지. 그러면 글 꼴이 무엇이든 그 차례를 지켜요."""
    return candidates(conditions, guide, memo)["told"]


def usual_shape(kind: str, meet: str | None) -> str:
    """그 업종에서 흔한 글 꼴 (우리 기준): 가서 겪는 글은 겪은 차례대로, 받아서 쓰는 것과 수업·책은 항목별로."""
    return "criteria" if meet != "visit" or kind == "교육·도서" else "story"


def say(axis: str, side: str, by: str, text: str, quote: str | None = None) -> dict:
    title = names.AXES[axis]["title"]
    return {"axis": axis, "side": side, "title": title, "label": names.AXES[axis][side][1], "by": by, "say": text, "quote": quote}


# 축마다 고를 수 있는 값과, AI 답을 못 썼을 때만 두는 값 (글 꼴은 업종에서 흔한 꼴)
SIDES = {"read": ("skim", "full"), "time": ("now", "save"), "value": ("worth", "aura"), "shape": ("story", "criteria")}
SPARE = {"read": "full", "time": "save", "value": "worth"}


def axes(ind: dict, conditions: dict, ai: dict) -> list[dict]:
    """네 축을 모두 AI가 정해요 (2026-12-13 카티 결정. 전에는 셋을 코드가 낱말로 정했어요). ai는 {축: 값, 축_quote: 가이드 문장}이에요.
    가이드에 없는 문장은 부르는 쪽이 이미 뺐고(인용만 버려요), AI가 고른 값은 그대로 써요. 기자단만 글 꼴이 정해져 있어요 (체험한 것처럼 쓰면 안 돼서예요, p6)."""
    out = []
    for axis, sides in SIDES.items():
        if axis == "shape" and conditions.get("campaign_type") == "기자단":
            out.append(say(axis, "criteria", "rule", "기자단이라 다녀온 것처럼 쓰지 않고 항목을 나눠 소개해요"))
        elif ai.get(axis) in sides:
            quote = ai.get(f"{axis}_quote") or None
            out.append(say(axis, ai[axis], "ai", "가이드 문장을 보고 정했어요" if quote else "가이드와 읽을 사람을 보고 정했어요", quote))
        elif axis == "shape":
            out.append(say(axis, usual_shape(ind["kind"], ind.get("meet")), "ref", "비슷한 글에서 흔히 쓰는 방식으로 뒀어요"))
        else:
            out.append(say(axis, SPARE[axis], "code", "아직 정하지 못해서 흔한 쪽으로 뒀어요"))
    return out


def spread(total: int, n: int) -> list[int]:
    """total을 n칸에 고르게. 남는 것은 앞 칸부터 하나씩."""
    return [total // n + (1 if i < total % n else 0) for i in range(n)] if n else []


def assemble(ind: dict, sides: dict, conditions: dict, locked: dict, reason: str, cover: str, cons: bool = True, guide: str = "", rows: list[dict] = (), wants: str = "") -> dict:
    """블록 차례·글자 수·사진 수·찍을 사진. 가이드가 정한 자리는 가이드대로(locked), 숫자는 가이드가 먼저예요.
    cons가 아니면(가이드가 아쉬운 점도 적어 달라고 하지 않았으면) 아쉬운 점 블록을 두지 않고 그 몫은 세부 블록에 나눠요 (2026-12-12 카티 결정).
    rows는 블로거가 적은 답이에요: 칸의 종류와 차례가 여기서 달라져요 (slots.pick). wants는 읽을 사람과 고를 이유의 말이에요: 모자라서 칸을 더할 때 먼저 볼 것이에요."""
    guide_chars = mins(conditions, "length")
    counts = has(conditions, "photo_count")
    guide_photos = any(isinstance(p.get("min"), int) and p["min"] > 0 and not p.get("subject") for p in counts)
    need = sum(p["min"] for p in counts if isinstance(p.get("min"), int) and p["min"] > 0 and p.get("subject"))
    # 초안의 사진 자리와 같은 함수예요. 가이드에 전체 장수가 없으면 대상 사진에 대표 사진 한 장을 더한 수보다는 많게 (대상 장수는 전체 장수가 아니에요)
    photos = max(1, draft.photo_range(conditions, max(DEFAULT_PHOTOS, need + 1))[0])
    total = guide_chars + max(OVER, int(guide_chars * draft.LENGTH_OVER)) if guide_chars else draft.goal_chars(conditions) or DEFAULT_CHARS
    total = max(guide_chars or 0, draft.capped(conditions, total))      # 초안의 [글자 수]와 같은 목표 (2026-12-10)
    visit, press = ind["meet"] == "visit", conditions.get("campaign_type") == "기자단"
    now, skim = sides["time"] == "now", sides["read"] == "skim"
    share = SHARE if cons else {**SHARE, "detail": SHARE["detail"] + SHARE["cons"]}
    practical = visit and ind["kind"] in PRACTICAL_KINDS
    room = max(total * share["detail"] / 100, (photos - 1) / slots.SLOT_PHOTOS * slots.SLOT_CHARS)      # 칸마다 사진 이름 넷을 다 써도 모자랄 때만 칸을 더해요 (2026-12-30 카티 결정)
    picked, _, fed = slots.pick(ind["kind"], ind["meet"], guide, rows, room, sides["shape"] != "story", ("간판 " if now else "") + wants, asked_of(conditions), (PRACTICAL,) if practical else (), conditions.get("product_name") or "")
    core = next((s.name for s in picked if s.core), "")
    picked = [(s.name, s.shots) for s in picked if not (press and s.name == slots.GOT)]      # 기자단은 받은 상자를 여는 글이 아니에요
    keep = max(3, min(len(picked), photos - 1))
    if len(picked) > keep:          # 사진이 블록보다 적으면 뒤쪽 블록을 한 자리로 합쳐요
        rest = picked[keep - 1:]
        while len("·".join(n for n, _ in rest)) > 30:      # 칸 이름은 30자까지예요 (contracts). 쓸 것이 없는 칸부터 빼고, 중심 칸은 두어요
            rest.remove(min((x for x in reversed(rest) if x[0] != core), key=lambda x: x[0] in fed))
        picked = picked[: keep - 1] + [("·".join(n for n, _ in rest), tuple(s[i] for i in range(2) for _, s in rest)[:4])]
    table = " 표" if sides["shape"] == "criteria" else ""

    # (블록, 묶음, 잠김) — 묶음은 글자 비율을 나눌 때 써요
    blocks = [("협찬 문구", None, False)]
    if locked.get("first"):
        blocks.append(("가이드가 정한 첫 문단", None, True))
    blocks += [("총평", "lead", False), ("대표 사진", None, bool(locked.get("cover")))]
    if visit and now:
        blocks.append(("위치 한 줄", "middle", False))
    if skim:
        blocks.append(("한눈에 정리" + table, "middle", False))
    if practical and now:
        blocks.append((PRACTICAL, "middle", False))
    blocks += [(name, "detail", False) for name, _ in picked]
    if cons:
        blocks.append(("아쉬운 점", "cons", False))
    if not skim:
        blocks.append(("정리" + table, "middle", False))
    if practical and not now:
        blocks.append((PRACTICAL, "middle", False))
    if visit and not now:
        blocks.append(("위치", "middle", False))
    if now and visit and ind["kind"] != "숙박·여행" and not any(n.endswith("길") for n, _ in picked):      # 들어가는 길, 찾아가는 길이 있으면 두지 않아요. 숙소의 가는 길은 맨 앞 칸이에요 (2026-12-30 카티 결정)
        blocks.append(("가는 길", "end", False))
    elif has(conditions, "link") and not visit:
        blocks.append(("구하는 길", "end", False))
    # 꼭 넣을 문구는 블록이 아니라 글 문장 안에 들어가요 (2026-12-10: 따로 된 블록이라 AI가 글 끝에 한 줄로 썼어요)
    if wants_video(conditions):           # 초안은 동영상 자리를 두는데 글 구성에는 칸이 없었어요 (2026-12-22, #359: 실제 가이드 20개 중 17개가 동영상을 요구)
        blocks.append(("동영상", None, False))
    blocks += [(name, None, False) for name, kind in (("지도", "map"), ("링크", "link")) if has(conditions, kind)]
    blocks.append(("마무리 · 태그", "end", False))

    groups: dict[str, list[int]] = {}
    for i, (_, g, _) in enumerate(blocks):
        if g:
            groups.setdefault(g, []).append(i)
    chars = [0] * len(blocks)
    for g, idx in groups.items():
        size = [2 if g == "detail" and fed & {*slots.pieces(blocks[i][0])} else 1 for i in idx]      # 쓸 것이 있는 칸은 두 배로 길게 (우리 기준)
        for i, n in zip(idx, size):
            chars[i] = round(total * share[g] / 100 * n / sum(size) / 5) * 5
    chars[groups["detail"][0]] += max(0, total - sum(chars))        # 반올림으로 모자란 글자는 첫 세부 블록에
    pics = [0] * len(blocks)
    pics[next(i for i, b in enumerate(blocks) if b[0] == "대표 사진")] = 1
    for i, n in zip(groups["detail"], spread(photos - 1, len(groups["detail"]))):
        pics[i] = n

    # 가이드가 정한 대표 사진은 안내 말이 아니라 그 줄이 말한 찍을 것이에요 (2026-12-22 카티 결정)
    fixed = next((s for ln in (guide or "").split("\n") if COVER_ASK.search(ln) for s in [draft.photo_scene(ln)] if s), "") if locked.get("cover") else ""
    if locked.get("cover") and not fixed:
        cover = draft.COVER              # 줄에서 찍을 것을 못 읽었으면 우리 추천을 대표 사진으로 말하지 않아요 (가이드가 먼저)
    shots = [{"scene": (fixed or cover or (f"고를 이유가 보이는 장면: {reason}" if reason else "가게나 제품 전체"))[:60],
              "part": "대표 사진", "count": 1, "from": "guide" if locked.get("cover") else "reason", "cover": True}]
    for p in has(conditions, "photo_count"):
        subject = p.get("subject")
        if isinstance(subject, str) and subject.strip():
            shots.append({"scene": subject.strip()[:60], "part": "가이드 사진", "count": p.get("min") or 1, "from": "guide", "cover": False})
    # 장수 없이 어떤 장면을 넣으라는 사진 조건 (judgment, about: photo. 2026-12-08)도 가이드 사진으로 먼저 넣어요. 가이드 문장 그대로예요.
    # 넣지 말라는 조건은 찍을 사진이 아니라서 아래 주의(notes)에 둬요
    banned = []
    for c in photo_rules(conditions):
        said = (c.get("guide_quote") or {}).get("text") or c.get("label") or ""
        said = " ".join(said.split())
        if not said or "배너" in said or fixed and COVER_ASK.search(said):      # 배너는 찍을 사진이 아니고, 대표 사진은 위에서 한 번 넣었어요
            continue
        if DONT.search(said):
            banned.append(said)
        else:
            shots.append({"scene": (draft.photo_scene(said) or said)[:60], "part": "가이드 사진", "count": 1, "from": "guide", "cover": False})
    scenes = dict(picked)
    room = photos - sum(s["count"] for s in shots)        # 찍을 사진을 다 더하면 전체 장수예요 (2026-12-13. 전에는 대상 사진을 전체에 더 얹어 세서 초안의 자리보다 많았어요)
    if room < 0 and len(shots) > 1 and not locked.get("cover"):
        shots = [{**shots[1], "cover": True}, *shots[2:]]      # 대상 사진만으로 꽉 차면 그 첫 장이 대표 사진이에요
    for (name, _, _), n in zip(blocks, pics):
        n = min(n, room)
        if name in scenes and n > 0:                      # 앞의 두 이름을 두 장씩 쓰고도 모자라면 뒤의 두 이름도 써요 (2026-12-30 카티 결정)
            shots += [{"scene": s, "part": name, "count": c, "from": "industry", "cover": False} for s, c in zip(scenes[name], spread(n, min(n, max(2, (n + 1) // 2), len(scenes[name]))))]
            room -= n
    notes = [f"가이드: {said}"[:80] for said in banned][:2] + ["대표 사진은 작게 보여도 알아보게 가까이 한 장 더 찍어요"]
    if visit:
        notes.append("다른 손님 얼굴이 나오지 않게 찍어요")
    if ind["meet"] == "online":
        notes.append("가이드가 허락한 화면만 찍어 주세요")
    if ind["claims"] == "body":
        notes.append("얼굴·피부·쓰기 전후 장면은 넣지 않아요")
    layout = [] if locked.get("order") else [{"part": name, "chars": c, "photos": n, "locked": lock}
                                             for (name, _, lock), c, n in zip(blocks, chars, pics)]
    return {"layout": layout, "order_locked": bool(locked.get("order")), "shots": shots[:20], "notes": notes[:4],
            "size": {"chars": total, "photos": photos, "chars_from": "guide" if guide_chars else "ours",
                     "photos_from": "guide" if guide_photos else "ours"}}


def asked_of(conditions: dict) -> list[str]:
    """가이드가 무엇을 쓰거나 찍으라고 한 말. 그 칸은 답이 없어도 둬요 (slots.pick). 넣지 말라는 말은 빼요."""
    said = [str((c.get("params") or {}).get("subject") or (c.get("guide_quote") or {}).get("text") or "") for c in conditions.get("conditions") or [] if c.get("type") in ("judgment", "photo_count")]
    return [s for s in said if not DONT.search(s)]


def candidates(conditions: dict, guide: str, memo: str = "") -> dict:
    """엔진 5에 미리 주는 칸 이름 (#292): slots(이 업종의 칸, 차례대로), told(그 차례가 블로거가 적은 일의 차례인지), common(같이 쓰는 칸).
    읽을 사람을 아직 몰라서 쓸 수 있는 칸을 모두 넣고, 이 글에 없는 칸은 코드가 빼요 (arrange). 고정 칸(HEAD_FIXED, TAIL_FIXED)은 코드가 두니 넣지 않아요."""
    kind, meet = industry.of(conditions)
    every, told, _ = slots.pick(kind, meet, guide, rows_of(conditions, guide, memo), 10 ** 6, product=conditions.get("product_name") or "")
    mine = [s.name for s in every]
    common = [n for n in COMMON_PARTS if (n != "아쉬운 점" or draft.asks_cons(conditions, guide)) and (n != PRACTICAL or kind in PRACTICAL_KINDS and meet == "visit")
              and n != "가는 길" and (meet == "visit" or n not in ("위치 한 줄", "위치"))]      # "가는 길"은 들어가는 길이 없을 때만 코드가 둬요
    return {"slots": mine, "told": told, "common": common}


def part_key(part: str) -> str:
    """칸 이름을 견줄 때 쓰는 꼴 (띄어쓰기를 하나로, 끝의 " 표"는 떼요)."""
    return re.sub(r"\s*표$", "", " ".join(str(part or "").split()))


def arrange(typed: dict, names: list[str], told: bool = False) -> dict:
    """엔진 5가 낸 칸 차례(names)로 typed["layout"]의 가운데 칸 차례를 정해요. 돌려주는 것: {"problems": 걸린 까닭, "inserted": 끼워 넣은 칸 수, "changed": 기본 차례와 다른지}.
    - 고정 칸: 앞의 HEAD_FIXED와 뒤의 TAIL_FIXED는 그 자리 그대로예요 (가이드가 정한 첫 문단·지도·링크 자리도 여기예요).
    - 칸 찾기: 가운데 칸마다 엔진 5가 낸 그 이름(또는 "·"로 합친 칸이면 그 조각)의 첫 자리예요. 목록에 없는 이름은 버려요.
    - 빠진 칸 (2026-12-13 카티 결정): 엔진 5가 낸 칸의 차례는 그대로 두고, 빠진 칸만 기본 차례에서 바로 앞에 있던 칸 뒤에 끼워 넣어요 (맨 앞 칸이면 맨 앞).
    - 때가 정해진 칸 (slots.when): 엔진 5가 옮겼어도 앞뒤 자리로 되돌려요. 바로 갈 곳을 찾는 사람의 가격·영업시간 칸은 업종 칸보다 앞이에요 (2026-12-30 카티 결정).
    - 겪은 차례: 글 꼴이 겪은 차례(story)거나 블로거가 적은 일의 차례(told)면 업종 칸끼리는 차례가 그대로여야 해요. 걸리면 기본 차례예요.
    가이드가 글 차례를 정했으면 layout이 비어 있어서 아무것도 하지 않아요."""
    layout = typed.get("layout") or []
    if not layout:
        return {"problems": [], "inserted": 0, "changed": False}
    head = 0
    while head < len(layout) and layout[head]["part"] in HEAD_FIXED:
        head += 1
    tail = len(layout)
    while tail > head and layout[tail - 1]["part"] in TAIL_FIXED:
        tail -= 1
    middle = layout[head:tail]
    said = [part_key(n) for n in names if isinstance(n, str) and n.strip()]
    at = {}
    for b in middle:
        keys = {part_key(b["part"]), *(part_key(k) for k in b["part"].split("·"))}
        at[b["part"]] = next((i for i, n in enumerate(said) if n in keys), None)
    moved = sorted((b for b in middle if at[b["part"]] is not None), key=lambda b: at[b["part"]])
    inserted = 0
    for i, b in enumerate(middle):
        if at[b["part"]] is None:
            before = middle[i - 1] if i else None
            moved.insert(moved.index(before) + 1 if before else 0, b)
            inserted += 1
    sides, ind = {a["axis"]: a["side"] for a in typed.get("axes") or []}, typed.get("industry") or {}
    lived = {s.name for s in slots.of(ind.get("kind"), ind.get("meet"))}
    is_lived = lambda b: any(part_key(k) in lived for k in b["part"].split("·"))
    if (sides.get("shape") == "story" or told) and [b["part"] for b in moved if is_lived(b)] != [b["part"] for b in middle if is_lived(b)]:
        return {"problems": ["겪은 차례가 바뀜"], "inserted": inserted, "changed": False}
    spots = [i for i, b in enumerate(moved) if is_lived(b)]
    for i, b in zip(spots, sorted((moved[i] for i in spots), key=lambda b: slots.when(b["part"]))):
        moved[i] = b
    late = next((b for b in moved[spots[0]:] if b["part"] == PRACTICAL), None) if spots and sides.get("time") == "now" else None
    if late:
        moved.remove(late)
        moved.insert(spots[0], late)
    typed["layout"] = layout[:head] + moved + layout[tail:]
    return {"problems": [], "inserted": inserted, "changed": moved != middle}


def decide(conditions: dict, guide: str, locked: dict, reason: str, cover: str, ai: dict, memo: str = "", wants: str = "") -> dict:
    """PromReader 결과 (reader-result의 promreader). ai: 네 축의 값과 인용 (axes). 인용은 가이드에 있는 것만 들어와요."""
    kind, meet = industry.of(conditions)
    ind = {"kind": kind, "meet": meet, "claims": "body" if kind in BODY_KINDS or BODY_WORDS.search(guide) else "none"}
    picked = axes(ind, conditions, ai)
    sides = {a["axis"]: a["side"] for a in picked}
    key = tuple(sides[a] for a in ("read", "time", "value", "shape"))
    code = "".join(names.AXES[a][sides[a]][0] for a in names.ORDER)
    return {"code": code, "name": names.TYPES[key][0], "axes": picked, "industry": ind,
            **assemble(ind, sides, conditions, locked, reason, cover, draft.asks_cons(conditions, guide), guide, rows_of(conditions, guide, memo), wants)}
