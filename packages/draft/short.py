"""짧은 답(공백 빼고 200자 미만)의 뜻 지키기 (2026-12-29 카티 결정).

답을 짧게 적으면 AI가 쓴 경험 문장을 그대로 두어서 "한 시간 있었어요"가 "세 시간 있었어요"로, "못 마셨어요"가 "마셨어요"로 나갔어요.
differs가 문장을 적은 답과 견주고, settle이 뜻이 다른 문장을 적은 문장으로 되돌리고 빠진 답을 넣어요. AI는 부르지 않아요.
답이 200자 이상이면 own.py의 finish가 같은 일을 해요.
"""

from __future__ import annotations

import functools
import re

from packages.draft import own
from packages.draft.once import once
from packages.draft.own import CASE_OF, ME_WORDS, ROLE, _coda, _forms, _make, _open, _split, _stems, _words, crossed, roles

# ── 견주기: 수, 안·못, 정도, 때, 누가 누구에게, 차례, 답에 없는 말 ───────────────────────
# ponytail: 우리 기준 낱말로만 봐요. 모르는 말로 바꿔 쓴 문장("샀어요" → "구매했어요")은 다르다고 보고 적은 문장으로 되돌려요. 뜻이 틀리는 것보다 나아요

NUMBERS = {"하나": 1, "한": 1, "첫": 1, "둘": 2, "두": 2, "셋": 3, "세": 3, "넷": 4, "네": 4, "다섯": 5, "여섯": 6, "일곱": 7, "여덟": 8, "아홉": 9, "열": 10, "열한": 11, "열두": 12,
           "스무": 20, "스물": 20, "서른": 30, "마흔": 40, "쉰": 50, "반": 0.5}
SINO = {"일": 1, "이": 2, "삼": 3, "사": 4, "오": 5, "육": 6, "칠": 7, "팔": 8, "구": 9, "십": 10, "백": 100, "천": 1000, "만": 10000}
UNIT = r"(?:시간|주일|개월|번째|단계|가지|그릇|접시|조각|켤레|군데|바퀴|마리|자리|봉지|숟갈|스푼|[번개분명잔병주달일시살장곳박권벌층대석원판줄쪽칸팀모줌입년회차]|kg|cm|g|m|%)"
COUNT = re.compile(rf"(?<![가-힣\d.])(\d+(?:\.\d+)?|{'|'.join(sorted(NUMBERS, key=len, reverse=True))}|[{''.join(SINO)}]+)\s?({UNIT})")
COUNT_TAIL = r"(?:정도|쯤|씩|째|이나|나|만|에|로|과|와|은|는|이|가|을|를|도|의)*(?![가-힣])"
SPANS = {"하루": "1일", "이틀": "2일", "사흘": "3일", "나흘": "4일", "닷새": "5일", "엿새": "6일", "열흘": "10일", "일주일": "1주", "이주일": "2주", "보름": "15일", "반나절": "0.5낮", "한나절": "1낮", "혼자": "1명",
         "둘이": "2명", "둘이서": "2명", "셋이": "3명", "셋이서": "3명", "넷이": "4명", "넷이서": "4명", "절반": "0.5", "처음": "1번째", "첫": "1번째"}
SPAN_TAIL = r"(?:쯤|동안|만에|만|째|간|이나|은|는|이라|이었[가-힣]*|에|에는|엔|부터|서|갔[가-힣]*)?"
SPAN = re.compile(rf"(?<![가-힣])({'|'.join(sorted(SPANS, key=len, reverse=True))}){SPAN_TAIL}(?![가-힣])")
NOT_COUNT = re.compile(r"(?<![가-힣])(?:이번|이 분|일주일|이주일|한번(?= 더| 보| 가| 해))")
DENY = re.compile(r"(?<![가-힣])(?:안|못)(?![가-힣])|(?<![가-힣])(?:안|못)(?=[가-힣]{2,}(?:요|다|음|함|는데|고)(?![가-힣]))(?!안[경내방쪽팎전]|못지)|지[는도를]?\s?(?:않|못)|(?<![가-힣])없|아니|말고(?![가-힣])|실패")
DEGREE = re.compile(r"(?<![가-힣])(더|덜|많이|조금|좀|살짝|약간|가끔|자주|매일|날마다|매번|항상|늘|계속|내내|무척|아주|너무|꽤|훨씬|제일|가장|전혀|별로|거의|겨우|벌써|아직|먼저|다시|또|오래|금방|바로|천천히|빨리|잘)(?:씩|은|는)?(?![가-힣])")
SAME_DEGREE = {"좀": "조금", "살짝": "조금", "약간": "조금", "너무": "아주", "무척": "아주", "제일": "가장", "날마다": "매일", "항상": "늘", "또": "다시"}
MUST_DEGREE = {"더", "덜", "가끔", "별로", "거의", "겨우", "전혀"}                           # 빠지면 뜻이 달라지는 말
WHEN = re.compile(r"(?<![가-힣])(지난주|이번 주|지난달|이번 달|다음 주|다음 달|작년|올해|어제|그제|그저께|오늘|주말|평일|휴일|연휴|[월화수목금토일]요일|아침|점심|저녁|새벽|오전|오후|밤|낮|[올지난]*(?:(?<![써어아여해가사타와봐둬줘] )봄|여름|가을|겨울)|\d+월)")
# 뜻을 더하지 않는 말
FREE = re.compile(r"(?:나서|저는|저희는?|우리는?|제가|저도|그래서|그리고|그런데|근데|이번에?는?|같이|함께|직접|정말|진짜|정도|동안|때는?|것|거|곳|편|수|이곳은?|여기|여기서|이거|이|있[가-힣]*|하[가-힣]*|했[가-힣]*|한|해[가-힣]*|됐[가-힣]*|되[가-힣]*|돼[가-힣]*"
                  r"|갔[가-힣]*|감|왔[가-힣]*|다녀[가-힣]*|보[니면고았]|봤[가-힣]*|뒀[가-힣]*|둠|둔|두고|두었[가-힣]*|놨[가-힣]*|나왔[가-힣]*|나오[가-힣]*|주었[가-힣]*|줬[가-힣]*|이에요|예요|임|입니다|였[가-힣]*|이었[가-힣]*|편이[가-힣]*|곳이[가-힣]*|거[가-힣]{0,3}|것[가-힣]{0,3}|건|게|걸)")
BREAK = re.compile(r"(?<=[고며서데만])\s|(?<=더니)\s|(?<=니까)\s|(?<=[가-힣]면)\s|(?<=,)\s")      # 답 한 문장을 토막으로 나누는 곳
PIECES = 8
THEN = re.compile(r"고\s|(?:뒤|후|다음)에?\s|나서\s|다가\s")
AFTER_ONE = re.compile(r"[어아여았었였겠은는을던고지서니면며게네도자다기더구]|려(?=고|면|는|던)|[ㄴㄹㅁㅂ]")          # 한 글자 줄기 뒤에 올 수 있는 끝말의 첫 글자
MORE_ENDS = ("더니", "니까", "니", "지만", "면", "서", "도", "지는", "지도", "지를", "고", "며", "던", "는", "은", "지", "게", "기", "다가", "자마자")
MORE_JOSA = ("도", "만", "나", "이나", "씩", "쯤", "째", "에는", "에서는", "부터", "까지", "마다", "으로는", "이라", "라", "처럼", "인", "이고", "이라서")
USED = re.compile(r"(?:써 봤|썼|(?:쓰기|듣기) 시작했|(?:아침|점심|저녁)에 먹어 봤|간식으로 먹어 봤|에 묵었)어요[.]?$")      # 언제부터 썼는지 고른 답. "이 책상을"처럼 가이드에 있는 제품 이름씨를 넣어 써도 돼요
WENT = re.compile(r"다녀|갔|왔|방문|썼|써 |시작|부터|묵었|먹어 봤|먹었|들었|에게 줬")       # 언제·누구와를 말한 문장
LINKED = re.compile(r"^(?:그래서|그런데|근데|하지만|그래도|덕분에|그러다|그러니)\s+")       # 앞 문장을 받는 말
SHOWS = "얘기 이야기 후기 기록 소개"                         # 언제부터 썼는지만 말한 소개 줄에 더 써도 되는 말
PRAISE = ("매력", "멋진", "멋있", "특별", "완벽", "근사", "일품", "돋보", "자랑", "유명", "인기", "감성", "사랑스", "아름다", "예쁜", "귀여", "재밌", "재미있", "즐거", "알찬", "든든", "최적", "제격")      # draft.CLAIMS에 없는 평가하는 말 (우리 기준)
CAUSE = re.compile(r"(?:[아어여해워와려져봐켜커가](?<!에 가)(?<!에 와)서|라서|니까|느라|때문[가-힣]*|덕분[가-힣]*|덕에|그래서)(?![가-힣])")      # 까닭을 말하는 말. 적은 답에 없으면 지어낸 까닭이에요 ("맛있어서 또 갔어요")
MADE_SO = re.compile(r"(?:게|도록)\s?(?:해|만들어)\s?(?:준|주는|줬|줘)|만들어\s?(?:준|주는|줬)")
TIES = re.compile(r"(?<=[가-힣]고)\s|(?<=[은는인한된]데)\s|(?<=다가)\s|(?<=[가-힣]며)\s|,\s")      # 답 여럿을 한 문장으로 이어도 뜻이 달라지지 않는 곳
CONS = re.compile(r"^아쉬")                               # 아쉬운 점을 적은 답
TOPIC = re.compile(r"[가-힣]{1,10}[은는]\s")              # "감자전은 "
LIGHT = re.compile(r"(?:써|썼|쓰|쓴|먹|묵|듣|들었|봤|봄|시작|갔|간|왔|온|다녀|부터|전부터|같이|함께)[가-힣]*")      # 고른 답("2주 전부터 써 봤어요")에서 내용이 아닌 말


def _number(s: str) -> str:
    if s[0].isdigit():
        return s
    if s in NUMBERS:
        return f"{NUMBERS[s]}"
    total = now = 0
    for ch in s:
        n = SINO[ch]
        total, now = (total + max(now, 1) * n, 0) if n >= 10 else (total, n)
    return str(total + now)


def counts(s: str) -> set[str]:
    """센 수와 단위: "세 시간"과 "3시간"은 3시간, "이틀"은 2일."""
    s = re.sub(r"(?<=\d),(?=\d{3})", "", s)
    out = {SPANS[k] for k in SPAN.findall(s)}
    out |= {_number(n) + {"주일": "주"}.get(u, u) for n, u in COUNT.findall(NOT_COUNT.sub(" ", s))}
    return out | set(re.findall(r"\d+", COUNT.sub(" ", s)))


def _jamo(s: str) -> list[str]:
    """글자를 소리로. 줄어든 홀소리는 풀어요 ("마셨"이 "마시"로 시작하게)."""
    out: list[str] = []
    for ch in s:
        if not "가" <= ch <= "힣":
            out.append(ch)
            continue
        a, b, c = _split(ch)
        out += [f"c{a}", *{9: ("v8", "v0"), 14: ("v13", "v4"), 6: ("v20", "v4"), 10: ("v11", "v20")}.get(b, (f"v{b}",)), *([f"t{c}"] if c else [])]
    return out


