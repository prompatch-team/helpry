"""가이드에 적힌 가게 정보 줄 (2026-12-11): 영업시간, 방문 가능 시간, 주소·위치, 주차, 가격, 예약·웨이팅.

조건(항목)이 아니라 글에 쓸 사실이에요. 초안과 독자 엔진이 가이드 글에서 이 줄만 받아 빈칸 없이 쓰고, "가서 확인할 것"에 넣지 않아요.
캠페인 운영 줄(신청·발표 기간, 페널티, 체험권·쿠폰 규칙, 연장·취소, 콘텐츠 업로드)은 빼요. AI를 부르지 않고 코드로만 찾아요.
"""
from __future__ import annotations

import re

# 방문 가능 시간은 영업시간과 따로 둬요 (체험할 수 있는 때와 가게가 여는 때는 달라요). 차례대로 보고 처음 맞는 종류로 둬요
# ponytail: 줄의 낱말로만 봐요 (우리 기준). 돌려 말한 줄("밤 10시면 닫아요")은 놓쳐요. 놓치면 낱말을 늘려요
KINDS = (
    ("visit_hours", re.compile(r"(?:방문|체험)\s*(?:가능\s*|할\s*수\s*있는\s*)?시간")),
    ("hours", re.compile(r"영업\s*시간|운영\s*시간|여는\s*시간|오픈\s*시간|브레이크\s*타임|라스트\s*오더|정기\s*휴무|휴무일"
                         # "영업시간"이라는 말 없이 적은 줄 ("밤 8시부터 새벽 1시까지 문을 열어요". 2026-12-22)
                         r"|\d\s*+(?:시\s*+)?(?:부터|~|-)\s*+(?:(?:오전|오후|낮|저녁|밤|새벽)\s*+)?\d{1,2}[^\n]{0,8}(?:열어|열고|엽니다|영업|운영)|[월화수목금토일]요일[은는엔]?\s*+(?:쉬|쉽|휴무)|연중\s*+무휴")),
    ("address", re.compile(r"(?:주소|위치)\s*[:：]|[가-힣](?:구|군|시)\s++[가-힣0-9]+(?:로|길)\s*+\d|\d\s*+번\s*+출구")),
    ("parking", re.compile(r"주차")),
    ("class", re.compile(r"(?:수업|강습|클래스)\s*시간|소요\s*시간|정원\s*[:：은]?\s*\d|준비물")),      # 배우는 곳 (2026-12-29)
    ("reservation", re.compile(r"예약|웨이팅|대기")),
    ("price", re.compile(r"(?<!\d)\d[\d,.]*+\s*+(?:(?:만|천)\s*+)?원")),
)
LABELS = {"address": "주소·위치", "hours": "영업시간", "visit_hours": "방문 가능 시간", "class": "수업", "parking": "주차", "price": "가격", "reservation": "예약·웨이팅"}
# 체험단 플랫폼의 운영 안내 줄: 예약 캘린더, 페이백, 선정·페널티 같은 규칙이에요. 가게 정보도, 고를 이유도, 업종을 고를 낱말도 아니에요 (2026-12-19).
# 가게 정보(guide_facts), 고를 이유(reader의 usp), 업종(promreader.industry)이 같이 써요. 우리 기준 낱말이에요
# ("체험단·캠페인·선정"은 "○○훠궈 체험단 모집" 같은 제목 줄에도 있어서 넣지 않아요)
# "가게 사정에 따라 …할 수 있어요"는 미리 양해를 구하는 말이라 가게 정보가 아니에요 ("주말 점심은 웨이팅 30분"은 그대로 가게 정보예요)
OPERATION = re.compile(r"페이백|캘린더|알림톡|이벤트\s*(?:안내|의)|응모|사이트\s*공지|체험이\s*거부|노쇼|페널티|패널티"
                       r"|(?:업체|업장|매장|가게|현장)\s*(?:의\s*)?사정(?:에|상|으로)")
# 캠페인 운영 줄: 가게 정보가 아니라 체험단 규칙이에요
# 글에 무엇을 쓰라는 안내 줄("위치와 영업시간을 소개해 주세요")과 주소창 줄도 사실이 아니에요
ADMIN = re.compile(OPERATION.pattern + r"|캠페인|체험단|선정|신청|발표|연장|취소|쿠폰|체험권|이용권|원고료|콘텐츠|포스팅|업로드|1\s*:\s*1|문의|본인\s*부담|수정\s*요청|인플루언서|기간|지급|수익|포인트\s*[:：]?\s*\d|\d\s*포인트"
                   r"|소개|기입|작성|언급|https?://")
