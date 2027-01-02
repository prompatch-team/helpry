"""문구 목록 (우리 기준).

공식 목록이 아니에요. 네이버·공정위 원문을 근거로 우리가 정한 목록이에요.
화면 문장에는 우리 기준이라고 적지 않아요 (2026-12-13 카티 결정).
목록을 고치면 `python -m unittest tests.checker.test_engine`으로 테스트를 다시 돌려 주세요.
"""
import re
from urllib.parse import unquote_plus

# 대가성 표현.
# 가이드가 문구를 정하지 않았을 때(disclosure 조건의 phrase가 null)와 원칙 점검 p1에서,
# 이 표현이 든 문장을 대가성 표시로 봐요. "제공받았습니다"처럼 어미가 달라도 잡히게 앞부분만 적어요.
# 근거: 네이버 D.I.A.+ (2020-11-18) "업체로부터 물품/서비스/기타 금전적 지원을 받았다면 모든 글에 명확하게 표기"
# "체험단"은 여기에 넣지 않아요. 공정위 지침이 명확하지 않은 문구로 든 말이라 아래 UNCLEAR_TERMS에 있어요.
DISCLOSURE_TERMS = [
    "제공받",
    "지원받",
    "협찬",
    "원고료",
    "소정의",
    "파트너스 활동",      # 쿠팡 파트너스 문구 "이 포스팅은 쿠팡 파트너스 활동의 일환으로 … 수수료를 제공받습니다" (10단계)
    # 협찬 뜻이 분명한 광고 말만 넣어요 (2026-12-04 밤 카티 결정). "광고" 낱말 하나는 넣지 않아요: "광고 문의", "광고 같지 않게"가 걸려요.
    # ponytail: 글자 그대로 찾아서 "광고를 포함하고 있지 않아요"도 걸려요 ("협찬 아님"이 "협찬"에 걸리는 것과 같아요)
    "광고를 포함하고 있",
    "광고를 포함한",
    "광고가 포함된",
    "광고가 포함되어",
    "유료 광고",
    "유료광고",
    "광고예요",
    "광고입니다",
]

# 대가성 표현 바로 뒤에서 받지 않았다고 하는 말 (2027-01-01 카티 결정: "협찬 아니에요", "제공받지 않았어요"는 협찬 표시가 아니에요).
# 사이의 공백은 세 칸까지만 봐요 (긴 공백에서 느려지지 않게). 표현마다 따로 봐요: "원고료는 받지 않고 제품만 제공받았어요"는 "제공받"이 남아서 협찬 표시예요. "협찬이 아니었으면 몰랐을"은 받았다는 말이라 빼요
DENIED = re.compile(r"(?:\s{0,3}(?:글|광고|후기|리뷰|포스팅|원고료|수수료|비용|제품|문의))?(?:이나|이|가|은|는|도|을|를)?\s{0,3}(?:절대|전혀|따로|일절)?\s{0,3}"
                    r"(?:아님|아닙|아닌(?!가)|아니(?!면|었으면|었다면|어도)|없[이음는었습어]|안\s{0,3}받|[Xx](?![A-Za-z])|(?:받)?지(?:는|도|를)?\s{0,3}(?:않|못)"
                    r"|(?:받)?은\s{0,3}(?:게|것이|것은|것도|건|적이|적은|적도|적)\s{0,3}(?:전혀\s{0,3})?(?:아니(?!면|었으면|었다면)|아닙|아님|없))")


def denied(text: str, end: int) -> bool:
    """대가성 표현이 끝나는 자리(end) 바로 뒤에서 받지 않았다고 하는지."""
    return bool(DENIED.match(text, end))


# 그냥 받았거나 불러서 갔다는 말 (2027-01-01 카티 결정). 협찬일 수도 아닐 수도 있어서 협찬 표시로 세지 않고, 빠졌다고도 하지 않아요.
# 협찬을 밝히는 자리(제목, 첫 문단)에서만 봐요. ponytail: 이 두 꼴만 봐요 (우리 기준). "주차는 무료로 이용"은 받은 것을 밝힌 말이 아니라 뺐어요
MAYBE_GIVEN = re.compile(r"무료로\s*(?:받|제공|체험|먹어|써\s*보)|(?:업체|매장|가게|식당|카페|브랜드|본사|회사|사장님|대표님)(?:\s*측)?(?:에서|께서|이|가|의)?\s*(?:저를|저희를|직접)?\s*(?:초대|초청)")