@functools.lru_cache(maxsize=8192)
def _roots(w: str) -> frozenset[str]:
    """풀이말의 줄기들."""
    out = set(_stems(w, True))
    for end in MORE_ENDS:
        if w.endswith(end) and len(w) > len(end):
            head = w[:-len(end)]
            out |= {head} | _open(head)
            if _coda(head[-1]) == own.SS:
                out |= _open(head[:-1] + _make(*_split(head[-1])[:2]))
    for x in [x for x in out if x]:                      # 매워요 ↔ 맵지
        if len(x) > 1 and x[-1] == "우" and _coda(x[-2]) == 0:
            out.add(x[:-2] + _make(*_split(x[-2])[:2], own.B))
        if _coda(x[-1]) == own.B:
            out.add(x[:-1] + _make(*_split(x[-1])[:2]) + "우")
    return frozenset(x for x in out if x and x not in ("이", "하", "되", "있", "그"))


@functools.lru_cache(maxsize=8192)
def _nouns_of(w: str) -> frozenset[str]:
    out = {f for x in {w, *(w[:-len(j)] for j in MORE_JOSA if w.endswith(j) and len(w) > len(j))} for src in (False, True) for f in _forms(x, src)}
    return frozenset(out | {x[:-1] for x in out if len(x) > 2 and x[-1] in "하되"})      # "산책을"과 "산책했어요"


@functools.lru_cache(maxsize=8192)
def _sounds(w: str) -> tuple[str, ...]:
    return tuple(_jamo(w))


@functools.lru_cache(maxsize=8192)
def _root_sounds(w: str) -> tuple[tuple[str, tuple[str, ...]], ...]:
    return tuple((root, _sounds(root)) for root in _roots(w))


@functools.lru_cache(maxsize=65536)
def kin(a: str, b: str) -> bool:
    """조사와 끝말만 다른 같은 낱말인지."""
    if not _nouns_of(a).isdisjoint(_nouns_of(b)):
        return True
    for x, y in ((a, b), (b, a)):
        sounds = _sounds(x)
        for root, k in _root_sounds(y):
            if sounds[:len(k)] == k and (len(root) > 1 or not x[1:] or AFTER_ONE.match(x[1:])):
                return True
    return False


def _flipped(text: str, said: str) -> bool:
    """두 일의 차례가 바뀌었는지: "밥을 먹고 산책했어요"와 "산책하고 밥을 먹었어요"."""
    if not (THEN.search(text) and THEN.search(said)):
        return False
    t, s = ([w for w in _words(x) if len(w) > 1] for x in (text, said))
    at = [i for w in t if (i := next((i for i, y in enumerate(s) if kin(w, y)), None)) is not None]
    return at != sorted(at)


def _does(s: str) -> set[str]:
    return {p for p, role in roles(s) if role == "하는"}


@once
def _acts(s: str) -> list[tuple[str, list[str]]]:
    """(한 사람, 그 사람이 한 일의 낱말들): "남편은 국수를, 저는 밥을 먹었어요". 풀이말이 없는 앞 토막은 뒤 토막의 풀이말을 같이 써요."""
    out, who = [], ""
    for x in re.split(r"(?<=,)\s|(?<=[고며서데만])\s|(?<=더니)\s", s):
        m = next((m for m in CASE_OF.finditer(x) if m[2] and ROLE.get(m[2], "하는") == "하는"), None)
        who = ME_WORDS.get(m[1], m[1]) if m else who
        out.append((who, _words(CASE_OF.sub(" ", x))))
    return [(p, ws + (out[i + 1][1][-1:] if i + 1 < len(out) and ws and re.search(r"[을를]$", ws[-1]) else [])) for i, (p, ws) in enumerate(out)]


def _swapped_acts(text: str, said: str) -> bool:
    theirs = _acts(said)
    if len({p for p, _ in theirs}) < 2:
        return False
    did = lambda p, ws: any(p == q and all(any(kin(w, y) for y in ys) for w in ws if not FREE.fullmatch(w)) for q, ys in theirs)
    return any(p and not did(p, ws) for p, ws in _acts(text))


# 누구나 쓰는 작은 수: "한 입", "첫 입", "한 번 더", "한 조각씩". 답에 다른 수가 있어도 어긋난 것이 아니에요 (2026-12-30 카티 결정)
SMALL = re.compile(r"(?<![가-힣])(?:한|첫|한두)\s?(?:입|모금|숟갈|숟가락|스푼|술|젓가락|조각|점|장|줄|쪽|칸|바퀴|군데|가지|번(?!째|만|에|도|은)(?:\s더(?![가-힣]))?)(?![가-힣]*째)")


# 한글로 쓴 수: "오 분쯤", "두어 번", "이틀". 채운 [예시]에 답과 가이드에 없는 수를 지어내지 않게요 (2027-01-01 카티 결정).
# "한 번, 한 입, 하나, 두 번째"는 흔한 말이라 보지 않아요. "한"은 시간, 주, 달을 셀 때만이에요
SPELLED = re.compile(rf"(?<![가-힣])(?:(?:두어|두세|서너|너덧|네댓|네다섯|대여섯|예닐곱|두|세|네|다섯|여섯|일곱|여덟|아홉|열한|열두|열|스무)\s?(?!번째){UNIT}|(?:한두|한)\s?(?:시간|주일|개월|달|주)"
                     r"|(?:[이삼사오육칠팔구]?십[일이삼사오육칠팔구]?|[삼사오육칠팔])\s?(?:분|초|일|개월|년)|(?<!하루 )이틀|사흘|나흘|닷새|엿새|열흘|보름|일주일|이주일|반나절|한나절)"
                     r"(?=(?:정도|쯤|씩|째|이나|나|만|에|로|과|와|은|는|이|가|을|를|도|의|간|동안|부터|까지)*(?![가-힣]))")


def made_counts(text: str, source: str) -> list[str]:
    """text에 한글로 쓴 수 가운데 source(답과 가이드)에 없는 것. "3분"과 "삼 분"은 같은 수예요. 단위를 모르는 수("2종")도 있는 것으로 보는데, 시간은 "10~15분"처럼 이어 적은 것만이에요."""
    have, flat = counts(source), re.sub(r"\s", "", source)
    loose = lambda n, unit: n in have and (not re.fullmatch(r"시간|개월|[분초일주달년낮]", unit) or bool(re.search(rf"(?<!\d){re.escape(n)}[~∼-]\d", flat)))
    known = lambda s: re.sub(r"\s", "", s) in flat or bool(got := counts(s)) and all(c in have or loose(*re.match(r"([\d.]+)(.*)", c).groups()) for c in got)
    return [m[0] for m in SPELLED.finditer(text) if not known(m[0])]


# 가게의 사실을 말한 문장과, 그러려면 가이드나 답에 있어야 하는 말 (2027-01-02 카티 결정: 경험이 아니라서 [예시]로도 지어내지 않아요).
# 블로거가 문을 연 것("문을 열고 들어가니")과 블로거가 쉬는 날("쉬는 날이라")은 가게의 사실이 아니에요. 수와 요일은 made_up이 따로 봐요
SHOP_FACTS = tuple((re.compile(a), re.compile(b)) for a, b in (
    (r"(?:영업|운영)\s?시간(?!.*확인)|브레이크\s?타임|라스트\s?오더|(?:까지|부터)\s(?:영업|운영)|문을\s?(?:열어요|닫아요|엽니다|닫습니다|엶|닫음|연다|닫는다)", r"영업|운영|오픈|마감|시까지|\d\s?시|\d:\d\d|브레이크|문을?\s?[여열닫]"),
    (r"휴무|휴업|무휴|요일(?:은|에|엔|에는|이면|마다)?\s?(?:가게[가는]\s)?(?:쉬(?:어요|니까|는\s?날(?!이라|에|이어서|이었|이고))|쉽니다|쉼|문을\s?닫)", r"휴무|휴업|휴일|휴점|무휴|쉬|쉼|쉽니다|닫"),
    (r"주차|차를\s?(?:세울|세우면|댈|대면)", r"주차|차를\s?[세대댔]"),
    (r"무료(?!한|하)|공짜", r"무료|공짜|서비스|(?<!\d)0원"),
    (r"주소[는가]", r"주소")))
SPELLED_EXIT = re.compile(r"(?<![가-힣])([일이삼사오육칠팔구십]{1,3})\s?번\s?출구")
PRICE = re.compile(r"(?<![\d,.])(\d[\d,.]{0,14}+)\s?([만천])?\s?원|(?<![가-힣\d])(?<!\d\s)([일이삼사오육칠팔구십]*[백천만][일이삼사오육칠팔구십백천만]*)\s?원(?!\s?(?:버스|지하철|전철|열차))(?=[이에은을대짜정인으,.\s]|$)")


def _prices(s: str) -> set[float]:
    """글에 든 값을 원으로: "9,000원", "9천 원", "구천 원"은 같은 9000이에요."""
    out = set()
    for n, unit, spelled in PRICE.findall(s):
        if spelled:
            man, _, rest = spelled.rpartition("만")
            out.add(float(int(_number(man or "일")) * 10000 * ("만" in spelled) + (int(_number(rest)) if rest else 0)))
        elif re.fullmatch(r"\d[\d,]*(?:\.\d+)?", n := n.rstrip(",.")):
            out.add(float(n.replace(",", "")) * {"만": 10000, "천": 1000}.get(unit, 1))
    return out


def made_up(text: str, source: str, memo: str) -> bool:
    """처음 쓴 [예시]가 답과 가이드(source)에 없는 수나 가게의 사실을 말하거나, 답이 꼽은 것 말고 다른 것을 "제일"이라고 하는지 (2027-01-02 카티 결정).
    값은 쓴 모양이 달라도 같은 금액이면, 때는 "18시"와 "오후 6시"처럼 같은 때면 있는 것으로 봐요."""
    if any(a.search(text) and not b.search(source) for a, b in SHOP_FACTS) or _prices(text) - _prices(source):
        return True
    have = set(re.findall(r"\d+", source.replace(",", ""))) | {re.match(r"\d*", c)[0] for c in counts(source)}
    later = lambda n: int(n) < 12 and str(int(n) + 12) in have and bool(re.search(r"오후|저녁|밤", text))
    if any(not (c.endswith("시") and later(c[:-1])) for m in made_counts(text, source) for c in counts(m) or {m}):
        return True
    bare = PRICE.sub(" ", re.sub(r"\d+\s?번째", " ", text))      # "3번째 이야기"는 센 수가 아니라 차례예요
    if any(n not in have and n.lstrip("0") not in have and not later(n) for n in [*re.findall(r"\d+", bare), *map(_number, SPELLED_EXIT.findall(text))]):
        return True
    if SHOP_FACTS[1][0].search(text) and any(d[0] not in source for d in re.findall(r"[월화수목금토일]요일", text)):
        return True
    best = [s for s in re.split(r"[.!?\n]", memo) if TOP.search(s)]
    about = lambda s: {w[:2] for w in re.findall(r"[가-힣]{2,}", TOP_WORDS.sub(" ", s))}
    return bool(best and TOP.search(text)) and not any(about(text) & about(s) for s in best)


