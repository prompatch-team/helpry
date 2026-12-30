"""들어오는 길(단계 코드 path)의 코드. AI를 쓰지 않아요. 2026-12-05에 packages/reader/reader.py에서 옮겼어요 (하는 일은 그대로예요).

공통 함수와 낱말 목록은 common(packages/reader/reader.py)에 있어요. 다른 단계도 쓰는 것이라 고칠 때는 공통 담당과 먼저 얘기해요.
"""
from __future__ import annotations

import re

from packages.checker import phrases
from packages.draft import draft

from ... import reader as common

NO_WORDS = "가이드에 키워드가 없어요. 넣고 싶은 검색어는 \"초안 만들기\" 창에 적어 주세요"


def search_words(conditions: dict, keywords: list[str] | None) -> list[dict]:
    """검색 고리의 낱말: 가이드의 제목·본문 키워드 항목, 그다음 블로거가 준 키워드. AI는 만들지 않아요."""
    out: list[dict] = []
    for c in conditions.get("conditions") or []:
        if c.get("type") in ("title_keyword", "keyword_count"):
            for w in (c.get("params") or {}).get("keywords") or []:
                if isinstance(w, str) and w.strip() and not draft.blank_word(w):      # 이름 자리("매장명")는 검색어가 아니에요 (2026-12-10 감사)
                    out.append({"word": common.cut(w, 40), "source": "guide"})
    out += [{"word": common.cut(w, 40), "source": "blogger"} for w in keywords or [] if isinstance(w, str) and w.strip()]
    seen, words = set(), []
    for w in out:
        if common.squeeze(w["word"]) not in seen:
            seen.add(common.squeeze(w["word"]))
            words.append(w)
    return words[:20]


def build(ctx: common.Ctx) -> dict:
    """결과의 search. 낱말은 Ctx가 search_words로 미리 정해 둔 것이에요."""
    return {"words": ctx.words, "note": None if ctx.words else NO_WORDS}


READER_FIELDS = ("who", "situation", "wants", "quote")     # 대안(alternative)은 그 사람이 대신 고를 것이라 보지 않아요


# 검색어에 흔한 업종 말. 붙여 쓴 검색어를 나누는 데만 써요: 업종은 낱말로 정하지 않아요 (2026-12-30 카티 결정)
SEARCH_WORDS = (
    r"식당|맛집|백반|국밥|버거|한식|중식|일식|양식|고기|삼겹|갈비|파스타|피자|치킨|초밥|횟집|분식|술집|포차|정식|요리|반찬|밥집|훠궈|마라탕|샤브|전골|회식|단체석",
    r"카페|커피|라떼|디저트|베이커리|빵|케이크|브런치|깜빠뉴|쿠키",
    r"화장품|(?<!아이스)(?<!생)크림|세럼|토너(?!먼트)|앰플|로션|선크림|립밤|립스틱|립글로스|립틴트|쿠션|파운데이션|클렌징|마스크팩|샴푸|뷰티|네일|에센스|스킨(?!십)",
    r"시술|피부\s*관리|에스테틱|마사지|왁싱|관리실|두피\s*관리|속눈썹|반영구",
    r"숙소|숙박|펜션|호텔|리조트|스테이|게스트하우스|글램핑|캠핑|객실|체크인|여행",
    r"교재|도서(?!\s*산간)|문제집|워크북|단어장|학습지|수험서|참고서|학습서|그림책|동화책",
    r"학원|강의|수업|클래스|과외|레슨|코칭|교육|강좌|수강",
    r"유산균|영양제|비타민|건강식품|선식|곡물|귀리|즙|스틱|분말|밀키트|간식|식품|음료|차\s*티백|젤리",
    r"청소기|프라이팬|냄비|건조대|수납|정리함|주방|세제|이불|침구|가전|매트|용품|가습기|선풍기|조명|의자",
)
# 위에 없지만 검색어에 흔한 업종 말 (2026-12-22, #359)
# ponytail: 업종마다 흔한 말만 넣어요. 실제 가이드 20개에 맞춰 늘리지 않아요 (끼워 맞추기가 돼요). 자주 쓰이면 SEARCH_WORDS로 옮겨요
EXTRA_KNOWN = ("이자카야", "주점", "와인바", "한정식", "오마카세", "금은방", "금거래소", "귀금속", "대관", "연회장", "파티룸", "잔치", "돌잔치", "환갑", "칠순")
# 뜻이 같은 짝 (2026-12-22, #359): 검색어 낱말과 읽을 사람 설명의 낱말이 달라도 같은 것을 찾는 말이에요. 짝으로 이어진 것은 따로 세요 (path/real.py)
PAIRS = ({"베이커리", "빵집", "빵"}, {"이자카야", "술집", "주점", "포차"}, {"숙소", "숙박", "호텔", "펜션", "리조트"},
         {"금은방", "금거래소", "귀금속"}, {"대관", "연회장", "파티룸"}, {"잔치", "돌잔치", "환갑", "칠순", "생신"})


def pair_of(word: str) -> set[str]:
    """그 낱말과 뜻이 같은 짝 (자기는 빼요). 짝이 없으면 빈 집합이에요."""
    return set().union(*[g for g in PAIRS if word in g]) - {word}


