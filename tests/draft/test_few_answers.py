"""답이 적을 때 [예시] 줄이기, 사진 자리에 안내 말 대신 찍을 것 (2026-12-22 카티 결정). 실행: python -m unittest tests.draft.test_few_answers

AI API를 부르지 않아요. 글·가이드·답은 전부 지어낸 것이에요.
"""
import unittest

from packages.draft import draft
from packages.extractor import facts
from tests.draft.test_draft import block, cond, part

GUIDE = """달그락 공방 방문 체험단
[공방 소개]
- 흙빛동 언덕 끝에 있는 단층 공방이에요.
- 물레 자리는 여섯 개이고, 창밖으로 대나무 밭이 보여요.
- 체험 값은 32,000원이에요.
- 흙 반죽이 최고예요!
- 자세한 소개는 홈페이지를 확인해 주세요.
[작성 안내]
- 글자 수: 800자 이상
- 작품은 3주 뒤에 받아요.
"""
FEW, FULL = "친구와 다녀왔어요", "물레를 돌릴 때 손끝이 간지러웠어요. " * 15
need = lambda n=800, spaces=None: {"version": "0.4", "conditions": [cond("n", "length", min=n, count_spaces=spaces)]}
sent = lambda *a, **k: draft.build_request(*a, **k)["messages"][0]["content"]


class FewAnswers(unittest.TestCase):
    def test_the_goal_is_just_above_the_guide_number(self):
        self.assertEqual([draft.goal_chars(need(), few) for few in (False, True)], [880, 656])              # 공백을 넣고 세면 820자쯤이에요
        self.assertEqual(draft.goal_chars(need(800, False), True), 820)                                     # 공백을 빼고 세라는 가이드
        self.assertEqual(draft.goal_chars({"version": "0.4", "conditions": [], "suggested_chars": 1000}, True), 816)
        self.assertIsNone(draft.goal_chars({"version": "0.4", "conditions": []}, True))

    def test_only_a_short_answer_turns_it_on(self):
        self.assertEqual([draft.few_answers(need(), m) for m in (None, "", FEW, FULL)], [True, True, True, False])
        self.assertFalse(draft.few_answers({**need(), "campaign_type": "기자단"}, None))                    # 겪은 일을 묻지 않아요
        few, full = (sent(need(), None, memo=m, guide_text=GUIDE) for m in (FEW, FULL))
        self.assertIn("[답이 적음]", few)
        self.assertIn("본문을 656자쯤 써", few)
        self.assertNotIn("[답이 적음]", full)
        self.assertIn("대나무 밭이 보여요", full)                                                            # 모자란 글자는 가이드의 사실로 채워요 (2026-12-22)
        self.assertIn("656자쯤을 목표로", full)                                                              # 넉넉히 적어도 가이드 숫자 바로 위예요
        self.assertIn("본문을 880자 넘게 써", sent({**need(), "campaign_type": "기자단"}, None, guide_text=GUIDE))

    def test_the_shop_lines_are_facts_only(self):
        self.assertEqual(facts.intro_lines(GUIDE), ["흙빛동 언덕 끝에 있는 단층 공방이에요.", "물레 자리는 여섯 개이고, 창밖으로 대나무 밭이 보여요."])      # 값은 guide_facts가 이미 보내요
        self.assertEqual(facts.intro_lines("소개 없는 가이드\n- 글자 수: 800자 이상"), [])
        self.assertIn("대나무 밭이 보여요", sent(need(), None, memo=FEW, guide_text=GUIDE))
        grown = draft.grow_request(need(), None, {"title": "", "blocks": []}, 100, FEW, None, GUIDE)["messages"][0]["content"]
        self.assertIn("대나무 밭이 보여요", grown)

    def test_short_is_counted_the_way_the_check_counts(self):
        body = lambda n: {"title": "", "blocks": [{**block("text", part("가나다 라마바사. " * n, "memo")), "text": "가나다 라마바사. " * n}]}
        for n in (60, 80, 90):
            left = draft.length_short(body(n), need(), True)
            self.assertEqual(left > 0, draft.body_chars(body(n), need()).chars_with_spaces < 800 + draft.FEW_MARGIN, n)

    def test_the_layout_follows_the_lower_goal(self):
        reader = {"who": "물레를 처음 돌리는 사람", "layout": [{"part": "총평", "chars": 380, "photos": 1}, {"part": "자리", "chars": 500, "photos": 2}]}
        self.assertEqual([b["chars"] for b in draft.fit_layout(reader, 656)["layout"]], [283, 373])
        self.assertIs(draft.fit_layout(reader, 1000), reader)