TOP_WORDS = re.compile(r"제일|가장|기억에?|인상(?:에|적\S*)?|남\S*|좋\S*|맛있\S*|(?<![가-힣])(?:것|건|점|때|순간)\S*")


def _own_counts(text: str, said: str) -> str:
    """text에서 said와 견줄 수가 아닌 것을 뺀 글: 누구나 쓰는 작은 수(SMALL)와, said에 같은 단위로 센 것이 없는 수예요."""
    unit = lambda s: {re.sub(r"^[\d.]+", "", c) for c in counts(s)}
    have, text = unit(said), SMALL.sub(" ", text)
    for rx in (SPAN, COUNT):
        text = rx.sub(lambda m: m[0] if unit(m[0]) & have else " ", text)
    return text if "" in have else re.sub(r"\d[\d,.]*(?![\d,.]*\s?" + UNIT + ")", " ", text)


@once
def _read(s: str) -> tuple:
    """differs가 문장 하나에서 보는 것. 짝마다 다시 읽지 않게 한 번에 모아요."""
    rest = DEGREE.sub(" ", re.sub(COUNT.pattern + COUNT_TAIL, " ", CASE_OF.sub(" ", s)))
    return (counts(s), bool(DENY.search(s)), {SAME_DEGREE.get(x, x) for x in DEGREE.findall(s)}, set(WHEN.findall(s)), bool(CAUSE.search(s)), {p for p, _ in roles(s)}, _does(s), own.owned(s),
            [w for w in _words(s) if len(w) > 1 and w[-1] == "만" and w[-2] != "지"],
            [w for w in _words(rest) if not (FREE.fullmatch(w) or DENY.search(w) or re.fullmatch(r"안|못|\d+|[않못][가-힣]*", w) or w in SPANS)])


@once
def _without(text: str, names: list[str]) -> str:
    for n in names:
        text = re.sub(rf"(?:(?<![가-힣])이 )?{re.escape(n)}(?:(?:에서|으로|[은는이가을를의도에로])(?![가-힣]))?", " ", text)
    return text


def differs(text: str, said: str, names: list[str] = (), extra: str = "", whole: bool = False, why: bool = False) -> str:
    """text가 said의 말만으로 같은 뜻을 말했으면 빈 글자, 아니면 까닭. names(이름과 키워드)와 extra의 낱말은 끼워 넣어도 돼요.
    whole: said가 답을 모두 이은 글일 때. 글의 한 문장이 답을 다 말하지 않아도 돼요. why: said가 까닭을 적은 답의 토막일 때. 앞 문장을 받는 "그래서"는 돼요."""
    if left := [n for n in sorted(filter(None, names), key=len, reverse=True) if n not in said]:
        text = _without(text, left)
    me = {"나", "우리"}
    (number, deny, degree, at, cause, people, does, whose, only, rest), (number2, deny2, degree2, at2, cause2, people2, does2, whose2, _, _) = _read(text), _read(said)
    if number - number2:
        return "수"
    if deny != deny2 and not (whole and deny2):
        return "안·못"
    if degree - degree2 or not whole and (degree2 - degree) & MUST_DEGREE:
        return "정도"
    if at - at2:
        return "때"
    if cause and not cause2 and not (why and LINKED.match(text) and not CAUSE.search(LINKED.sub("", text))):
        return "까닭"
    if ((people and people2 or whose and whose2) and crossed(text, said) or people - people2 - me or not whole and does2 - does - me
            or "나" in does and does2 - me and "나" not in people2 or _swapped_acts(text, said)):
        return "누가"
    if not whole and any(p not in me and p not in people and re.search(rf"(?<![가-힣]){w}", text) for p, w in whose2):      # "언니 집에 뒀어요" → "집에 뒀어요"
        return "누가"
    if any(w not in said for w in only):
        return "만"
    have = (*_words(said), *_words(" ".join([*filter(None, names), extra])))
    if any(not any(kin(w, y) for y in have) for w in rest):
        return "보탠 말"
    return "차례" if _flipped(text, said) else ""


@once
def pieces(said: str) -> tuple[str, ...]:
    """답 한 문장과 그 토막들. AI가 답 하나를 두 문장으로 나눠 쓸 때가 많아요. 토막이 많으면(우리 기준 PIECES) 둘씩만 이어 봐요 (이어 적은 긴 답에 시간이 오래 걸리지 않게)."""
    c = [x.strip() for x in BREAK.split(said) if x.strip()]
    for i in range(1, len(c)):                           # "선배가 앉고 커피를 샀어요"의 뒤 토막도 선배가 한 일이에요
        m = next((m for m in CASE_OF.finditer(c[i - 1]) if m[2] in ("이", "가", "은", "는", "께서") and m[1] not in ("저", "제", "나", "내", "저희", "우리")), None)
        if m and re.search(r"[고며]$", c[i - 1]) and not CASE_OF.search(c[i]):
            c[i] = f"{m[0].strip()} {c[i]}"
    far = len(c) if len(c) <= PIECES else 2
    return tuple(dict.fromkeys([said] + [" ".join(c[i:j]) for i in range(len(c)) for j in range(i + 1, min(i + far, len(c)) + 1)]))


CUTS = 24                                  # 답 둘이나 셋을 이은 문장이 이보다 여러 토막이면 이은 문장으로 보지 않아요 (우리 기준)


@once
def ties(text: str, saids: list[str], names: list[str] = ()) -> bool:
    """이어 적은 답 둘이나 셋을 "-고", "-는데"로 이은 문장인지. 이은 곳에서 나눠서 토막마다 제 답과 견줘요: 사람이나 차례가 바뀌면 아니에요 (2026-12-29 카티 결정)."""
    cut = [x for x in TIES.split(text.strip()) if x.strip()]
    if not 2 <= len(cut) <= CUTS or not 2 <= len(saids) <= 3:
        return False
    whole = lambda t, said: _in(_content(said), t) >= 0.5 and not differs(t, said, names)

    def fits(i: int, k: int) -> bool:                    # cut[i:]가 saids[k:]를 차례대로 말하는지
        if k == len(saids):
            return i == len(cut)
        head = TOPIC.match(saids[k - 1]) if k else None      # "감자전은 바삭했고 둘이 나눠 먹었어요": 앞 토막의 "감자전은"이 이어져요
        lead = head[0] if head and saids[k].startswith(head[0]) else ""
        return any(whole(t if lead and t.startswith(lead) else lead + t, saids[k]) and fits(j, k + 1) for j in (range(i + 1, len(cut) + 1) if k + 1 < len(saids) else (len(cut),) if i < len(cut) else ()) for t in [" ".join(cut[i:j])])
    return fits(0, 0)


def joined(text: str, rows: list[dict], names: list[str] = ()) -> list[str]:
    """이어 적은 답 둘이나 셋을 합친 글. text가 그 답들을 다 맞게 말할 때만이에요. 언제·누구와를 고른 답은 한 토막에 섞어 써도 돼요."""
    half = lambda r: (words := _content(r["said"], True)) == [] or _in(words, text) >= 0.5
    runs = [rows[i:i + n] for n in (2, 3) for i in range(len(rows) - n + 1)]

    def about(a: dict, r: dict) -> bool:                 # 앞 답에서 말한 것을 넣어 쓴 문장 ("안장이 낮았음. 직원이 올려 줌." → "직원이 안장을 올려 줬어요")
        if a["line"] != r["line"]:
            return False
        thing = re.match(r"([가-힣A-Za-z]{2,10}?)(?:은|는|이|가|을|를|에서|에)?\s", a["said"])
        return bool(thing) and not TIES.search(text) and _in(_content(r["said"]), text) == 1 and not differs(text, r["said"], names, thing[1])
    return [f"{a['said']} {r['said']}" for a, r in zip(rows, rows[1:]) if about(a, r)] + [" ".join(r["said"] for r in run) for run in runs if len(run) == 2 and run[0]["pick"] and all(map(half, run)) or ties(text, [r["said"] for r in run], names)]


def agrees(text: str, rows: list[dict], names: list[str] = (), guide: str = "") -> bool:
    """적은 답 하나, 그 토막, 이어 적은 답 둘이나 셋 가운데 하나와 뜻이 같은 문장인지."""
    saids = [r["said"] for r in rows]
    return (any(not differs(text, c, names, why=bool(CAUSE.search(s))) for s in saids for c in pieces(s)) or any(not differs(text, c, names) for c in joined(text, rows, names))
            or bool(guide) and any(USED.search(s) and not differs(text, s, names, guide) for s in saids))


# ── 되돌리기 ──────────────────────────────────────────────

NEAR = 0.6                                 # 답의 낱말이 이만큼 든 문장은 그 답을 쓴 자리로 봐요 (우리 기준. own.TOLD와 같아요)
STATES = ("고소", "바삭", "촉촉", "담백", "달콤", "달달", "쫄깃", "쫀득", "신선", "든든", "따뜻", "시원", "친절", "깔끔", "깨끗", "조용", "아늑", "편안", "편리", "넉넉", "푸짐", "불편", "부족", "답답", "복잡", "한산", "튼튼", "단단", "폭신", "포근", "아담", "만족")
SHORT_ENDS = {**{w: w + "했어요" for w in STATES}, "굿": "좋았어요", "최고": "최고였어요", "별로": "별로였어요", "켬": "켰어요", "끔": "껐어요", "엶": "열었어요", "비쌈": "비쌌어요", "예쁨": "예뻤어요", "웃음": "웃었어요"}      # 문장이 아닌 답("라떼 고소")과 own.tell이 모르는 답의 끝말 (우리 기준 낱말)
NOUNISH = {*STATES, "굿", "최고", "별로"}                 # 앞말에 "이/가"를 넣어 줄 수 있는 끝말
STILL = re.compile(r"(?<![가-힣])(?:지금|아직|여전히|요즘)(?:은|도|까지)?\s")


def sentence_of(said: str) -> str:
    """적은 답을 해요체 한 문장으로. "라떼 고소"처럼 문장이 아닌 답은 아는 말일 때만 짧은 문장으로 만들고, 확실하지 않으면 빈 글자예요 (2026-12-29 카티 결정)."""
    words = re.sub(r"[^가-힣A-Za-z0-9\s]", " ", said).split()
    if len(words) < 2 or words[-1] not in SHORT_ENDS or said.rstrip().endswith("?"):
        text = own.tell(said)
        return text if re.search(r"[요다][.!~]*$|\?$", text) else ""
    *head, last = words
    bare = len(words) == 2 and last in NOUNISH and not DENY.search(said) and head[0] not in DEGREE.findall(said)      # "라떼 고소"
    if bare and not re.search(r"[가-힣][은는]$|[가-힣]{2}[이가도]$", head[0]) or last in NOUNISH and re.search(r"[가-힣]기$", head[-1]):      # "닦기 불편"
        head[-1] += own.josa(head[-1], "이가")
    return f"{' '.join(head)} {last + '해요' if last in STATES and STILL.search(said) else SHORT_ENDS[last]}."


def listed(rows: list[dict]) -> list[dict]:
    """쉼표로 늘어놓은 짧은 답("직원 친절, 주차는 불편")을 하나씩."""
    out = []
    for r in rows:
        cut = [x.strip() for x in r["said"].split(",") if x.strip()]
        out += [{**r, "said": x} for x in cut] if all(1 < len(x.split()) <= 3 for x in cut) and all(map(sentence_of, cut)) else [r]
    return out


