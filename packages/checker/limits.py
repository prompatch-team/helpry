"""가이드 문장에서 최소·최대 숫자를 읽어요 (2026-12-29). 조건 뽑기와, 전에 저장해 둔 조건을 바로잡는 서버가 같이 써요.

AI는 최소(min)만 답해요. 이상인지 이하인지는 AI의 답을 믿지 않고 인용한 가이드 문장으로 여기서 다시 정해요.
원칙: 무엇을, 몇 개, 이상인지 이하인지가 모두 분명할 때만 수 조건으로 봐요. 하나라도 애매하면 "직접 확인"이에요 (틀린 "고칠 것"이 더 나빠요).
      최소만 있는 문장("15장 이상")은 건드리지 않아요.
ponytail: 낱말 목록으로만 읽어요. 모르는 말이 섞이면 애매한 것으로 둬요
"""
from __future__ import annotations

import re
from dataclasses import dataclass

KINDS = {"length": "자", "photo_count": "장", "video_count": "개", "keyword_count": "번", "hashtag": "개"}
MOST = 100_000

_KO = {"한": 1, "두": 2, "세": 3, "네": 4, "다섯": 5, "여섯": 6, "일곱": 7, "여덟": 8, "아홉": 9, "열": 10}
_UNIT = (r"(?:글자|자(?![리세녀전동연유신])|장(?![소면점르비식])|컷|개월|개(?![월인봉업수])|편|회(?![원사전의차])|번(?![째호지])|차례"
         r"|초|분|시간|시|일|주|인분|인|명|만\s?원|원|세|살|줄|문단|단락|문장|잔|병|박|위|층|월|년|가지|곳|건|kg|g|ml|cm|mm|%)")
_NUM = r"(?:\d[\d,]*+(?:\s?천)?|(?<![가-힣])(?:한|두|세|네|다섯|여섯|일곱|여덟|아홉|열)(?=\s?(?:장|컷|개(?!월)|편|번(?!째)|차례)))"
_JOIN = r"(?:[~∼〜～\-–—]|에서|부터)"
NUMBER = re.compile(rf"(?<![\d.,:/])(?:(?P<lo>{_NUM})\s?(?P<u1>{_UNIT})?\s*{_JOIN}\s*(?:최대\s*)?)?(?P<n>{_NUM})\s?(?P<u>{_UNIT})(?![\d])")
_CLASS = {"자": "length", "글자": "length", "장": "photo_count", "컷": "photo_count", "회": "keyword_count", "번": "keyword_count", "차례": "keyword_count", "개": "each", "편": "each"}

# 숫자 앞의 말에서 무엇의 수인지. other가 마지막이면 글 전체의 수가 아니에요 ("제목 30자", "소제목 3개", "첫 문단 100자")
NOUN = re.compile(r"(?P<other>소제목|제목|문단|단락|문장|줄|링크|주소|메뉴|지도|스티커|인용구|댓글|캡션|설명|소개\s?글|요약|한줄|초반|서두|도입|앞부분|첫|사이|마다|당(?=\s|$)"
                  r"|인스타|릴스|쇼츠|숏폼|클립|틱톡|유튜브|스토리|피드|영수증|플레이스|구매평|스레드|카페\s?글|별점|신청|예약|방문)"
                  r"|(?P<gif>움짤|gif|움직이는\s?(?:사진|이미지))|(?P<photo_count>사진|이미지|(?<![가-힣])컷)|(?P<video_count>동영상|영상|비디오)"
                  r"|(?P<hashtag>해시\s?태그|태그)|(?P<keyword_count>키워드|검색어)", re.I)
