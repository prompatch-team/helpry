"""[예시] 표시와 사진 이름 (2026-12-29 카티 결정). 가이드와 글은 모두 지어냈어요."""

import unittest

from packages.draft import draft

GUIDE = """구름마루 공방 체험 안내
- 위치: 은행나무길 첫 골목, 초록 지붕 건물 2층
- 영업 시간: 10:00~19:00 (매주 화요일 휴무)
- 주차: 옆 공영 주차장 2시간 지원
- 뒤뜰 주차 3대
- 이동 주차 문의
- 좌석 24석, 아기 의자 2개
- 크기: 15~25cm 정도
- 다리 높이 3단계 조절 (60, 65, 70cm)
- 색상은 하늘색과 회색 중 선택
- 방마다 작은 욕조가 있어요
- 저녁 7시까지 모닥불을 피워요
- 아침 식사 8시부터 9시 30분까지, 전복죽과 물김치
- 걸어서 갈 수 있는 솔숲 산책로
- 반려견 동반은 별도 문의
- 단체 예약 가능 인원 상이
- 음료 리필 1회
- 토요일 10:00~18:00, 일요일 휴무
- 입장은 만 5세 이상"""
# (가이드 한 줄과 같은 사실, 그 문장을 비틀어 지어낸 문장)
PAIRS = (
    ("매주 화요일은 쉬어요.", "매주 화요일은 안 쉬어요."),
    ("매주 화요일 휴무예요.", "매주 월요일은 쉬어요."),
    ("주차는 옆 공영 주차장을 2시간 지원해 줘요.", "옆 공영 주차장을 2시간 지원해 줘서 편했어요."),
    ("옆 공영 주차장을 2시간 지원해 줌.", "옆 공영 주차장을 2시간만 지원해 줘요."),
    ("주차는 뒤뜰에 3대 가능함.", "뒤뜰에 3대 주차 가능해서 바로 댔어요."),
    ("뒤뜰 주차는 3대 가능해요.", "이동 주차가 가능해요."),
    ("크기는 15~25cm 정도임.", "크기는 15~25cm 정도라 아담했어요."),
    ("다리 높이는 60, 65, 70cm 세 단계로 바꿀 수 있어요.", "다리 높이는 네 단계로 바꿀 수 있어요."),
    ("색상은 하늘색과 회색 중에 고를 수 있어요.", "색상은 하늘색과 회색과 분홍색 중에 고를 수 있어요."),
    ("방마다 작은 욕조가 있음.", "방마다 큰 욕조가 있음."),
    ("저녁 7시까지 모닥불을 피움.", "모닥불은 저녁 7시부터 피워요."),
    ("저녁 7시까지 모닥불을 피워요.", "저녁 7시까지 모닥불을 피워서 따뜻했음."),
    ("아침 식사는 8시부터 9시 30분까지 전복죽과 물김치로 나와요.", "아침 식사는 8시부터 9시 30분까지 전복죽과 깍두기로 나와요."),
    ("걸어서 갈 수 있는 솔숲 산책로가 있어요.", "걸어서 갈 수 있는 조용한 솔숲 산책로가 있어요."),
    ("좌석은 24석이고 아기 의자도 2개 있어요.", "좌석은 24석이고 아기 의자도 4개 있어요."),
    ("음료는 1회 리필해 줘요.", "음료는 무료로 리필해 줘요."),
    ("토요일은 10:00부터 18:00까지예요.", "단체 예약이 가능해요."),
    ("영업은 10시부터 19시까지예요.", "영업은 19시부터예요."),
    ("입장은 만 5세 이상 할 수 있어요.", "입장은 만 5세 이상 못 할 수 있어요."),
    ("만 5세 이상 입장 가능해요.", "만 5세 이하 입장 가능해요."),
)