# 명확하지 않은 협찬 표현. 이 말만 있는 문장은 협찬 표시로 보지 않아요 (2026-11-30 카티 결정).
# "체험단으로 제품을 제공받아"처럼 위의 대가성 표현이 함께 있으면 그 문장은 협찬 표시예요. 띄어쓰기가 달라도 찾아요.
# 근거: 공정위 추천·보증 심사지침 Ⅴ.6.나.(3) 명확하지 않은 문구의 예 '체험 후기', '체험단'
UNCLEAR_TERMS = [
    "체험단",
    "체험 후기",
    "서포터즈",          # 서포터즈는 2026-12-19 카티 결정 (같은 까닭: 무엇을 받았는지 말하지 않아요)
    "서포터스",
]
# 협찬을 알리는 말 (2026-12-02 저녁): 가이드 협찬 문구에 이 말이 하나라도 있으면 분명한 문구로 봐요. "체험단에 지원해"의 '지원'은 세지 않아요 ('지원받'만)
SPONSOR_WORDS = re.compile(r"제공\s*받|지원\s*받|협찬|원고료|소정|무상|후원|대가|광고|파트너스|수수료")


FLAT_DISCLOSURE_TERMS = [re.sub(r"\s+", "", term) for term in DISCLOSURE_TERMS]


def clear_disclosure(phrase) -> bool:
    """협찬이라고 분명히 읽히는 문구인지: 대가성 표현(DISCLOSURE_TERMS)이 들어 있을 때. 띄어쓰기는 보지 않아요."""
    flat = re.sub(r"\s+", "", phrase or "")
    return any(term in flat for term in FLAT_DISCLOSURE_TERMS)


def vague_disclosure(phrase) -> bool:
    """가이드 협찬 문구에 받은 것을 알리는 말이 하나도 없는지 ("체험단으로 참여했습니다"). 이런 문구는 쓰지 않고 고정 문구를 써요 (2026-12-19 카티 결정)."""
    return bool(phrase) and not clear_disclosure(phrase) and not SPONSOR_WORDS.search(phrase)

# 모호한 대가성 표현 (원칙 점검 p2). 띄어쓰기가 달라도 찾아요.
# 근거: 공정위 추천·보증 심사지침 (2024-12-01 시행)
#       "소정의 수수료를 지급받을 수 있음" 같은 조건부 표현은 부적절
VAGUE_TERMS = [
    "받을 수 있음",
    "지급받을 수 있",
    "받을 수도 있",
]

# ── 도움이 될 팁 (점검 결과의 tips. 판정이 아니에요) ──────────────────────
# 전부 우리 기준이에요. 공식 근거가 없어서 팁의 note에 "우리 기준"이라고 적어요.

# 키워드를 넣을 자리의 짧은 틀. 문장을 통째로 쓰지 않아요: 빈칸(○○)은 블로거가 채우고, 문장 끝도 블로거가 써요.
# {k} = 키워드, {ro} = 로/으로, {eul} = 을/를 (engine.josa가 받침을 보고 골라요)
TIP_FRAMES_REGION = ("○○ 찾다가 알게 된 {k}", "{k}{ro} 유명한 ○○", "○○하기 좋은 {k}")        # 지역 이름이 든 키워드 (부산맛집)
TIP_FRAMES_GENERAL = ("○○ 찾다가 알게 된 {k}", "{k}{eul} 고른 이유는 ○○", "○○할 때 쓰기 좋은 {k}")   # 그 밖의 키워드