QUOTED = re.compile(r"['\"‘“「『]([^'\"‘’“”「」『』\n]{2,30})['\"’”」』]")
# 숫자 앞에 있어도 무엇인지 흐리지 않는 말. 이 말을 다 떼고도 글자가 남으면 무엇의 수인지 애매해요 ("음식 사진 5장 이하"의 "음식")
FILLER = re.compile(r"동영상|영상|사진|이미지|컷|해시\s?태그|태그|키워드|검색어|움짤|gif|글자|띄어쓰기|공백|포함|제외|빼고|블로그|포스팅|게시물|게시글|콘텐츠|컨텐츠|리뷰|후기|본문|원고|내용|분량|길이|횟수|개수|장수|갯수"
                    r"|최소한?|최대한?|적어도|많아야|많아도|길어도|못해도|합계|합쳐서?|모두|전체|전부|각각|메인|서브|대표|핵심|필수|지정|세부|선택|반드시|직접|찍은|촬영한?|촬영|업로드|첨부|작성|등록|사용|반복|삽입|노출|언급"
                    r"|기준|텍스트|목록|(?:이)?라는\s?말|중(?=\s)|그리고|자연스럽게|한\s?글|같은|동일한?|똑같은|대략|꼭|총|약|각|단|글|안|속|수|및|(?:하|해)(?:여|서|되|고)|에는|에서|으로|에|은|는|이|가|을|를|의|로|만|도|와|과|한|씩", re.I)

_LEAD = re.compile(r"^\W*(?:(?:규칙|미션|조건|항목)\s?\d*|하나|둘|셋|넷|다섯|여섯|제\s?\d+조|\d+번?|[가-하])\s?[.):](?!\d)")      # 줄 맨 앞의 차례 표시
_EACH = re.compile(r"(?:하나|한\s?개|개|키워드|검색어|단어)\s?(?:당|마다)(?=\s)")

_SOFT = r"(?:정도|내외|안팎|가량|쯤|전후|남짓)"
_PLEA = re.compile(r"권장|권고|추천|권해|가급적|되도록|가능하면|가능하시면|좋겠|좋아요|좋습니다|예시|예\)|예:|ex\)|선택\s?사항|자유|[가-힣]지\s?않(?:아|으셔)도|강제")
WORD = re.compile(rf"\s*+(?:{_SOFT}\s*+)?(?:(?:을|를|은|는)\s*+)?(?P<w>이상|이하|이내|미만|초과|까지|안쪽|안으로|안에서|밑으로|아래로|만(?=\s|$|[.,)])|만(?=\s?(?:넣|써|쓰|달|올|첨부|작성|적))|넘)")
CLAUSE = re.compile(r"[,，.!?;/|·•()\[\]（）→\n]|(?<=[가-힣])고\s|(?<=[가-힣])며\s|면서\s|\s-\s")
_BAD = r"(?:반려(?!동물|견|묘|식물)|재작성|수정|다시|미지급|지급|불이익|제재|[패페]널티|누락|저품질|스팸|취소|환수|불가|인정|검수|보완)"
_TOK = (r"(?:반복|사용|언급|삽입|첨부|등록|업로드|노출|기재|작성|포함|나열|도배|제출|과도하게|너무|절대|신|쓸|연속(?:으로)?|연달아|무리하게|같은|넣|올리|올려|쓰|써|적|달|들어가|되|된|하|한|할|일|인|이|의|로|으로|은|는|을|를|게|기|으시면|으면|시면|었을|았을|시|면|경우|때|글|원고|포스팅|리뷰|게시물|에는|에|어서|여|서)")
STOP = re.compile(rf"\s*+(?:(?>{_TOK})\s*+)*(?:금지|불가|(?<![A-Za-z])[Xx](?![A-Za-z])|삼가|지양|자제|안\s?(?:됩|돼|되)|수\s?없|(?:[가-힣]{{1,2}})?지\s?(?:말|마|않)|말아|마세요|말\s?것|피해)")
PENALTY = re.compile(rf"\s*+(?:(?>{_TOK})\s*+)*{_BAD}")
UNLESS = re.compile(r"(?:않|(?<![가-힣])안\s|못|미달|미충족|미첨부|미작성|미준수|부족|없|아니|아닌|안\s?되)[^,.\n]{0,8}?(?:면|시|경우|때)")
ENOUGH = re.compile(r"(?:도|면)\s?(?:돼|되|됩|괜찮|좋|충분)|가능|무방")      # "1개만 넣어도 돼요": 더 넣는 것을 막는 말이 아니에요
TROUBLE = re.compile(rf"금지|삼가|지양|자제|않|말아|마세요|{_BAD}")


