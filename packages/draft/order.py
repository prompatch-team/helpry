"""지어낸 [예시]의 때를 맞추고, 추천할 사람을 한 번만 말하게 해요 (2026-12-30 카티 결정).

글의 차례: 고르기와 기다리기 → 받기(음식이 나옴, 상자를 받음, 체크인) → 처음 본 모습 → 먹거나 쓰기 → 느낌 → 누구에게 맞는지.
적은 답과 가이드 사실은 움직이지 않아요. 답보다 때가 어긋난 [예시]만 맞는 자리로 옮기고, 맞는 자리가 없으면 빼요.
"""
# ponytail: 우리 기준 낱말로만 때를 알아요. 때를 모르는 문장은 AI가 고른 자리에 그대로 둬요

from __future__ import annotations

import re

from packages.draft import own, short

BEFORE, LOOKING, CHOOSE, WAIT, GOT, FIRST, MIX, SIP, USE, SLEPT, DONE, AGAIN, WHO = -2, 1.9, 2, 3, 3.5, 3.7, 3.8, 3.9, 4, 23, 88, 95, 99
PHASE = ((WAIT, 0), (GOT, 1), (FIRST, 2), (80, 3))      # 이 때까지는 그 차례. 넘으면 4 (다 먹거나 쓴 뒤)
WHOM = re.compile(r"추천(?:하|해|드)|권하고|권해|(?:사람|분)(?:들)?(?:에게|한테|이라면|께|은|도|이)(?:는|도)?\s.{0,40}(?:좋|맞|어울|만하|만해|즐기|즐길|생각날)|(?:가|오|쓰|먹|묵|들르)기\s좋은\s(?:곳|집|구성|제품|가게|숙소|카페)|(?:저처럼|나처럼)\s.{0,40}다면|좋아(?:한다면|하신다면)")      # 누구에게 맞는지 말한 문장
NEXT = re.compile(r"(?:다음에(?:는|도)?|다음번(?:에|에는)?|또|다시\s(?=오|온|올|가|간|갈|방문|들르|찾))\s?.{0,70}(?:싶|생각|예정|볼 것|갈 것|올 것|때(?:는|도))")
BEFORE_IT = re.compile(r"어디로\s갈지|(?:이곳|여기|이\s집|이\s가게)(?:을|를|로|으로)?\s(?:정했|정하|골랐|고르|찾아)|(?:가|오|사|고르|받|시키|주문하|예약하|예약을 하|써 보|먹어 보|들르|신청하)기\s?전|(?:미리|검색|후기).{0,12}(?:찾아|검색|읽|봤|보고|떠올)|(?:사진|이름)(?:으로|만)만?\s(?:보|봐|듣|들어).{0,40}궁금|검색부터|(?:어떤|무슨)\s(?:맛|느낌|모습|음식|식감|향|모양)일지.{0,20}궁금")
WAITING = re.compile(r"기다리(?:는|며|면서|다)|기다렸|주문하고\s나|(?:나오|도착하)면\s")
SERVED = re.compile(r"(?:나왔을|놓였을|나올)\s때|나오자|놓이자|놓이는\s동안|열어\s보고\s싶|(?:음식|솥|그릇|접시|상|음료|잔|한\s상)(?:이|가)?\s.{0,8}(?:나왔|놓였|차려)|차려[지졌진]|받아\s?들")
BOX = re.compile(r"상자|택배|포장을|꺼냈을\s때|받자마자|처음\s?(?:받|꺼냈|들어\s?봤)")
LOOK = re.compile(r"사진(?:보다|이랑|하고)|눈에\s(?:먼저\s)?들어[왔오온]|뚜껑을\s?(?:여니|열)|첫인상|처음\s(?:봤|보고|본)")
SHOT = re.compile(r"사진부터|각도|(?:한\s장|몇\s장|서둘러)\s(?:더\s)?(?:찍|남기)|사진으로\s남기")      # 먹기 전에 찍는 사진
EAT = re.compile(r"한\s?(?:입|모금|숟|술|젓가락)|첫\s?(?:입|모금|숟)|먹[어을는다으었]|먹기(?!\s?전)|넣[어었]|마[시셔셨]|씹|비[비벼볐]|숟가락|젓가락|떠서|쫄깃|고슬|바삭|배가?\s?불|반찬|섞[으어었]")
NOT_EATEN = re.compile(r"(?<![가-힣])(?:못|안)\s?(?:먹|마[시셨셔])|(?:먹|마시)지[는도]?\s?(?:못|않)")
TASTE = re.compile(r"맛|손이\s가|고소|달콤|달달")
SIPPED = re.compile(r"처음에|먼저\s한\s?(?:입|모금|숟|술)|첫\s?(?:입|모금|숟|술)")
OVER = re.compile(r"다\s?(?:먹|비우|쓰|마시)고|계산(?:하고|을\s(?:하고|마))|(?:나서|나가|나오|떠나|일어나|일어서)(?:면서|며|는\s길|기\s전)|집(?:까지|으로|에)\s(?:걸|가|갔|오|왔|와|돌아)|돌아(?:가|갔|왔|와)|마지막\s(?:한\s)?(?:입|모금|숟|조각)|비우고\s나|식사를\s마|기억에\s남|나오면서도|돌아오는\s길|집에\s(?:와|돌아)")
PICKING = re.compile(r"메뉴판|메뉴를|(?<!사진을 )(?<!쪽을 )(?:고르(?!게)|골랐|골라(?!서\s.{0,8}(?:집|먹|떼|담)))|시켰|시킬|시켜|주문|로\s정(?:하|했)|먹어\s?보기로")
MIXED_IT = re.compile(r"비[비벼볐](?!.{0,20}먹)|저[어었](?!.{0,20}마)")      # 먹기 전에 비비거나 저은 일
WEIGHING = re.compile(r"고민|비교|훑|한참|눈이|눈에|읽어")      # 정하기 전에 살펴본 말
ASLEEP = re.compile(r"(?<![가-힣])(?:푹 |일찍 |늦게 )?(?:잤|잠들|잠이)")


