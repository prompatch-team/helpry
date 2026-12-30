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
# 가이드 한 줄에 정보가 여럿일 때 (그 줄, 짝이 맞는 문장들, 짝을 바꾼 문장들)
ROWS = (
    ("준비물 없음, 앞치마와 장갑 제공", ("준비물은 없고 앞치마와 장갑은 제공돼요.", "앞치마와 장갑은 제공됩니다."), ("앞치마와 장갑은 없어요.", "준비물은 제공돼요.")),
    ("좌석 28석, 창가 자리 6석", ("좌석은 28석이에요.", "창가 자리가 6석 있어요."), ("좌석은 6석이에요.", "창가 자리가 28석 있어요.")),
    ("포장 가능, 배달 불가", ("포장은 가능해요.", "배달은 불가해요."), ("포장은 불가해요.", "배달은 가능해요.")),
    ("영업 시간 11:00~20:30, 브레이크 타임 15:00~16:30", ("브레이크 타임은 15시부터 16시 30분까지예요.", "영업 시간은 11:00~20:30이에요."), ("브레이크 타임은 11:00~20:30이에요.", "영업 시간은 11:00~16:30이에요.")),
    ("들깨 국수, 매운 국수 3단계 조절", ("매운 국수는 3단계로 조절할 수 있어요.", "매운 국수는 세 단계로 조절할 수 있어요."), ("들깨 국수는 3단계로 조절할 수 있어요.", "들깨 국수는 세 단계로 조절할 수 있어요.")),
    ("건물 뒤 5대, 만차 시 옆 유료 주차장 이용", ("건물 뒤에 5대 가능해요.", "만차 시 옆 유료 주차장을 이용해요."), ("주차는 유료예요.", "옆 주차장에 5대 가능해요.")),
    ("좌석 24석, 아기 의자 2개", ("좌석은 24석에 아기 의자도 2개 있어요.", "아기 의자는 2개예요."), ("좌석은 2석에 아기 의자도 24개 있어요.", "아기 의자는 24개예요.")),
    ("성인 12,000원, 어린이 8,000원", ("어린이는 8,000원이에요.", "성인은 12,000원이에요."), ("어린이는 12,000원이에요.", "성인은 8,000원이에요.")),
    ("음료 1잔 무료, 디저트 유료", ("음료 1잔은 무료예요.", "디저트는 유료예요."), ("디저트는 무료예요.", "음료는 유료예요.")),
    ("수건 2장 제공, 칫솔 미제공", ("수건을 2장 제공해요.", "수건은 2장 제공돼요."), ("칫솔을 2장 제공해요.", "칫솔은 제공돼요.")),
    ("체험 시간 90분, 정원 6명", ("체험 시간은 90분이에요.", "정원은 6명이에요."), ("체험 시간은 6분이에요.", "정원은 90명이에요.")),
    ("주차: 앞마당 3대, 뒷마당 7대", ("뒷마당에 7대 주차할 수 있어요.", "앞마당에 3대 주차할 수 있어요."), ("뒷마당에 3대 주차할 수 있어요.", "앞마당에 7대 주차할 수 있어요.")),
    ("접은 폭 12cm, 무게 1.8kg", ("접은 폭은 12cm에 무게는 1.8kg임.", "접은 폭 12cm에 무게 1.8kg이에요.", "무게는 1.8kg이에요."), ("접은 폭은 1.8cm에 무게는 12kg임.", "펼친 폭은 12cm에 무게는 1.8kg임.", "무게는 12cm예요.")),
    ("3만 원 이상 구매 시 배송 무료", ("3만 원 이상 구매 시 배송은 무료예요.",), ("배송은 무료예요.",)),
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

    def test_a_number_or_a_yes_no_goes_with_its_own_word(self):
        for row, right, swapped in ROWS:
            self.assertEqual(len(right), len(swapped))
            for by in ("example", "guide"):
                for want, said in [(False, s) for s in right] + [(True, s) for s in swapped]:
                    with self.subTest(by=by, row=row, said=said):
                        self.assertEqual(tidied(said, by=by, guide=f"{row}\n- 위치: 은행나무길"), [(want, False)])

    def test_less_than_before_is_kept_only_when_the_answer_says_it(self):
        memo = "물통을 위에서 바로 부을 수 있어서 뚜껑을 뒤집지 않아도 돼요. 물통 안쪽에 손이 잘 안 들어가요"
        for text, mark in (("뚜껑을 뒤집지 않아도 돼요.", False), ("뚜껑을 뒤집지 않아도 돼서 손이 덜 갔어요.", True)):
            made = draft.tidy({"title": "", "blocks": [{"kind": "text", "parts": [{"text": "책상에 뒀어요.", "from": ["memo"]}, {"text": text, "from": ["memo"]}]}]}, {"items": []}, None, memo, "가습기")
            self.assertEqual([p["example"] for b in made["blocks"] for p in b["parts"] if "뚜껑" in p["text"]], [mark], text)

    def test_a_whole_guide_row_is_never_mispaired(self):
        for row in ("운영 시간: 화~일 10:30~18:30 (월요일 휴무)", "체크인 15시 / 체크아웃 11시", "돼지갈비 3인분 + 된장찌개 (주류 별도)", "주중 1박 (2인 기준, 그릴 대여 포함)"):
            self.assertFalse(draft.mispaired(row, row), row)

    def test_an_answer_with_something_added_keeps_the_mark(self):
        memo = "\n".join(("화분에 물을 가득 주고 잤더니 아침에 잎이 펴져 있었어요.", "접으면 얇아서 책장 옆에 두고 써요.", "언니가 접시를 하나 더 고르자고 했어요.",
                          "따뜻한 국물을 숟가락으로 계속 떠먹었어요.", "문을 열면 왼쪽 벽이 전부 그림책이에요.", "동생이 그 앞에서 이십 분 넘게 서 있었어요."))
        marked = lambda s: draft.tidy({"title": "", "blocks": [{"kind": "text", "text": s, "parts": [{"text": s, "from": ["memo"]}]}]}, {"conditions": []}, None, memo=memo, guide=GUIDE)["blocks"][0]["parts"][0]["example"]
        for right, added in (("화분에 물을 가득 주고 잤어요.", "화분에 물을 가득 주고 창틀에 두었어요."), ("접으면 얇아서 책장 옆에 둬요.", "얇은 편이라 책장에 두기에도 좋았어요."),
                             ("언니가 접시를 하나 더 고르자고 했어요.", "언니도 국물부터 떠먹었어요."), ("문을 열면 왼쪽 벽이 전부 그림책이었고 동생이 그 앞에서 이십 분 넘게 서 있었어요.", "언니는 국물을 숟가락으로 떠먹었고 저는 그림책을 봤어요.")):
            with self.subTest(right=right, added=added):
                self.assertFalse(marked(right))
                self.assertTrue(marked(added))

    def test_a_made_up_sentence_without_a_period_is_not_a_heading(self):
        """소제목에는 [예시]를 붙이지 않아서, 문장을 소제목으로 잘못 보면 지어낸 말이 표시 없이 나가요."""
        for s in ("보관은 옷장 서랍에 넣어 둠", "햇빛이 창으로 들어옴", "처음엔 좀 어이없어", "또 갈까 싶고", "수건은 ○○", "생각보다 가벼웠음ㅎㅎ", "두 번이면 다 펴짐", "담이 낮아 아늑한 느낌이 듦", "밝기는 버튼 하나로 바꿈"):
            with self.subTest(s):
                self.assertEqual(tidied(s), [(True, False)])
        for s in ("한 그릇 뚝딱", "처음엔 반신반의", "서랍에 넣어 둔 상태", "매일 아침 켜는 중"):
            with self.subTest(s):
                self.assertEqual(tidied(s), [(True, False)])
                self.assertEqual(tidied("국물이 진했어요.", s)[-1], (True, False))
        self.assertEqual(tidied("물을 채워 봤어요.", "책상 옆 자리", "금방 켜졌어요."), [(True, False)] * 3)      # 문단 가운데 낀 말

    def test_a_real_heading_stays_a_heading(self):
        for s in ("찾아가는 길", "햇감자 조림", "챙겨 온 아이템", "화장품 보관", "느린 삶", "어릴 적 꿈", "가격과 구성", "주차와 위치", "제품 상태", "영업 중", "개봉 전 상태", "매일 쓰는 이유"):
            with self.subTest(s):
                self.assertEqual(tidied(s), [(False, True)])
                self.assertEqual(tidied("국물이 진했어요.", s)[-1], (False, True))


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

    def test_a_part_gives_its_own_photo_names_before_giving_up(self):
        """숙소의 "가는 길"에서 주소 한 줄만 쓰면 뒤의 세 자리가 "더 넣을 사진"이었어요 (2026-12-30 카티)."""
        said = lambda text, part: {"kind": "text", "text": text, "part": part, "parts": [{"text": text, "from": ["guide"], "example": False}]}
        photo = lambda: {"kind": "photo", "text": "[사진]", "parts": []}
        for kind, want in (("숙박·여행", ["가는 길", "입구", "건물 바깥"]), ("음식점", ["더 넣을 사진"] * 3)):      # 이 업종에 없는 칸이면 전과 같아요
            for campaign in (None, "기자단"):
                made = {"blocks": [photo(), said("주소는 솔숲길 21이에요.", "가는 길"), photo(), photo(), photo()]}
                draft.follow_layout(made, {"layout": [{"part": "가는 길"}]})
                draft.name_photos(made["blocks"], {"conditions": [], "campaign_type": campaign, "industry": {"kind": kind, "meet": "visit", "by": "ai"}})
                got = [b["text"].split(": ", 1)[-1].rstrip("]") for b in made["blocks"] if b["kind"] == "photo"][1:]
                self.assertEqual(got, ["더 넣을 사진"] * 3 if campaign else want)
                self.assertNotIn(draft.SLOT_MARK, str(draft.drop_wrap(made)))      # 표시는 밖으로 나가지 않아요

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