@dataclass
class Limit:
    lo: int | None = None
    hi: int | None = None
    sure: bool = True       # 무엇을, 몇 개, 이상인지 이하인지가 모두 분명한지
    soft: bool = False      # "정도", "내외", "약": 꼭 지킬 숫자가 아니에요
    turned: bool = False    # "5회 이상 반복 금지"처럼 뜻이 뒤집힌 말
    said: tuple = ()        # 읽은 자리들 (시작, 끝)


def _value(text: str) -> int:
    text = text.strip()
    if text in _KO:
        return _KO[text]
    return int(re.sub(r"[,\s천]", "", text)[:9]) * (1000 if "천" in text else 1)


def _direction(before: str, after: str, n: int):
    """숫자 하나의 방향: (최소, 최대, 분명한지, 뒤집혔는지, 읽은 말의 길이). 방향을 말하지 않았으면 None."""
    m = WORD.match(after)
    top = re.search(r"(?:최대(?!한)|많아야|많아도|길어도)[^\d]{0,12}$", before)
    if not m:
        if re.search(r"제한[^\d]{0,6}$", before):       # "글자 수 제한은 2,200자": 최대로 보이지만 분명하지 않아요
            return None, n, False, False, 0
        return (None, n, True, False, 0) if top else (n, None, True, False, 0) if re.search(r"(?:최소|적어도|못해도)[^\d]{0,12}$", before) else None
    word, rest = m["w"], after[m.end():]
    cut = CLAUSE.search(rest)
    clause = rest[:cut.start()] if cut else rest
    beside = rest[cut.end():cut.end() + 15] if cut and not clause.strip() and cut[0] in "(（→" else ""      # "20장 미만(반려)"
    unless = UNLESS.search(clause)
    if word in ("이상", "초과", "넘"):
        most = n - 1 if word == "이상" else n
        if word == "넘":
            if re.match(r"(?:기|어)?지\s?(?:않|말|마)|기지\s?(?:않|말|마)|지\s?(?:않|말|마)", clause):
                return None if re.search(r"않아도|않으셔도|않으면|않을|않는\s?경우", clause) else (None, most, True, False, m.end())
            if re.match(r"게\s?(?:[가-힣]{1,3})지\s?(?:않|말|마)", clause) and not re.search(r"않아도|않으셔도|않으면|않을", clause):      # "5번 넘게 쓰지 말아 주세요"
                return None, most, True, False, m.end()
            return (None, most, True, False, m.end()) if re.match(rf"(?:으|기|을|는|길|긴|어가)[가-힣\s]{{0,12}}?(?:{_BAD}|금지|안\s?(?:됩|돼|되))", clause) else None
        if not unless and (STOP.match(clause) or PENALTY.match(clause)):
            return None, most, True, word == "이상", m.end()
        # "초과"는 그 수를 넣지 않아요. 넘겨도 된다는 말("초과해도 괜찮아요")은 최소가 아니라서, 바로 끝나거나 쓰라는 말이 이어질 때만 봐요 (2027-01-02 카티 결정)
        over = word == "초과" and re.match(r"\s*+(?:$|(?:으로|로|하여|해서)?\s*+(?:작성|써|쓰|적어|채워|부탁|필수))", clause) and not ENOUGH.search(clause)
        return (n, None, True, False, m.end()) if word == "이상" else (n + 1, None, True, False, m.end()) if over else None
    least = n if word == "미만" else n + 1
    if not unless and (STOP.match(clause) or PENALTY.match(clause) or beside and re.match(rf"\s*(?:시\s*)?{_BAD}", beside)):
        return least, None, True, True, m.end()
    return None, n - 1 if word == "미만" else n, not TROUBLE.search(clause) and not TROUBLE.search(beside), False, m.end()