def when(text: str, kind: str, said: bool = False) -> float | None:
    """한 문장이 언제의 일인지. 모르면 None. said: 적은 답. 제품의 답은 때를 안 적었으면 쓰는 이야기예요. kind: draft.told_kind (가서 쓰는 글 visit, 숙소 stay, 그 밖은 받아서 쓰는 글)."""
    from packages.draft import draft as base
    text = base.unmark(text)
    if WHOM.search(text):
        return WHO
    if NEXT.search(text):
        return AGAIN
    if BEFORE_IT.search(text):
        return BEFORE
    if OVER.search(text):
        return DONE
    if kind == "stay":
        return SLEPT if (at := base.staged(text, kind)[0][1]) is None and ASLEEP.search(text) else at
    if kind != "visit":
        return CHOOSE if re.search(r"골랐|고를|고르게\s됐|정하기로|주문(?:하기로|했)|사기로", text) else GOT if BOX.search(text) else FIRST if LOOK.search(text) else USE if said else None
    for rx, at in ((WAITING, WAIT), (SERVED, GOT), (LOOK, FIRST), (SHOT, FIRST)):
        if rx.search(text):
            return at if at != FIRST or not PICKING.search(text) else LOOKING
    if PICKING.search(text) and WEIGHING.search(text):
        return LOOKING
    if PICKING.search(text):                             # "귤차를 시켰고 동생은 코코아를 마셨어요"도 시킨 이야기예요
        return CHOOSE
    if EAT.search(text):
        return SIP if SIPPED.search(text) else MIX if MIXED_IT.search(text) else USE
    at = base.staged(text, kind)[0][1]
    return at if at is not None and at != base.EATING else USE if at is not None else None


def phase(at: float) -> int:
    return next((n for top, n in PHASE if at <= top), 4)


