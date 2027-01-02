"""초안의 제목과 [예시]에 두지 않는 말 (2027-01-01 카티 결정). 빠져야 하는 보기와 두어야 하는 보기를 같은 수로 둬요. 보기는 모두 지어낸 것이에요."""
import copy
import unittest
from unittest import mock

from packages.draft import draft

CONDS = [
    {"id": "c1", "type": "banned_terms", "label": "쓰면 안 되는 말", "countable": True, "params": {"terms": ["최고", "1위"], "scope": "title_and_body"}, "guide_quote": {"text": "최고, 1위는 쓰지 마세요", "start": 0, "end": 14}},
    {"id": "c2", "type": "title_keyword", "label": "제목 키워드", "countable": True, "params": {"keywords": ["달빛역 국밥"], "pick": "each"}, "guide_quote": {"text": "제목에 달빛역 국밥", "start": 0, "end": 10}},
]
CLAIMS = ("통증이 없어졌어요.", "머리가 덜 빠져요.", "당뇨가 나았어요.", "두통이 싹 사라졌어요.", "붓기가 빠졌어요.", "어깨 통증이 많이 줄었어요.")
FEELINGS = ("향이 은은했어요.", "머리를 말릴 때 가벼웠어요.", "얼룩이 없어졌어요.", "거품이 금방 사라졌어요.", "물을 붓기가 편했어요.", "피부에 바르니 촉촉했어요.")
VERSUS = ("다른 가게보다 훨씬 진했어요.", "근처 국밥집과 달리 깔끔했어요.", "동네 식당에서 먹던 것보다 맑았어요.", "타사 제품보다 가벼웠어요.", "여느 카페랑 다르게 조용했어요.", "다른 곳에 비해 양이 많았어요.")
NOT_VERSUS = ("생각보다 진했어요.", "평소보다 오래 앉아 있었어요.", "다른 메뉴보다 먼저 나왔어요.", "집에서 먹던 것보다 많이 담겨 있었어요.", "다른 가게에 들렀다가 왔어요.", "사진으로 본 것과 달리 뚜껑이 있었어요.")
BANNED = ("동네에서 최고였어요.", "맛은 1위예요.", "국물이 최고예요.")
NOT_BANNED = ("최고급 그릇에 담겨 나왔어요.", "최근에 문을 열었어요.", "1인 자리가 있어요.")


def make(says, title="달빛역 국밥 먹고 온 날", conds=(), **more) -> dict:
    reply = {"title": title, "blocks": [{"kind": "text", "parts": [{"text": t, "from": [f]} for t, f in says]}]}
    with mock.patch.object(draft, "call_llm", lambda r: (copy.deepcopy(reply), {"input_tokens": 1, "output_tokens": 1})), \
            mock.patch.object(draft.own_text, "_ask", side_effect=RuntimeError("AI 없음")):
        return draft.make({"version": "0.4", "campaign_type": "방문형", "conditions": list(conds)}, None, product="달빛국밥", **more)


def said(d: dict) -> list[str]:
    return [draft.unmark(p["text"]) for b in d["blocks"] if not b.get("fixed") for p in b.get("parts") or []]


class Examples(unittest.TestCase):
    def left(self, texts, conds=()):
        return said(make([(t, "example") for t in texts], conds=conds))

    def stay(self, texts, conds=()):      # 하나씩 봐요: 이어진 "~했어요"는 끝말이 바뀌어요
        for t in texts:
            self.assertEqual(self.left([t], conds), [t])

    def test_made_up_claims_are_taken_out(self):
        self.assertEqual(self.left((*CLAIMS, "국물이 맑았어요.")), ["국물이 맑았어요."])

    def test_ordinary_feelings_stay(self):
        self.stay(FEELINGS)

    def test_comparing_with_other_shops_is_taken_out(self):
        self.assertEqual(self.left((*VERSUS, "국물이 맑았어요.")), ["국물이 맑았어요."])

    def test_other_comparisons_stay(self):
        self.stay(NOT_VERSUS)

    def test_words_the_guide_bans_are_taken_out_only_when_the_guide_bans_them(self):
        self.assertEqual(self.left((*BANNED, "국물이 맑았어요."), CONDS), ["국물이 맑았어요."])
        self.assertEqual(self.left(BANNED), [t for t in BANNED if "1위" not in t])      # 지어낸 수("1위")는 막지 않은 가이드에서도 빼요 (2027-01-02 카티 결정)

    def test_words_that_only_look_banned_stay(self):
        self.stay(NOT_BANNED, CONDS)

    def test_a_claim_ai_says_is_from_the_guide_is_still_made_up(self):
        self.assertEqual(said(make([("통증이 없어졌어요.", "guide"), ("국물이 맑았어요.", "example")])), ["국물이 맑았어요."])

    def test_what_the_blogger_wrote_stays(self):
        memo = "통증이 없어졌어요\n다른 가게보다 진했어요\n향이 은은했어요"
        got = said(make([("통증이 없어졌어요.", "memo"), ("다른 가게보다 진했어요.", "memo"), ("향이 은은했어요.", "memo")], conds=CONDS, memo=memo))
        for s in ("통증이 없어졌어요", "다른 가게보다 진했어요", "향이 은은했어요"):
            self.assertTrue(any(s in t for t in got), (s, got))

    def test_an_answer_taken_out_as_a_claim_is_told(self):
        memo = "주름이 옅어졌어요\n향이 은은했어요"
        d = make([("주름이 옅어졌어요.", "memo"), ("향이 은은했어요.", "memo")], memo=memo)
        self.assertFalse([t for t in said(d) if "주름" in t])
        self.assertEqual([n["label"] for n in draft.answer_notes(d, {"conditions": []}, memo, "달빛국밥") if "주름" in n["note"]], ["뺀 답"])


class Titles(unittest.TestCase):
    SAYS = [("국물이 맑았어요.", "example")]

    def title(self, title, conds=CONDS, **more):
        return draft.unmark(make(self.SAYS, title, conds, **more)["title"])

    def test_a_barred_title_is_made_again_from_the_keyword(self):
        for t in ("달빛역 국밥 최고 맛집 후기", "달빛역 국밥 다른 가게보다 진한 국물", "달빛역 국밥 먹고 두통이 사라졌어요"):
            self.assertEqual(self.title(t), "달빛역 국밥 달빛국밥 후기", t)

    def test_other_titles_are_left_alone(self):
        for t in ("달빛역 국밥 최고급 그릇에 담긴 한 끼", "달빛역 국밥 생각보다 맑은 국물", "달빛역 국밥 먹고 얼룩이 사라진 식탁"):
            self.assertEqual(self.title(t), t)

    def test_only_the_barred_piece_goes_when_the_rest_reads(self):
        self.assertEqual(self.title("달빛역 국밥 먹고 온 날, 동네 최고"), "달빛역 국밥 먹고 온 날")

    def test_a_title_the_blogger_picked_is_kept(self):
        self.assertEqual(self.title("달빛역 국밥 한 그릇", reader={"title": "달빛역 국밥 최고예요"}), "달빛역 국밥 최고예요")


class LongText(unittest.TestCase):
    def test_repeated_words_end_quickly(self):
        import time
        for piece in (" ", "다른 가게", "다른 ", "근처 국밥집에서 먹던 ", "통증이 많이 ", "머리가 ", "동네동네"):
            text, start = piece * (20000 // len(piece)), time.perf_counter()
            draft.BODY_CHANGE.search(text), draft.SHOP_VERSUS.search(text)
            self.assertLess(time.perf_counter() - start, 2, piece)


if __name__ == "__main__":
    unittest.main()
