"""업종과 만나는 방법 (2026-12-30 카티 결정): 가이드에서 조건을 뽑을 때 AI가 같이 답하고, 조건 목록의 industry 칸 하나에만 둬요.

- 업종 목록은 이 파일 한 곳에만 있어요. 지시문(prompt.py)과 형식(conditions.schema.json)이 같은 목록이어야 해요 (tests/extractor/test_industry.py).
- 모르거나 없는 짝("병원·배송")이면 칸을 두지 않아요. 맞힌 척하지 않고 블로거가 고르게 하려고요.
"""
from __future__ import annotations

KINDS = {
    "음식점": "식사나 술을 파는 가게와 배달 음식",
    "카페·디저트": "커피, 빵, 케이크를 파는 가게와 택배로 받는 디저트",
    "식품": "집에서 먹는 재료, 가공식품, 건강식품",
    "뷰티·관리": "화장품과 미용실, 네일, 피부·몸 관리실",
    "병원": "병원, 의원, 피부과, 치과, 한의원에서 받는 진료와 시술. 병원이 추천하거나 만든 제품은 병원이 아니에요",
    "숙박·여행": "묵는 곳과 여행 상품. 여행 때 쓰는 물건은 아니에요",
    "교육·도서": "수업, 클래스, 강의와 받아서 보는 책, 교재. 책을 파는 가게는 아니에요",
    "생활·리빙": "가구, 침구, 주방용품, 생활용품, 캠핑용품",
    "가전·디지털": "전기로 움직이는 제품과 그 부속, 앱",
    "패션·잡화": "옷, 신발, 가방, 액세서리",
    "육아·키즈": "아기와 아이가 쓰는 물건, 아이가 노는 곳",
    "반려동물": "반려동물이 먹거나 쓰는 것, 반려동물과 가는 곳",
    "기타": "무엇인지는 알지만 위의 어디에도 맞지 않는 것. 사진관, 책방, 세탁소처럼 위에 없는 가게를 가장 가까운 업종으로 끌어가지 않아요",
}
MEETS = {"방문": "visit", "배송": "ship", "온라인": "online"}
UNKNOWN = "모름"
VISIT_ONLY = ("병원", "숙박·여행")          # 보내 줄 수 없는 것
ONLINE = ("교육·도서",)                     # 화면으로 듣는 강의

RULE = """

## 업종과 만나는 방법

조건을 모두 적은 뒤에 두 칸을 채워요. 조건에는 넣지 않아요.
industry는 리뷰할 것의 업종 하나예요. 이름이나 키워드에 든 낱말이 아니라, 블로거가 무엇을 받는지로 골라요.
""" + "\n".join(f"- {k}: {v}" for k, v in KINDS.items()) + f"""
- {UNKNOWN}: 가이드만으로는 무엇을 리뷰하는지 알 수 없을 때

둘에 걸치면 누가 쓰는지가 먼저예요: 반려동물이 쓰면 반려동물, 아기나 아이가 쓰면 육아·키즈. 동물이나 아이 모양일 뿐 사람이 쓰는 물건은 그 물건의 업종이에요.
meet는 만나는 방법이에요. "방문": 가게나 장소에 직접 가요. "배송": 물건을 받아서 써요. 배송이라는 말이 없어도 받아서 쓰는 물건이면 배송이에요. "온라인": 화면으로 듣는 강의예요.
직접 가지 않고 자료로 쓰는 글도, 그 글이 소개하는 곳이 가게면 "방문", 물건이면 "배송"이에요. 알 수 없으면 "{UNKNOWN}"이에요.
"""


def fits(kind, meet) -> bool:
    """있을 수 있는 짝인지. meet은 visit·ship·online."""
    return kind in KINDS and (meet == "visit" or meet == "ship" and kind not in VISIT_ONLY or meet == "online" and kind in ONLINE)


def read(raw) -> dict | None:
    """AI가 답한 업종과 만나는 방법을 조건 목록의 칸으로. 하나라도 모르거나 없는 짝이면 None."""
    kind, meet = (raw.get("industry"), raw.get("meet")) if isinstance(raw, dict) else (None, None)
    meet = MEETS.get(meet) if isinstance(meet, str) else None
    return {"kind": kind, "meet": meet, "by": "ai"} if isinstance(kind, str) and fits(kind, meet) else None


SAY = {"visit": "직접 가는 곳", "ship": "받아서 쓰는 것", "online": "화면으로 보는 것"}


def block(conditions: dict | None) -> list[str]:
    """글 설계와 초안의 AI에 알려 줄 업종 한 줄. 업종을 모르는 옛 화면이면 빈 목록이에요."""
    kind, meet = of(conditions)
    return [f"<industry>\n{kind}, {SAY[meet]}\n</industry>"] if (conditions or {}).get("industry") else []


def of(conditions: dict | None) -> tuple[str, str]:
    """조건 목록의 업종과 만나는 방법. 칸이 없으면(옛 화면, 못 찾은 가이드) "기타 · 방문"이에요."""
    got = (conditions or {}).get("industry")
    pair = (got.get("kind"), got.get("meet")) if isinstance(got, dict) else (None, None)
    return pair if fits(*pair) else ("기타", "visit")