def one_whom(draft: dict) -> list[str]:
    """추천할 사람과 "다음에는 ~하고 싶다"는 글 전체에서 한 번씩만: 답이나 가이드가 말했으면 [예시]는 모두 빼고, 아니면 맨 뒤의 [예시] 하나만 남겨요. 뺀 문장을 돌려줘요."""
    from packages.draft import draft as base
    gone = []
    for rx in (WHOM, NEXT):
        rows = [(b, p) for b in own._bodies(draft) for p in b["parts"] if rx.search(base.unmark(p["text"]))]
        made = [(b, p) for b, p in rows if p.get("example")]
        extra = made if len(made) < len(rows) else made[:-1]
        for b, p in extra:
            b["parts"] = [q for q in b["parts"] if q is not p]
        gone += extra
    _tidy(draft)
    return [base.unmark(p["text"]) for _, p in gone]


def not_tasted(draft: dict) -> list[str]:
    """"저는 한 입도 못 먹었어요" 바로 뒤의 "씹는 맛이 좋았어요"를 빼요: 못 먹은 것을 먹은 것으로 읽혀요. 뺀 문장을 돌려줘요."""
    from packages.draft import draft as base
    gone, denied = [], False
    for b in own._bodies(draft):
        kept = []
        for p in b["parts"]:
            text = base.unmark(p["text"])
            if not p.get("example"):
                denied = p["from"] == ["memo"] and bool(NOT_EATEN.search(text))
            elif denied and (EAT.search(text) or TASTE.search(text)):
                gone.append(text)
                continue
            kept.append(p)
        b["parts"] = kept
    _tidy(draft)
    return gone


def told_facts(draft: dict, names: list[str]) -> list[str]:
    """글에 있는 가이드 문장과 같은 사실만 또 말한 [예시]를 빼요: "색은 남색, 귀리색이에요" 앞의 "색은 귀리색과 남색 가운데 고를 수 있어요". 뺀 문장을 돌려줘요."""
    from packages.draft import draft as base
    bare = lambda s: short._no_names(base.unmark(s), names)
    known = [t for b in own._bodies(draft) for p in b["parts"] if p["from"] == ["guide"] and not p.get("example") and len(short._content(t := bare(p["text"]))) > 1]
    gone = []
    for b in own._bodies(draft):
        extra = [p for p in b["parts"] if p.get("example") and not base.EXPERIENCE.search(base.unmark(p["text"])) and any(short.says_again(t, [bare(p["text"])]) for t in known)]
        b["parts"] = [p for p in b["parts"] if p not in extra]
        gone += [base.unmark(p["text"]) for p in extra]
    _tidy(draft)
    return gone


def _tidy(draft: dict) -> None:
    draft["blocks"] = [b for b in draft["blocks"] if b.get("kind") != "text" or b.get("fixed") or b.get("parts")]
    own._sync(draft)


