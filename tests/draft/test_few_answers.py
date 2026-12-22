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
        self.assertNotIn("shop_lines", full)
        self.assertIn("본문을 880자 넘게 써", full)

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