# 키워드가 어울리는 문단을 고르는 낱말과 점수. 낱말 묶음마다 한 번만 더해요.
PLACE_CUES = (
    (2, ("다녀왔", "다녀온", "방문", "찾다가", "찾아", "들렀", "알게", "예약")),       # 방문 이유
    (2, ("추천", "재방문", "다음에", "또 가", "또 올", "총평", "마무리")),             # 마무리
    (1, ("위치", "주차", "매장", "가게", "메뉴", "분위기", "근처", "역에서")),         # 가게·지역 소개
)

# 키워드 앞머리가 이 이름이면 지역 키워드로 봐요.
# ponytail: 목록에 없는 동네 이름은 아래 모양 규칙(○○동 + 맛집)으로만 알아봐요. "대구탕맛집"처럼 잘못 알아볼 수도 있어요.
# 틀 종류와 문단 고르기 점수만 달라지고 판정에는 쓰지 않아요. 필요하면 목록을 늘려요.
REGIONS = (
    "서울", "부산", "대구", "인천", "광주", "대전", "울산", "세종", "경기", "강원", "충북", "충남", "전북", "전남", "경북", "경남",
    "제주도", "제주", "서귀포", "애월", "강남", "홍대", "성수", "잠실", "명동", "이태원", "연남", "망원", "합정", "건대", "신촌",
    "종로", "을지로", "여의도", "해운대", "서면", "전포", "광안리", "남포동", "동성로", "송도", "부평", "수원", "판교", "분당", "일산",
    "경주", "전주", "여수", "속초", "강릉", "춘천", "천안", "청주", "포항", "창원", "김해",
)
REGION_ENDS = ("동", "역", "구", "시", "군", "읍", "면", "리")
PLACE_KINDS = ("맛집", "카페", "술집", "식당", "숙소", "펜션", "호텔", "미용실", "네일", "헬스장", "필라테스", "병원", "치과",
               "피부과", "데이트", "여행", "가볼만한곳", "핫플")

# 금지어 뒤에 붙어도 "그 단어를 그대로 쓴 것"으로 보는 말 (조사, 서술어).
# 금지어 뒤에 이 목록에 없는 글자가 이어지면("효과적") note에 "다른 단어 안에 들어 있어요"라고 구분해요.
# 어느 쪽이든 위치는 잡고 빠짐으로 판정해요. 구분만 달라져요.
PARTICLES = (
    "은", "는", "이", "가", "을", "를", "의", "에", "도", "만", "와", "과", "로", "으로",
    "나", "랑", "요", "께", "야", "여",
    "입니다", "입니", "이다", "예요", "였", "인", "임", "일", "보다", "처럼", "까지", "부터", "라고", "라는",
)

# ── 사고 나서 돌려받는 캠페인 (2026-12-03 카티 결정 22) ──────────────────────────
# 가이드의 줄(또는 조건의 인용)에 이 낱말이 있으면 "사고 나서 돌려받는" 캠페인으로 봐요. AI에 묻지 않아요.
# 가이드를 읽는 코드(packages/extractor/extract.py)와 점검(packages/checker/engine.py)이 같이 써요. 판단하는 낱말은 여기 한 곳에만 둬요.
# ponytail: 낱말 넷이에요 (우리 기준. "환급"·"캐시백"은 2026-12-04에 더했어요). 이 낱말 없이 풀어 쓴 가이드는 놓쳐요.
#           놓치는 가이드가 보이면 낱말을 더해요.
PAYBACK_TERMS = ["페이백", "돌려받", "환급", "캐시백"]
PAYBACK_TERM = re.compile("|".join(PAYBACK_TERMS))
# 돌려받는 방식이 아니라고 하는 말 (낱말 바로 뒤): "페이백: 없음", "환급 해당 없음", "캐시백 X", "페이백은 제공되지 않습니다", "돌려받지 않아요".
# "후기를 안 올리면 환급되지 않아요"처럼 앞에 조건이 붙은 줄은 돌려받는 방식의 불이익 안내라서 빼지 않아요 (PAYBACK_IF).
# 주의 (검증 전): 실제 가이드에서 잰 숫자가 적어요. 지어낸 줄로만 시험했어요.
PAYBACK_NONE = re.compile(r"[가-힣]*(?:\s++[가-힣]{1,4}){0,2}?\s*+(?:[:：\-=]\s*+)?(?:없[음이어습는]|해당\s*+(?:사항\s*+)?없|미제공|미지급|불가|[xX✕✗×❌](?![A-Za-z가-힣])"
                          r"|(?:(?:따로|별도로)\s*+)?(?:제공|지급|진행|해당)(?:되지|하지|드리지)\s*+않|않)")
