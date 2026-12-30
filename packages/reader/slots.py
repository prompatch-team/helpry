"""업종과 만나는 방법마다의 칸 (2026-12-30 카티 결정): 글을 이루는 장면과 그 칸에서 찍을 사진 둘. 전에는 겪은 차례 목록과 기준 목록이 따로 있었어요.

- 업종은 조건 목록의 값(packages/extractor/industry.py)만 써요. 여기서 낱말로 맞히지 않아요.
- 표의 차례가 글의 차례가 아니에요: 가이드가 정한 차례 → 때가 정해진 칸(when) → 블로거가 적은 일의 차례 → 표의 차례예요 (pick).
- 답이나 가이드 사실이 있는 칸을 길게 써요. 둘 다 없는 칸은 그래도 글자 수가 모자랄 때만 읽을 사람이 궁금해할 것부터 하나씩 더해요.
- 가이드 사실은 칸마다 자리를 정해 줘요 (places): 없앤 칸(계산, 기다림, 위치와 주차, 써 본 느낌)에 들어가던 것도요.
"""
from __future__ import annotations

import math
import re
from typing import NamedTuple

from packages.extractor import facts as guide_facts


class Slot(NamedTuple):
    name: str
    shots: tuple[str, ...]     # 찍을 사진 이름 둘
    basis: bool                # 항목별로 쓰는 글에서도 써요
    asked: bool                # 가이드가 그 말을 했을 때만 둬요