def read(text: str, trust: str | None = None) -> dict[str, Limit]:
    """한 줄에서 종류마다 최소·최대. trust: AI가 이 줄을 이 종류로 읽었을 때 (키워드 횟수와 글자 수는 앞말에 모르는 낱말이 있어도 그 종류로 봐요)."""
    found: dict[str, list[Limit]] = {}
    last_end, last_kind, last_unit, last_noun = 0, None, None, None
    hits = list(NUMBER.finditer(text))
    for i, m in enumerate(hits):
        unit, n = _CLASS.get(m["u"].replace(" ", "")), _value(m["n"])
        lo = _value(m["lo"]) if m["lo"] else None
        stop = hits[i + 1].start() if i + 1 < len(hits) else len(text)
        gap, after = text[last_end:m.start()], text[m.end():stop]
        breaks = list(re.finditer(r"[,，.!?;/|•\n]|\s·\s|(?<=[가-힣])고\s|(?<=[가-힣])며\s", gap))
        before = re.sub(r"[가-힣\s]{1,20}포함(?:해서?|하여)\s", " ", _EACH.sub(" ", _LEAD.sub(" ", gap[breaks[-1].end():] if breaks else gap)))      # "정면, 측면을 포함해 7~12장"은 모두 합친 수예요
        nouns = [k.lastgroup for k in NOUN.finditer(QUOTED.sub(" ", before))]
        left = re.sub(r"[^가-힣A-Za-z]", "", FILLER.sub("", QUOTED.sub(" ", before)))
        noun = nouns[-1] if nouns else None
        behind = NOUN.match(re.sub(rf"^\s*+(?:{_SOFT}\s*+)?(?:이상|이하|이내|미만)?(?:의|으로|까지)?\s*+", "", after))
        kind = None
        if unit and (unit != "each" or noun or behind or last_unit == "each") and "other" not in nouns[-1:]:
            same = not left and noun is None and last_unit == unit
            if unit == "each":
                kind = noun or (behind.lastgroup if behind and not left else last_kind if same else None)
                kind = kind if kind in ("video_count", "hashtag", "photo_count", "gif") else None
            elif unit == "keyword_count":
                named = noun == "keyword_count" or bool(QUOTED.search(before)) or behind and behind.lastgroup == "keyword_count" or same and last_kind == unit or last_noun == unit and not breaks
                kind = unit if (named or trust == unit) and noun in (None, "keyword_count") else None
            else:
                kind = "gif" if noun == "gif" else unit if noun in (None, unit) or unit == "length" and noun == "keyword_count" or unit == "photo_count" and unit in nouns and noun == "video_count" else None
        clear = not left if trust != kind or kind in ("photo_count", "video_count", "gif") else True
        if kind == "photo_count" and re.match(r"\s*(?:사이(?:에(?!서)|마다|사이)|간격|마다|당)" if lo is not None else r"\s*(?:사이|간격|마다|당)", after) or lo is not None and (m["u1"] and _CLASS.get(m["u1"]) != unit or lo > n):
            kind = None
        soft = bool(re.search(r"(?<![가-힣])(?:약|대략)\s*$", before) or re.match(rf"\s*+(?:이상|이하|이내)?\s*+{_SOFT}", after))
        way = _direction(before, after, n)
        last_end, last_kind, last_unit, last_noun = m.end() + (way[4] if way else 0), kind, unit, noun
        if not kind or not 0 < n <= MOST:
            continue
        plea = bool(_PLEA.search(text[max(0, m.start() - 12):m.start()]) or _PLEA.search(CLAUSE.split(after)[0]))
        at = (m.start(), last_end)
        if lo is not None:
            odd = bool(re.match(r"\s*(?:이상|초과)", after)) or bool(STOP.match(CLAUSE.split(after)[0]))
            one = Limit(lo, n, clear and not odd and not plea, soft, False, (at,))
        elif way:
            one = Limit(way[0], way[1], clear and way[2] and (way[1] is None or not plea), soft, way[3], (at,))
        elif soft:
            one = Limit(n, None, False, True, False, (at,))
        else:
            continue
        found.setdefault(kind, []).append(one)
    return {kind: _joined(rows) for kind, rows in found.items()}