class OwnWords(unittest.TestCase):
    """답을 넉넉히 적었을 때 (2026-12-22 카티 결정): 적은 답과 가이드에 있는 내용으로만 써요."""

    MEMO = "물레를 돌릴 때 손끝이 간지러웠어요.\n그릇 바닥이 두꺼워서 선생님이 한 번 깎아 주셨어요.\n" + "가마에서 나온 초록 접시를 두 손으로 받았어요. 딸은 토끼 모양 컵을 골랐어요. " * 5

    def tidy(self, *parts, memo=MEMO, **more):
        made = draft.tidy({"title": "", "blocks": [block("text", *parts)]}, need(), None, memo=memo, guide=GUIDE, **more)
        return [(p["text"], p["example"]) for b in made["blocks"] for p in b["parts"]], made

    def test_scenes_nobody_told_are_dropped(self):
        got, _ = self.tidy(part("물레를 돌릴 때 손끝이 간지러웠어요.", "memo"), part("창가에서 노을을 보며 따뜻한 차를 마셨어요.", "example"))
        self.assertEqual(got, [("물레를 돌릴 때 손끝이 간지러웠어요.", False)])
        few, _ = self.tidy(part("창가에서 노을을 보며 따뜻한 차를 마셨어요.", "example"), memo=FEW)
        self.assertEqual(few, [(draft.EXAMPLE_MARK + "창가에서 노을을 보며 따뜻한 차를 마셨어요.", True)])        # 거의 안 적었으면 전과 같아요

    def test_a_title_made_of_the_answers_has_no_mark(self):
        title = lambda t: draft.tidy({"title": t, "blocks": []}, need(), None, memo=self.MEMO, guide=GUIDE)["title"]
        self.assertEqual(title("초록 접시를 두 손으로 받은 후기"), "초록 접시를 두 손으로 받은 후기")
        self.assertTrue(title("피아노 연주가 좋았던 후기").startswith(draft.EXAMPLE_MARK))

    def test_the_same_answer_is_not_told_twice(self):
        got, _ = self.tidy(part("물레를 돌릴 때 손끝이 간지러웠어요.", "memo"), part("손끝이 간지러웠던 물레 돌리기였어요.", "memo"))
        self.assertEqual(len(got), 1)

    def test_the_short_copy_and_the_button_words_go(self):
        got, _ = self.tidy(part("제가 썼어요.", "memo"), part("전시 모습을 소개해요.", "guide"), part("물레를 돌릴 때 손끝이 간지러웠어요.", "memo"))
        self.assertEqual(len(got), 1)
        text = lambda s: {"kind": "text", "text": s, "parts": [{"text": s, "from": ["memo"], "example": False}]}
        made = {"blocks": [text("지난달부터 썼어요."), text("초록 냄비를 지난달부터 썼어요.")]}
        draft.drop_told_twice(made)
        self.assertEqual([b["text"] for b in made["blocks"]], ["초록 냄비를 지난달부터 썼어요."])
        # 키워드를 넣어 다시 쓴 문장은 앞의 문장과 바꾸고, 추천하는 말은 뒤에 둬요
        made = {"blocks": [text("혼자 쉬고 싶은 사람에게 추천해요."), text("초록 접시를 두 손으로 조심조심 받았어요."), text("딸은 토끼 모양 컵을 골랐어요"),
                           text("언덕 공방에서 초록 접시를 두 손으로 조심조심 받았어요."), text("언덕 공방은 혼자 쉬고 싶은 사람에게 추천해요.")]}
        draft.drop_told_twice(made, ["언덕 공방"])
        self.assertEqual([b["text"] for b in made["blocks"]], ["언덕 공방에서 초록 접시를 두 손으로 조심조심 받았어요.", "딸은 토끼 모양 컵을 골랐어요.", "언덕 공방은 혼자 쉬고 싶은 사람에게 추천해요."])

    def test_the_advice_comes_after_the_visit(self):
        text = lambda s: {"kind": "text", "text": s, "parts": [{"text": s, "from": ["memo"], "example": False}]}
        made = {"blocks": [text("혼자 쉬고 싶은 사람에게 추천해요."), {"kind": "photo", "text": "", "parts": []}, text("언덕 공방에 다녀왔어요."), text("컵을 빚었어요.")]}
        draft.advise_later(made)
        self.assertEqual([b["text"] for b in made["blocks"]], ["", "언덕 공방에 다녀왔어요. 혼자 쉬고 싶은 사람에게 추천해요.", "컵을 빚었어요."])

    def test_the_first_time_is_only_told_by_the_blogger(self):
        got, _ = self.tidy(part("물레를 돌려 본 건 이번이 처음이었어요.", "memo"), memo=self.MEMO + "\n처음 해 보는 사람에게 추천해요")
        self.assertEqual(got, [])
        got, _ = self.tidy(part("물레를 돌려 본 건 이번이 처음이었어요.", "memo"), memo=self.MEMO + "\n물레는 이번이 처음이었어요.")
        self.assertEqual(len(got), 1)

    def test_an_unknown_value_leaves_the_text_and_is_listed(self):
        got, made = self.tidy(part("물레를 돌릴 때 손끝이 간지러웠어요.", "memo"), part("주차 요금은 ○○원이에요.", "example"))
        self.assertEqual(len(got), 1)
        self.assertEqual(draft.unknown_notes(made["unknown"])[0]["label"], "주차 요금")

    def test_a_count_nobody_told_is_not_the_bloggers_word(self):
        """[예시] 없이 지어낸 일: 적지 않은 횟수를 붙이거나, 한 조각에 지어낸 문장을 같이 담은 것."""
        got, _ = self.tidy(part("날마다 물레를 돌릴 때 손끝이 간지러웠어요.", "memo"), memo=FEW + "\n물레를 돌릴 때 손끝이 간지러웠어요.")
        self.assertTrue(got[0][1])
        got, _ = self.tidy(part("물레를 돌릴 때 손끝이 간지러웠어요. 옆자리 손님이 박수를 쳐 줬어요.", "memo"), memo=FEW + "\n물레를 돌릴 때 손끝이 간지러웠어요.")
        self.assertEqual([x for _, x in got], [False, True])

    def test_a_guide_fact_has_no_mark_but_a_feeling_keeps_it(self):
        got, _ = self.tidy(part("흙빛동 언덕 끝에 있는 단층 공방이에요.", "example"), part("창밖으로 대나무 밭이 보여서 마음이 편했어요.", "example"), memo=FEW)
        self.assertEqual([x for _, x in got], [False, True])