@once
def _content(said: str, pick: bool = False) -> list[str]:
    return [w for w in _words(re.sub(r"(직원|주인)분", r"\1", said)) if not FREE.fullmatch(w) and w not in ("안", "못") and not (pick and LIGHT.fullmatch(w))]      # 안·못은 differs가 따로 봐요


@once
def _in(words: list[str], text: str) -> float:
    """낱말 가운데 글에 든 만큼."""
    have = _words(re.sub(r"(직원|주인)분", r"\1", text))
    return sum(any(kin(w, y) for y in have) for w in words) / len(words) if words else 0


def told_by(rows: list[dict], texts: list[str], names: list[str], guide: str = "") -> set[int]:
    """[예시]가 아닌 문장들(texts)이 이미 말한 답의 번호. 두 문장으로 나눠 쓴 답과, 두 답을 합쳐 쓴 문장도 봐요."""
    out = set()
    for i, r in enumerate(rows):
        mine = " ".join(t for t in texts if any(not differs(t, c, names, guide if USED.search(r["said"]) else "", why=bool(CAUSE.search(r["said"]))) for c in (*pieces(r["said"]), *joined(t, rows[max(i - 2, 0):i + 3], names))))
        if mine and (own.same(mine, r["said"], names) or _in(_content(r["said"], r["pick"]), mine) == 1 and not counts(r["said"]) - counts(mine)):
            out.add(i)
    return out


def _spell(s: str) -> str:
    """붙이거나 줄여 적은 말을 한 가지로: "처음엔"은 "처음에는", "닦은 걸"은 "닦은 거"."""
    s = re.sub(r"[^가-힣A-Za-z0-9\s]+", " ", s)
    s = re.sub(r"[엔턴](?![가-힣])", lambda m: {"엔": "에는", "턴": "터는"}[m[0]], s)
    s = re.sub(r"(?<![가-힣])([이그저]?)(?:걸|것|게)(?=[을이은도]?(?![가-힣]))", r"\1거", s)
    return re.sub(r"(?<![가-힣])좀(?![가-힣])", "조금", s).strip()


def _sound(s: str) -> str:
    return re.sub(r"c18v1(?!\d)", "c18v0", "".join(_jamo(s)))      # "했"과 "함"은 같은 말이에요


SAID_END = re.compile(r"(?:이에요|예요|이었어요|였어요|입니다|(?:거든|더라고|네|지|[아어여])?요|습니다|음|다)$")
SAID_GAP = "(?:" + "|".join(map(_sound, ("을", "를", "이", "가", "에", "은", "는", "도", "서"))) + r")?\s*"      # 사이에 끼어도 되는 조사와 띄어쓰기
SAID_WITH = re.compile(r"([가-힣]+?)(?:이랑|랑|와|과|하고)\s(?:같이|함께)\s")
SAID_DONE = re.compile(r"(?:(?<!까)요|죠|니다|[음함임됨]|(?<!려)고|[어아여해]서|니까|더니|는데|은데|던데|인데|지만|며)$")      # 답의 마지막 낱말이 이렇게 끝나야 그 일을 한 것이에요. "마실 수 없었어요", "마신 적이", "마시기로"는 아니에요


def told_as(said: str, text: str, memo: str = "") -> bool:
    """답을 받침, 띄어쓰기, 조사, 끝맺음만 다듬어 쓴 문장인지 ("커피는 못마심"과 "커피는 못 마셨어요"). 답의 글자가 차례대로 다 있고, 사이에는 조사와 띄어쓰기,
    다른 칸에 적은 "동생과 같이"만 끼어들 수 있어요. 앞에 다른 사람이 붙거나 뒤에서 뒤집으면("마시지 않았어요", "마실 수 없었어요", "마시려고 했어요") 아니에요.
    ponytail: 낱말을 하나라도 바꿔 쓴 문장은 못 알아봐요. 그때는 전처럼 알려요"""
    said, text = _spell(said), _spell(text)
    text = SAID_WITH.sub(lambda m: "" if m[1] not in said and m[1] in memo else m[0], text)
    body = SAID_END.sub("", said).split()
    if len("".join(body)) < 4:
        return False
    stem = [_sound(c) for c in "".join(body)]
    last = re.sub(r"^c11v[04]t20$", "", stem[-1])      # "높았"의 았
    stem = stem[:-1] + [last] if last else stem[:-1]
    stem[-1] = re.sub(r"(?<=v11)v20t20$|(?<=\d)v[04]t20$|(?<=v[04])t20$|t16$", "", stem[-1]) if not re.search(r"^c\d+v[04]t20$", stem[-1]) else stem[-1][:-3]
    if stem[-1].endswith("v18"):                        # "소리지름"과 "질렀어요", "아픔"과 "아팠어요"
        stem[-1] = "(?:t8)?" + stem[-1][:-3]
    spots, at = {}, 0                                    # 소리의 자리 → 글의 자리
    for i, c in enumerate(text):
        spots[at] = i
        at += len(_sound(c))
    sound = "".join(map(_sound, text))
    for m in re.finditer(SAID_GAP.join(stem) + r"(?!\d)", sound):
        i = spots.get(m.start())
        if i is None or i and text[i - 1].strip() or re.search(r"(?<![가-힣])[안못]\s*$", text[:i]):
            continue
        end = max(k for k in spots if k < m.end())
        last, after = re.match(r"\S*", text[spots[end]:])[0], text[spots[end]:].split()[1:2]
        if not SAID_DONE.search(last) or last.endswith("고") and after and after[0].startswith("싶"):
            continue
        before = [x for x in BREAK.split(text[:i]) if x and x.strip()]
        if not i or re.search(r"[고며서데만니]\s*$", text[:i]) or not before or not {p for p, _ in roles(before[-1])} - {p for p, _ in roles(said)}:
            return True
    return False


def near(row: dict, texts: list[str]) -> bool:
    """답을 다른 말로 쓴 문장이 있는지: 넣지 못했다고 알리기 전에 한 번 더 너그럽게 봐요 (소개 줄에 든 답, 둘로 나눠 쓴 답, 맞춤법만 고친 답)."""
    words = _content(row["said"], row["pick"])
    return not words or _in(words, " ".join(t for t in texts if _in(words, t) > 0 and not _opposite(t, row["said"], []))) >= NEAR


def _again(row: dict, text: str) -> bool:
    """적은 답을 한 낱말만 바꾸거나 보태서 또 말한 문장인지 ("버스를 타고 갔어요"와 "지하철을 타고 갔어요")."""
    words = _content(text, row["pick"])
    if not words or row["pick"] and "추천" not in row["said"] and not WENT.search(text):
        return False
    new = sum(not _in([w], row["said"]) for w in words)
    if len(words) == 1:
        return not new or bool(WHEN.search(text) and WHEN.search(row["said"]) or counts(text) and counts(row["said"]) or roles(text) and roles(row["said"]))
    same = 1 - new / len(words)
    return new <= 1 and (min(_in(_content(row["said"], row["pick"]), text), same) >= 0.5 or same >= 0.75)


def _opposite(text: str, said: str, names: list[str]) -> bool:
    """말을 보탠 것이 아니라 뜻이 다른지. "누가"는 사람이 바뀌었을 때만이에요."""
    why = differs(text, said, names)
    return why not in ("", "보탠 말", "만", "까닭") and (why != "누가" or crossed(text, said) or any(p not in said for p in {p for p, _ in roles(text)} - {p for p, _ in roles(said)}))


def against(text: str, rows: list[dict]) -> bool:
    """적은 답과 같은 이야기를 하면서 뜻이 다른 문장인지 ("커피는 못 마셨어요"라고 적었는데 "커피를 마셨어요")."""
    return any(_opposite(_own_counts(text, r["said"]), r["said"], []) for r in rows if len(w := _content(text)) > 0 and _in(w, r["said"]) >= 0.5)


# ── [예시]에 쓸 수 있는 것 (2026-12-30 카티 결정) ──────
# 날씨, 다른 사람과 그 사람의 말, 하지 않았거나 아쉬웠던 것은 [예시]에 쓰지 않아요. 어긋나는 짝을 낱말로 하나씩 찾으면 새 글마다 새는 말이 나와서, 어긋날 거리를 통째로 비켜 가요
# ponytail: 우리 기준 낱말로만 봐요. [예시]는 다시 채울 수 있어서, 애매하면 빼는 쪽이에요

SKY = re.compile(r"햇[살빛볕님]|화창|맑[은았]\s?날|하늘|노을|구름|안개|날씨|우산|빗[소방물길]|소나기|장마|선선|쌀쌀|산들|그늘|(?<![가-힣])바람(?:이|도|을|에)?\s(?!막)|(?<![가-힣])비(?:가|도|를|는)?\s(?:오|와|왔|온|내[리려렸]|맞|그[치쳐친])|(?<![가-힣])눈(?:이|도|을)?\s(?:오[는던]|왔|내[리려렸]|쌓|맞)"
                 r"|(?<![가-힣])해(?:가|는)\s(?:[가-힣]{1,3}\s){0,2}(?:지|져|졌|진|질|뜨|떠|떴|넘|길|짧)|(?<![가-힣])달(?:이|은|을)\s(?:뜨|떠|떴|보|밝)|(?<![가-힣])별(?:이|은|을|빛[가-힣]*)\s|(?<![가-힣])(?:더운|추운|더워|추워|더웠|추웠)")
COMPANY = re.compile(r"(?<![가-힣])(?:남자친구|여자친구|친구|언니|오빠|누나|형|동생|엄마|아빠|어머니|아버지|부모님|남편|아내|신랑|와이프|아이|아기|아들|딸|조카|선배|후배|동료|동기|이모|삼촌|고모|할머니|할아버지|가족|일행)(?:들|분|네)?"
                     r"(?:은|는|이|가|을|를|도|와|과|랑|이랑|의|에게|께|께서|한테|하고|끼리)?(?![가-힣])|둘이|셋이|(?<![가-힣])(?:같이|함께)\s(?:간|가[는도서]|갔|먹|마[시셔]|앉|걸|온|오[는면]|왔|다녀)|(?<![가-힣])나눠\s(?:먹|마[시셔]|쓰|썼)|번갈아")
