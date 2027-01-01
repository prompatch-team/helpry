"""다 채운 초안의 사진 자리·소제목·되풀이한 낱말 (2026-12-31 카티 결정). 실행: python -m unittest tests.draft.test_layout

AI API를 부르지 않아요. 글과 가이드는 전부 지어낸 것이에요.
"""
import copy
import unittest

from packages.draft import draft, layout, own
from packages.reader import slots

CAFE = {"campaign_type": "체험단", "industry": "카페·디저트", "meet": "visit", "conditions": []}
ORDER = {**CAFE, "conditions": [{"id": "c1", "type": "judgment", "label": "글 순서", "countable": False, "params": {},
                                 "guide_quote": {"text": "글 순서: 외관 → 빵 → 음료 → 테라스"}}]}
TABLE = slots.of("카페·디저트", "visit")


def part(text, frm="memo", example=False):
    return {"text": ("[예시] " if example else "") + text, "from": [frm], "example": example}


def post(*paras):
    """문단마다 문장 목록. 글자 하나면 사진 자리예요."""
    d = {"title": "버들 찻집", "blocks": [{"kind": "photo", "text": f"[사진: {p}]", "parts": []} if isinstance(p, str) else
                                       {"kind": "text", "text": "", "parts": [x if isinstance(x, dict) else part(x) for x in p]} for p in paras]}
    own._sync(d)
    return d


def shown(d):
    return [b["text"] for b in d["blocks"]]


class Photos(unittest.TestCase):
    def test_a_photo_goes_beside_its_story_and_the_numbers_follow(self):
        d = post(["귤 타르트가 예뻤어요."], "찻집 바깥", ["진열대 앞에서 오래 골랐어요."], ["차가 따뜻했어요."], "진열대", ["창밖에 강이 보였어요."])
        self.assertEqual(layout.photos_home(d, CAFE, TABLE), 1)
        self.assertEqual(shown(d)[1:5], ["[사진 1: 찻집 바깥]", "진열대 앞에서 오래 골랐어요.", "[사진 2: 진열대]", "차가 따뜻했어요."])

    def test_an_example_does_not_draw_a_photo(self):
        d = post(["귤 타르트가 예뻤어요."], "찻집 바깥", [part("진열대를 둘러봤어요.", example=True)], ["차가 따뜻했어요."], "진열대", ["창밖에 강이 보였어요."])
        self.assertEqual(layout.photos_home(d, CAFE, TABLE), 0)

    def test_the_first_photo_stays_first(self):
        d = post(["진열대 앞에서 오래 골랐어요."], ["귤 타르트가 예뻤어요."], "찻집 바깥", ["차가 따뜻했어요."], "진열대", ["창밖에 강이 보였어요."])
        self.assertEqual(layout.photos_home(d, CAFE, TABLE), 0)
        self.assertIn("찻집 바깥", next(x for x in shown(d) if x.startswith("[사진")))

    def test_the_guides_photo_stays(self):
        guide = {**CAFE, "conditions": [{"id": "c1", "type": "photo_count", "label": "사진", "countable": True, "params": {"min": 1, "subject": "진열대"}}]}
        d = post(["귤 타르트가 예뻤어요."], "찻집 바깥", ["진열대 앞에서 오래 골랐어요."], ["차가 따뜻했어요."], "진열대", ["창밖에 강이 보였어요."])
        self.assertEqual(layout.photos_home(d, guide, TABLE), 0)