def tidied(*said, by="example", guide=GUIDE):
    """문장마다 [예시]인지, 소제목인지."""
    parts = [{"text": s, "from": [by]} for s in said]
    made = draft.tidy({"title": "", "blocks": [{"kind": "text", "text": " ".join(said), "parts": parts}]}, {"conditions": []}, None, memo="지난주에 다녀왔어요", guide=guide)
    return [(p["example"], p["from"] == ["head"]) for b in made["blocks"] for p in b["parts"]]


def scenes(*blocks, shots=None, conditions=()):
    """글자는 문단, None은 빈 사진 자리, ("…",)는 AI가 적은 사진 자리."""
    made = [{"kind": "text", "text": b, "parts": [{"text": b, "from": ["memo"], "example": False}]} if isinstance(b, str)
            else {"kind": "photo", "text": f"[사진: {b[0]}]" if b else "[사진]", "parts": []} for b in blocks]
    draft.name_photos(made, {"conditions": list(conditions)}, shots)
    return [b["text"].split(": ", 1)[-1].rstrip("]") for b in made if b["kind"] == "photo"]


class Marks(unittest.TestCase):
    def test_guide_facts_lose_the_mark_and_twisted_ones_keep_it(self):
        for by in ("example", "guide"):
            for fact, made_up in PAIRS:
                with self.subTest(by=by, fact=fact, made_up=made_up):
                    self.assertEqual(tidied(fact, by=by), [(False, False)])
                    self.assertEqual(tidied(made_up, by=by), [(True, False)])

    def test_a_made_up_sentence_without_a_period_is_not_a_heading(self):
        """소제목에는 [예시]를 붙이지 않아서, 문장을 소제목으로 잘못 보면 지어낸 말이 표시 없이 나가요."""
        for s in ("보관은 옷장 서랍에 넣어 둠", "햇빛이 창으로 들어옴", "처음엔 좀 어이없어", "또 갈까 싶고", "수건은 ○○", "생각보다 가벼웠음ㅎㅎ", "두 번이면 다 펴짐", "담이 낮아 아늑한 느낌이 듦", "밝기는 버튼 하나로 바꿈"):
            with self.subTest(s):
                self.assertEqual(tidied(s), [(True, False)])
        self.assertEqual(tidied("물을 채워 봤어요.", "책상 옆 자리", "금방 켜졌어요."), [(True, False)] * 3)      # 문단 가운데 낀 말

    def test_a_real_heading_stays_a_heading(self):
        for s in ("찾아가는 길", "햇감자 조림", "챙겨 온 아이템", "화장품 보관", "느린 삶", "어릴 적 꿈", "가격과 구성"):
            with self.subTest(s):
                self.assertEqual(tidied(s), [(False, True)])


class NothingIsLost(unittest.TestCase):
    KEYWORD = {"conditions": [{"type": "keyword_count", "params": {"keywords": ["그늘막"], "min": 1, "pick": "any", "scope": "body"}}]}

    def paragraph(self, *said):
        return {"kind": "text", "text": " ".join(said), "parts": [{"text": s, "from": ["example"], "example": True} for s in said]}

    def test_a_guide_figure_told_once_is_not_cut_for_a_repeated_keyword(self):
        said = "그늘막을 마당에 폈어요.", "그늘막은 3~4분이면 펴져요."
        made = draft.trim_keywords({"title": "", "blocks": [self.paragraph(*said)]}, self.KEYWORD, guide="설치 3~4분")
        self.assertEqual([b["text"] for b in made["blocks"]], list(said))              # 한 문단에 키워드는 한 번이라 따로 떼요
        made = draft.trim_keywords({"title": "", "blocks": [self.paragraph(*said)]}, self.KEYWORD, guide="설치가 쉬워요")
        self.assertEqual([b["text"] for b in made["blocks"]], [said[0]])                # 가이드에 없는 숫자는 전처럼 빼요

    def test_a_guide_maximum_still_wins(self):
        capped = {"conditions": [{"type": "keyword_count", "params": {"keywords": ["그늘막"], "max": 1, "pick": "any", "scope": "body"}}]}
        blocks = [self.paragraph("마당에 폈어요.", "그늘막은 3~4분이면 펴져요."), self.paragraph("아침이에요.", "그늘막 색이 밝아요.")]
        text = " ".join(b["text"] for b in draft.trim_keywords({"title": "", "blocks": blocks}, capped, guide="설치 3~4분")["blocks"])
        self.assertIn("3~4분", text)                                                    # 다른 문장부터 빼요
        self.assertEqual(text.count("그늘막"), 1)

    def test_a_line_that_only_says_i_went_stays(self):
        memo = "지난주에 언니와 다녀왔어요. " + "물레 앞에 앉아서 컵을 만들었는데 손이 자꾸 미끄러져서 둘이 한참 웃었어요. " * 6
        said = ["물레 앞에 앉아서 컵을 만들었어요.", "노을공방에서 도자기 수업을 해 봤어요.", "노을공방에서 유리 공예를 구경했어요."]
        doc = {"conditions": [{"type": "keyword_count", "params": {"keywords": ["도자기 수업"], "min": 1, "pick": "any", "scope": "body"}}]}
        made = draft.tidy({"title": "", "blocks": [{"kind": "text", "text": " ".join(said), "parts": [{"text": s, "from": ["memo"]} for s in said]}]}, doc, None, memo=memo, product="노을공방", guide="노을공방 도자기 수업")
        text = " ".join(b["text"] for b in made["blocks"])
        self.assertIn(said[1], text)
        self.assertNotIn("유리 공예", text)