STAFF = re.compile(r"(?<![가-힣])(?:직원|사장님|주인|선생님|강사님?|손님)(?:들|분)*(?:은|는|이|가|을|를|도|의|에게|께|께서|한테)?(?![가-힣])")      # 처음 초안의 "직원분이 친절했어요"는 바꿔 쓸 [예시]로 두고, 채운 문장에서만 빼요
SPOKE = re.compile(r"[가-힣][다냐자라]고(?:도|는|요)?\s|[가-힣](?:대요|래요|냬요|재요|냐며|라며|다며)|[았었했였]대(?![가-힣])|(?<![가-힣])(?:말씀|대답|답[하했함해]|얘기|이야기|목소리|물어|물으|여쭤|들려[주줬])|(?:설명|추천|안내|소개)해\s?[주줬준]|알려\s?[주줬준]|[다냐자라]는\s(?:말|말씀|이야기|얘기|소리)[을를이에도]?\s")
TOP = re.compile(r"(?<![가-힣])(?:제일|가장)\s[^.!?]*(?:기억|인상|좋았|좋아|맛있)")      # 답에서 하나를 꼽았는데 채운 [예시]가 다른 것을 또 꼽으면 답의 뜻이 흐려져요 (2027-01-01)
CROWD = re.compile(r"(?<![가-힣])(?:사람|손님)(?:들)?(?:이|은|도|의|으로)?\s(?:얼굴|표정|웃음|꽤\s|제법\s|몇|많|적[었은어]|모여|모인|몰려|줄을|북적|보였|보이|바뀌|바뀔|채워)|(?<![가-힣])다들\s|북적|붐[비벼볐]")      # 답에 없는 다른 사람들 모습. 채운 문장에만 봐요 (2026-12-30)
BETTER = re.compile(r"(?:좋아|나아|편해|편안해|수월해|쉬워|가벼워|부드러워|촉촉해|매끈해|밝아|맑아|깨끗해|개운해|따뜻해|시원해|든든해|또렷해|익숙해)(?:지|져|졌|집|진|질|짐)|줄어[들드듭든요]|(?<![가-힣])(?:한결|훨씬|덜)(?![가-힣])|(?<![가-힣])(?:기분|마음|만족|안심|걱정|부담)")      # 결과나 느낌이 좋아졌다는 말. 채운 문장에만 봐요

THING = re.compile(r"(?<![가-힣])([가-힣]{1,10}?)(은|는|을|를|도|에|에는|에서|에서는|까지는|까지|만|이|가|로|으로|로는|으로는|와|과|랑|이랑|의)(?=\s)")
NO_THING = re.compile(r"비|눈|낮|진|그|해|저|제|나|내|것|거|수|때|점|날|더|잘|못|한|두|세|하나|하나하나|둘|때문|뒤로|번|안|속|위|옆|앞|뒤|쪽|자리|손|시간|사람|혼자|아직|처음|오늘|이번|다음|그때|정도|건|생각|중간|끝")
ADNOUN = re.compile(r"[펴가오보자사서쓰크남많작높같좋씻깎넓좁짧얇굵붉늦닫찾받듣걷웃입먹묻젊옳찍넣덮늙맑싫돌굽]")      # "남은 감자"의 남: 이름이 아니에요
RELATED = (  # 하지 않은 것과 같이 나오는 말: 공연을 못 봤으면 북소리도 못 들었어요
    ("공연", r"무대|북소리|북을|연주|관객|박자"), ("숲길|산책로|둘레길", r"산책|오솔길"), ("욕조|온천|탕", r"몸을 담|담그|목욕|반신욕|입욕"), ("장작불|모닥불", r"불멍|불꽃|장작|불 앞|불빛 앞|모닥불|타는 냄새"),
    ("수영장|바다|계곡", r"수영|물놀이|물장구|파도|발을 담"), ("커피|음료|차", r"라떼|아메리카노|한 모금|찻잔|커피|음료"), ("방음|말소리", r"소리가|소리도|조용|고요"), ("사진", r"찍")
)
SAFE_DENY = re.compile(r"(?:어렵|헷갈리|불편|부족|아깝|지루|복잡|번거롭|힘들|무겁)지\s?않|(?:부담|막힘|걱정|문제|무리|불편함?|아쉬움)[이은]?\s없")      # 나쁘지 않았다는 말은 있었던 일을 뒤집지 않아요
LAST_DENY = re.compile(r"(?:(?<![가-힣])(?:안|못)(?!전|내|쪽|경|심|락)(?:\s[가-힣]+|[가-힣]{2,})|[가-힣](?:지[는도를]?|진|질)\s?(?:않|못)[가-힣]*|(?<![가-힣])없[가-힣]*|품절[가-힣]*)[.!~]*$")      # 문장이 하지 않았다는 말로 끝나는지
THIS = re.compile(r"(?:이|그)(?:게|건|걸|것|거)(?:[은이을도]|가)?\s")      # 바로 앞 답을 가리키는 말로 시작하는 답
FOLLOWS = re.compile(r"그(?:때|걸|게|런|\s)")      # 앞 문장을 가리키는 말로 시작하는 문장 ("그 모습만 봐도")
# 무엇을 고른 이야기: "칼국수로 정했어요", "이걸 먼저 고르기로 했어요" (2027-01-01 카티 결정: [예시]에 한 번만)
CHOSE = re.compile(r"(?<![가-힣])(?:결)?정(?:했|하기로)|고르기로|골랐|선택했|시키기로")
DEED_SKIP = re.compile(r".*(?:에|에서|에는|에서는|으로|(?<!기)로|(?<![았었했렀])을|를|이|도|의|와|과|만|쪽|부터)|때는?|더|덜|많이|조금|좀|살짝|잠깐|다시|또|금방|먼저|한참|천천히|바로|다|한|두|번|몇|하나|직접|꼭|꾹|[한두]?\s?(?:모금|입|숟갈|조각)씩?")


def _deeds(s: str) -> list[tuple[set[str], str, str]]:
    """(무엇, 조사, 그것에 한 일): "본체를 받침대에 올려 두고" → 본체, 를, 올려. "국물 색부터"는 국물과 색 둘 다예요."""
    words, out = re.sub(r"(?<=[가-힣])을 때", " 때", re.sub(r"[^가-힣A-Za-z0-9\s]", " ", s)).split(), []      # "잡을 때"의 을은 조사가 아니에요
    for i, w in enumerate(words):
        if (m := re.fullmatch(r"([가-힣]+)(을|를|부터)", w)) and not NO_THING.fullmatch(m[1]):
            before = {words[i - 1]} if m[2] == "부터" and i and not DEED_SKIP.fullmatch(words[i - 1]) else set()
            out.append(({m[1]} | before, m[2], next((x for x in words[i + 1:i + 5] if not DEED_SKIP.fullmatch(x)), "")))
    return out


def same_deed(a: str, b: str) -> bool:
    """같은 물건에 같은 일을 한 두 문장인지: "국물 색부터 살펴봤어요"와 "국물부터 떠서 맛봤어요", "본체를 받침대에 올렸다가"와 "본체를 받침대에 올려 두고" (우리 기준)."""
    thing = lambda m, n: kin(m, n) or len(min(m, n, key=len)) > 1 and (m.endswith(n) or n.endswith(m))      # "가운데"와 "한가운데"
    return any(x & y if p == q == "부터" else v and w and any(thing(m, n) for m in x for n in y) and kin(v, w) for x, p, v in _deeds(a) for y, q, w in _deeds(b))


COMMON = re.compile(r"(?:고르|고를|고른|골라|넣|담[으을아]|챙[기겨]|되|됩|돼|됨|크기|보[이여였니면고]|보|볼|본|봤|봐|앉|들어|나오|나가|나왔|놓|올[려라]|두|둬|더|먼저|한참|조금|천천히|바로|금방|생각|때|처음|하나|한번|있|좋|느낌|편|듯|정도)[가-힣]*")      # 장면이 달라도 자주 나오는 말 (alike)
# 겪은 이야기면 어느 문장에나 나오는 말: "~겠다는 생각이 들었어요", "다음에는 다른 메뉴도", "한 모금 마시고". 이것만 같으면 같은 장면이 아니에요 (2026-12-30 카티 결정)
USUAL = re.compile(r"(?:(?:들었|들어서|들기|싶|궁금|다음|다른|다르|다시|어떤|어떻게|얼마나|이번|시[키켜켰]|먹|마[시셔셨신]|맛|메뉴|음료|음식|가게|사람|분들|자리|모금|한두|반쯤|아침|점심|저녁|시간|대표|이름|나서|나니|나면|같[은이]|때문|제일|가장|계속|정말|잠깐|사진|찍)[가-힣]*|[한두세몇첫단입컵잔번장개]|입[을에은])")


def told_things(rows: list[dict], names: list[str] = ()) -> set[str]:
    """블로거가 적은 답에 나온 것의 이름: "콩고물이 소매에 다 쏟아졌어요"의 콩고물, 소매. 가게·제품 이름과 키워드, 사람은 빼요."""
    out = set()
    for r in rows:
        said = COUNT.sub(" ", r["said"]) + " "
        for m in THING.finditer(said):
            w, j = re.sub(r"(?<=[가-힣]{2})(?:에서|으로)$", "", m[1]), m[2]
            if NO_THING.fullmatch(w) or re.fullmatch(own.PEOPLE, w) or any(w in n for n in names if n) or j == "는" and w[-1] in "있없하되지리":
                continue
            if len(w) > 1 or not ADNOUN.fullmatch(w) and (j in ("을", "를", "에", "에는", "에서", "도") or j in ("은", "는") and bool(_coda(w)) == (j == "은")):
                out.add(w)
    return out


def touches(text: str, things: set[str]) -> bool:
    """그 이름을 말한 문장인지. 한 글자 이름("벽")은 조사까지 봐요."""
    words = _words(text)
    if any(re.search(rel, text) for of, rel in RELATED if any(re.fullmatch(of, t) for t in things)):
        return True
    return any(re.search(rf"(?<![가-힣]){t}(?:은|는|이|가|을|를|에|에는|에서|도|의|까지|이라|이에요|으로|로|쪽[가-힣]*)?(?![가-힣])", text) if len(t) == 1 else any(w.startswith(t) for w in words) for t in things)


def undone_things(rows: list[dict], names: list[str] = ()) -> set[str]:
    """하지 않았거나 없다고, 또는 아쉬웠다고 적은 것의 이름: "보온 가방은 없어서 천 가방에 넣어요"의 보온, "숲길은 못 걸었어요"의 숲길.
    무엇인지 적지 않았으면 같은 줄의 앞 답에서 찾아요: "호박 찰떡은 언니가 다 먹었어요. 저는 한 입도 못 먹었어요"의 호박."""
    def of(s: str) -> set[str]:
        out = set()
        for m in THING.finditer(s := COUNT.sub(" ", s) + " "):
            first = re.search(r"(?<![가-힣])([가-힣]{2,6})\s$", s[:m.start()])
            if first and not re.search(r"[은는이가을를도에의데고서면운한인된로]$", first[1]):      # "소설 쪽은"의 소설, "보온 가방은"의 보온
                out |= told_things([{"said": first[1] + "을"}], names)
            else:
                out |= told_things([{"said": m[0]}], names)
        return out

    out, before, line = set(), set(), None
    for r in rows:
        if _not_so(r["said"]) and not CONS.match(r["said"]):      # 맛과 느낌이 그렇지 않았다는 답은 물건 말고 그 맛을 막아요 (opposite_state)
            before = of(r["said"]) or before
            continue
        if r["line"] != line:
            before, line = set(), r["line"]
        parts = [r["said"]] if CONS.match(r["said"]) else [p for p in BREAK.split(r["said"]) if NOT_DONE.search(p) or re.search(r"[가-힣]만\s", p) and roles(p)]
        if parts:
            out |= set().union(*map(of, parts)) or of(r["said"]) or before
        before = of(r["said"]) or before
    return out


