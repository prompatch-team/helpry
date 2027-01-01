"""초안이 가이드 최대를 넘지 않는지 (2026-12-29). 가이드, 답, AI 답은 모두 지어낸 것이고 AI를 부르지 않아요."""
import json
import unittest
from unittest import mock

from packages.checker import engine
from packages.draft import draft
from tests.draft.test_draft import block, cond, part

KW = "솔길동 카페"
MUST = "주차는 건물 뒤편에 할 수 있어요."


def made(answer, conditions, memo=None):
    with mock.patch.object(draft, "call_llm", lambda request: (json.loads(json.dumps(answer)), None)):
        out = draft.make(conditions, None, memo=memo)
    results = engine.check(conditions, draft.to_request(out, conditions=conditions))["results"]
    return out, {r["condition_id"]: r for r in results}


def text(out):
    return "\n".join(b["text"] for b in out["blocks"])


def answer(paragraphs=12, keyword_in=(), photos=0):
    blocks = [block("text", part(f"{KW + '에서 ' if i in keyword_in else ''}{i}번째 자리에서 창밖을 오래 바라봤어요.", "example"), part(f"따뜻한 잔을 {i}번 들었다 놓으며 천천히 쉬었어요.", "example")) for i in range(1, paragraphs + 1)]
    return {"title": f"{KW} 다녀온 날", "blocks": blocks + [block("photo", part(f"장면 {i}", "example")) for i in range(photos)]}


class FitMax(unittest.TestCase):
    def test_length_top_with_required_things_kept(self):
        doc = {"version": "0.5", "conditions": [cond("c1", "length", min=300, max=400, count_spaces=True), cond("c2", "keyword_count", keywords=[KW], pick="any", scope="body", min=2, max=3),
                                                cond("c3", "required_phrase", phrase=MUST, scope="body")]}
        out, got = made(answer(30, keyword_in=(5, 9, 20, 28)), doc)
        self.assertEqual({k: v["status"] for k, v in got.items()}, {"c1": "kept", "c2": "kept", "c3": "kept"}, got)
        self.assertIn(MUST, text(out))

    def test_only_a_top(self):
        doc = {"version": "0.5", "conditions": [cond("c1", "length", max=500, count_spaces=None), cond("c2", "keyword_count", keywords=[KW], pick="any", scope="body", max=2)]}
        out, got = made(answer(40, keyword_in=range(1, 9)), doc)
        self.assertEqual({k: v["status"] for k, v in got.items()}, {"c1": "kept", "c2": "kept"}, got)
        self.assertLessEqual(draft.goal_chars(doc), 375)

    def test_the_answers_are_never_cut(self):
        memo = "창가 자리에서 호수가 보였어요.\n직원분이 담요를 가져다줬어요."
        doc = {"version": "0.5", "conditions": [cond("c1", "length", max=300, count_spaces=True)]}
        rows = answer(20)
        rows["blocks"].insert(9, block("text", part("창가 자리에서 호수가 보였어요.", "memo"), part("직원분이 담요를 가져다줬어요.", "memo")))
        out, _ = made(rows, doc, memo)
        for line in ("창가 자리에서 호수가 보이더라고요.", "직원분이 담요를 가져다줬어요."):      # 이어진 "~했어요"라서 본 것의 끝말만 바뀌어요 (2027-01-01)
            self.assertIn(line, text(out))

    def test_an_answer_told_in_other_words_is_not_cut_either(self):
        memo = "점심에는 자리가 금방 차서 열두 시 전에 가는 게 좋겠어요."
        rows = answer(20)
        rows["blocks"].insert(15, block("text", part("점심에는 자리가 금방 차서 열두 시 전에 도착하는 편이 낫겠더라고요.", "example")))
        out, _ = made(rows, {"version": "0.5", "conditions": [cond("c1", "length", max=300, count_spaces=True)]}, memo)
        self.assertIn("자리가 금방 차서", text(out))

    def test_words_that_were_not_chosen_are_left_alone(self):
        """3개 중 2개를 골라 2~3번: 고른 둘이 맞으면 안 고른 "디저트"가 든 문장을 빼지 않아요. 긴 키워드 안의 "라떼"도 또 세지 않아요."""
        words = ["호두 라떼", "라떼", "디저트"]
        body = [f"{w}를 {i}번째로 떠올리며 창밖을 바라봤어요." for i, w in enumerate(["호두 라떼"] * 2 + ["라떼"] * 2 + ["디저트"] * 6, 1)]
        rows = {"title": "다녀온 날", "blocks": [block("text", part(s, "example"), part(f"그날은 {i}시까지 천천히 쉬었어요.", "example")) for i, s in enumerate(body, 1)]}
        doc = {"version": "0.5", "conditions": [cond("c1", "keyword_count", keywords=words, pick=2, scope="body", min=2, max=3)]}
        self.assertEqual(text(draft.fit_max(draft.count({"title": rows["title"], "blocks": [{**b, "text": " ".join(p["text"] for p in b["parts"])} for b in rows["blocks"]]}), doc)).count("디저트"), 6)
        out, got = made(rows, doc)
        self.assertEqual(got["c1"]["status"], "kept", got)

    def test_never_below_the_bottom(self):
        doc = {"version": "0.5", "conditions": [cond("c1", "length", min=380, max=400, count_spaces=True)]}
        for n in range(8, 16):
            _, got = made(answer(n), doc)
            if n >= 12:
                self.assertGreaterEqual(got["c1"]["actual"], 380, n)

    def test_photo_places(self):
        for p, want in (({"max": 4}, 4), ({"min": 6, "max": 9}, 6), ({"min": 6}, 6)):
            out, got = made(answer(12, photos=20), {"version": "0.5", "conditions": [cond("c1", "photo_count", **p)]})
            self.assertEqual((sum(b["kind"] == "photo" for b in out["blocks"]), got["c1"]["status"]), (want, "kept"), p)
        menu = {"version": "0.5", "conditions": [cond("c1", "photo_count", max=3), cond("c2", "photo_count", countable=False, min=1, subject="메뉴판")]}
        rows = answer(12, photos=8)
        rows["blocks"].append(block("photo", part("메뉴판", "example")))
        out, _ = made(rows, menu)
        photos = [b["text"] for b in out["blocks"] if b["kind"] == "photo"]
        self.assertEqual((len(photos), any("메뉴판" in t for t in photos)), (3, True), photos)

    def test_at_least_makes_the_same_request_as_before(self):
        doc = {"version": "0.5", "conditions": [cond("c1", "length", min=1000), cond("c2", "keyword_count", keywords=[KW], pick="any", min=3)]}
        self.assertNotIn("[최대]", draft.build_request(doc, None)["messages"][0]["content"])
        doc["conditions"][1]["params"]["max"] = 5
        self.assertIn(f'"{KW}": 5번', draft.build_request(doc, None)["messages"][0]["content"])

    def test_two_of_three(self):
        words = ["가나다", "라마바", "사아자"]
        doc = {"version": "0.5", "conditions": [cond("c1", "title_keyword", keywords=words, pick=2), cond("c2", "hashtag", tags=["#" + w for w in words], pick=2)]}
        out, got = made({**answer(6), "title": "가나다 다녀온 날"}, doc)
        self.assertEqual([got[c]["status"] for c in ("c1", "c2")], ["kept", "kept"], out["title"])
        self.assertEqual(sum("#" + w in text(out) for w in words), 2)


if __name__ == "__main__":
    unittest.main()