# 칸은 |로 나누고 "이름:사진,사진"이에요. *: 항목별로 쓰는 글에서도, ?: 가이드가 그 말을 했을 때만
TABLE = {
    ("음식점", "visit"): "들어가는 길:간판과 입구,골목|자리*:앉은 자리,창가 자리|주문:메뉴판,주문한 음식 전체|대표 메뉴*:대표 메뉴 가까이,한 입 뜬 모습|곁들임*:반찬,국물|양과 가격*:한 상 전체,메뉴판 가격",
    ("음식점", "ship"): "받은 모습:포장,음식 구성|차리기:그릇에 옮긴 모습,데우는 모습|대표 메뉴*:대표 메뉴 가까이,한 입 뜬 모습|양과 곁들임*:반찬,한 상 전체|남은 것 보관*:통에 담은 모습,냉장고 안",
    ("카페·디저트", "visit"): "들어가는 길:간판과 입구,골목|자리*:앉은 자리,창가 자리|주문:진열대,메뉴판|대표 음료와 디저트*:음료,디저트 가까이|머문 시간*:테이블 위,창밖|포장?:포장한 모습,들고 나온 봉투",
    ("카페·디저트", "ship"): "받은 모습:포장,디저트 구성|보관과 해동*:냉동실 안,꺼내 둔 모습|차리기:접시에 담은 모습,자른 단면|맛*:한 입 뜬 모습,속 재료|양*:손바닥 위 크기,접시 위 개수",
    ("식품", "visit"): "들어가는 길:간판과 입구,골목|고르기*:진열대,고른 제품|맛보기*:맛보기 접시,담은 잔|가격과 종류*:가격표,나란히 놓인 제품|사 온 것*:사 온 제품,뒷면 표시",
    ("식품", "ship"): "받은 모습:포장,제품 구성|먹는 법*:조리하는 모습,그릇에 담은 모습|맛*:한 입 뜬 모습,접시 가까이|양*:한 번 먹는 양,봉지 무게 표시|보관과 휴대*:냉장고 안,가방에 넣은 모습",
    ("뷰티·관리", "visit"): "들어가는 길:간판과 입구,대기 자리|상담*:상담 자리,고른 디자인표|관리 받은 곳*:관리 자리,조명|관리 순서*:쓰는 도구,쓰는 제품|받고 난 뒤:안내받은 관리법,나온 자리|예약과 가격*:안내판,가격표",
    ("뷰티·관리", "ship"): "받은 모습:포장,제품 구성|제형과 향*:손등 위 제형,용기 입구|쓰는 순서와 양*:덜어 쓴 양,순서대로 놓은 제품|쓴 느낌*:손등에 펴 바른 모습,화장대 위|용기와 보관*:용기,뚜껑",
    ("병원", "visit"): "찾아가는 길:건물 입구,층별 안내|예약과 접수*:접수대,예약 안내문|대기*:대기실,대기실 의자|상담과 안내*:상담실,받은 안내문|시설*:복도,진료실 문 앞|비용 안내*:비용 안내문,주차 안내",
    ("숙박·여행", "visit"): "가는 길:가는 길,입구|체크인*:안내대,열쇠|객실*:객실 전체,침대|욕실*:욕실,비품|부대시설*:마당,같이 쓰는 공간|아침?:아침상,식당|체크아웃:떠나며 본 바깥,짐을 싼 모습",
    ("교육·도서", "visit"): "찾아가는 길:간판과 입구,교실|시작한 까닭:준비물,작업대|수업 방식*:작업하는 손,선생님이 보여 준 견본|만들거나 배운 것*:완성한 것,만드는 중|난이도와 시간*:수업 자료,시간표|예약과 준비물*:예약 안내,앞치마와 도구",
    ("교육·도서", "ship"): "받은 모습:표지,책과 자료 구성|내용 구성*:목차,펼친 쪽|공부하는 법*:책상 위 책과 공책,필기한 쪽|난이도*:첫 단원,문제 쪽|함께 주는 자료*:부록,자료 화면",
    ("교육·도서", "online"): "시작한 까닭:준비물,책상|신청과 첫 화면:강의 목록,첫 화면|수업 방식*:수업 화면,받아 적은 공책|과제와 피드백*:과제,받은 피드백|난이도와 시간*:첫 주 자료,시간표",
    ("생활·리빙", "visit"): "들어가는 길:간판과 입구,층별 안내|둘러보기*:진열된 제품,코너|써 보기*:만져 보는 손,앉거나 펴 본 모습|크기와 가격*:가격표,크기 표시|고른 것*:고른 제품,고른 색",
    ("생활·리빙", "ship"): "받은 모습:상자,제품 구성|조립과 놓기*:조립하는 모습,놓은 모습|쓰는 장면*:쓰는 모습,제품 가까이|크기와 무게*:손에 든 모습,옆 물건과 견준 크기|손질과 보관*:닦거나 빠는 모습,접어 둔 모습",
    ("가전·디지털", "visit"): "들어가는 길:간판과 입구,층별 안내|둘러보기*:진열된 제품,비교표|눌러 보기*:버튼과 화면,작동하는 모습|설명과 가격*:가격표,안내문|고른 것*:고른 제품,고른 색",
    ("가전·디지털", "ship"): "받은 모습:상자,제품 구성|설치와 첫 설정*:연결하는 모습,놓은 모습|쓰는 장면*:작동하는 모습,버튼과 화면|크기와 소리*:옆 물건과 견준 크기,놓은 곳 둘레|손질과 보관*:닦는 모습,부품",
    ("패션·잡화", "visit"): "들어가는 길:간판과 입구,매장 안|둘러보기*:진열대,걸린 옷|입거나 들어 보기*:거울 앞 목 아래 모습,소매나 끈|크기와 소재*:안쪽 라벨,천 가까이|고른 것*:고른 제품,가격표",
    ("패션·잡화", "ship"): "받은 모습:포장,제품 구성|소재와 마감*:천 가까이,바느질과 지퍼|입거나 든 모습*:목 아래로 착용한 모습,손에 든 모습|크기와 수납*:안쪽,물건을 넣은 모습|손질과 보관*:안쪽 라벨,접어 둔 모습",
    ("육아·키즈", "visit"): "들어가는 길:간판과 입구,신발장|이용 안내*:안내판,요금표|놀이 공간*:놀이 시설,바닥 매트|보호자 자리*:앉은 자리,간식|안전과 청결*:손 씻는 곳,모서리 마감|나온 뒤:나오는 길,아이 신발",
    ("육아·키즈", "ship"): "받은 모습:상자,제품 구성|소재와 마감*:제품 가까이,모서리|쓰는 장면*:쓰는 아이 손,놓은 모습|크기와 안전*:손에 든 모습,안전 표시|세척과 보관*:닦는 모습,담아 둔 모습",
    ("반려동물", "visit"): "들어가는 길:간판과 입구,안전문|이용 안내*:안내판,요금표|노는 공간*:마당,놀이 시설|우리 아이 반응*:노는 모습,쉬는 모습|보호자 자리*:앉은 자리,음료",
    ("반려동물", "ship"): "받은 모습:포장,제품 구성|성분과 크기*:뒷면 표시,손바닥 위 크기|주거나 쓰는 장면*:그릇에 담은 모습,쓰는 모습|우리 아이 반응*:다가온 모습,쉬는 모습|보관과 손질*:담아 둔 통,닦는 모습",
    ("기타", "visit"): "찾아가는 길:간판과 입구,안내판|둘러보기*:안쪽 모습,눈에 띈 것|해 본 것*:하는 손,쓴 도구|받은 것*:받거나 고른 것,가까이 찍은 모습|좋았던 점*:눈에 남은 자리,나오는 길",
    ("기타", "ship"): "받은 모습:포장,제품 구성|첫인상*:제품 전체,제품 가까이|쓰는 장면*:쓰는 모습,놓은 모습|크기와 보관*:손에 든 모습,보관한 모습|좋았던 점*:자주 쓰는 부분,쓰고 난 모습",
}
SLOTS = {pair: tuple(Slot(name.rstrip("*?"), tuple(shots.split(",")), "*" in name, "?" in name) for name, shots in (cell.split(":") for cell in row.split("|")))
         for pair, row in TABLE.items()}
