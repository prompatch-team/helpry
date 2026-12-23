"""지어낸 교재 체험단 가이드 (2026-12-08). 엔진끼리 어긋나던 일을 다시 만들어 보는 시험 재료예요. 실제 가이드가 아니에요.

키워드 항목과 글자 수 항목은 없고, 제품 이름은 띄어 쓴 여러 낱말이에요. 사진 조건 셋, 유료 강의 악보를 넣지 말라는 조건, 글 차례 지정이 있어요.
가이드 글에는 강의 낱말(무료강의·유료 강의 여섯 번)이 교재 낱말(제품 이름의 워크북까지 다섯 번)보다 많아요.
"""

PRODUCT = "동백골 우쿨렐레 연주 워크북"
DISCLOSURE = "동백골 악기점에서 교재를 제공받아 쓴 글입니다"
GUIDE = f"""{PRODUCT} 체험단 안내
교재 맨 뒤의 자장가를 가족 앞에서 쳐 본 날을 들려주세요.
무료강의는 상자 속 카드로 맡고, 강의 날 아침에 줄을 맞춰 두세요.
사진 1: 창틀에 교재를 세워 둔 사진
사진 2: 거실에서 무료강의 박자에 손뼉 치는 장면
사진 3: 무료강의 신청 카드를 든 사진
유료 강의 악보는 넣지 마세요.
글 차례: 상자 열기, 교재 고른 까닭, 무료강의 첫날, 자장가 연주 순서로 써 주세요.
협찬 문구: {DISCLOSURE}
"""


def _quote(text: str) -> dict:
    start = GUIDE.index(text)
    return {"text": text, "start": start, "end": start + len(text)}


def _cond(cid: str, kind: str, label: str, quote: str, countable: bool = True, **params) -> dict:
    return {"id": cid, "type": kind, "label": label, "countable": countable, "params": params, "guide_quote": _quote(quote)}


CONDITIONS = {"version": "0.4", "platform": None, "campaign_type": "체험", "conditions": [
    _cond("c1", "disclosure", "협찬 문구", DISCLOSURE, phrase=DISCLOSURE, position="any"),
    _cond("c2", "judgment", "창틀에 교재를 세워 둔 사진", "창틀에 교재를 세워 둔 사진", False,
          question="창틀에 교재를 세워 둔 사진이 있는가", about="photo"),
    _cond("c3", "judgment", "거실에서 무료강의 박자에 손뼉 치는 장면", "거실에서 무료강의 박자에 손뼉 치는 장면", False,
          question="거실에서 무료강의 박자에 손뼉 치는 장면 사진이 있는가", about="photo"),
    _cond("c4", "judgment", "무료강의 신청 카드를 든 사진", "무료강의 신청 카드를 든 사진", False, question="무료강의 신청 카드를 든 사진이 있는가", about="photo"),
    _cond("c5", "judgment", "유료 강의 악보 넣지 않기", "유료 강의 악보는 넣지 마세요.", False,
          question="유료 강의 악보를 넣지 않았는가", about="photo"),
    _cond("c6", "judgment", "글 차례", "글 차례: 상자 열기, 교재 고른 까닭, 무료강의 첫날, 자장가 연주 순서로 써 주세요.", False,
          question="상자 열기, 교재 고른 까닭, 무료강의 첫날, 자장가 연주 순서인가"),
]}
