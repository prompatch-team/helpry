"""답을 얼마나 적었든 가이드 최소 글자 수를 채워요 (2026-12-29 카티 결정). 가이드와 답은 모두 지어냈어요."""
import json
import unittest
from unittest import mock

from packages.draft import draft

GUIDE = "모래시계 식당 체험단\n- 귤 화채는 6,000원이에요."
SAID = ["문 앞에 풍경이 달려 있었어요", "커피는 못 마셨어요", "귤 화채를 두 그릇 먹었어요"]
LONG = SAID + [f"{w} 접시에 {f} 무늬가 그려져 있었어요" for w, f in (("첫째", "토끼"), ("둘째", "거북이"), ("셋째", "올빼미"), ("넷째", "고래"), ("다섯째", "여우"), ("여섯째", "사슴"), ("일곱째", "참새"), ("여덟째", "다람쥐"), ("아홉째", "해바라기"), ("열째", "단풍잎"))]
SCENES = ["창가로 햇빛이 길게 들어왔어요.", "수저통이 벽 쪽에 놓여 있었어요.", "골목이 한산해서 걷기 편했어요.", "메뉴판 글씨가 큼직했어요.", "의자를 당길 때 소리가 작았어요.", "천장에 종이 등이 매달려 있었어요."]


def doc(least=None, most=None, *more):
    size = {k: v for k, v in (("min", least), ("max", most)) if v}
    return {"version": "0.4", "campaign_type": "방문형", "conditions": [*([{"id": "c1", "type": "length", "label": "글자 수", "countable": True, "params": {**size, "count_spaces": True}}] if size else []), *more]}


def run(conditions, answers, scenes, card=None, fail=False):
    """(만든 초안, 채우기를 부른 요청들). 답은 그대로 쓰고, 채우기에는 scenes를 돌려줘요."""
    fills = []

    def fake(request):
        ask, use = request["messages"][0]["content"], {"input_tokens": 1, "output_tokens": 1}
        if request["output_config"]["format"]["schema"] is draft.OUTPUT_SCHEMA:
            return {"title": "모래시계 식당 후기", "blocks": [{"kind": "text", "parts": [{"text": s + ".", "from": ["memo"]}]} for s in answers]}, use
        if "[채우기]" not in ask:
            return {"paragraphs": []}, use
        fills.append(ask)
        assert 0 < request["timeout"] <= draft.FILL_UNTIL
        if fail:
            raise RuntimeError("끊겼어요")
        return {"paragraphs": [{"after": 0, "parts": [{"text": t, "from": [by]}]} for t, by in (s if isinstance(s, tuple) else (s, "example") for s in scenes)]}, use

    with mock.patch.object(draft, "call_llm", fake), mock.patch.object(draft.own_text, "Hand", Quiet):
        return draft.make(conditions, card, memo="\n".join(answers), product="모래시계 식당", guide_text=GUIDE), fills


class Quiet(draft.own_text.Hand):
    """긴 답을 다듬는 AI는 부르지 않아요."""
    def ask(self, *a, **k):
        return {}


parts = lambda d: [p for b in d["blocks"] if b["kind"] == "text" and not b.get("fixed") for p in b["parts"]]
size = lambda d, c: draft.body_chars(d, c).chars_with_spaces
mine = lambda d: [p["text"] for p in parts(d) if p["from"] == ["memo"] and not p["example"]]


