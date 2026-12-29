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

    def test_an_example_does_not_go_against_what_was_told(self):
        told = {"비가 와서 숲길은 못 걸었어요": ["숲길에 솔방울이 떨어져 있었어요.", "산책하는 사람이 눈에 띄었어요.", "햇살이 마루까지 들어왔어요."],
                "욕조는 이모만 썼어요. 저는 감기라 안 들어갔어요": ["욕조에 몸을 담그니 피로가 풀렸어요."],
                "들깨국수는 품절이라 못 먹었어요": ["들깨국수는 국물이 걸쭉했어요."], "바람이 하나도 없었어요": ["들판 곳곳에 억새가 흔들리고 있었어요."], "제 방은 좁아서 못 놨어요": ["현관에서 방까지 들고 오기 괜찮았어요.", "밝은 방이라 잘 어울렸어요."], "높이는 62cm로만 썼어요": ["쓸 때마다 높이가 달라져서 재미있었어요."],
                "공연은 늦게 가서 못 봤어요": ["북소리가 멀리까지 울렸어요."], "벽에는 안 걸었어요": ["벽에 걸어 두니 방이 달라 보였어요."],
                "혼자 갔어요": ["둘이 나눠 먹기 좋았어요."], "아쉬운 건 방음이 약한 점이에요": ["방음은 나쁘지 않은 편이에요."],
                "이모와 같이 갔어요": ["이모가 다음에 또 오자고 했어요.", "이모 걸음이 가벼워 보였어요.", "모양이 살아 있었대요.", "그 모습에 기분이 좋아졌어요.", "그래도 금방 잠들었어요.", "사진을 찍어 가도 되냐고 물었어요."], "세 번 가져왔어요. 물을 세 잔 마셨어요": ["물을 한 잔 마셨어요."],
                "해가 진 다음에 갔어요": ["나무 그늘이 시원했어요.", "도착하니 해가 막 넘어가는 시간이었어요."]}
        for said, wrong in told.items():
            rows = draft.own_text.rows_of(said, False)
            block = [{"kind": "text", "text": "", "parts": [{"text": t, "from": ["example"], "example": True} for t in ts]} for ts in (["수저통이 옆에 놓여 있었어요."], wrong)]
            self.assertEqual((said, draft.sift(block, block, said, "모래시계 식당", doc())), (said, wrong))
            self.assertTrue(all(draft.short_text.held_back(r["said"]) for r in rows if "못" in r["said"] or "안 " in r["said"]))

    def test_a_scene_that_fits_the_answers_stays(self):
        said = "참나무는 다 떨어져서 못 봤어요. 비가 와서 지하철을 탔어요. 아쉬운 건 방음이 약한 점이에요"
        block = [{"kind": "text", "text": "", "parts": [{"text": t, "from": ["example"], "example": True}]} for t in ("공방 안에는 나무 냄새가 퍼져 있었어요.", "처음 해도 어렵지 않았어요.", "바닥이 따뜻해서 앉자마자 누웠어요.", "처마 끝에서 빗물이 떨어졌어요.")]
        self.assertEqual(draft.sift(block, block, said, "모래시계 공방", doc()), [])

    def test_scenes_written_after_a_place_that_was_not_visited_go_too(self):
        block = [{"kind": "text", "text": "", "parts": [{"text": "걸어서 5분 거리에 연못이 있어요.", "from": ["guide"], "example": False}, {"text": "[예시] 물고기가 천천히 헤엄치고 있었어요.", "from": ["example"], "example": True}]}]
        self.assertEqual(draft.sift(block, block, "연못은 못 가 봤어요", "", doc()), ["물고기가 천천히 헤엄치고 있었어요."])
        self.assertEqual([p["text"] for p in block[0]["parts"]], ["걸어서 5분 거리에 연못이 있어요."])

    def test_the_same_scene_is_not_filled_twice_and_the_next_ask_knows_it(self):
        plain, _ = run(doc(), LONG, SCENES)
        again = ["창가로 햇빛이 길게 들어오는 자리예요.", "메뉴판 글씨가 큼직해서 보기 편했어요."]
        got, fills = run(doc(size(plain, doc()) + 400), LONG, [SCENES[0], SCENES[3], *again])
        said = [draft.unmark(p["text"]) for p in parts(got)]
        self.assertEqual([t for t in again if t in said], [])
        self.assertEqual(len(fills), draft.FILL_TIMES)                # 모자라도 정해진 횟수까지만 불러요
        self.assertIn(again[0], fills[1][fills[1].index("<dropped>"):fills[1].index("</dropped>")])
        self.assertIn("커피는 못 마셨어요", fills[0][fills[0].index("<not_done>"):fills[0].index("</not_done>")])

    def test_the_same_thing_told_with_the_same_ending_goes_and_so_does_a_repeated_fact(self):
        row = lambda t, by: {"kind": "text", "text": t, "parts": [{"text": t, "from": [by], "example": by == "example"}]}
        now = [row("켜자마자 물안개가 바로 올라왔어요.", "example"), row("상판 모서리는 둥글게 마감돼 있어요.", "guide")]
        new = [row("누우면 물안개가 은은하게 올라왔어요.", "example"), row("모서리를 둥글게 마감했어요.", "guide"), row("무게는 3kg이에요.", "guide")]
        self.assertEqual(draft.sift(new, now, None, "", doc()), ["누우면 물안개가 은은하게 올라왔어요.", "모서리를 둥글게 마감했어요."])
        self.assertEqual(new[2]["parts"][0]["from"], ["guide"])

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
        _, fills = run(c, LONG, ["귤빛 골목에서 커피를 마셨어요."])      # 어긋나서 빠지면 다음에는 하나 더 부탁해요
        self.assertEqual([f'"times": {n}' in f for n, f in zip((1, 2), fills)], [True, True])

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