def _joined(rows: list[Limit]) -> Limit:
    """같은 종류의 숫자들을 하나로: "15장 이상 (최대 50장)" → 15~50. 서로 어긋나면 애매한 것이에요."""
    rows = [r for r in rows if r.sure or r.soft] or rows
    los, his = {r.lo for r in rows if r.lo is not None}, {r.hi for r in rows if r.hi is not None}
    lo, hi = (min(los) if los else None), (max(his) if his else None)
    clash = len(los) > 1 or len(his) > 1 or lo is not None and hi is not None and lo > hi
    return Limit(lo, hi, all(r.sure for r in rows) and not clash, any(r.soft for r in rows), any(r.turned for r in rows), tuple(s for r in rows for s in r.said))


_ENDING = re.compile(r"띄어\s?쓰기|(?:이)?라는\s?말|주시(?:고|되)|지킬|한다|[쓴쓰]다|쓰였|괜찮[가-힣]{0,3}|[MG]B|부탁\s?드[가-힣]{0,4}|골라|고르[가-힣]{0,2}|저품질이?|될\s?수\s?있[가-힣]{0,2}|피해|해(?=\s)|(?:이)?예요|이에요|것|들어[가갔][가-힣]{0,2}|(?:넣|올려|올리|달|적|써|쓰|작성|첨부|사용|포함|등록|반복|언급|삽입|맞춰|지켜|줄여|유지|업로드|기재|노출)[가-힣]{0,3}|주(?:세요|십시오|시기|시면)|바랍니다|됩니다|돼요|합니다|해요|하기|금지|불가|초과|이상|이하|이내|미만"
                     r"|까지|넘[가-힣]{1,3}|않[가-힣]{0,3}|말[가-힣]{0,2}|마세요|반려[가-힣]{0,3}|수정|요청|재작성|경우|인가|있는가|했는가|썼는가|없는가|가이드의?|이대로|횟수가|정확히|개수가|맞는가|너무|많이|범위|사이|최대|[가-힣]?지|(?<!해)시|는가|가|요|게|면")


def rest(text: str, limit: Limit) -> str:
    """수 조건을 뗀 뒤 이 줄에 남는 말. 비어 있으면 이 줄은 그 수만 말한 줄이에요."""
    for a, b in sorted(limit.said, reverse=True):
        text = text[:a] + " " + text[b:]
    text = _ENDING.sub(" ", QUOTED.sub(" ", _LEAD.sub(" ", text)))
    return re.sub(r"[^가-힣A-Za-z]", "", FILLER.sub("", text))


_FEW = r"(?P<n>[2-9]|두|세|네|다섯)\s*(?:개|가지)"
CHOOSE = re.compile(rf"(?:중|가운데)(?:에서|에)?\s*(?:최소\s*)?{_FEW}|(?<![\d~∼-]){_FEW.replace('<n>', '<m>')}\s*(?:이상)?(?:을|를)?\s*(?:선택|골라|고르|선정)")


def choose(text: str) -> int | None:
    """"키워드 3개 중 2개 이상", "3개 이상 선택하여": 골라 넣을 개수. 하나만 고르거나 말이 없으면 None."""
    m = CHOOSE.search(text)
    return _value(m["n"] or m["m"]) if m else None


def _or_more(text: str) -> bool:
    """"3개 이상 골라"처럼 고를 개수에 "이상"이 붙었는지. "3개를 골라"면 아니에요."""
    m = CHOOSE.search(text)
    return bool(m and ("최소" in m[0] or re.match(r"\s*(?:개|가지)\s*이상", text[max(m.end("n"), m.end("m")):])))