HEAD_MAX = 12                        # 숫자 없이 이보다 짧고 "및"·"안내"가 들거나 "시간"·":"으로 끝나는 줄은 머리 줄이에요 ("주차 및 예약", "체험할 수 있는 시간")
HEAD = re.compile(r".*(?:및|안내).*|.*시간|.*[:：]")
BULLET = re.compile(r"^[\s\-*※★☆•·>]+")
LINE_MAX = 150                       # 이보다 긴 줄은 문단이라 사실 줄로 보지 않아요 (우리 기준)


# 글을 어떻게 쓰라는 줄 (2026-12-24 카티 결정): 글자 수, 사진·영상 수, 키워드 횟수, 해시태그, 링크, 마감과 제출. 가게 사실이 아니라서 초안 본문에 쓰지 않아요.
# ponytail: 우리 기준 낱말로만 가려요. 가게나 제품을 설명하는 숫자("사진 15장을 인화해 줘요")는 SERVICE로 남겨요
_TEXT = r"(?:(?<![가-힣])글|본문|원고|포스팅|리뷰|후기)"
_LEAST = r"\s*(?:이상|이하|이내|내외|안팎|넘게|필수)"
WRITING = re.compile("|".join((
    rf"(?:글자\s*수|분량|공백|{_TEXT})[^\n]{{0,15}}?\d\s*자(?!리)", rf"(?:\d,\d{{3}}|\d{{3}})\s*자(?:{_LEAST}|\s*정도)",
    rf"(?:사진|이미지|컷)[^\n]{{0,12}}?\d\s*(?:장|컷|매|개){_LEAST}", rf"\d\s*장{_LEAST}[^\n]{{0,8}}?사진", r"(?:사진|이미지|영상|움짤|GIF)[^\n]{0,15}?(?:첨부|삽입|(?:넣어|올려)(?:\s?주세요|야))",
    rf"(?:영상|움짤|GIF|릴스|쇼츠|숏폼)[^\n]{{0,12}}?\d\s*(?:개|초|편|컷|분){_LEAST}", rf"\d\s*초{_LEAST}[^\n]{{0,8}}?영상",
    r"키워드(?:\s*[:：]|[는은]\s)", r"키워드[^\n]{0,20}?(?:\d\s*(?:회|번|개)|본문|제목|포함|반복|넣)", r"(?:본문|제목)[^\n]{0,15}?\d\s*(?:회|번)",
    r"해시\s*태그|(?:필수|지정)\s*태그|(?:^|\s)#[가-힣A-Za-z_]",
    r"(?:링크|URL)[^\n]{0,15}?(?:삽입|첨부|필수|포함|넣어|걸어|기재)", rf"(?:{_TEXT}|하단)[^\n]{{0,10}}?(?:링크|URL)",
    rf"(?:{_TEXT}|작성|등록|제출|업로드|게시)\s*(?:마감|기한)", r"(?<!예약 )(?<!접수 )(?<!모집 )마감(?:일|\s*기한)?\s*(?:은|:|：)?\s*\d{1,2}\s*(?:월|/)", rf"(?:제출|업로드)\s*방법|(?:{_TEXT}|링크|URL)\S{{0,2}}\s*(?:제출|업로드|등록)",
    rf"(?:{_TEXT}|제목|첫머리|첫\s*문단|맨\s*위|맨\s*아래|하단|상단)[^\n]{{0,60}}?(?:넣어|적어|써|포함해|표시해|달아)\s?(?:주세요|주십시오|야)")))
SERVICE = re.compile(r"인화|출력|인쇄|현상|보정|각인|새겨|새길|들어가|담[을아은긴]|보관|꽂|저장|녹화|드려|드리|드립|줘요|줍니다|받을|받아|받는|할인|무료|수 있")
WRITING_HEAD = re.compile(r"(?:(?:글|리뷰|포스팅|원고|콘텐츠)?\s*작성|글|포스팅|원고|리뷰|후기|콘텐츠|제출|필수|촬영|사진|키워드|해시\s*태그)\s*(?:조건|방법|기준|안내|가이드|규칙|미션|사항|주의\s*사항)")      # 괄호 없이 적은 "작성 조건"도 소개 칸을 끝내요