# 맛과 느낌을 말하는 낱말끼리. "안 매웠음"이라고 적었으면 [예시]도 맵다고 하지 않아요 (2026-12-30 카티 결정. 전에는 그 음식을 말한 [예시]를 모두 뺐어요)
# ponytail: 적어 둔 낱말만 알아요. 모르는 낱말은 전처럼 그 물건을 말한 [예시]를 모두 빼요
TASTES = (r"맵|매[운웠워콤울]|얼큰|칼칼", r"(?<![진가공])짜(?![내리임증])|짠|짰|짭|간이\s?(?:세|셌|센)", r"(?<![가-힣])달(?=[았고지아게])|단맛|(?<![가-힣])단\s|달달|달콤", r"(?<![가-힣])시(?=[었고지])|신맛|시큼|새콤", r"쓴맛|쌉싸", r"느끼|기름[지진졌]", r"비리|비린|비렸",
          r"질기|질긴|질겼", r"퍽퍽|뻑뻑|팍팍", r"자극", r"답답", r"무겁|무거|묵직", r"끈적|끈끈", r"옅|싱겁|싱거|밍밍|연해[지졌]", r"눅눅|흐물|물[러렀]", r"시끄|소란", r"어렵|어려|힘들|힘든")

NO_SCENT = re.compile(r"([가-힣]{1,8})\s(맛|향|냄새)(?:이|가|은|는|도)?\s(?:[가-힣]{1,4}\s)?(?:안|못)\s?(?:났|나[고는서지]|남|느[꼈껴])")


def _not_so(said: str) -> list[str]:
    """그렇지 않았다고 적은 맛과 느낌의 낱말 묶음: "많이 맵지 않았음"이면 매운 쪽. 하지 않았거나 없었다는 말이 섞였으면 빈 목록이에요."""
    denied = [m for m in DENY.finditer(said)]
    hit = [s for m in denied for s in TASTES if re.match(rf"(?:안|못)?\s?(?:{s})", said[m.start():]) or re.search(rf"(?:{s})[가-힣]*\s?$", said[:m.start()])]
    hit += [rf"{re.escape(m[1])}(?:\s?{m[2]}|[은는이가]\s(?:[가-힣]+\s)?(?:진하|진한|진했|또렷|강하|강한|강했))" for m in NO_SCENT.finditer(said)]      # "처음에는 귤 맛이 거의 안 났음"은 귤을 안 먹었다는 말이 아니에요. "귤 맛"과 "귤은 진하다"만 막아요
    return hit if len(hit) >= len(denied) else []


def opposite_state(text: str, rows: list[dict]) -> bool:
    """그렇지 않았다고 적은 맛이나 느낌을 그렇다고 쓴 문장인지. "맵지 않았어요"처럼 같이 아니라고 한 말은 두어요."""
    return any(re.search(s, text) and s not in _not_so(text) for r in rows for s in _not_so(r["said"]))


NOT_DONE = re.compile(DENY.pattern + r"|잃어버|망가|고장|품절|닫았")


def says_again(text: str, others: list[str]) -> bool:
    """이미 쓴 문장을 되풀이했는지 (가이드 사실): 낱말이 한 문장에 거의 다 있거나, 앞의 문장들에 모두 있을 때예요 (우리 기준)."""
    words = _content(text)
    said = [_content(o) for o in others]
    hit = lambda pool: sum(any(kin(w, x) or len(w) > 1 and w[:2] == x[:2] for x in pool) for w in words)
    return bool(words) and (any(hit(s) >= len(words) * 0.8 for s in said) or hit([x for s in said for x in s]) == len(words))


def same_story(a: str, b: str, rows: list[dict]) -> bool:
    """두 문장이 블로거가 한 줄에 이어 적은 이야기인지, b가 바로 앞을 가리키는 말("이게 제일 기억에 남아요")로 시작하는지. 그 사이에는 [예시]를 끼우지 않아요."""
    def lines(s: str) -> set:
        words = _content(s)
        best = max(rows, key=lambda r: sum(_in([w], r["said"]) for w in words), default=None)
        out = {best["line"]} if best and words and sum(_in([w], best["said"]) for w in words) * 2 > len(words) else set()
        return out | {r["line"] for r in rows if len(own_words := _content(r["said"])) > 1 and _in(own_words, s) >= 0.6}      # 답 둘을 이은 문장은 두 줄 모두예요
    return bool(THIS.match(b)) or bool(lines(a) & lines(b))


SMELL = re.compile(r"([가-힣]{1,8})\s(?:향|냄새)(?=[이가은는부을도]|\s|$)")


def clashes(text: str, rows: list[dict], names: list[str], things: set[str], retold: bool = True, called: list[str] | None = None) -> bool:
    """[예시]로 쓰지 않는 문장인지: 날씨, 다른 사람과 그 사람의 말, 하지 않았다는 말, things(하지 않았거나 아쉬웠던 것), 답과 반대이거나 답을 되풀이한 말 (retold=False면 되풀이는 봐줘요).
    called: 되풀이를 볼 때 뺄 이름 (메뉴 이름까지). 하지 않은 일을 볼 때는 메뉴 이름을 빼지 않아요."""
    bare = _no_names(text, names)
    if SKY.search(bare + " ") or COMPANY.search(bare) or SPOKE.search(bare + " ") or LAST_DENY.search(text) and not SAFE_DENY.search(text) or touches(bare, things) or opposite_state(bare, rows) or against(text, rows):
        return True
    words = _not_name(_content(_no_names(text, called or names)), called or [])      # 메뉴 이름의 조각("귤 화채"의 화채)이 같다고 되풀이는 아니에요
    if retold and set(SMELL.findall(text)) & {w for r in rows for w in SMELL.findall(r["said"])}:      # "귤 냄새부터 났음" 뒤의 "귤 향이 올라왔어요"
        return True
    bare_count = all(LIGHT.fullmatch(w) or counts(w) for w in words)      # "사흘 동안 써 봤어요"처럼 수만 말한 문장은 겹치는 낱말이 없어도 견줘요
    for r in rows:
        same = sum(_in([w], r["said"]) for w in words)
        if retold and (same >= 3 or same >= 2 and same >= len(words) * 0.6) or (same or bare_count) and counts(_own_counts(text, r["said"])) - counts(r["said"]):
            return True
    return False


def _no_names(text: str, names: list[str]) -> str:
    for n in sorted(filter(None, names), key=len, reverse=True):      # 메뉴 이름은 띄어쓰기를 뺀 채로 와요 (slots.dishes)
        text = re.sub(r"\s?".join(map(re.escape, re.sub(r"\s", "", n))), " ", text)
    return text


def _not_name(words: list[str], names: list[str]) -> list[str]:
    """이름의 조각인 낱말을 빼요: "귤빛 화채"가 이름이면 "화채"가 같다고 같은 이야기는 아니에요 (2026-12-30. 이름은 전부터 빼고 셌어요)."""
    whole = [re.sub(r"\s", "", n) for n in names if n]
    return [w for w in words if not any(w in n or re.sub(r"(?:은|는|이|가|을|를|도|에|의|만|과|와|으로|로)$", "", w) in n for n in whole)]


@once
def _scene(text: str, names: tuple[str, ...]) -> tuple[list[str], list[str]]:
    """문장의 낱말: 이름과 흔한 말을 뺀 것, 흔한 말까지 든 것."""
    words, out = _content(_no_names(text, names)), []
    for w in _not_name(words, names):
        if not COMMON.fullmatch(w) and not USUAL.fullmatch(w) and not any(kin(w, o) for o in out):
            out.append(w)
    return out, words


def alike(a: str, b: str, names: list[str] = ()) -> bool:
    """두 문장이 같은 장면을 말하는지: 이름(과 그 조각)과 흔한 말을 뺀 낱말이 셋 이상 겹치거나, 짧은 쪽의 절반이 넘게 둘 겹치거나, "박수를 쳤"처럼 이어진 두 낱말이 같거나, "물안개가 올라왔"처럼 같은 것을 같은 말로 맺을 때예요 (우리 기준)."""
    (x, p), (y, q) = _scene(a, tuple(names)), _scene(b, tuple(names))
    x, y = sorted((x, y), key=len)
    if any(kin(x[i], y[j]) and kin(x[i + 1], y[j + 1]) for i in range(len(x) - 1) for j in range(len(y) - 1)):
        return True
    same = sum(any(kin(w, o) for o in y) for w in x)
    p, q = sorted((p, q), key=len)      # 흔한 말만으로도 거의 같은 문장: "대표 메뉴부터 시켜 보자는 생각이 들었어요"가 두 번
    if len(p) > 3 and sum(any(kin(w, o) for o in q) for w in p) >= len(p) * 0.7:
        return True
    if x and y and kin(x[-1], y[-1]) and any(kin(w, o) and not kin(w, x[-1]) for w in x for o in y):
        return True
    return same >= 3 or same >= 2 and same * 2 > len(x)