def known_words() -> list[str]:
    """붙여 쓴 검색어를 나눌 때 쓰는 아는 말: 업종 낱말(SEARCH_WORDS, promreader.MEAL), 장소 종류(phrases.PLACE_KINDS), EXTRA_KNOWN.
    지역 이름(phrases.REGIONS)은 쓰지 않아요: "부산대" 안의 "부산"처럼 더 긴 지명을 잘라요. 지역은 업종 말을 떼고 남은 조각으로 남아요.
    두 글자 이상만 써요 ("빵" 한 글자는 다른 낱말 속에도 흔해서요). 긴 말부터 찾아요."""
    from ... import promreader
    patterns = [*SEARCH_WORDS, promreader.MEAL.pattern]
    words = {w for p in patterns for w in re.findall(r"[가-힣A-Za-z]{2,}", re.sub(r"\(\?<?[!=][^)]*\)", "", p))}
    return sorted(words | set(phrases.PLACE_KINDS) | set(EXTRA_KNOWN), key=len, reverse=True)


def split_known(word: str) -> list[str]:
    """붙여 쓴 낱말을 아는 말과 그 사이 조각으로 나눠요 (2026-12-22, #359). 아는 말이 없으면 그대로예요.
    솔밭동디저트카페 → 솔밭동·디저트·카페, 바닷가펜션 → 바닷가·펜션. 실제 가이드 20개에서 못 이은 검색어 62개 가운데 약 44개가 지역과 업종을 붙여 쓴 것이었어요
    (읽을 사람 설명은 "솔밭동 근처 디저트 카페"처럼 띄어 써서 한 덩어리로는 겹치지 않았어요). 한 글자 조각은 버려요."""
    rx = re.compile("|".join(map(re.escape, known_words())))
    out, at = [], 0
    for m in rx.finditer(word):
        out += [word[at:m.start()], m.group()]
        at = m.end()
    return [p for p in out + [word[at:]] if len(p) >= 2] or [word]


def parts(word: str) -> list[str]:
    """겹침을 볼 검색어 낱말. 흔한 낱말(글 종류 말, '되는'·'좋은' 같은 꾸밈말)은 빼요.
    붙여 쓴 낱말은 통째와 함께 아는 말로 나눈 조각도 봐요 (split_known, 2026-12-22 #359). 이름·제품 이름은 아는 말이 아니라 나누지 않아요."""
    from packages.draft import draft
    words = [w for t in draft.title_words(word) for w in dict.fromkeys([t, *split_known(t)])]
    # ponytail: 끝 글자 '는·은'으로 꾸밈말을 거르는 단순한 막이예요. 이름이 '은'으로 끝나 빠지는 일이 잦으면 낱말 목록으로 바꿔요
    return [p for p in dict.fromkeys(words) if p not in draft.TITLE_FRAME and p[-1] not in "는은"]


def ties(result: dict, guide: str) -> list[dict]:
    """검색어마다 이어지는 읽을 사람과 찾는 때 (2026-12-06, #178). 검색어는 result의 search.words 그대로예요 (새로 만들지 않아요).

    - 읽을 사람: 검색어 낱말이 그 사람의 누구·상황·궁금한 것·가이드 인용에 가장 많이 나오는 사람이에요. 같으면 앞사람(고른 사람)이에요.
      겹치는 낱말이 없으면 뜻이 같은 짝(PAIRS)으로 찾고(by_pair), 그래도 없으면 None이에요 (억지로 잇지 않아요). reader_by는 그 사람이 가이드 문장으로 확인됐으면 guide, 아니면 guess예요.
    - 찾는 때: 카드(PromReader)의 찾는 때를 그대로 써요. 검색어 하나에 규칙을 다시 쓰면 지역·끼니 말이 없는 검색어만 저장으로 뒤집혀요.
      time_from은 근거예요: guide(AI가 가이드 문장으로 정함, 그 문장을 둬요), word(이 검색어에 지역·끼니 말이 있음), card(카드를 따름).
      지금 규칙에서는 카드와 다르게 정할 분명한 근거가 없어요: 가이드 문장이 가장 세고, 받아서 쓰는 것·미리 알아보는 업종은 낱말보다 앞서요.
    아직 결과(search)에는 넣지 않아요. 연결 형식에 칸이 없어서예요.
    """
    from ... import promreader
    pr = result.get("promreader") or {}
    axis = next((a for a in pr.get("axes") or [] if a.get("axis") == "time"), {})
    ind = pr.get("industry") or {"kind": "기타", "meet": "visit"}
    by_word = ind.get("meet") == "visit" and ind.get("kind") not in promreader.SAVE_KINDS and axis.get("side") == "now"
    readers = result.get("readers") or []
    seen = [common.squeeze(" ".join(r.get(k) or "" for k in READER_FIELDS)) for r in readers]
    out = []
    for w in (result.get("search") or {}).get("words") or []:
        ps = parts(w["word"])
        shared = [[p for p in ps if p in text] for text in seen]
        best = max(range(len(readers)), key=lambda i: (len(shared[i]), -i), default=None)
        by_pair = False
        if best is not None and not shared[best]:          # 같은 낱말이 없으면 뜻이 같은 짝으로 찾아요 (2026-12-22, #359: 베이커리 ↔ 빵)
            shared = [sorted({q for p in ps for q in pair_of(p) if q in text}) for text in seen]
            best = max(range(len(readers)), key=lambda i: (len(shared[i]), -i), default=None)
            by_pair = best is not None and bool(shared[best])
            if not by_pair:
                best = None
        r = readers[best] if best is not None else {}
        by = None if best is None else "guide" if r.get("source") == "guide" and common.in_guide(r.get("quote") or "", guide) else "guess"
        cue = by_word and bool(promreader.rules.REGION.search(w["word"]) or promreader.MEAL.search(w["word"]))
        time_from = "guide" if axis.get("quote") else "word" if cue else "card"
        out.append({"word": w["word"], "source": w["source"], "reader": best, "reader_by": by,
                    "shared": shared[best] if best is not None else [], "by_pair": by_pair,
                    "time": axis.get("side"), "time_from": time_from, "time_quote": axis.get("quote") if time_from == "guide" else None})
    return out
