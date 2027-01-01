"""다 만든 초안을 말투 카드의 문단 길이, 끝맺음, 이모지에 맞춰요 (2026-12-30 카티 결정). 카드가 없으면 이어진 "~했어요"만 나눠요 (turns).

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
NOUN_OF = {"써 봤": "써 본", "먹어 봤": "먹어 본", "썼": "쓴", "먹었": "먹은", "들었": "들은"}
START_OF = {"써 봤": "써 보기", "먹어 봤": "먹어 보기", "썼": "쓰기", "먹었": "먹기", "들었": "듣기"}


def _trip_shapes(line: str, who: str, text: str) -> tuple[str, list[str]] | None:
    """(문장에서 바꿀 앞부분, 같은 뜻의 꼴들). line은 때를 말한 답 한 줄, who는 같이 간 사람 ("친구와 같이", "혼자"). 꼴의 첫째는 지금 그대로예요."""
    batchim = lambda w: bool(_coda(w[-1]))
    if (m := re.fullmatch(r"(.+)에 (다녀왔|묵었)어요[.]?", line)) and who:
        at, verb = m.groups()
        side = re.escape(re.sub(r" (?:같이|함께)$", "", who))
        if not (t := re.match(rf"({re.escape(at)}에 ({side}(?: 같이| 함께)?) {verb}){TAIL}", text)):
            return None
        whom_, end = t.group(2), t.group(3)      # "엄마와 같이 다녀온 건 주말이었어요"는 어색해서 쓰지 않고, "혼자"는 때 뒤에만 둬요 (2027-01-01 카티 결정)
        return t.group(0), [t.group(0), *([f"{whom_} {at}에 {verb}{end}"] if who != "혼자" else []), *([f"{at}, {whom_} {verb}{end}"] if " " in at else [])]
    if not (t := re.match(rf"{re.escape(re.sub('어요[.]?$', '', line))}{TAIL}", text)):
        return None
    end, be = t.group(1), lambda w: w + BE[t.group(1)][not batchim(w)]
    if m := re.fullmatch(rf"(.+)부터 {WHEN_VERB}어요[.]?", line):
        made = [f"{START_OF[m['verb']]} 시작한 건 {be(m.group(1))}"]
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


# 보고, 맛보고, 느낀 것을 말하는 줄기 (우리 기준 낱말). 여기 있는 말로 끝난 문장만 "~더라고요"로 바꿔요. 여러 뜻인 말("달다", "짜다", "적다", "차다")은 넣지 않아요
# ponytail: 목록에 적은 말만 알아요. 모르는 말은 그대로 둬요
FELT_HA = ("편|불편|신기|고소|담백|진|연|든든|시원|따뜻|따끈|쫄깃|바삭|촉촉|말랑|폭신|푹신|단단|튼튼|묵직|깨끗|조용|한적|아늑|넉넉|푸짐|간단|간편|편리|깔끔|선명|또렷|뽀송|은은|향긋|짭짤|매콤|새콤|달콤|달달|심심|답답|"
           "두툼|부족|충분|비슷|환|포근|상쾌|개운|얼얼|칼칼|구수|느끼|눅눅|퍽퍽|아담|독특|친절|고슬고슬|보들보들|꼬들꼬들|큼직|널찍|딱딱|쌉싸름|상큼|산뜻|싱싱|신선|미지근").split("|")
FELT_B = "맵|쉽|어렵|무겁|가볍|뜨겁|차갑|두껍|어둡|가깝|부드럽|귀엽|즐겁|아쉽|싱겁|미끄럽|매끄럽|시끄럽|번거롭|새롭|자연스럽".split("|")
FELT = "좋|괜찮|많|작|길|짧|높|낮|넓|좁|밝|얇|크|예쁘|빠르|느리|맛있|맛없|재미있|재밌|똑같|힘들".split("|")
SAW = ({own._past(s): s for s in FELT} | {f"{s}했어요": f"{s}하" for s in FELT_HA} | {own._past(s[:-1] + own._make(*own._split(s[-1])[:2]) + "우"): s for s in FELT_B}
       | {"느껴졌어요": "느껴지"})      # "~해졌어요"는 끝난 일이라 "~해지더라고요"로 바꾸면 늘 그렇다는 말이 돼요
CALM = {f"{s}{'하' if s in FELT_HA else ''}지" for s in (*FELT, *FELT_HA, *FELT_B)}      # "어렵지 않았어요"
# 앞말까지 봐야 본 것인지 아는 말: (앞말, 끝, 줄기)
SAW_AFTER = ((re.compile(r"것 $"), "같았어요", "같"), (re.compile(r"\d\s?(?:분|시간|초)(?:쯤|정도)? $|(?:^|\s)[가-힣]+ (?:분|시간)(?:쯤|정도)? $"), "걸렸어요", "걸리"), (re.compile(r"(?:기대|도움)[이가] $"), "됐어요", "되"),
             (re.compile(r"소리[가도] (?:\S+ )?$"), "들렸어요", "들리"), (re.compile(r"[이가도] (?:\S+ )?$"), "보였어요", "보이"), (re.compile(r"배가 $"), "불렀어요", "부르"),
             (re.compile(r"(?:냄새|향|향기|소리|맛|윤기)[이가도] (?:\S+ )?$"), "났어요", "나"), (re.compile(r"(?:간이|입에) (?:딱 |잘 )?$"), "맞았어요", "맞"))
OTHERS = re.compile(r"(?:^|\s)(?:주|하|오)셨어요$")      # 높여 말한 남의 일. "마셨어요"는 내가 한 일이에요
# "화분이 있었어요"처럼 눈에 보인 것. 내 사정("약속이 있었어요")과 하던 일("앉아 있었어요", "들어가 있었어요", "같이 있었어요")은 아니에요
# ponytail: 물건 이름인지는 글자로만 봐요. 두 글자가 안 되는 말("문이")과 "~도"는 놓쳐요
THERE = re.compile(r"(?:^|\s)([가-힣]{2,})(?<!같)(?<!많)(?<!깊)(?<!높)[이가] (?:(\S+) )?([있없])었어요$")
GOING = re.compile(r"(?:들어|돌아|올라|내려|걸어|찾아|따라|건너|다녀|놀러|보러|먹으러)$")
MINE = re.compile(r"(?:시간|약속|관심|경험|적|일|계획|생각|마음|자신|자신감|걱정|예정|기억|고민|여유|용기|추억|느낌|기분|기운|사람|아이|아들|딸|동생|언니|누나|오빠|남편|아내|친구|엄마|아빠|가족|이모|고양이|강아지|수|줄|필요|일정|수업|회의|말|이유|까닭|알레르기|비염|통증|두통|상처|습관|버릇|취미|우리|저희)$")
AT_HOME = re.compile(r"(?<![가-힣])(?:집에(?:는|도|서)?|(?:우리|저희|저|나)(?:는|도|랑|한테)?|제|내|제가|내가)(?![가-힣])")
LAID = ("달려", "걸려", "놓여", "쌓여", "열려", "적혀", "붙어", "켜져", "꺼져", "깔려", "담겨", "비어", "들어", "쓰여", "그려져", "남아")
DOING = re.compile(r"(?:[아어여워와해려켜져혀쳐겨가나서내]|고)$")
TURNED = re.compile(r"(?:더라(?:고|구)요|네요)[^가-힣]*$")
TURN_RUN, TURN_GAP = 3, 6                 # 같은 끝이 이만큼 넘게 이어진 곳에서만 바꾸고, 카드가 없으면 여섯 문장에 한 번까지예요 (2027-01-01 카티 결정)


def saw(text: str) -> str | None:
    """"국물이 진했어요." → "국물이 진하더라고요.". 보고, 맛보고, 느낀 것이고 바꿀 말이 하나로 정해질 때만이에요. 끝말 앞은 그대로예요."""
    body = re.sub(r"[.!~ ]+$", "", text)
    if not body.endswith("어요") or "추천" in body or "권하" in body:
        return None
    last = body.rsplit(None, 1)[-1]
    head, stem = body[:-len(last)], SAW.get(last)
    if last == "않았어요" and head.split()[-1:] and head.split()[-1] in CALM:
        stem = "않"
    if last == "컸어요" and re.search(r"(?:많이|훌쩍|쑥|아이[가는도]?|아기[가는도]?) ", head):      # 자랐다는 말이에요
        return None
    if not stem:
        stem = next((s for before, past, s in SAW_AFTER if last == past and before.search(head)), None)
    if not stem and (m := THERE.search(body)) and not MINE.search(m[1]) and not GOING.search(m[1]) and not AT_HOME.search(body) and (not m[2] or m[2] in LAID or not DOING.search(m[2])):
        stem = m[3]
    if stem and re.search(r"[을를]\s(?:\S+\s)?$", head):        # "비를 맞았어요", "크기를 작게 …"처럼 무엇을 한 말일 수 있어요
        return None
    if not stem and OTHERS.search(body):
        stem = last[:-3] + "시"
    return f"{head}{stem}더라고요{text[len(body):]}" if stem else None


def turns(draft: dict, card: dict | None, fixed: list[str], fits=lambda: True, told=lambda text: False) -> None:
    """"~했어요"가 세 문장 넘게 이어진 곳에서 본 것과 느낀 것을 "~더라고요"로 끝내요 (2027-01-01 카티 결정). 문장은 잇지 않고 끝말만 바꿔요.
    말투 카드가 있으면 카드에 "~고요"가 있을 때만 그 비율까지, 없으면 여섯 문장에 한 번까지예요. "~네요"는 쓰지 않아요: "냄새가 났네요"처럼 나중에 깨달은 말이 돼요. told: 가이드의 사실을 말한 문장인지 (바꾸지 않아요)."""
    from packages.draft import draft as base
    parts = [p for b in own._bodies(draft) for p in b["parts"] if p.get("from") != ["head"]]
    polite = lambda p: p["text"].rstrip(" .!~").endswith("어요") and base.is_past(p["text"])
    room, gap = len(parts), TURN_GAP
    if card:
        share = sum(e.get("share") or 0 for e in card.get("endings") or [] if str(e.get("form")).endswith("고요"))
        room = round(share * len(parts)) - sum(bool(TURNED.search(p["text"])) for p in parts)
        gap = max(2, round(1 / share)) if share else 0
    if sum(p["text"].rstrip(" .!?~").endswith("요") for p in parts) * 2 < len(parts):      # "했다"체, "했음"체 글
        return
    for i, p in enumerate(parts) if gap else ():
        if room <= 0:
            return
        if not polite(p) or any(TURNED.search(q["text"]) for q in parts[max(0, i - gap + 1):i + gap]):
            continue
        a = b = i
        while a and polite(parts[a - 1]):
            a -= 1
        while b + 1 < len(parts) and polite(parts[b + 1]):
            b += 1
        if b - a < TURN_RUN or a == i or "guide" in p["from"] or p["from"] == ["style"] or told(p["text"]):      # 이어진 첫 문장은 그대로 둬요
            continue
        made = saw(p["text"])
        if made and not any(w in p["text"] and w not in made for w in (f.rstrip(" .!") for f in fixed)) and _swap(draft, p, made, fits):
            room -= 1


def follow(draft: dict, card: dict | None, fixed: list[str], fits=lambda: True, memo: str | None = None, product: str | None = None) -> None:
    """추천하는 문장의 끝말을 나누고, 말투 카드의 문단 → 끝맺음 → 이모지 차례로 맞춰요. 글을 다 만든 뒤에 한 번만 불러요. fits: 글자 수가 가이드에 맞는지."""
    whom(draft, memo, product, fixed, fits)
    if card:
        paragraphs(draft, card)
        endings(draft, card, fixed, fits)
        emoji(draft, card, fixed, fits)
        own._sync(draft)