def settle(draft: dict, rows: list[dict], conditions: dict, card: dict | None, names: list[str], guide: str = "", last: bool = True, ask=None) -> None:
    """짧은 답으로 만든 초안의 경험 문장을 적은 답(own.rows_of)과 맞춰요.
    뜻이 다르거나 말을 보탠 문장, 답이 반만 든 문장, 답이 안에만 남은 [예시]는 그 자리에서 적은 문장으로 바꾸고, 없는 답은 겪은 차례 자리에 넣어요.
    바꾸면 키워드가 모자라는 문장은 [예시]로 두고 적은 문장을 옆에 넣어요. 문장으로 만들지 못한 답은 [예시]예요.
    ask: 답들을 주면 이을 곳 {앞 답의 번호: "고" 또는 "는데"}을 돌려주는 함수. 이을 만한 두 문장이 붙어 있을 때만 한 번 불러요."""
    from packages.draft import draft as base
    if not rows:
        return
    rows = listed(rows)
    saids = [r["said"] for r in rows]
    bare = lambda p: base.unmark(p["text"])
    parts = lambda: [(b, p) for b in own._bodies(draft) for p in b["parts"]]
    mine = lambda p: p["from"] == ["memo"] and not p.get("example")
    short = lambda: sum(n for _, n in base.keyword_gaps(draft, conditions))
    example = lambda p: {**p, "text": base.EXAMPLE_MARK + bare(p), "from": ["example"], "example": True}
    tails = (card or {}).get("tails") or []
    form = max(tails, key=lambda t: t.get("share") or 0).get("form") if tails else "요"
    # 되돌린 문장의 끝맺음. 한 말투로 쓰는 카드는 뒤에서 own.match_ends가, "~니다"를 섞는 카드는 voice.endings가 비율대로 바꿔요
    toned = lambda s: s if own.card_kind(card) or form == "요" or own.card_mix(card)["니다"] else own.card_end(s, "음") if own._coda(form[-1]) == own.M else re.sub(r"(?<=[가-힣])어요(?=[.!]*$)", "다", s) if re.search(r"[았었였했갔왔봤뒀줬졌렸켰]어요[.!]*$", s) else s
    first = next((p for _, p in parts()), None)

    def intro(p: dict) -> bool:                          # 첫 소개 줄은 여러 답과 이름을 한 줄에 담아요
        return p is first and any(n and n in p["text"] for n in names)

    def fine(p: dict) -> bool:
        if agrees(bare(p), rows, names, guide):
            return True
        turned = any(DENY.search(s) and not DENY.search(bare(p)) and _in(_content(DENY.sub(" ", s)), bare(p)) >= NEAR for s in saids)
        if not intro(p) or turned:
            return False
        shows = re.search(r"(?:이에요|예요|입니다|임|소개[가-힣]*)[.!]?[^가-힣]*$", p["text"])      # 가게나 제품을 소개하는 끝맺음
        told = " ".join(saids)
        praise = any(any(x in w for x in (*base.CLAIMS, *PRAISE)) and differs(w, told, names, guide, whole=True) for w in _words(bare(p)))      # 답에도 가이드에도 없는 평가("매력인")가 든 소개 줄은 [예시]예요 (2026-12-29 카티 결정)
        cut = any(own._coda(w[-1]) == own.M and w in bare(p).split()[:-1] for s in saids for w in s.rstrip(" .!~").split()[-1:])      # 메모 토막이 가운데 낀 소개 줄 ("물 채움 가습기는 …")
        made_so = MADE_SO.search(bare(p)) and not MADE_SO.search(told)      # 적지 않은 까닭 ("허리가 덜 아프게 해 준 책상")
        return not (praise or cut or made_so) and differs(bare(p), told, names, guide, whole=True) in ("", *(["보탠 말"] if shows else []))      # 소개 줄이 답의 말로 됐는지는 draft.tidy가 먼저 봤어요 (2026-12-20 카티 결정)

    dotted = [bool(re.search(r"[.!?~]\W*$", p["text"])) for _, p in parts()]

    def written(i: int) -> dict:
        text = sentence_of(saids[i])
        said = toned(text) if text else ""
        if sum(dotted) * 2 < len(dotted):                # 마침표를 쓰지 않는 글이면 되돌린 문장에도 찍지 않아요
            said = said.rstrip(".")
        part = {"text": said, "from": ["memo"], "example": False}
        return part if text else example({**part, "text": base.ended(saids[i])})

    def swap(p: dict, new: list[dict], said: str = "") -> None:
        b, before = next(b for b, q in parts() if q is p), short()
        at = next(i for i, q in enumerate(b["parts"]) if q is p)
        b["parts"][at:at + 1] = new
        own._sync(draft)
        if short() > before:
            b["parts"].insert(at, example(p))
            own._sync(draft)
        elif not new and at < len(b["parts"]) and b["parts"][at].get("example") and LINKED.search(bare(b["parts"][at])):
            follow(b, at, said)

    def follow(b: dict, at: int, said: str) -> None:
        """앞 문장이 빠져서 "그래서 …"만 남은 [예시]들은 그 답을 말한 문장 뒤로 옮겨요. 그런 문장이 없으면 빼고, 빼면 가이드 최소에 못 미칠 때는 "그래서"만 떼고 제자리에 둬요 (2026-12-29 카티 결정)."""
        end = next((n for n in range(at, len(b["parts"])) if not b["parts"][n].get("example")), len(b["parts"]))
        held, lacks = b["parts"][at:end], (short(), base.length_short(draft, conditions, True))
        home = next(((c, n) for c, q in parts() if mine(q) and own.same(bare(q), said, names) for n, x in enumerate(c["parts"]) if x is q), None) if said else None
        del b["parts"][at:end]
        if home:
            home[0]["parts"][home[1] + 1:home[1] + 1] = held
        own._sync(draft)
        if not home and (short() > lacks[0] or base.length_short(draft, conditions, True) > lacks[1]):
            held[0]["text"] = base.EXAMPLE_MARK + LINKED.sub("", bare(held[0]))
            b["parts"][at:at] = held
            own._sync(draft)

    flat = lambda s: s.strip().rstrip(" .!~")
    for b in own._bodies(draft):                         # 적은 메모가 그대로 남은 문장("자전거 타러 감. 바람 시원.")은 하나씩 나눠서 문장으로 바꿔요
        for p in [p for p in b["parts"] if mine(p)]:
            told = [next((i for i, s in enumerate(saids) if flat(s) == flat(x)), None) for x in base.SENTENCES.split(bare(p).strip())]
            if None not in told:
                at = next(n for n, q in enumerate(b["parts"]) if q is p)
                b["parts"][at:at + 1] = [written(i) for i in told]
    for _, p in parts():                                 # 적은 답만 맞게 이어 쓴 [예시]는 적은 답이에요
        if p.get("example") and base.BLANK_MARK not in p["text"] and not intro(p) and joined(bare(p), rows, names) and told_by(rows, [bare(p)], names):
            p.update(text=bare(p), **{"from": ["memo"], "example": False})
    own._sync(draft)
    if first is not None and intro(first) and mine(first) and not fine(first):      # 꾸미는 말 하나만 빼면 되는 소개 줄("멋진 찻집이에요")은 그 말만 빼요
        words = bare(first).split()
        for n, w in enumerate(words):
            if _coda(w[-1]) == 4 and not (n and re.search(r"[이가은는을를]$", words[n - 1])) and fine({**first, "text": (less := " ".join(words[:n] + words[n + 1:]))}):
                first["text"] = less
                own._sync(draft)
                break
    opened = {i for i, r in enumerate(rows) if first is not None and intro(first) and (r["pick"] or mine(first) and went_with(r["said"])) and _in(_content(r["said"], True), bare(first)) == 1 and not differs(bare(first), r["said"], names, SHOWS)}
    if opened and first.get("example"):
        first.update(text=bare(first), **{"from": ["memo"], "example": False})      # 언제부터 썼는지만 말한 소개 줄은 적은 답이에요. 같은 말을 또 넣지 않아요
        own._sync(draft)

    left = set(range(len(rows))) - told_by(rows, [bare(p) for _, p in parts() if mine(p) and fine(p)], names, guide) - opened
    opening = {id(p) for b in own._bodies(draft)[:1] for p in b["parts"]}
    usable = [p for _, p in parts() if not intro(p) and base.BLANK_MARK not in p["text"] and (mine(p) or p.get("example"))]
    kept = [mine(p) and fine(p) for p in usable]         # 맞게 쓴 문장은 그 답의 한 토막일 때만 전체로 바꿔요
    homes: dict[int, list[int]] = {}
    for i in sorted(left):                               # 답마다 가장 맞는 자리: 답으로 쓴 문장이 먼저, 그다음 [예시]
        pick, want = rows[i]["pick"], _content(saids[i], rows[i]["pick"])
        seen = []
        for k, p in enumerate(usable):
            text = bare(p)
            words, told = _content(text, pick), _in(want, text)
            part = len(words) > (not pick) and agrees(text, [rows[i]], names)
            near = told == 1 and WENT.search(text) and (mine(p) or id(p) in opening) if pick else told >= NEAR      # 언제·누구와는 첫 문단에. 뒤 문단의 [예시] 자리로 가지 않아요
            if part or not kept[k] and (near or _again(rows[i], text)):
                both = sum(r["pick"] and _in(_content(r["said"], True), text) == 1 for r in rows) if pick else 0      # "10월에"와 "조카와"를 한 문장에 쓴 자리가 먼저
                seen.append((both, mine(p), told + _in(words, saids[i]), -k))
        if seen:
            homes.setdefault(-max(seen)[3], []).append(i)
    for k, got in homes.items():
        two = own._when_who(*(sentence_of(saids[i]) for i in got)) if len(got) == 2 and all(rows[i]["pick"] for i in got) else None
        swap(usable[k], [{"text": two if sum(dotted) * 2 >= len(dotted) else two.rstrip("."), "from": ["memo"], "example": False}] if two else [written(i) for i in got])
        left -= set(got)
    whole = [rows[i] for got in homes.values() for i in got]
    for k, p in enumerate(usable):                       # 남은 문장: 적은 답을 다르게 또 말했으면 빼고, 답에 없는 말이면 [예시]
        if k in homes or kept[k] and not any(agrees(bare(p), [r], names) for r in whole):
            continue
        again = next((i for i in range(len(rows)) if i not in left and (_again(rows[i], bare(p)) or mine(p) and _in(_content(bare(p), rows[i]["pick"]), saids[i]) >= NEAR)), None)
        if again is not None:
            b, at = next((b, n) for b, _ in parts() for n, q in enumerate(b["parts"]) if q is p)
            before = base.length_short(draft, conditions, True)
            swap(p, [], saids[again])
            harmless = p.get("example") and not any(_opposite(bare(p), s, names) for s in saids if _in(_content(bare(p)), s) >= 0.5)
            if harmless and not before and base.length_short(draft, conditions, True):      # 뜻이 다르지 않은 [예시]는 빼면 가이드 최소에 못 미칠 때 남겨요
                b["parts"].insert(at, p)
                own._sync(draft)
        elif mine(p):
            p.update(example(p))
    if first is not None and intro(first) and mine(first) and not fine(first):
        first.update(example(first))
    draft["blocks"] = [b for b in draft["blocks"] if b.get("kind") != "text" or b.get("fixed") or b.get("parts")]
    for i in sorted(left):
        _put(draft, rows, i, written(i), names)
    for r in rows:                                       # 한 답을 다 말한 문장이 있으면, 같은 말을 또 한 문장은 빼요
        told = [p for _, p in parts() if mine(p) and not intro(p)]
        full = [p for p in told if own.same(bare(p), r["said"], names)]
        part = lambda p: not r["pick"] and len(w := _content(bare(p))) > 1 and _in(w, r["said"]) == 1 and not any(own.same(bare(p), s, names) for s in saids)
        for p in [p for p in told if full and p is not full[0] and (any(p is q for q in full) or part(p))]:
            swap(p, [], r["said"])
    if last:
        _cons_last(draft, rows, names)
        _link(draft, rows, conditions, card, names, ask)
    draft["blocks"] = [b for b in draft["blocks"] if b.get("kind") != "text" or b.get("fixed") or b.get("parts")]
    base.drop_empty_heads(draft)
    own._sync(draft)


def went_with(said: str) -> bool:
    """언제나 누구와 갔는지를 적은 답인지. 소개 줄이 "언니랑 먹었어요"를 "언니랑 찻집에 갔어요"로 받았으면 다 말한 것이라 또 넣지 않아요 (2026-12-30 카티 결정)."""
    words = _words(said)
    return bool(words and LIGHT.fullmatch(words[-1]) and (WHEN.search(said) or SPAN.search(said) or any(role == "같이" for _, role in roles(said))))


OF_OWN = re.compile(r"(?<!많)(?<!같)(?<!없)(?<!높)(?<!깊)(?<!일찍)[가-힣](?:은|는|이|가|께서|을|를|도)\s")      # 무엇이나 누가를 적은 문장


def leans(rows: list[dict], i: int) -> bool:
    """바로 앞에 적은 답이 있어야 뜻이 정해지는 답인지: "귤을 넣어 끓였어요. 잼이랑 비슷했어요"의 뒤 문장은 앞 문장과 떨어지면 다른 것의 이야기로 읽혀요 (2026-12-30 카티 결정)."""
    r = rows[i]
    return i > 0 and rows[i - 1]["line"] == r["line"] and not r["pick"] and "추천" not in r["said"] and (own._points(rows, i) or not OF_OWN.search(r["said"]))