class Heads(unittest.TestCase):
    def draft(self):
        long = "그날 이야기를 오래 나누면서 창밖을 바라보고 앉아 있었어요. " * 6
        return post(["귤 타르트가 예뻤어요."], ["간판이 작았어요. " + long], ["빵은 귤 타르트를 골랐어요. " + long], ["음료는 차를 시켰어요. " + long], ["테라스에 앉았어요. " + long])

    def test_names_come_from_the_guides_order(self):
        d = self.draft()
        self.assertEqual(layout.heads(d, ORDER, ""), 3)
        at = [b["text"] for b in d["blocks"] if draft.is_head_block(b)]
        self.assertEqual((at[0], at[-1], len(at)), ("외관", "음료와 테라스", 3))
        self.assertEqual(layout.heads(d, ORDER, ""), 0)          # 이미 있으면 더 넣지 않아요

    def test_none_when_the_guide_speaks_of_heads_or_has_no_order(self):
        for guide, said in ((ORDER, "소제목은 쓰지 말아 주세요"), (CAFE, "")):
            d = self.draft()
            self.assertEqual(layout.heads(d, guide, said), 0)

    def test_none_when_they_would_pass_the_guides_most(self):
        d = self.draft()
        size = draft.body_chars(d, ORDER).chars_with_spaces
        for most, heads in ((size, 0), (size + 50, 3)):
            guide = {**ORDER, "conditions": ORDER["conditions"] + [{"id": "c2", "type": "length", "label": "글자 수", "countable": True, "params": {"max": most, "include_spaces": True}}]}
            now = copy.deepcopy(d)
            draft.settle(now, lambda: draft.lay_out(now, guide, ""))
            self.assertEqual(sum(draft.is_head_block(b) for b in now["blocks"]), heads)


class Thin(unittest.TestCase):
    def test_only_a_repeated_word_in_an_example_goes(self):
        paras = [[part("천천히 골랐어요.")], [part("차를 천천히 따라 봤어요.", example=True)], [part("천천히요.", example=True), part("조금 더 앉아 있었어요.", example=True), part("조금 걸려요.", example=True)]]
        d = post(*paras)
        self.assertEqual(layout.thin(d, lambda: True), 1)
        self.assertEqual([p["text"] for b in d["blocks"] for p in b["parts"]],
                         ["천천히 골랐어요.", "[예시] 차를 따라 봤어요.", "[예시] 천천히요.", "[예시] 조금 더 앉아 있었어요.", "[예시] 조금 걸려요."])
        d = post(*paras)
        self.assertEqual(layout.thin(d, lambda: False), 0)       # 빼면 가이드 글자 수에 모자랄 때

    def test_the_thought_line_stays_once_and_the_others_say_it_shorter(self):
        e = lambda t: part(t, "example", True)
        before = ["먼저 들러 봐야겠다는 생각이 들었어요.", "겨울에도 와 보고 싶다는 생각이 들었어요.", "오래 쓸 것 같다는 생각이 들었거든요.", "하나면 넉넉하다는 생각이 들었습니다.",
                  "언제 익을까 하는 생각이 들었음.", "손으로 쌓은 집이라는 생각이 들었다.", "하나 더 있으면 좋겠다는 생각이 들어서 골랐어요.", "주인이 된 듯한 생각이 들었어요."]
        after = before[:1] + ["겨울에도 와 보고 싶었어요.", "오래 쓸 것 같았거든요.", "하나면 넉넉하다 싶었습니다.",
                              "언제 익을까 싶었음.", "손으로 쌓은 집이라고 생각했다.", "하나 더 있으면 좋겠다 싶어서 골랐어요.", before[7]]      # 맞는 말이 없으면 그대로
        d = post([e(t) for t in before])
        self.assertEqual(layout.one_thought(d, lambda: False), 0)                       # 줄면 가이드 글자 수에 모자랄 때
        self.assertEqual([layout._base().unmark(p["text"]) for p in d["blocks"][0]["parts"]], before)
        layout.one_thought(d, lambda: True)
        self.assertEqual([layout._base().unmark(p["text"]) for p in d["blocks"][0]["parts"]], after)
        d = post([part("잘 골랐다는 생각이 들었어요.")], [e(before[0])])                  # 적은 답은 그대로 두고 세기만 해요
        layout.one_thought(d, lambda: True)
        self.assertEqual([layout._base().unmark(b["parts"][0]["text"]) for b in d["blocks"]], ["잘 골랐다는 생각이 들었어요.", "먼저 들러 봐야겠다 싶었어요."])

    def test_a_failing_step_leaves_the_draft_as_it_was(self):
        d = post(["하나예요."])
        was = copy.deepcopy(d)
        def broken():
            d["blocks"].clear()
            raise ValueError
        draft.settle(d, broken)
        self.assertEqual(d["blocks"], was["blocks"])
        draft.last_call.failed = None


if __name__ == "__main__":
    unittest.main()