class PhotoNames(unittest.TestCase):
    def test_the_same_thing_is_used_twice_at_most(self):
        got = scenes("초록 접시를 받았어요.", None, None, None, None)
        self.assertEqual(got[1:], ["초록 접시 다른 각도", "더 넣을 사진", "더 넣을 사진"])

    def test_nothing_is_borrowed_from_another_paragraph(self):
        got = scenes("상자를 열었어요.", None, "창가에 화분을 뒀어요.", None, "동생이 웃었어요.", None, shots=["물레 앞"])
        self.assertEqual(got[2], "더 넣을 사진")

    def test_greetings_blanks_and_sentences_are_not_names(self):
        got = scenes("안녕 다들", None, "숙소 가는 길은 ○○", None, "설치는 금방 끝남", None)
        for bad in ("안녕", "○○", "끝남"):
            self.assertNotIn(bad, " ".join(got))

    def test_words_that_cannot_be_shot_are_not_names(self):
        said = "한참을 걸었어요. 요령을 익혔어요. 위치를 옮겼어요. 비누를 덧바를 때도 좋아요. 언니랑 창가에 앉았어요. 수프는 단호박 수프예요. 동생은 머그잔을 골랐어요. 동생은 머그잔을 닦았어요."
        names = draft.scenes_in(said, said)
        self.assertIn("창가", names)
        for bad in ("한참", "요령", "위치", "덧바", "언니랑 창가", "수프는 단호박", "동생은 머그잔"):
            self.assertNotIn(bad, names)

    def test_asked_photos_keep_their_count(self):
        asked = {"type": "photo_count", "params": {"min": 3, "subject": "가마"}, "guide_quote": {"text": "가마 사진 3장"}}
        got = scenes("초록 접시를 받았어요.", None, None, None, None, None, None, conditions=[asked])
        self.assertEqual(len(got), 6)
        self.assertEqual(sum("가마" in s for s in got), 3)

    def test_naming_again_changes_nothing(self):
        """글을 다 옮긴 뒤 한 번 더 불러요."""
        blocks = [{"kind": "text", "text": "초록 접시를 받았어요.", "parts": [{"text": "초록 접시를 받았어요.", "from": ["memo"], "example": False}]},
                  *({"kind": "photo", "text": "[사진]", "parts": []} for _ in range(4))]
        draft.name_photos(blocks, {"conditions": []})
        once = [b["text"] for b in blocks]
        draft.name_photos(blocks, {"conditions": []})
        self.assertEqual([b["text"] for b in blocks], once)


if __name__ == "__main__":
    unittest.main()