def said(text: str, noun: str, unit: str) -> Limit | None:
    """저장 형식에 최대 칸이 없는 것의 수를 가이드 문장에서 읽어요 (2027-01-02 카티 결정): 제목 키워드, 링크, 제목 글자 수.
    noun은 숫자 앞 같은 구절에 있어야 하는 말, unit은 단위예요. 최소·최대를 말하지 않았으면 None. "1개만"은 분명하지 않은 최대로 봐요 (sure=False)."""
    rows, text = [], re.sub(r"(?<![가-힣])하나만", "1개만", text)
    hits = [m for m in NUMBER.finditer(text) if re.fullmatch(unit, m["u"])]
    for i, m in enumerate(hits):
        start = max((c.end() for c in CLAUSE.finditer(text, 0, m.start()) if c[0] not in "()[]（）"), default=0)
        before, after = text[start:m.start()], text[m.end():hits[i + 1].start() if i + 1 < len(hits) else len(text)]
        if not re.search(noun, before) and not rows or re.search(r"소제목|부제목|본문", before):
            continue
        tail, n = CLAUSE.split(after)[0], _value(m["n"])
        soft = bool(re.search(r"(?<![가-힣])(?:약|대략)\s*$", before) or re.match(rf"\s*+{_SOFT}", after) or _PLEA.search(text[start:m.end()] + tail))
        way = (_value(m["lo"]), n, True) if m["lo"] else _direction(before, after, n) or soft and (None, n, False)
        if not way or ENOUGH.search(tail):
            continue
        rows.append(Limit(way[0], way[1], way[2] and not re.match(r"\s*+만", after), soft, False, ((m.start(), m.end() + (way[4] if len(way) > 4 else 0)),)))
    return _joined(rows) if rows else None


def advised(c: dict) -> bool:
    """권하기만 한 줄인지 ("5회 정도 권장"). 그러면 하나도 없어도 고칠 것이 아니에요."""
    return bool(_PLEA.search((c.get("guide_quote") or {}).get("text") or ""))


GIVEN = re.compile(r"제공|전달|보내\s?드|증정|동봉")      # 가이드 쪽이 주는 사진·영상의 수


def label(kind: str, params: dict, line: str = "") -> str:
    """조건 이름. 화면의 가이드 항목 이름으로 나와요."""
    lo, hi, unit = params.get("min"), params.get("max"), "개" if params.get("gif") else KINDS[kind]
    size = f"{lo:,}~{hi:,}{unit}" if lo and hi and lo != hi else f"{hi:,}{unit} 이하" if hi and not lo else f"{(lo or hi):,}{unit}" if hi else f"{lo:,}{unit} 이상"
    if params.get("unsure") == "soft":
        size = re.sub(r" 이상$| 이하$", "", size) + " 정도"
    pick, many = params.get("pick"), len(params.get("keywords") or []) > 1
    if kind == "length":
        return ("공백 제외 " if params.get("count_spaces") is False else "글자 수 ") + size
    if kind == "photo_count":
        return ("움짤(GIF) " if params.get("gif") else "사진 ") + size + (" (동영상 포함)" if params.get("include_video") else "")
    if kind == "keyword_count":
        how = "" if not many else {"any": " 1개를", "each": "마다", "sum": " 합쳐서"}.get(pick, "" if not isinstance(pick, int) else f" {pick}개 이상," if _or_more(line) else f" {pick}개를")
        return f"{'본문 키워드' if params.get('scope', 'body') == 'body' else '제목·본문 키워드'}{how} {size}"
    return {"video_count": "동영상 ", "hashtag": "해시태그 "}[kind] + size


def _bound(c: dict, kind: str, got: Limit, line: str = "") -> bool:
    """읽은 숫자를 조건에 옮겨요. 바꾼 것이 없으면 False. 최소만 있는 조건은 그대로 둬요."""
    p, was = c["params"], (dict(c["params"]), c["label"])
    over = got.sure and "초과" in line and p.get("min") == (got.lo or 0) - 1      # "1,200자 초과"는 1,201자부터예요
    if got.hi is None and not got.soft and not over and not (got.turned and got.sure and (p.get("min") != got.lo or p.get("needs_review"))):
        return False
    if got.hi is None and got.lo is None:
        return False
    # AI가 답한 최소가 이 줄에 따로 적힌 숫자면 최소도 같이 말한 줄이에요 ("필수 1개, 최대 3개")
    if got.lo is None and p.get("min") and p["min"] < (got.hi or 0) and any(_CLASS.get(m["u"].replace(" ", "")) in (kind, None if kind in ("length", "photo_count", "keyword_count") else "each") and _CLASS.get(m["u"].replace(" ", "")) and _value(m["n"]) in (p["min"], p["min"] - 1) for m in NUMBER.finditer(line)):
        got = Limit(p["min"], got.hi, got.sure, got.soft, got.turned, got.said)
    if got.lo is not None or got.hi is not None and p.get("min") is not None:
        p.pop("min", None)
    if got.lo is not None:
        p["min"] = got.lo
    p.pop("max", None)
    if got.hi is not None:
        p["max"] = got.hi
    p.pop("needs_review", None)
    p.pop("unsure", None)
    if got.soft or not got.sure:
        p["unsure"] = "soft" if got.soft else "unclear"
    if not (p.get("tags") and kind == "hashtag"):
        c["label"] = label(kind, p, line)
    return (p, c["label"]) != was