PAYBACK_IF = re.compile(r"(?:\s시|경우|[가-힣]면|때)(?:에는|에도|엔|에|는|도)?[\s,]")
# 돈이 아니라 빌린 제품을 돌려받거나(업체가 회수), 보증금·예약금을 돌려받는 줄은 사고 나서 돌려받는 방식이 아니에요
THING_BACK = re.compile(r"(?:제품|상품|물품|기기|샘플|대여품)(?:(?!금액|비용|대금|가격|값|돈|결제|구매|구입|포인트)[^.\n]){0,15}?돌려받")
DEPOSIT = re.compile(r"(?:보증금|예약금|예치금)(?!.*(?:구매|결제|구입))", re.S)      # 낱말 앞 DEPOSIT_NEAR자 안에서, 그 사이에 산다는 말이 없을 때
DEPOSIT_NEAR = 25
# 직접 샀다는 말 (결정 20·21). 돌려받는 캠페인에서는 사실일 수 있어서 막지 않고 "직접 볼 것"으로 알려요 (원칙 점검 p11).
# "구매 후기"·"구매 리뷰"는 뺐어요 (2026-12-04): 직접 샀다는 말이 아니라 글의 종류를 가리킬 때가 많아요.
# 돌려받는 캠페인이 아닐 때 이 말과 대가 부정 말("내돈내산" 등)을 "고칠 것"으로 삼는 규칙은 없어요.
# "직접 구매·내돈내산이라고 쓰면 안 된다"는 공식 문장이 아니라 우리 기준이에요 (2026-12-04 카티 결정).
BOUGHT = re.compile(r"직접\s*(?:구매|샀|사서)|제\s*돈으로|내\s*돈으로|제\s*돈\s*주고|돈\s*주고\s*산|사비로|자비로")

# 부정적인 내용(단점·아쉬운 점)을 쓰지 말라는 가이드 말 (2026-12-10). "숨기지 말고·솔직하게"처럼 쓰라는 말은 빼요.
# 가이드 읽기(packages/extractor)가 AI가 놓친 줄을 조건으로 남길 때 써요. 초안의 bans_cons(packages/draft)와 같은 무늬예요
# 2027-01-01에 두 꼴을 더했어요: "비방 금지"(다른 업체를 비방하지 말라는 줄은 빼요)와 "긍정적으로 작성 부탁드려요"
# ponytail: 낱말 무늬예요 (우리 기준). 돌려 말한 가이드("좋은 점 위주로")는 놓쳐요. 놓치는 것이 보이면 낱말을 늘려요
NO_CONS = re.compile(r"(?:부정적|단점|아쉬운\s*점|악평)(?:(?!숨기|감추|빼지|솔직)[^.\n]){0,25}?"
                     r"(?:삼가|피해|피하|자제|금지|말아|마세요|말\s*것|지양|불가|페널티|패널티|빼\s*주|빼고|제외|쓰지\s*않|넣지\s*않)"
                     r"|(?:^|(?<=[.!?\n]))(?:(?!타\s|타사|타업체|타브랜드|다른|경쟁|비교|상대)[^.\n]){0,40}?비방[^.\n]{0,15}?(?:삼가|자제|금지|말아|마세요|말\s*것|지양|불가|하지\s*않)"
                     r"|긍정적(?:으로\s*(?=작성|써|적어|소개|표현|부탁)|인\s*(?:후기|리뷰|내용|방향|표현|글))(?:(?!솔직|아니|아닌|않|말)[^.\n]){0,20}?(?:부탁|주세요|주시|바랍|바라|요망|필수)(?![^.\n]{0,12}(?:아니|않))")