def about_writing(line: str) -> bool:
    """가게·제품 이야기가 아니라 글을 어떻게 쓰라는 말인지."""
    return bool(WRITING.search(line)) and not SERVICE.search(line)


def guide_facts(guide: str | None) -> list[dict]:
    """가이드 글 → [{"kind": 종류, "text": 그 가이드 줄}]. 가이드 차례 그대로, 같은 줄은 한 번만."""
    out, seen = [], set()
    for raw in (guide or "").splitlines():
        line = BULLET.sub("", raw).strip()
        head = len(line) <= HEAD_MAX and not re.search(r"\d", line) and HEAD.fullmatch(line)
        if not line or len(line) > LINE_MAX or line in seen or head or ADMIN.search(line) or about_writing(line):
            continue
        kind = next((k for k, rx in KINDS if rx.search(line)), None)
        if kind:
            seen.add(line)
            out.append({"kind": kind, "text": line})
    return out


# 가게·제품을 소개하는 칸의 줄 (2026-12-22 카티 결정): 블로거의 답이 적을 때만 초안에 더 보내요. 없는 경험을 예시로 채우는 대신 사실을 먼저 쓰게요
# ponytail: 칸 제목의 낱말로만 찾아요 (우리 기준). 제목 없이 소개만 이어 쓴 가이드는 못 찾아요
INTRO_HEAD = re.compile(r"(?:매장|가게|업체|업소|카페|식당|숙소|공방|공간|제품|상품|메뉴|브랜드|시설|프로그램|수업|클래스)\s*(?:소개|정보|특징|특장점|설명|안내|내용)"
                        # "이용 안내", "집 이야기", "체험 순서" (2026-12-30: 이 칸의 사실을 못 읽어서 없는 모습으로 글자 수를 채웠어요)
                        r"|(?:이용|시설|체험|숙박|객실|프로그램|수업|제품|상품)\s*(?:안내|구성|순서|정보)|[가-힣]{1,6}\s*이야기")
NOT_FACT = re.compile(r"주세요|주십시오|부탁|바랍니다|필수|금지|불가|마세요|키워드|태그|제공\s*(?:내역|사항)|강조|어필|언급|안내\s*사항|[?？]|[○◯]|_{2}")
# 광고 말은 사실이 아니라 평가예요. 보내면 "맛이 일품이에요"가 블로거의 말처럼 [예시] 없이 들어갈 수 있어요
PROMO = re.compile(r"맛집|최고|최상|최적|최강|일품|매력|만족|친절|가성비|비교|경쟁력|핫한|유명|모시|만나\s*보|즐기|재미|착한|괜찮|완벽|특별|[!！]")
INTRO_MAX = 12                       # 한 가이드에서 보내는 줄 수 (우리 기준)


def intro_lines(guide: str | None) -> list[str]:
    """소개 칸("[매장 소개]")의 사실 줄. 다음 칸 제목 앞까지이고, 부탁·운영 안내, 광고 말, guide_facts가 이미 찾은 줄은 빼요."""
    known, out, on = {f["text"] for f in guide_facts(guide)}, [], False
    for raw in (guide or "").splitlines():
        line = BULLET.sub("", raw).strip()
        bare = line.strip("[]【】<>■●◆▶#: ")
        if line and len(bare) <= HEAD_MAX and not re.search(r"\d|[.!]$|(?:요|다)$", bare) and (INTRO_HEAD.search(bare) or WRITING_HEAD.fullmatch(bare) or line[0] in "[【<■●◆▶#"):
            on = bool(INTRO_HEAD.fullmatch(bare))
        elif on and 5 <= len(line) <= LINE_MAX and line not in known and line not in out and not ADMIN.search(line) and not about_writing(line) and not NOT_FACT.search(line) and not PROMO.search(line):
            out.append(line)
    return out[:INTRO_MAX]


def lines(facts: list[dict]) -> str:
    """AI에 줄 글: 종류 이름과 가이드 줄을 한 줄씩."""
    return "\n".join(f"- {LABELS[f['kind']]}: {f['text']}" for f in facts)