def keep_close(draft: dict, rows: list[dict], names: list[str]) -> None:
    """앞말을 받는 답을 앞의 답 바로 뒤로 옮겨요. 사이에 사진만 있으면 그대로예요."""
    from packages.draft import draft as base
    for i in range(1, len(rows)):
        if not leans(rows, i):
            continue
        flat = [(b, p) for b in draft["blocks"] if b.get("kind") == "text" and not b.get("fixed") for p in b.get("parts") or []]
        at = lambda k: next((n for n, (_, p) in enumerate(flat) if p["from"] == ["memo"] and not p.get("example") and own.same(p["text"], rows[k]["said"], names)), None)
        a, b = at(i - 1), at(i)
        if a is None or b is None or b == a + 1:
            continue
        (home, before), (left, moved) = flat[a], flat[b]
        left["parts"] = [p for p in left["parts"] if p is not moved]
        home["parts"].insert(next(n for n, p in enumerate(home["parts"]) if p is before) + 1, moved)
        draft["blocks"] = [x for x in draft["blocks"] if x.get("kind") != "text" or x.get("fixed") or x.get("parts")]
        own._sync(draft)


FOR_WHOM = re.compile(r"기\s?좋|같[음아았]|추천")      # 누가 오면 좋을지 말한 문장: "조카랑 오기 좋은 공방 같았어요"의 조카는 같이 간 사람이 아니에요


def right_people(draft: dict, rows: list[dict], guide: str = "") -> None:
    """지난 일을 쓴 문장에서 같이 간 사람, 쓴 사람, 받은 사람이 적은 답과 다르면 적은 사람으로 바꿔요 (2026-12-30 카티 결정: "조카랑 오기 좋은 공방 같음"처럼 지난 일이 아닌 답의 사람을 같이 간 사람으로 쓴 일이 있었어요).
    그 자리에 적은 사람이 하나일 때만이에요. 답에 그 자리의 사람이 없으면 다른 검사(clashes, fine)에 맡겨요."""
    from packages.draft import draft as base
    told: dict[str, dict[str, str]] = {}                 # 자리 → {사람: 적은 글자}
    for r in rows:
        if r["pick"] and "추천" not in r["said"] or base.is_past(sentence_of(r["said"]) or r["said"]) and not FOR_WHOM.search(r["said"]):      # "조카랑 오기 좋은 공방 같음"은 같이 간 사람이 아니에요
            for m in own.CASE_OF.finditer(r["said"]):
                told.setdefault(ROLE.get(m[2], "하는") if m[2] else "", {})[ME_WORDS.get(m[1], m[1])] = re.sub(rf"{m[2]}$", "", m[0]) if m[2] else m[0]
    known = {who for d in told.values() for who in d} | {who for who, _ in roles(guide)}

    def swap(m: re.Match) -> str:
        who, role = ME_WORDS.get(m[1], m[1]), ROLE.get(m[2], "하는") if m[2] else ""
        right = told.get(role) or {}
        if who in known or who in ("나", "우리") or role not in ("같이", "하는", "받는") or len(right) != 1 or next(iter(right)) in ("나", "우리"):
            return m[0]
        name = next(iter(right.values()))
        return name + ("이랑" if _coda(name[-1]) else "랑") if m[2] in ("이랑", "랑") else name + own.josa(name, m[2])
    for b in own._bodies(draft):
        for p in b["parts"]:
            if p["from"] not in (["guide"], ["style"], ["head"]) and base.is_past(p["text"]) and not FOR_WHOM.search(p["text"]):
                p["text"] = own.CASE_OF.sub(swap, p["text"])
    own._sync(draft)


LINK_MAX = 1.5                              # 이은 문장은 말투 카드 문장 길이의 이만큼까지. 카드가 아주 짧아도 보통 문장 길이(draft.SENTENCE_CHARS)까지는 이어요 (우리 기준)


def _most(card: dict | None) -> int:
    from packages.draft import draft as base
    size = ((card or {}).get("sentence_length") or {}).get("median")
    return min(own.JOIN_MAX, max(base.SENTENCE_CHARS, round(size * LINK_MAX))) if size else own.JOIN_MAX


def _tie(said: str, after: str, how: str | None, most: int) -> str | None:
    """적은 답과 바로 뒤 문장을 이은 글. 이을 수 없으면 None. how: "고"나 "는데". None이면 같은 말로 시작하는 문장만 "-고"로 이어요."""
    a = sentence_of(said)
    topic = TOPIC.match(a)
    alike = bool(topic and after.startswith(topic[0]))
    if not a or not (alike or how):
        return None
    after, how = after[len(topic[0]):] if alike else after, how or "고"
    a, was = re.subn(r"(?:이에요|예요)(?=[.!]*$)", {"고": "이고", "는데": "인데"}[how], a)
    text = (None if LINKED.match(after) else f"{a.rstrip(' .!')} {after}") if was else own._linked(a, after, how)
    return text if text and len(text) <= most else None


def _link(draft: dict, rows: list[dict], conditions: dict, card: dict | None, names: list[str], ask) -> None:
    """뚝뚝 끊기는 답 둘을 한 문장으로 이어요 ("카페에 갔는데 고양이가 있었어요"). 어디를 이을지는 AI가 고르고 잇는 것은 코드예요 (긴 답의 own.join_pairs와 같아요).
    같은 말로 시작하는 두 답은 AI 없이 "-고"로 이어요 ("감자전은 바삭했고 둘이 나눠 먹었어요"). 셋은 잇지 않고, 이은 문장이 잇달아 나오지도 않게 해요."""
    from packages.draft import draft as base
    how, most = None if ask else {}, _most(card)
    lacks = lambda: (sum(n for _, n in base.keyword_gaps(draft, conditions)), base.length_short(draft, conditions, True))
    for b in own._bodies(draft):
        i, just = 0, False
        while i + 1 < len(b["parts"]):
            p, q = b["parts"][i:i + 2]
            n = next((k for k, r in enumerate(rows[:-1]) if rows[k + 1]["line"] == r["line"] and all(x["from"] == ["memo"] and not x.get("example") and own.same(x["text"], y["said"], names) for x, y in ((p, r), (q, rows[k + 1])))), None)
            if how is None and n is not None and not just and _tie(rows[n]["said"], q["text"], "고", most):
                how = ask(rows)
            text = _tie(rows[n]["said"], q["text"], (how or {}).get(n), most) if n is not None and not just else None
            if text:
                before = lacks()
                b["parts"][i:i + 2] = [{**p, "text": text}]
                own._sync(draft)
                if any(x > y for x, y in zip(lacks(), before)):
                    b["parts"][i:i + 1] = [p, q]
                    own._sync(draft)
                    text = None
            i, just = i + 1, bool(text)


def _cons_last(draft: dict, rows: list[dict], names: list[str]) -> None:
    """아쉬운 점은 겪은 장면들 뒤, 추천과 끝인사 앞이에요 (2026-12-29 카티 결정). 같이 적은 답과 이어받는 [예시]도 같이 옮겨요."""
    from packages.draft import draft as base
    for r in [r for r in rows if CONS.search(r["said"])]:
        blocks = draft["blocks"]
        at, n = next(((i, n) for i, b in enumerate(blocks) if b.get("kind") == "text" and not b.get("fixed") for n, p in enumerate(b.get("parts") or []) if p["from"] == ["memo"] and not p.get("example") and own.same(base.unmark(p["text"]), r["said"], names)), (None, 0))
        if at is None or any(base.is_head_block(b) and base.CONS_HEAD.search(b.get("text") or "") for b in blocks[max(at - 2, 0):at]):
            continue
        mates = [x["said"] for x in rows if x["line"] == r["line"]]
        along = lambda p: p.get("example") or any(own.same(LINKED.sub("", base.unmark(p["text"])), s, names) for s in mates)
        ps, about = blocks[at]["parts"], {w for s in mates for w in _content(s) if len(w) > 1}
        end = next((k for k in range(n + 1, len(ps)) if not along(ps[k])), len(ps))
        last = k = at + 1
        while end == len(ps) and k < len(blocks) and not base.is_head_block(blocks[k]):      # 바로 뒤에서 같은 이야기를 잇는 [예시] 문단들 (사이의 사진 자리도 같이)
            if blocks[k].get("kind") == "text":
                qs = blocks[k].get("parts") if not blocks[k].get("fixed") else None
                if not qs or not all(along(p) for p in qs) or not any(kin(w, y) for w in about for q in qs for y in _words(base.unmark(q["text"]))):
                    break
                last = k + 1
            elif blocks[k].get("kind") != "photo":
                break
            k += 1
        to = base.closing_at(blocks)
        if last >= to:
            continue
        moved = [{**blocks[at], "parts": ps[n:end]}, *blocks[at + 1:last]]
        blocks[to:to] = moved
        blocks[at:last] = [{**blocks[at], "parts": ps[:n] + ps[end:]}] if ps[:n] + ps[end:] else []
        own._sync(draft)


def _put(draft: dict, rows: list[dict], i: int, new: dict, names: list[str]) -> None:
    """빠진 답을 넣을 자리: 같은 칸에 적은 앞 문장 뒤, 뒤 문장 앞, 겪은 차례에 맞는 문장 옆, 앞에 적은 답 뒤, 언제·누구와는 첫 문단, 추천하는 말은 마무리 인사 앞, 없으면 마무리 앞."""
    from packages.draft import draft as base
    me, at = rows[i], rows[i]["at"]
    advises = lambda r: "추천" in r["said"]
    source = lambda p: next((k for k, r in enumerate(rows) if k != i and not p.get("example") and p["from"] == ["memo"] and any(not differs(p["text"], c, names) for c in pieces(r["said"]))), None)
    known = [(b, p, k) for b in own._bodies(draft) for p in b["parts"] if (k := source(p)) is not None]
    by_row, stage = lambda x: x[2], lambda x: rows[x[2]]["at"]
    line = [x for x in known if rows[x[2]]["line"] == me["line"] or rows[x[2]]["pick"] and me["pick"] and not advises(rows[x[2]]) and not advises(me)]
    timed = [x for x in known if None not in (at, stage(x)) and not advises(rows[x[2]])]
    before = max((x for x in line if x[2] < i), key=by_row, default=None) or max((x for x in timed if stage(x) <= at), key=stage, default=None)
    after = min((x for x in line if x[2] > i), key=by_row, default=None) or min((x for x in timed if stage(x) > at), key=stage, default=None)
    if not before and not after and not advises(me):
        before = max((x for x in known if x[2] < i and not advises(rows[x[2]])), key=by_row, default=None)
    bodies = own._bodies(draft)
    if spot := before or after:
        b, p, _ = spot
        b["parts"].insert(next(n for n, q in enumerate(b["parts"]) if q is p) + bool(before), new)
    elif bodies and advises(me):
        q = bodies[-1]["parts"]
        q.insert(next(n for n in range(len(q), -1, -1) if not n or q[n - 1]["from"] != ["style"]), new)
    elif bodies and me["pick"]:
        bodies[0]["parts"].append(new)
    else:
        draft["blocks"].insert(base.closing_at(draft["blocks"]), {"kind": "text", "text": new["text"], "parts": [new]})
    own._sync(draft)