# 부정을 막은 가이드의 글에서 찾는 아쉬운 말 (2027-01-01 카티 결정). 가게·제품을 나쁘게 평가한 말이 분명할 때만 고칠 것이에요.
# "비쌌어요", "시끄러웠어요"는 다른 가게나 사기 전 이야기일 수도 있어서 자리만 보여 주고 직접 보게 해요.
# 낱말은 더 늘리지 않아요. 목록 밖의 말은 전처럼 "부정적인 내용이 글에 없는지 확인해 주세요"예요
CONS_SURE = re.compile(r"불친절(?:했|하|해)|맛이?\s*없(?:었|어[요서]|네|더|습)|기분(?:이|은|만)?\s*(?:나빴|나빠|나쁜|상했)|불쾌(?:했|하|해)|최악(?:이|의|였)|실망(?:했|스러)")
CONS_MAYBE = re.compile(r"더러[웠워운]|지저분|비[쌌싸싼]|시끄[러럽]|아쉬[웠워운]|아쉽|불편|별로(?:였|예|다|네)")
# 아쉬운 말을 뒤집는 말: 바로 앞의 "안", "전혀", "하나도"와 바로 뒤의 "않", "없", "아니"
CONS_TURNED = re.compile(r"[가-힣]{0,6}\s{0,3}(?:(?:거나|고|지|는|도|은|다는|다고|한|할|점|함|느낌|생각|곳|적|것|건|게|줄)\s{0,3}){0,4}(?:이|은|는|도|을|를|가)?\s{0,3}(?:전혀\s{0,3}|하나도\s{0,3})?(?:않|없|아니|아닌|모르|몰|못\s{0,3}느)")
CONS_NOT = re.compile(r"(?:(?<![가-힣])안|전혀|하나도|절대)\s*$")
# 나쁜 것이 없었다는 말: "기분 나쁜 냄새가 없었어요", "시끄러운 소리가 안 났어요". 꾸미는 말과 "없" 사이에 이름이 하나 들어요 (2027-01-01).
# "없어질 때까지", "없지는 않았어요", "없었으면"은 있었다는 말이라서 빼요
CONS_NONE = re.compile(r"(?:(?<=[쁜싼의])|[운는])\s{1,3}[가-힣]{1,8}[이가은는도]\s{1,3}(?:(?:전혀|하나도|거의)\s{1,3})?(?:없(?!어[지져졌진질]|[애앤앴]|(?:지[는도]?|진)\s{0,3}않|었?으면)|안\s{0,3}(?:났|나[요는던]))")
# 남의 평가를 옮긴 말: "최악이라는 후기도 있던데", "실망했다는 리뷰를 보고". 있거나 많다거나 봤다는 말이 뒤에 있을 때만이에요. "최악이라는 후기를 올렸어요"는 내 평가예요
CONS_HEARD = re.compile(r"[가-힣]{0,2}(?:라는|다는|라던|다던)\s{1,3}(?:후기|리뷰|평|댓글|소문)(?:[도이가]\s{1,3}(?:있|많)|[을를]?\s{1,3}(?:보고|보니|봤|본|읽))")
# 다른 곳이나 전의 이야기일 수 있는 문장: 분명한 말이 있어도 고칠 것으로 하지 않아요
CONS_ELSEWHERE = re.compile(r"다른|딴\s|옆|예전|이전|전에|기존|쓰던|먹던|다니던|그동안|처음엔|처음에는|줄\s*알|까\s*봐|걱정|보다|지만|는데")


def cons_said(text: str) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    """글의 아쉬운 말 자리: (분명한 것, 애매한 것)."""
    sure, maybe = [], []
    for rx in (CONS_SURE, CONS_MAYBE):
        for m in rx.finditer(text):
            if CONS_TURNED.match(text, m.end()) or CONS_NONE.match(text, m.end()) or CONS_NOT.search(text[max(0, m.start() - 6):m.start()]):
                continue
            start = max(text.rfind(ch, 0, m.start()) for ch in ".!?\n") + 1
            end = min((i for ch in ".!?\n" if (i := text.find(ch, m.end())) >= 0), default=len(text))
            (sure if rx is CONS_SURE and not CONS_ELSEWHERE.search(text, start, end) and not CONS_HEARD.match(text, m.end()) else maybe).append(m.span())
    return sure, maybe