GOT = "받은 모습"
OPTIONAL = {"포장": r"포장|테이크\s*아웃|싸\s*(?:가|갈)", "아침": r"조식|아침\s*식사|브렉퍼스트"}      # asked인 칸을 가이드가 말했는지
NOT_OFFERED = re.compile(r"안\s*[돼되됩]|않|불가|어렵|어려|없어|없습|없음|없는|못\s*해|못\s*합|금지|미포함|미제공")

# (칸 이름, 그 칸 이야기에 흔한 말). 적은 답과 가이드 사실이 어느 칸 이야기인지만 봐요. 업종을 정하는 데는 쓰지 않아요
# ponytail: 우리 기준 낱말로만 가려요. 못 가린 답은 칸의 차례를 바꾸지 않고, 못 가린 사실은 첫 기준 칸에 둬요
SAYS = tuple((re.compile(name), re.compile(said)) for name, said in (
    (r"길$", r"간판|입구|골목|주차|출구|역에서|역까지|\d층|엘리베이터|계단|찾아[가갔]|찾기|버스|지하철|주소|위치|도착|건물|외관"),
    (r"^주문$|접수|체크인|^대기$|이용 안내", r"주문|키오스크|계산|결제|선불|기다[렸리림려]|웨이팅|대기|줄을|줄이|번호표|진동벨|접수|체크인|입실"),
    (r"^주문$|고르기|둘러보기|고른 것", r"메뉴판|진열|골랐|고르|고른|종류"),
    (r"자리$|^대기$", r"자리|앉|창가|좌석|의자|테이블|콘센트|소파"),
    (r"머문", r"시간 ?(?:동안|쯤|넘게)|오래|책을|노트북|창밖|쉬었"),
    (r"대표|맛|먹는 법|차리기", r"먹|마[시셨]|맛[이은도을있]|한 ?입|고소|달[았콤]|씹|음료|커피|라떼|케이크|빵"),
    (r"먹는 법|차리기", r"끓[이였여]|데[우웠워]|구[웠워]|냄비|전자레인지|프라이팬|접시에"),
    (r"곁들임", r"반찬|김치|곁들|소스|국물"),
    (r"양$|^양|가격|비용|이용 안내", r"\d ?(?:만|천)? ?원|가격|값[이은도]|요금|비용|인분|(?<![가-힣])양[이은도을]|배불|배가 불|리필"),
    (r"받은 모습", r"상자|포장|택배|박스|구성|배송|뜯"),
    (r"^포장$", r"포장|싸 ?[가갔왔]"),
    (r"보관|휴대|해동|남은 것", r"냉장|냉동|보관|해동|남은|남[겨긴겼]|가방에|들고 다|유통|넣어 ?[두둬뒀]|서랍"),
    (r"손질|세척|보관", r"닦|씻|세탁|빨[았아]|빨래[하했]|걸레|청소"),
    (r"용기", r"뚜껑|용기|펌프|튜브"),
    (r"크기|무게|수납", r"크기|무게|\d ?(?:cm|mm|kg|g(?![A-Za-z])|ml|L|리터)|가[벼볍]|무[거겁]|폭|높이|두께|작[아은았]|커서|넓|좁|주머니"),
    (r"소리|눌러", r"소리|소음|시끄|조용|버튼|화면"),
    (r"조립|설치", r"조립|설치|연결|충전|설정|꽂|나사|건전지"),
    (r"쓰는 장면|쓴 느낌|써 보기|눌러 보기|해 본|입거나", r"써 ?[보봤]|썼|쓰[는니면]|사용|켜|켰|틀[어었]|눌러|눌렀|바르|발[라랐]|입[어었]|들어 ?[보봤]|느낌|편[했하]"),
    (r"제형|향", r"제형|질감|향[이은도]|촉촉|끈적|흡수|발[라랐림]"),
    (r"소재|마감", r"소재|재질|가죽|바느질|지퍼|촉감|모서리|안감"),
    (r"성분", r"성분|원료|알갱이|크기"),
    (r"상담|안내|설명", r"상담|설명|안내|물어"),
    (r"받은 곳|시설|청결|안전", r"깨끗|청결|조명|복도|소독|매트|안전"),
    (r"순서|수업 방식|공부하는 법", r"순서|단계|먼저|가르쳐|보여 ?[주줬]|따라 ?[하했]|풀[었어]|필기"),
    (r"난 뒤|나온 뒤|체크아웃", r"나와서|나오는|끝나고|집에|퇴실|돌아오"),
    (r"객실", r"객실|침대|방[이은에]|이불|베개|창문"),
    (r"욕실", r"욕실|샤워|수건|세면|욕조"),
    (r"부대시설", r"수영장|마당|바비큐|바베큐|모닥불|라운지|주방"),
    (r"아침", r"조식|아침"),
    (r"시작한 까닭", r"배우고|배워|시작|하고 싶|계기"),
    (r"만들거나|받은 것|사 온 것|고른 것", r"만들|만든|완성|가져[왔온]|샀|사 ?[왔온]|받[았은]|골랐"),
    (r"난이도", r"어려|쉬[웠운워]|난이도|수준|시간"),
    (r"내용 구성|함께 주는 자료", r"목차|단원|쪽|부록|자료|구성|음원"),
    (r"과제", r"과제|피드백|숙제"),
    (r"신청", r"신청|로그인|첫 화면"),
    (r"예약", r"예약|준비물|당일"),
    (r"이용 안내", r"입장|양말|이용 시간|접종"),
    (r"반응", r"꼬리|킁킁|잘 먹|뛰[어었]|짖|핥|다가"),
    (r"주거나", r"그릇|줬|주[었니면]"),
    (r"공간", r"마당|잔디|미끄럼|놀[이았다]|뛰[어었]"),
    (r"좋았던 점|첫인상", r"좋았|마음에|처음 [봤본]|예[뻤쁘]"),
))
# 가게 정보 종류마다 먼저 볼 칸 (facts.KINDS). 주차와 위치는 가는 길, 기다림과 예약은 주문·접수예요 (2026-12-30 카티 결정)
FIRST = {"address": r"길$", "parking": r"길$", "reservation": r"예약|^주문$|접수|체크인|이용 안내|길$", "price": r"가격|비용|이용 안내|^주문$|예약",
         "hours": r"영업시간|이용 안내|예약|비용|체크인|길$", "visit_hours": r"영업시간|이용 안내|예약|비용|체크인|길$", "class": r"난이도|수업|예약"}