def in_order(draft: dict, rows: list[dict], kind: str) -> list[str]:
    """때가 어긋난 [예시]를 맞는 자리로 옮기고, 어디에 둬도 답보다 늦은 것은 빼요. 뺀 문장을 돌려줘요. rows: own.rows_of."""
    from packages.draft import draft as base
    blocks = draft["blocks"]
    body = [i for i, b in enumerate(blocks) if b.get("kind") == "text" and not b.get("fixed") and b.get("parts") and not base.is_head_block(b) and not base.opening_only(b)]
    if len(body) < 3:
        return []
    start, end = body[0] + 1, body[-1] + 1               # 첫 문단은 소개 줄이라 그대로예요
    line: list[dict] = []                                # 글을 문장 하나씩 펴요: 문장이거나, 옮기지 않는 블록(사진, 소제목)
    for i in range(start, end):
        b = blocks[i]
        movable = i in body
        for n, p in enumerate(b["parts"]) if movable else [(0, None)]:
            line.append({"b": b, "p": p, "head": n == 0, "said": (said := bool(p and p["from"] == ["memo"] and not p.get("example"))), "made": bool(p and p.get("example")), "at": _time(p, kind, said) if p else None})
    units: list[list[dict]] = []                         # 같이 옮길 것: 이어진 [예시]는 때가 같은 만큼 한 덩어리
    for x in line:
        last = units[-1] if units else None
        joins = last and x["made"] and last[-1]["made"] and x["b"] is last[-1]["b"] and (
            x["at"] is None or short.LINKED.match(base.unmark(x["p"]["text"])) or short.FOLLOWS.match(base.unmark(x["p"]["text"])) or _at(last) in (None, x["at"]))
        last.append(x) if joins else units.append([x])
    tied = lambda a, b: a[-1]["said"] and b[0]["said"] and short.same_story(a[-1]["p"]["text"], b[0]["p"]["text"], rows)

    def off(rest: list, k: int, at: float) -> tuple[int, int]:
        """그 자리에 두면 어긋나는 수: 뒤의 일이 앞에 있는 것이 더 나빠요."""
        early = sum(1 for u in rest[:k] if (t := _at(u)) is not None and t > at)
        late = sum(1 for u in rest[k:] if (t := _at(u)) is not None and t < at)
        return early * 2 + late, early
    for _ in range(3):
        moved = False
        for u in [u for u in units if u[0]["made"] and _at(u) is not None]:
            here = next(i for i, x in enumerate(units) if x is u)
            rest = units[:here] + units[here + 1:]
            free = [k for k in range(len(rest) + 1) if k in (here, 0) or (not tied(rest[k - 1], rest[k]) if k < len(rest) else _at(u) >= DONE and rest[-1][-1]["said"])]      # 글의 맨 끝에는 다 먹거나 쓴 뒤의 일만, 끝이 답일 때만
            cost = lambda k: (off(rest, k, _at(u))[0], 0 < k < len(rest) and rest[k - 1][-1]["b"] is rest[k][0]["b"], abs(k - here))
            best = min(free, key=cost)
            if cost(best)[0] < cost(here)[0]:
                rest.insert(best, u)
                units, moved = rest, True
        if not moved:
            break
    gone = []
    for u in [u for u in units if u[0]["made"] and _at(u) is not None]:
        k = next(i for i, x in enumerate(units) if x is u)
        if phase(_at(u)) == 4 and any(_at(x) is not None and phase(_at(x)) < 4 for x in units[k + 1:]):      # 다 먹거나 쓴 뒤의 일은 먹거나 쓴 이야기 뒤에만 (2026-12-30 카티 결정)
            units.pop(k)
            gone += [base.unmark(x["p"]["text"]) for x in u]
        elif phase(_at(u)) < 3 and any(x[0]["said"] and _at(x) is not None and phase(_at(x)) > max(phase(_at(u)), 1) for x in units[:k]):
            units.pop(k)
            gone += [base.unmark(x["p"]["text"]) for x in u]
    out: list[dict] = []
    for u in units:
        for x in u:
            if x["p"] is None:
                out.append(x["b"])
            elif out and (out[-1].get("_of") is x["b"] or x["made"] and _goes_on(out[-1], x["p"], kind)):
                out[-1]["parts"].append(x["p"])
            else:
                out.append({**x["b"], "parts": [x["p"]], "_of": x["b"]})
    for b in out:
        b.pop("_of", None)
    draft["blocks"] = blocks[:start] + out + blocks[end:]
    _tidy(draft)
    return gone


def _time(p: dict, kind: str, said: bool) -> float | None:
    """글 속 문장의 때. "컵은 두툼한 유리컵이에요", "고를 때는 폭을 봐요"처럼 겪은 일이 아닌 [예시]는 때가 없어서 옮기지 않아요."""
    from packages.draft import draft as base
    if not said and not p.get("example"):
        return None
    at = when(p["text"], kind, said)
    return at if said or at in (AGAIN, WHO) or base.EXPERIENCE.search(base.unmark(p["text"])) else None


def _goes_on(b: dict, p: dict, kind: str) -> bool:
    """같은 때의 [예시]끼리는 한 문단으로 (세 문장까지)."""
    if b.get("kind") != "text" or b.get("fixed") or not b.get("parts") or not all(q.get("example") for q in b["parts"]) or len(b["parts"]) > 2:
        return False
    a, c = _time(b["parts"][-1], kind, False), _time(p, kind, False)
    return a is not None and c is not None and phase(a) == phase(c)


def _at(unit: list[dict]) -> float | None:
    return next((x["at"] for x in unit if x["at"] is not None), None)