# 병이나 증상이 나았다는 말 (2027-01-01 카티 결정). "피부가 촉촉해요" 같은 느낌은 들지 않아요.
# ponytail: 증상 이름과 나았다는 말이 가까이 있을 때만 봐요 (우리 기준). 돌려 말한 것("이제 약을 안 먹어요")은 놓쳐요
HEALED = re.compile(r"(?:당뇨|고혈압|혈압|혈당|비염|아토피|여드름|탈모|관절염|두통|통증|염증|변비|불면증|감기|디스크|생리통|위염|무좀|가려움(?:증)?|흉터|[붓부]기)(?:이|가|도|은|는|까지)?\s*"
                    r"(?:(?:싹|다|많이|확|금방|바로|완전히|거의|정말|진짜|눈에\s*띄게|훨씬|조금)\s*){0,2}"
                    r"(?:나았(?!으면)|나아졌|없어졌(?!으면)|사라졌(?!으면)|빠졌(?!으면)|가라앉았|줄었|줄어들었|좋아졌|완치|치료됐|치료되었|개선됐|개선되었)"
                    r"|(?:머리|머리카락)(?:이|가|도)?\s*(?:훨씬\s*|확실히\s*|많이\s*)?덜\s*빠(?:져|졌|지)")


def payback(text) -> bool:
    """가이드의 한 줄이나 조건의 인용이 사고 나서 돌려받는 방식을 말하는지."""
    if not isinstance(text, str) or THING_BACK.search(text):
        return False
    for m in PAYBACK_TERM.finditer(text):         # 낱말마다 따로 봐요: 한 낱말이라도 돌려받는 방식을 말하면 그래요
        none = PAYBACK_NONE.match(text, m.end()) and not PAYBACK_IF.search(text[:m.start()])
        if not none and not DEPOSIT.search(text[max(0, m.start() - DEPOSIT_NEAR):m.start()]):
            return True
    return False


# 협찬 문구가 가이드에 정해져 있지 않을 때 쓰는 고정 문구 (2026-12-19 카티 결정: 원고료·페이백이면 그 말로). 초안, 글 설계의 미리보기, 점검의 예시가 같이 써요.
# 화면(apps/web-legacy/app.js의 DISCLOSURE_EXAMPLE)은 첫째 문구만 갖고 있고, 나머지는 점검 결과의 disclosure_example로 받아요
DISCLOSURE_EXAMPLE = "본 포스팅은 업체로부터 제품 또는 서비스를 제공받아 작성했습니다."
DISCLOSURE_FEE = "본 포스팅은 업체로부터 원고료를 지원받아 작성했습니다."
DISCLOSURE_PAYBACK = "본 포스팅은 업체로부터 제품을 제공받고 구매 금액의 일부를 돌려받아 작성했습니다."
FIXED_DISCLOSURES = (DISCLOSURE_EXAMPLE, DISCLOSURE_FEE, DISCLOSURE_PAYBACK)
# 원고료가 없다는 줄. "안 지키면 원고료가 지급되지 않아요"처럼 앞에 조건이 붙은 줄(PAYBACK_IF)은 원고료를 주는 캠페인의 불이익 안내예요 (페이백과 같은 생각)
NO_FEE = re.compile(r"없|않|안\s*(?:드|나|돼|되)|미지급|불가|제외|환수|회수|반환|반납|청구|취소|원고료\s*+(?:[:：]\s*+)?(?:0\s*원|[xX✕✗×])")
FEE_SAID = re.compile(r"원고료[를을]?\s*(?:지원\s*|제공\s*)?받")      # 협찬 문구 예시일 때가 많아서 세지 않아요
ALL_BACK = re.compile(r"전액|전부|100\s*%")      # 모두 돌려받으면 "일부"가 아니라서 기존 문구예요