NOT_IN_ORDER = re.compile(r"아쉬|고민한|불편했던")          # draft.ASIDE와 같은 말
CAME = re.compile(r"(?<!다녀)왔어요[.]?$")                     # "상자가 젖어서 왔어요"는 짧아도 고른 답("어제 다녀왔어요")이 아니에요
# 때가 정해진 칸 (2026-12-30 카티 결정): 답을 언제 적었든 앞은 앞, 뒤는 뒤예요. 나머지(2)만 적은 차례를 따라요
WHEN = ((0, re.compile(r"길$|^받은 모습$")), (1, re.compile(r"^체크인$")), (3, re.compile(r"^(?:체크아웃|나온 뒤|받고 난 뒤|포장)$|보관")))
SLOT_CHARS = 250              # 쓸 것이 있는 칸 하나를 길게 쓸 때의 어림 글자 수 (우리 기준)
SLOT_PHOTOS = 4               # 칸 하나에 둘 사진 수의 끝: 칸마다 사진 이름이 둘이고 같은 물건은 두 장까지예요 (draft.name_photos)
FEWEST = 3


def of(kind: str, meet: str) -> tuple[Slot, ...]:
    return SLOTS.get((kind, meet)) or SLOTS["기타", "ship" if meet == "ship" else "visit"]