class PhotoScene(unittest.TestCase):
    def test_only_what_to_shoot_is_left(self):
        for line, want in (("- 대표 사진은 접시 옆면으로 해 주세요.", "접시 옆면"), ("※ 물레 앞자리를 메인 사진으로 써 주세요", "물레 앞자리"), ("썸네일: 가마 문이 열린 순간", "가마 문이 열린 순간"), ("공방 전체가 보이게 해 주세요", ""),
                           ("물레가 보이는 사진을 꼭 넣어 주세요.", "물레가 보이는 사진"), ("가이드가 정한 대표 사진", ""), ("모든 접시를 한 장에 담아 주세요.", "")):
            self.assertEqual(draft.photo_scene(line), want, line)

    def test_a_copied_instruction_is_replaced_in_the_draft(self):
        blocks = [{"kind": "photo", "text": f"[사진: {t}]", "parts": []} for t in ("가이드가 정한 대표 사진", "물레 앞", "대표 사진은 접시 옆면으로 해 주세요.")]
        draft.name_photos(blocks, {"version": "0.4", "conditions": []}, [{"scene": "가이드가 정한 대표 사진"}, {"scene": "- 대표 사진은 접시 옆면으로 해 주세요."}, {"scene": "물레 앞"}, {"scene": "가마"}])
        self.assertEqual([b["text"] for b in blocks], ["[사진 1: 대표로 쓸 사진 - 접시 옆면]", "[사진 2: 물레 앞]", "[사진 3: 가마]"])


if __name__ == "__main__":
    unittest.main()