def fixed_disclosure(guide) -> str:
    """가이드 글에 맞는 고정 협찬 문구. 원고료나 페이백 가운데 하나로 분명할 때만 그 문구고, 둘 다이거나 애매하면 기존 문구예요."""
    lines = guide.splitlines() if isinstance(guide, str) else []
    paid = [bool(not NO_FEE.search(ln) or PAYBACK_IF.search(ln[:ln.index("원고료")])) for ln in lines if "원고료" in ln and not FEE_SAID.search(ln)]
    fee = bool(paid) and all(paid)
    back = [ln for ln in lines if payback(ln)]
    if fee == bool(back) or any(ALL_BACK.search(ln) for ln in back):
        return DISCLOSURE_EXAMPLE
    return DISCLOSURE_FEE if fee else DISCLOSURE_PAYBACK


# 가이드 안에서 말이 다른 곳 (조건 뽑기가 붙이는 이름의 앞말). 내 글이 아니라 가이드를 볼 일이라 AI에게 묻지 않아요
CONFLICT = "가이드 안에서 말이 달라요"


def title_line(cond: dict) -> str:
    """제목의 글자 수를 말한 가이드 줄 (없으면 빈 글). 저장 형식에는 이 종류가 없어서 "눈으로 볼 것"으로 와요. 코드가 세니까 글 AI에 묻지 않아요 (2027-01-02 카티 결정)."""
    about = f"{cond.get('label') or ''} {(cond.get('params') or {}).get('question') or ''}"
    if cond.get("type") != "judgment" or not re.search(r"(?<![소부])제목", about) or not re.search(r"\d\s*(?:글자|자)(?!리)|글자\s?수|길이", about):
        return ""
    told = str((cond.get("guide_quote") or {}).get("text") or "")
    return next((ln for ln in told.splitlines() if re.search(r"(?<![소부])제목", ln) and re.search(r"\d\s*(?:글자|자)(?!리)", ln)), "")


def conflicts(cond: dict) -> bool:
    return cond.get("type") == "judgment" and str(cond.get("label") or "").startswith(CONFLICT)


# "해시태그로도 달면 좋겠어요"처럼 권하기만 한 태그 (2026-12-22 카티 결정): 안 넣어도 고칠 것이 아니라 조언이에요.
# 조건 형식은 그대로 두고 가이드 문장으로 읽어요 (태그 자리와 같아요). ponytail: 이 권하는 말들만 봐요 (우리 기준)
NICE = re.compile(r"좋아요|좋습니다|좋을\s*것|좋겠|권장|권해")


def nice_tags(cond: dict) -> bool:
    """태그를 말한 가이드 문장이 모두 권하는 말인 해시태그 조건인지. 꼭 넣으라는 문장이 하나라도 있으면 아니에요."""
    quotes = [cond.get("guide_quote") or {}, *(cond.get("extra_quotes") or [])]
    said = [s for q in quotes for s in re.split(r"[.!?\n]\s*", q.get("text") or "") if "태그" in s]
    return cond.get("type") == "hashtag" and bool(said) and all(NICE.search(s) and not re.search(r"필수|꼭|반드시", s) for s in said)


def norm_url(url: str) -> str:
    """같은 주소인지 견줄 꼴: 앞의 http(s)://와 끝의 /를 빼고, 한글 주소는 한글로 (편집기가 http://를 붙이고 xn--로 바꿔요. 2026-12-22)."""
    host, slash, path = re.sub(r"^https?://", "", url.strip().rstrip("/"), flags=re.I).partition("/")
    try:
        host = host.encode("ascii").decode("idna") if "xn--" in host.lower() else host
    except UnicodeError:
        pass
    return host.lower() + slash + _untracked(path)