def kind_of(c: dict) -> str | None:
    """수를 세는 조건의 종류. 대상이 붙은 사진("메뉴판 사진 2장")은 글 전체의 수가 아니라 빼요."""
    p = c.get("params") or {}
    if c.get("type") == "photo_count" and (p.get("gif") or re.search(r"움짤|gif", p.get("subject") or "", re.I)):
        return "gif"
    if c.get("type") not in KINDS or not c.get("countable") or p.get("free") or c["type"] == "photo_count" and p.get("subject"):
        return None
    return c["type"]


# "반려 기준", "이런 글은 수정 요청을 드려요" 같은 제목. 그 아래의 "사진 8장 미만"은 하지 말라는 쪽이에요
REJECT_HEAD = re.compile(rf"(?:반려(?!동물|견|묘|식물)|재작성|수정\s?요청|미지급|탈락|불이익|[패페]널티|검수\s?불가|금지)")


def fix_count(c: dict, line: str, reject: bool | None = None) -> bool:
    """이미 수 조건인 것의 최소·최대를 그 가이드 줄(line)로 바로잡아요. reject: 반려 기준 같은 제목 아래의 줄인지 (모르면 None: 저장해 둔 조건에는 제목이 없어요)."""
    kind = kind_of(c)
    if c["type"] == "photo_count" and not kind and c["params"].get("subject"):      # "메뉴판 사진 2장 이내": 글 전체의 장수는 아니지만 "2장 이상"으로 보이면 안 돼요
        got = read(line).get("photo_count")
        if not got or got.hi is None or c["params"].get("min") not in (got.lo, got.hi, got.hi + 1) or c["params"].get("max") == got.hi:
            return False
        c["params"].update(min=got.lo or 1, max=got.hi)
        return True
    got = read(line, kind).get(kind) if kind else None
    if not got:
        if reject and kind and re.search(r"초과\W*$", line):
            c["params"]["unsure"] = "unclear"
            return True
        return False
    if kind == "gif":
        if got.hi is None or not got.sure:
            return False
        c["params"].pop("subject", None)
        c["params"]["gif"], c["countable"], kind = True, True, "photo_count"
    under = bool(re.search(r"미만\W*$", line)) and got.lo is None and got.hi is not None and c["params"].get("min") == got.hi + 1
    if under and reject:                # AI도 8장이 최소라고 했어요
        got = Limit(got.hi + 1, None, True, got.soft, True, got.said)
        c["label"] = label(kind, {**c["params"], "min": got.lo}, line)
    elif under and reject is None or reject and not got.turned and (got.hi is not None or re.search(r"(?:이상|초과)\W*$", line)):
        c["params"]["unsure"] = "unclear"      # 어느 쪽인지 제목까지 봐도 분명하지 않아요
        return True
    return _bound(c, kind, got, line)


def fix_pick(c: dict, line: str) -> bool:
    """"키워드 3개 중 2개 이상": 골라 넣을 개수(pick)를 줄에서 읽어요. 하나만 넣어도 지킨 것이 되던 것을 바로잡아요."""
    words = c["params"].get("keywords") or c["params"].get("tags") or []
    n = choose(line) if c["type"] in ("title_keyword", "keyword_count", "hashtag") and len(words) > 1 else None
    if not n or c["type"] == "title_keyword" and re.search(r"제목을?\s*포함", line):      # 제목까지 합쳐서 세라는 줄: 제목에 몇 개인지는 몰라요
        return False
    # 키워드 횟수는 고른 것마다인지 합쳐서인지 모르면 개수로 둬요. 점검이 어느 쪽으로도 모자랄 때만 고칠 것으로 봐요
    pick = n if n < len(words) or c["type"] == "keyword_count" and not re.search(r"각|마다", line) else "each"
    if c["params"].get("pick") == pick:
        return False
    c["params"]["pick"] = pick
    if c["type"] == "title_keyword":
        c["label"] = f"제목에 키워드 {n}개{' 이상' if _or_more(line) else ''}"
    elif c["type"] == "keyword_count" and (c["params"].get("min") or c["params"].get("max")):
        c["label"] = label("keyword_count", c["params"], line)
    return True