def pieces(name: str) -> list[str]:
    """칸 이름. 사진이 모자라 합친 칸("곁들임·양과 가격")은 조각마다예요."""
    return [x.strip() for x in str(name or "").split("·") if x.strip()]


def when(name: str) -> int:
    """칸이 놓일 때: 0 맨 앞, 1 체크인, 2 적은 차례, 3 맨 뒤. 합친 칸은 조각 가운데 가장 늦은 때예요."""
    return max((next((n for n, rx in WHEN if rx.search(x)), 2) for x in pieces(name)), default=2)


def heard(name: str, text: str) -> int | None:
    """글에서 이 칸 이야기가 처음 나온 자리. 없으면 None."""
    at = [m.start() for slot, said in SAYS if any(slot.search(x) for x in pieces(name)) for m in [said.search(text)] if m]
    return min(at, default=None)


def _place(kind: str, text: str, names: list[str]) -> str | None:
    """가이드 사실 한 줄이 들어갈 칸. 어느 칸 이야기인지 모르면 None."""
    first = next((n for want in FIRST.get(kind, "").split("|") if want for n in names if any(re.search(want, x) for x in pieces(n))), None)
    return first or min(((at, i, n) for i, n in enumerate(names) if (at := heard(n, text)) is not None), default=(0, 0, None))[2]


def places(found: list[dict], intro: list[str], names: list[str]) -> list[tuple[str, str]]:
    """가이드 사실 줄마다 들어갈 칸: [(칸, 줄)]. 어느 줄도 빠지지 않아요. found: facts.guide_facts, intro: facts.intro_lines, names: 이 글의 칸."""
    if not names:
        return []
    home = next((n for n in names if "영업시간" not in pieces(n)), names[0])      # 어느 칸 이야기인지 모르는 줄. 가격·영업시간 칸에는 두지 않아요
    return [(_place(kind, text, names) or home, text) for kind, text in _lines(found, intro)]


def _lines(found: list[dict], intro: list[str]) -> list[tuple[str, str]]:
    return [(f["kind"], f["text"]) for f in found] + [("", x) for x in intro]