class Fill(unittest.TestCase):
    def test_a_long_answer_reaches_the_least_and_keeps_every_answer(self):
        plain, none = run(doc(), LONG, SCENES)
        self.assertEqual(none, [])                                   # 가이드에 최소가 없으면 채우지 않아요
        self.assertEqual([p for p in parts(plain) if p["example"]], [])
        least = size(plain, doc()) + 40
        got, fills = run(doc(least), LONG, SCENES)
        self.assertEqual(len(fills), 1)
        self.assertGreaterEqual(size(got, doc(least)), least)
        self.assertEqual(mine(got), mine(plain))                      # 적은 문장과 차례 그대로
        new = [p for p in parts(got) if p["text"] not in {q["text"] for q in parts(plain)}]
        self.assertTrue(new and all(p["example"] and p["text"].startswith(draft.EXAMPLE_MARK) for p in new))
        self.assertLess(len(new), len(SCENES))                       # 필요한 것보다 많이 채우지 않아요

    def test_a_filled_sentence_is_never_the_bloggers_word(self):
        plain, _ = run(doc(), LONG, SCENES)
        least = size(plain, doc()) + 90
        wrong = [("커피를 마셨어요.", "example"), ("귤 화채를 세 그릇 먹었어요.", "example"), ("귤 화채를 두 그릇 먹었어요.", "memo"), ("문 앞에 풍경이 달려 있었어요.", "example"), ("주차비는 ○○이에요.", "example")]
        got, _ = run(doc(least), LONG, [*wrong, *((s, "memo") for s in SCENES)])
        said = [draft.unmark(p["text"]) for p in parts(got)]
        self.assertEqual([t for t, _ in wrong if said.count(t) > (t[:-1] in SAID)], [])      # 답과 어긋나거나 되풀이한 말, 모르는 값은 빼요
        self.assertEqual([p["text"] for p in parts(got) if draft.unmark(p["text"]) in SCENES and not p["example"]], [])      # AI가 답에서 왔다고 해도 [예시]예요
        self.assertTrue(any(s in said for s in SCENES))
        self.assertNotIn("unknown", got)

    def test_the_most_is_not_passed(self):
        plain, _ = run(doc(), LONG, SCENES)
        c = doc(size(plain, doc()) + 30, size(plain, doc()) + 60)
        got, _ = run(c, LONG, SCENES)
        self.assertTrue(c["conditions"][0]["params"]["min"] <= size(got, c) <= c["conditions"][0]["params"]["max"])

    def test_a_missing_keyword_is_asked_for_and_kept(self):
        key = {"id": "c2", "type": "keyword_count", "label": "키워드", "countable": True, "params": {"keywords": ["귤빛 골목"], "min": 1}}
        plain, _ = run(doc(), LONG, SCENES)
        c = doc(size(plain, doc()) - 10, None, key)                  # 글자 수는 찼는데 키워드가 모자라요
        got, fills = run(c, LONG, [*SCENES[:2], "귤빛 골목 끝에 우체통이 있었어요.", *SCENES[2:]])
        self.assertIn(draft.FILL_KEYWORDS, fills[0])
        self.assertEqual(draft.keyword_gaps(got, c), [])
        self.assertEqual(sum(p["example"] for p in parts(got)), 1)   # 키워드가 든 문장 하나만 남아요

    def test_a_failed_fill_keeps_the_draft(self):
        plain, _ = run(doc(), LONG, SCENES)
        got, fills = run(doc(size(plain, doc()) + 200), LONG, SCENES, fail=True)
        self.assertEqual((len(fills), mine(got)), (1, mine(plain)))

    def test_no_fill_starts_when_the_screen_is_about_to_stop_waiting(self):
        plain, _ = run(doc(), LONG, SCENES)
        with mock.patch.object(draft, "FILL_UNTIL", 1):
            got, fills = run(doc(size(plain, doc()) + 40), LONG, SCENES)
        self.assertEqual((fills, mine(got)), ([], mine(plain)))

    def test_a_topic_line_is_not_a_fact(self):
        facts = draft.unused_facts({"blocks": []}, "모래시계 식당\n\n매장 정보\n주차 2대\n\n꼭 써 주세요\n1. 창가 자리와 화채\n2. 주차는 2대까지 돼요")
        self.assertFalse(any("창가 자리와 화채" in f for f in facts), facts)
        self.assertTrue(any("2대" in f for f in facts), facts)
        for line in ("1. 주차 가능", "2. 무료 와이파이", "3) 예약 필수", "4. 화채는 매일 만들어요"):
            self.assertIsNone(draft.TOPIC_LINE.fullmatch(line), line)
        for line in ("1. 창가 자리와 화채", "2) 귤 화채"):
            self.assertIsNotNone(draft.TOPIC_LINE.fullmatch(line), line)


if __name__ == "__main__":
    unittest.main()