# 어디서 눌렀는지만 적는 값 (2026-12-29). 이 값만 더 붙은 주소는 같은 페이지예요. 상품 번호처럼 여기 없는 값이 다르면 다른 주소예요
TRACKING = re.compile(r"(?:utm_\w+|fbclid|gclid|gbraid|wbraid|dclid|msclkid|igsh|igshid|mc_cid|mc_eid|_ga|_gl|yclid|ttclid|n_media|n_query|n_rank|n_ad_group|n_ad|n_keyword|n_keyword_id|n_campaign_type|n_ad_group_type|napm)=[^&#]*", re.I)


def tracked(url: str) -> frozenset:
    """주소에 붙은 추적용 값들. 가이드 링크의 값이 내 링크에 다 있어야 그 링크를 그대로 넣은 것이에요 (2026-12-29 카티 결정)."""
    pairs = (q.partition("=") for q in url.partition("?")[2].partition("#")[0].split("&") if TRACKING.fullmatch(q))
    return frozenset((k.lower(), unquote_plus(v)) for k, _, v in pairs)


def _untracked(path: str) -> str:
    head, mark, query = path.partition("?")
    if not mark:
        return path
    query, sharp, tail = query.partition("#")
    kept = "&".join(q for q in query.split("&") if q and not TRACKING.fullmatch(q))
    return (f"{head}?{kept}" if kept else head.rstrip("/")) + sharp + tail


# 링크 조건이 말한 링크의 이름 (2026-12-22): "구매 링크"와 "유튜브 링크"는 따로 넣을 두 개예요. 조건 뽑기와 점검이 같이 써요.
# ponytail: 이 이름들만 봐요 (우리 기준). 이름이 없거나("링크 삽입") 겹치면("제품 홈페이지" ↔ "제품 구매") 같은 링크일 수 있어서 하나로 봐요
LINK_NAMES = {"예약": r"예약", "인스타": r"인스타|instagram", "구매": r"구매|상품|제품|스토어|쇼핑|판매|주문|store|shop", "홈페이지": r"홈페이지|공홈|웹\s*사이트",
              "유튜브": r"유튜브|youtube", "카카오": r"카카오|카톡|kakao", "지도": r"지도|플레이스|오시는|map"}


def link_names(cond: dict) -> set[str]:
    """링크 조건의 이름표와 주소에서 읽은 이름. 없으면 가이드 문장에서 읽어요."""
    p, quote = cond.get("params") or {}, (cond.get("guide_quote") or {}).get("text") or ""
    read = lambda text: {name for name, words in LINK_NAMES.items() if re.search(words, text, re.I)}
    return read(f'{cond.get("label") or ""} {p.get("url") or ""}') or read(quote)


def other_link(a: dict, b: dict) -> bool:
    """이름이 서로 달라서 따로 넣어야 하는 두 링크인지."""
    one, two = link_names(a), link_names(b)
    return bool(one and two) and not one & two


# 한 칸의 글쓰기 미션 줄을 묶은 judgment (묶는 것은 packages/extractor/extract.py의 group_missions). 물음 글에서 줄을 다시 꺼내는 곳은 여기 하나예요:
# 초안의 "직접 확인할 것", 점검기, 글 AI가 같이 써요 (2026-12-17 카티 결정: 미션을 하나씩 세요)
ASK_HEAD = "가이드의 이 내용을 글에 적었는가: "
ASK_JOIN = " / "


def missions(cond: dict) -> list[str]:
    """묶은 judgment의 미션 줄들. 묶은 것이 아니면 빈 목록이에요."""
    asked = (cond.get("params") or {}).get("question")
    if cond.get("type") != "judgment" or not isinstance(asked, str) or not asked.startswith(ASK_HEAD):
        return []
    return [line for line in asked[len(ASK_HEAD):].split(ASK_JOIN) if line.strip()]


def mission_list(lines: list[str]) -> str:
    """화면에 늘어놓을 미션 줄들. 앞 번호와 끝 마침표는 빼고, 줄 안의 마침표는 쉼표로 적어요 (화면이 마침표에서 문장을 나눠요)."""
    return ASK_JOIN.join(re.sub(r"\.\s+", ", ", re.sub(r"^\d{1,2}[.)]\s*", "", line.strip()).rstrip(". ")) for line in lines)