def keywords_in(line: str, known: list[str]) -> list[str]:
    """이 줄이 말한 키워드: 따옴표 안의 말, 없으면 다른 조건이 이미 아는 키워드 가운데 이 줄에 그대로 있는 것. 모르면 빈 목록."""
    said = list(dict.fromkeys(w.strip() for w in QUOTED.findall(line)))
    if not said:
        said = [k for k in dict.fromkeys(known) if k in line]
        said = [k for k in said if not any(k != o and k in o for o in said)]
    if not said and len(set(known)) == 1 and re.search(r"키워드|검색어", line):
        said = [known[0]]
    return said


def from_judgment(line: str, known: list[str], pick=lambda text, words: "any") -> list[tuple[dict, Limit]]:
    """글로 볼 조건이던 줄에서 만들 수 있는 수 조건들. 최대가 있고 모두 분명할 때만이에요 (최소만 있는 줄은 AI가 그렇게 둔 까닭이 있을 수 있어서 그대로 둬요)."""
    out = []
    if GIVEN.search(line):
        return out
    for kind, got in read(line).items():
        if not got.sure or got.soft or got.hi is None or kind == "gif":
            continue
        if kind == "length" and got.hi < 300:            # 한 줄 평 같은 다른 글의 숫자일 수 있어요 (우리 기준)
            continue
        params: dict = {}
        if kind == "keyword_count":
            words = keywords_in(line, known)
            if not words:
                continue
            params = {"keywords": words, "pick": pick(line, words), "scope": "body"}
        elif kind == "hashtag":
            params = {"tags": [], "pick": "each"}
        elif kind == "length":
            spaces = re.search(r"(?:공백|띄어쓰기)\s*[을를은는]?\s*(제외|빼고|미포함|포함)", line)
            params = {"count_spaces": None if not spaces else spaces[1] == "포함"}
        c = {"type": kind, "label": "", "countable": True, "params": params}
        _bound(c, kind, got)
        out.append((c, got))
    return out


def settle(doc: dict) -> dict:
    """전에 저장해 둔 조건 목록(0.4)을 인용한 가이드 문장으로 다시 읽어 바로잡은 새 목록(0.5). AI를 부르지 않아요.
    항목을 더하거나 빼지 않고 제자리에서만 고쳐요: 화면에 남은 결과와 번호가 이어져요."""
    if doc.get("version") != "0.4":
        return doc
    conds = [{**c, "params": dict(c["params"])} for c in doc["conditions"]]
    known = [k for c in conds for k in c["params"].get("keywords") or [] if isinstance(k, str)]
    taken: list[tuple[str, int, int]] = []
    said = lambda c: "\n".join([c["guide_quote"]["text"], *(q["text"] for q in c.get("extra_quotes") or [])])
    for c in conds:
        fix_count(c, said(c))
        fix_pick(c, said(c))
        if c["type"] in KINDS and c["countable"]:
            taken.append((c["type"], c["guide_quote"]["start"], c["guide_quote"]["end"]))
    for c in conds:
        q = c["guide_quote"]
        if c["type"] != "judgment" or c["params"].get("banner") or "\n" in q["text"].strip():
            continue
        made = from_judgment(q["text"], known)
        if len(made) == 1 and not rest(q["text"], made[0][1]) and not any(k == made[0][0]["type"] and a < q["end"] and q["start"] < b for k, a, b in taken):
            c.update(made[0][0])
            taken.append((c["type"], q["start"], q["end"]))
    return {**doc, "version": "0.5", "conditions": conds}