def told(rows: list[dict], names: list[str]) -> list[str]:
    """적은 답(own.rows_of)에 나온 칸을 겪은 차례대로. 때를 모르는 문장은 앞 문장을 따라가요. 고른 답, 추천하는 말, 따로 모아 적은 말("아쉬운 건 …")은 보지 않고, 기억에 남는 순간은 첫 문단에 쓰는 말이라 뒤에 세요."""
    seen, now = [], -1
    for i, r in enumerate(rows):
        if r.get("pick") and not CAME.search(r["said"]) or NOT_IN_ORDER.match(r["said"]):
            continue
        when = now if r.get("at") is None else r["at"]
        now = now if r.get("moment") else when
        seen += [(bool(r.get("moment")), when, i, at, k) for k, n in enumerate(names) if (at := heard(n, r["said"])) is not None]
    return list(dict.fromkeys(names[k] for *_, k in sorted(seen)))


def offered(name: str, guide: str) -> bool:
    """가이드(와 적은 답)가 이 칸의 말을 했고, 그 문장이 안 된다고 하지 않았는지 (asked인 칸만 봐요)."""
    said = [s for s in re.split(r"\n|(?<=[.!?])\s+", guide or "") if re.search(OPTIONAL[name], s)]
    return any(not NOT_OFFERED.search(s) for s in said)


def asks(guide: str) -> list[str]:
    """소개 칸 밖에 숫자로 적은 가이드 줄("크기 14cm, 무게 620g"). 칸을 고를 때만 봐요."""
    lines = [guide_facts.BULLET.sub("", x).strip() for x in (guide or "").splitlines()]
    return [x for x in lines if re.search(r"\d", x) and len(x) <= guide_facts.LINE_MAX and not guide_facts.ADMIN.search(x) and not guide_facts.about_writing(x) and not guide_facts.NOT_FACT.search(x)]


def pick(kind: str, meet: str, guide: str, rows: list[dict], chars: float, basis: bool = False, wants: str = "", asked: list[str] = (), beside: tuple[str, ...] = ()) -> tuple[list[Slot], bool, set[str]]:
    """이 글의 칸, 그 차례가 블로거가 적은 일에서 왔는지, 쓸 것(답이나 가이드 사실)이 있는 칸 이름.
    chars는 칸들에 쓸 글자 수예요. 쓸 것이 있는 칸을 길게 써도 모자랄 때만 다른 칸을 하나씩 더해요: wants(읽을 사람과 고를 이유)에 나온 것, 항목으로 쓰는 칸, 나머지 차례예요.
    basis: 항목별로 쓰는 글이라 더하는 칸은 항목(*)만. asked: 가이드가 넣으라고 한 것. beside: 칸 밖에 가이드 사실을 쓸 자리 (가격·영업시간).
    받아서 쓰는 글은 적은 칸이 앞이고, 가서 쓰는 글은 적지 않은 칸을 표에서 그 뒤에 오는 칸 앞에 둬요. 그다음 때가 정해진 칸을 제자리에 둬요 (when)."""
    known = "\n".join([guide, *(r["said"] for r in rows)])      # 가이드가 말하지 않아도 블로거가 싸 왔으면 포장 칸을 둬요
    table = [s for s in of(kind, meet) if not s.asked or offered(s.name, known)]
    by, names = {s.name: s for s in table}, [s.name for s in table]
    said = told(rows, names)
    lines = _lines(guide_facts.guide_facts(guide), guide_facts.intro_lines(guide)) + [("", x) for x in [*asks(guide), *asked]]
    fed = {*said, *(s.name for s in table if s.asked), *(_place(k, text, [*names, *beside]) for k, text in lines)} & {*names}
    curious = lambda n: (0, at) if (at := heard(n, wants)) is not None else (1 if by[n].basis else 2, names.index(n))
    spare = sorted((n for n in names if n not in fed and (by[n].basis or not basis)), key=curious)
    mine = {*fed, *spare[:max(0, int(min(len(names), max(FEWEST, math.ceil(chars / SLOT_CHARS)))) - len(fed))]}
    out = list(said)
    for i, n in enumerate(names):
        if n in mine and n not in out:
            after = next((m for m in out if names.index(m) > i), None) if meet != "ship" else None
            out.insert(out.index(after) if after else len(out), n)
    return [by[n] for n in sorted(out, key=when)], sum(when(n) == 2 for n in said) > 1, fed
