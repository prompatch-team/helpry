"""답을 얼마나 적었든 가이드 최소 글자 수를 채워요 (2026-12-29 카티 결정). 가이드와 답은 모두 지어냈어요."""
import json
import unittest
from types import SimpleNamespace
from unittest import mock

from packages.draft import draft, short

GUIDE = "모래시계 식당 체험단\n- 귤 화채는 6,000원이에요."
SAID = ["문 앞에 풍경이 달려 있었어요", "커피는 못 마셨어요", "귤 화채를 두 그릇 먹었어요"]
LONG = SAID + [f"{w} 접시에 {f} 무늬가 그려져 있었어요" for w, f in (("첫째", "토끼"), ("둘째", "거북이"), ("셋째", "올빼미"), ("넷째", "고래"), ("다섯째", "여우"), ("여섯째", "사슴"), ("일곱째", "참새"), ("여덟째", "다람쥐"), ("아홉째", "해바라기"), ("열째", "단풍잎"))]
SCENES = ["창가에 긴 의자가 놓여 있어요.", "수저통은 벽 쪽 선반에 있어요.", "번호표를 뽑고 기다리면 돼요.", "메뉴판 글씨가 큼직해요.", "겉옷은 옷걸이에 걸어 두면 돼요.", "천장에 종이 등이 매달려 있어요."]


def doc(least=None, most=None, *more):
    size = {k: v for k, v in (("min", least), ("max", most)) if v}
    return {"version": "0.4", "campaign_type": "방문형", "conditions": [*([{"id": "c1", "type": "length", "label": "글자 수", "countable": True, "params": {**size, "count_spaces": True}}] if size else []), *more]}


def run(conditions, answers, scenes, card=None, fail=False, odd=(), clock=None, takes=(0, 0, 0)):
    """(만든 초안, 채우기를 부른 요청들). 답은 그대로 쓰고, 채우기에는 scenes를 돌려줘요. odd: AI가 맞지 않는다고 고를 문장 ("끊김"이면 묻다가 끊기고, "늦음"이면 기다릴 수 있는 만큼 기다리다 끊겨요).
    clock: 가짜 시계 [초]. takes: 처음 초안, 채우기, 확인에 걸리는 초."""
    fills, clock = [], clock if clock is not None else [0]

    def fake(request):
        ask, use = request["messages"][0]["content"], {"input_tokens": 1, "output_tokens": 1}
        if request["output_config"]["format"]["schema"] is draft.OUTPUT_SCHEMA:
            assert 0 < request["within"] <= draft.FILL_UNTIL
            clock[0] += takes[0]
            return {"title": "모래시계 식당 후기", "blocks": [{"kind": "text", "parts": [{"text": s + ".", "from": ["memo"]}]} for s in answers]}, use
        if request["output_config"]["format"]["schema"] is draft.ODD_SCHEMA:
            clock[0] += request["timeout"] if odd == "늦음" else min(takes[2], request["timeout"])
            if odd == "늦음":
                raise draft.client.AIError(draft.client.AI_TIMEOUT, "오지 않았어요")
            if odd == "끊김":
                raise RuntimeError("끊겼어요")
            post = json.loads(ask[ask.index("<post>\n", ask.index("</memo>")) + 7:ask.rindex("\n</post>")])
            return {"found": [{"why": "", "kind": "어긋남", "n": x["n"]} for x in post if x["text"] in odd]}, use
        if "[채우기]" not in ask:
            return {"paragraphs": []}, use
        fills.append(ask)
        assert 0 < request["timeout"] <= draft.FILL_UNTIL
        clock[0] += min(takes[1], request["timeout"])
        if fail:
            raise RuntimeError("끊겼어요")
        return {"paragraphs": [{"after": 0, "parts": [{"text": t, "from": [by]}]} for t, by in (s if isinstance(s, tuple) else (s, "example") for s in scenes)]}, use

    with mock.patch.object(draft, "call_llm", fake), mock.patch.object(draft.own_text, "Hand", Quiet), \
            mock.patch.object(draft, "time", SimpleNamespace(monotonic=lambda: clock[0])):
        return draft.make(conditions, card, memo="\n".join(answers), product="모래시계 식당", guide_text=GUIDE), fills


class Quiet(draft.own_text.Hand):
    """긴 답을 다듬는 AI는 부르지 않아요."""
    def ask(self, *a, **k):
        return {}


def take_out(d, text):
    for b in d["blocks"]:
        b["parts"] = [p for p in b.get("parts") or [] if draft.unmark(p["text"]) != text]


parts = lambda d: [p for b in d["blocks"] if b["kind"] == "text" and not b.get("fixed") for p in b["parts"]]
size = lambda d, c: draft.body_chars(d, c).chars_with_spaces
mine = lambda d: [p["text"] for p in parts(d) if p["from"] == ["memo"] and not p["example"]]


class TwoHalves(unittest.TestCase):
    """채우기를 둘로 나눠 받아서 겹친 이야기와 한글로 쓴 지어낸 수 (2027-01-01 카티 결정). 글은 모두 지어냈어요."""

    def left(self, *said, conditions=None):
        made = {"title": "", "blocks": [{"kind": "text", "text": " ".join(x), "parts": [{"text": draft.EXAMPLE_MARK + s, "from": ["example"], "example": True} for s in x]} for x in said]}
        draft.drop_same(made, conditions or {"conditions": []})
        return [[p["text"][len(draft.EXAMPLE_MARK):] for p in b["parts"]] for b in made["blocks"]]

    def test_a_choice_and_the_same_deed_are_told_once(self):
        first, plain = "차림표를 보다가 메밀국수로 정했어요.", "그릇이 묵직해서 두 손으로 들었어요."
        self.assertEqual(self.left([first, plain], ["대표 메뉴라서 그걸 먼저 고르기로 했어요."], ["남색과 밤색 중에 밤색을 골랐어요."]), [[first, plain], [], []])
        for a, b in (("국수가 나오자 국물 색부터 살펴봤어요.", "그릇을 당겨서 국물부터 한 숟갈 떠서 맛봤어요."), ("본체를 받침대에 올렸다가 내려 봤습니다.", "본체를 받침대에 올려 두고 단추를 찾아봤습니다."),
                     ("흙 가운데를 잡는 데 힘이 들어갔어요.", "한가운데를 잡을 때 손이 떨렸어요.")):
            self.assertEqual(self.left([a, plain], [b]), [[a, plain], []], b)

    def test_another_thing_another_deed_or_advice_stays(self):
        for a, b in (("본체를 받침대에서 떼어 봤습니다.", "본체를 한참 들여다봤습니다."), ("국물부터 맛봤어요.", "면부터 건져 먹었어요."), ("보관 자리를 고정했어요.", "그릇을 골랐어요."),
                     ("높이를 먼저 보면 됩니다.", "자리마다 높이를 보면 됩니다.")):
            self.assertEqual(self.left([a], [b]), [[a], [b]])

    def test_it_stays_when_the_guide_needs_it_or_the_next_line_leans_on_it(self):
        a, b = "차림표를 보다가 메밀국수로 정했어요.", "국물이 궁금해서 온메밀로 정했어요."
        least = {"conditions": [{"id": "c1", "type": "length", "label": "글자 수", "countable": True, "params": {"min": 30}}]}
        word = {"conditions": [{"id": "c1", "type": "keyword_count", "label": "키워드", "countable": True, "params": {"keywords": ["온메밀"], "min": 1, "pick": "any", "scope": "body"}}]}
        for doc_ in (least, word):
            self.assertEqual(self.left([a], [b], conditions=doc_), [[a], [b]])
        self.assertEqual(self.left([a], [b, "그래도 냉메밀이 아른거렸어요."]), [[a], [b, "그래도 냉메밀이 아른거렸어요."]])

    def test_a_guide_fact_told_once_stays(self):
        """겹친 [예시]와 남는 [예시]를 뺄 때 글에 한 번뿐인 가이드 사실은 남겨요 (2027-01-01 카티 결정)."""
        guide = "[매장 소개]\n메밀전은 매일 가게에서 부침\n걸이 있음 (나사는 들어 있지 않음)"
        fact, hook, plain = "메밀전은 매일 가게에서 부친다고 해요.", "현관 선반에는 걸이가 달려 있고 나사는 들어 있지 않아요.", "그릇이 묵직해서 두 손으로 들었어요."
        block = lambda *said: {"kind": "text", "text": " ".join(said), "parts": [{"text": draft.EXAMPLE_MARK + s, "from": ["example"], "example": True} for s in said]}
        said = lambda d: [draft.unmark(p["text"]) for b in d["blocks"] for p in b["parts"]]
        made = {"title": "", "blocks": [block(plain, fact), block(hook)]}
        draft.drop_extra(made, {"conditions": []}, set(), guide)
        self.assertEqual(said(made), [fact, hook])
        made = {"title": "", "blocks": [block(plain, fact), block("메밀전은 가게에서 매일 부쳐요.")]}      # 두 번 말한 사실은 하나만 남아요
        draft.drop_extra(made, {"conditions": []}, set(), guide)
        self.assertEqual(said(made), [fact])
        for other in ("메밀전은 매일 가게에서 부치고 국물은 사흘 끓여요.", "걸이가 달려 있고 나사도 들어 있어요."):      # 지어낸 말이 섞였거나 사실과 반대면 가이드 사실이 아니에요
            self.assertFalse(draft.tells_new_fact(other, [], guide), other)
        top = {"conditions": [{"id": "c1", "type": "length", "label": "글자 수", "countable": True, "params": {"max": 50, "count_spaces": True}}]}      # 최대를 넘으면 [예시]부터
        made = draft.fit_max(draft.count({"title": "", "blocks": [block(plain, fact), block("창가 쪽이 밝아서 거기 앉았어요.")]}), top, None, guide)
        self.assertIn(fact, said(made))
        self.assertLess(len(said(made)), 3)

    def test_a_spelled_out_number_needs_a_source(self):
        source = "담장 한 바퀴 5분, 조명 2종, 이용 10~15분. 세 번 저었어요. 닷새 썼어요"
        for made in ("돌아오는 데 육 분쯤 걸렸어요.", "두어 번 흔들어 봤어요.", "한두 시간 더 말렸어요.", "한 달쯤 지났어요.", "아홉 번을 세어 봤어요.", "이틀 뒤에 다시 열었어요.", "삼십 분쯤 기다렸어요."):
            self.assertTrue(short.made_counts(made, source), made)
        for fine in ("오 분쯤 걸렸어요.", "두 가지 조명이 있어요.", "십 분쯤 앉아 있었어요.", "3번 저었어요.", "닷새째예요.", "한 번 더 봤어요.", "한 입 먹었어요.", "하나를 집었어요.", "두 번째 입이 더 좋았어요.", "두 손으로 들었어요.",
                     "짐은 구석에 뒀어요.", "이곳이에요.", "이번에는 앉아 봤어요.", "신발을 벗어 둘 자리예요.", "천장이 높아요.", "하루 이틀 쓸 물건이 아니에요.", "한 조각씩 먹었어요."):
            self.assertEqual(short.made_counts(fine, source), [], fine)
        new = [{"kind": "text", "text": "", "parts": [{"text": s, "from": ["example"], "example": True} for s in ("담을 따라 육 분쯤 걸었어요.", "문고리가 반들반들했어요.")]}]
        self.assertEqual(draft.sift(new, [], None, "", {"conditions": []}, guide_text=source), ["담을 따라 육 분쯤 걸었어요."])


class Fill(unittest.TestCase):
    def test_the_phrases_to_avoid_go_with_every_fill(self):
        _, fills = run(doc(3000), LONG, SCENES)
        self.assertTrue(fills)
        for ask in fills:
            self.assertIn("생각이 들었", ask.split("<avoid_phrases>")[1].split("</avoid_phrases>")[0])
            self.assertNotIn("생각이 들", ask.split("</avoid_phrases>")[1])              # 지시문이 그 말을 시키지 않아요
            self.assertNotIn("다음에는", ask)                                            # "다음에는 ~싶어요"로 끝나는 글이 많아서 그 보기도 뺐어요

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
        wrong = [("커피를 마셨어요.", "example"), ("귤 화채를 세 그릇 먹었어요.", "example"), ("귤 화채를 두 그릇 먹었어요.", "memo"), ("문 앞에 풍경이 달려 있었어요.", "example"), ("주차비는 ○○이에요.", "example"), ("창가로 햇빛이 들어와요.", "example"), ("친구와 앉기 좋아요.", "example"), ("직원이 물을 가져다 줘요.", "example"), ("화채가 인기라고 해요.", "example"), ("더위가 한결 나아져요.", "example"), ("수저를 꺼내 닦았어요.", "example")]
        got, _ = run(doc(least), LONG, [*wrong, *((s, "memo") for s in SCENES)])
        said = [draft.unmark(p["text"]) for p in parts(got)]
        self.assertEqual([t for t, _ in wrong if t != "수저를 꺼내 닦았어요." and said.count(t) > (t[:-1] in SAID)], [])      # 답과 어긋나거나 되풀이한 말, 모르는 값, 날씨, 다른 사람, 남의 말, 좋아졌다는 말은 빼요
        self.assertTrue(all(p["example"] for p in parts(got) if "수저를 꺼내" in p["text"]))      # 겪은 일로 쓴 문장은 [예시]로 두어요 (2026-12-30 카티 결정)
        self.assertEqual([p["text"] for p in parts(got) if draft.unmark(p["text"]) in SCENES and not p["example"]], [])      # AI가 답에서 왔다고 해도 [예시]예요
        self.assertTrue(any(s in said for s in SCENES))
        self.assertNotIn("unknown", got)

    def test_an_example_does_not_go_against_what_was_told(self):
        told = {"비가 와서 숲길은 못 걸었어요": ["숲길에 솔방울이 떨어져 있었어요.", "햇살이 마루까지 들어왔어요."], "욕조는 이모만 썼어요. 저는 감기라 안 들어갔어요": ["욕조에 몸을 담그니 피로가 풀렸어요."],
                "들깨국수는 품절이라 못 먹었어요": ["들깨국수는 국물이 걸쭉했어요."], "공연은 늦게 가서 못 봤어요": ["북소리가 멀리까지 울렸어요."], "벽에는 안 걸었어요": ["벽에 걸어 두니 방이 달라 보였어요."],
                "보자기는 첫날 잃어버렸어요": ["보자기에 싸 두면 자리를 덜 차지해요."], "호박 찰떡은 형이 다 먹었어요. 저는 한 입도 못 먹었어요": ["호박 찰떡은 말랑해요."],
                "혼자 갔어요": ["둘이 나눠 먹기 좋았어요."], "아쉬운 건 방음이 약한 점이에요": ["방음은 나쁘지 않은 편이에요."],
                "이모와 같이 갔어요": ["이모가 다음에 또 오자고 했어요.", "이모 걸음이 가벼워 보였어요.", "모양이 살아 있었대요.", "뭐가 좋았냐고 물으니 등이라고 답함."], "세 번 가져왔어요. 물을 세 잔 마셨어요": ["물을 한 잔 마셨어요."],
                "구름이 많아서 달은 못 봤어요": ["창밖으로 별이 몇 개 보였음.", "도착하니 해가 막 넘어가는 시간이었어요."]}
        for said, wrong in told.items():
            block = [{"kind": "text", "text": "", "parts": [{"text": t, "from": ["example"], "example": True} for t in ts]} for ts in (["수저통이 옆에 놓여 있었어요."], wrong)]
            self.assertEqual((said, draft.sift(block, block, said, "모래시계 식당", doc())), (said, wrong))

    def test_a_scene_that_fits_the_answers_stays(self):
        said = "참나무는 다 떨어져서 못 봤어요. 비가 와서 지하철을 탔어요. 아쉬운 건 접시가 작은 점이에요"
        block = [{"kind": "text", "text": "", "parts": [{"text": t, "from": ["example"], "example": True}]} for t in ("공방 안에는 나무 냄새가 퍼져 있었어요.", "처음 해도 어렵지 않았어요.", "눈에 띄는 곳에 이름표가 붙어 있었어요.", "문 앞에서 확인하고 들어가면 안전해요.")]
        self.assertEqual(draft.sift(block, block, said, "모래시계 공방", doc()), [])

    def test_a_guide_fact_is_never_dropped_for_what_was_told(self):
        guide = "모래시계 식당 [방문 체험단 모집]\n\n가게 안내\n주소: 모래길 안쪽 1층\n\n제공 내역\n귤 화채 한 그릇\n\n그릇 이야기\n접시는 가게에서 직접 볶은 흙으로 만들어요\n그릇은 모두 식기세척기에 넣어도 돼요\n\n작성 조건\n글자 수 1,000자 이상\n"
        row = lambda t, by: {"kind": "text", "text": t, "parts": [{"text": t, "from": [by], "example": by == "example"}]}
        said = "아쉬운 건 접시가 작은 점이에요. 식기세척기는 없어서 못 써 봤어요"
        now = [row("접시는 가게에서 직접 볶은 흙으로 만든다고 해요.", "example")]
        self.assertEqual(draft.sift(now, now, said, "모래시계 식당", doc(), guide_text=guide), [])      # 처음 초안이 [예시]로 적은 사실도 남아요
        new = [row("그릇은 모두 식기세척기에 넣어도 돼요.", "guide"), row("접시는 가게에서 직접 볶은 흙으로 만들어요.", "guide")]
        self.assertEqual(draft.sift(new, now, said, "모래시계 식당", doc(), guide_text=guide), ["접시는 가게에서 직접 볶은 흙으로 만들어요."])      # 이미 쓴 사실만 빼요

    def test_a_story_told_on_one_line_is_not_split(self):
        answers = [*LONG, "뚜껑을 덮은 채로 데울 뻔했어요. 옆자리 손님이 말려 줬어요"]
        rows = draft.own_text.rows_of("\n".join(answers), False)
        self.assertTrue(draft.short_text.same_story("뚜껑을 덮은 채로 데울 뻔했어요.", "옆자리 손님이 말려 줬어요.", rows))
        got, _ = run(doc(size(run(doc(), answers, [])[0], doc()) + 60), answers, SCENES)
        kinds = ["답" if p["from"] == ["memo"] else "예시" for p in parts(got)]
        self.assertEqual(kinds[0], "답")                              # 첫 이야기보다 앞에 넣지 않아요
        self.assertIn("예시", kinds)
        self.assertFalse(draft.short_text.same_story("문 앞에 풍경이 달려 있었어요.", "옆자리 손님이 말려 줬어요.", rows))

    def test_a_scene_stays_in_its_place_when_an_answer_comes_late(self):
        """뒤쪽 문단이 답으로 시작한다고 앞에 넣을 장면을 그 뒤로 몰지 않아요."""
        row = lambda t, by: {"kind": "text", "text": t, "parts": [{"text": t, "from": [by], "example": by == "example"}]}
        now = {"title": "", "blocks": [row("모래시계 공방은 접시를 굽는 곳이에요.", "guide"), row("골목 끝에 문이 있어요.", "example"), row("마당에 화분이 놓여 있어요.", "example"), row("물레가 빨리 돌았어요.", "memo"), row("다음에도 가고 싶어요.", "example")]}
        more = {"paragraphs": [{"after": 1, "parts": [{"text": "담장 위로 감나무가 보여요.", "from": ["example"]}]}]}
        with mock.patch.object(draft, "call_llm", lambda request: (json.loads(json.dumps(more)), None)):
            made = draft.grow(doc(500), None, now, "물레가 빨리 돌았어요.", "모래시계 공방", GUIDE, fill=True)
        said = " / ".join(draft.unmark(b["text"]) for b in made["blocks"])
        self.assertLess(said.index("감나무"), said.index("화분이"), said)

    def test_scenes_written_after_a_place_that_was_not_visited_go_too(self):
        block = [{"kind": "text", "text": "", "parts": [{"text": "걸어서 5분 거리에 연못이 있어요.", "from": ["guide"], "example": False}, {"text": "[예시] 물고기가 천천히 헤엄치고 있었어요.", "from": ["example"], "example": True}]}]
        self.assertEqual(draft.sift(block, block, "연못은 못 가 봤어요", "", doc()), ["물고기가 천천히 헤엄치고 있었어요."])
        self.assertEqual([p["text"] for p in block[0]["parts"]], ["걸어서 5분 거리에 연못이 있어요."])

    def test_the_same_scene_is_not_filled_twice_and_the_next_ask_knows_it(self):
        plain, _ = run(doc(), LONG, SCENES)
        again = ["창가에 놓인 의자가 길어요.", "메뉴판 글씨가 큼직해서 잘 보여요."]
        got, fills = run(doc(size(plain, doc()) + 400), LONG, [SCENES[0], SCENES[3], *again])
        said = [draft.unmark(p["text"]) for p in parts(got)]
        self.assertEqual([t for t in again if t in said], [])
        self.assertEqual(len(fills), draft.FILL_TIMES + draft.STORY_TIMES)      # 모자라도 정해진 횟수까지만 불러요. 겪은 이야기는 한 번에 둘로 나눠요
        self.assertIn(again[0], fills[2][fills[2].index("<dropped>"):fills[2].index("</dropped>")])
        self.assertIn("커피", fills[0][fills[0].index("<not_done>"):fills[0].index("</not_done>")])

    def test_the_same_thing_told_with_the_same_ending_goes_and_so_does_a_repeated_fact(self):
        row = lambda t, by: {"kind": "text", "text": t, "parts": [{"text": t, "from": [by], "example": by == "example"}]}
        now = [row("켜자마자 물안개가 바로 올라왔어요.", "example"), row("상판 모서리는 둥글게 마감돼 있어요.", "guide")]
        new = [row("누우면 물안개가 은은하게 올라와요.", "example"), row("모서리를 둥글게 마감했어요.", "guide"), row("무게는 3kg이에요.", "guide")]
        self.assertEqual(draft.sift(new, now, None, "", doc()), ["누우면 물안개가 은은하게 올라와요.", "모서리를 둥글게 마감했어요."])
        self.assertEqual(new[2]["parts"][0]["from"], ["guide"])

    def test_the_first_line_that_introduces_the_place_stays(self):
        """소개 줄이 뒤의 답과 비슷하다고 빼면 첫 문단에 [예시] 한 줄만 남아요. 뒤에서 같은 말을 되풀이한 [예시]는 전처럼 빼요."""
        mark = lambda t: {"text": draft.EXAMPLE_MARK + t, "from": ["example"], "example": True}
        block = lambda *ps: {"kind": "text", "text": " ".join(p["text"] for p in ps), "parts": list(ps)}
        intro, more, again = "모래시계 식당에서 귤 화채를 골라 한 그릇 먹어 보니 상큼했어요.", "보리차도 같이 시켰어요.", "귤 화채를 한 그릇 먹어 보니 상큼했어요."
        told = {"text": "귤 화채를 한 그릇 먹으니 상큼했어요.", "from": ["memo"], "example": False}
        hello = {"text": "안녕하세요. 모카예요.", "from": ["style"], "example": False}
        for head in ([], [block(hello)]):
            blocks = [*head, block(mark(intro), mark(more)), block(told, mark(again))]
            gone = draft.sift(blocks, blocks, told["text"], "모래시계 식당", doc(500), guide_text=GUIDE)
            self.assertEqual(gone, [again])
            self.assertEqual([draft.unmark(p["text"]) for p in blocks[len(head)]["parts"]], [intro, more])
        blocks = [block(mark(intro), told)]
        self.assertEqual(draft.sift(blocks, blocks, told["text"], "모래시계 식당", doc(500), guide_text=GUIDE), [intro])      # 같은 장면이 바로 옆에 있으면 한 번만
        blocks = [block(mark("모래시계 식당은 커피를 마시며 쉬는 곳이에요."), mark(more))]
        self.assertEqual(len(draft.sift(blocks, blocks, "커피는 못 마셨어요", "모래시계 식당", doc(500), guide_text=GUIDE)), 1)      # 답과 어긋나는 소개는 빼요

    def test_an_example_the_ai_finds_wrong_goes_but_facts_and_answers_stay(self):
        """맞지 않는다고 고른 문장도 [예시]만 빼고 다시 채워요. 가이드 사실과 적은 답은 골라도 그대로예요 (2026-12-30 카티 결정)."""
        fact, scenes = "귤 화채는 6,000원이에요.", SCENES
        got, fills = run(doc(500), LONG, [(fact, "guide"), *scenes], odd=(scenes[0], fact, LONG[0] + "."))
        texts = [draft.unmark(p["text"]) for p in parts(got)]
        self.assertNotIn(scenes[0], texts)
        self.assertIn(fact, texts)
        self.assertEqual(sum(LONG[0] in t for t in texts), 1)
        if len(fills) > 2:
            self.assertIn(scenes[0], fills[2])
        self.assertIn(scenes[0], [draft.unmark(p["text"]) for p in parts(run(doc(500), LONG, [(fact, "guide"), *scenes], odd="끊김")[0])])      # 묻지 못하면 채운 그대로

    def test_a_guide_fact_only_this_sentence_tells_is_not_dropped(self):
        """AI가 맞지 않는다고 골라도, 글의 다른 곳에 없는 가이드 사실이면 남아요 (2026-12-30 카티 결정)."""
        guide = "너럭바위 실내 클라이밍 체험 안내\n\n이용 안내\n평일 12:00~22:30, 주말 10:00~20:00\n기기 세 대까지 연결\n다리를 세우면 높이 2단계\n\n작성 조건\n1,000자 이상"
        hours, legs, near = "평일에는 12:00부터 22:30까지 열어요.", "다리를 세우면 높이를 2단계로 바꿀 수 있습니다.", "기기는 세 대까지 등록해 둡니다."
        rest = [("주말에는 10:00부터 20:00까지예요.", "guide"), ("기기 세 대까지 연결할 수 있습니다.", "guide"), ("다리는 안 세우고 썼어요.", "memo")]

        def drop(*wrong, more=()):
            rows = [*rest, *more, *((t, "example") for t in wrong)]
            made = {"blocks": [{"kind": "text", "text": t, "parts": [{"text": t, "from": [by], "example": by == "example"}]} for t, by in rows]}
            with mock.patch.object(draft, "call_llm", lambda r: ({"found": [{"why": "", "kind": "어긋남", "n": n} for n in range(len(rows))]}, {})):
                return draft.drop_odd(made, "", guide, "claude-sonnet-5-5", 10)
        self.assertEqual(drop(hours, legs, near), [near])
        self.assertEqual(drop(hours, more=[("평일 12:00~22:30에 이용해요.", "guide")]), [hours])      # 다른 문장이 이미 말했으면 빼요
        self.assertEqual(drop(hours, "평일은 12:00~22:30이에요."), [hours])                            # 같은 사실을 말한 둘을 골랐으면 하나는 남아요
        for wrong in ("평일에는 11:00부터 22:30까지 열어요.", "다리를 세우면 높이를 3단계로 바꿀 수 있습니다.", "다리를 세워도 높이 2단계는 없어요."):
            self.assertEqual(drop(wrong), [wrong])                                                       # 숫자나 뜻이 가이드와 다르면 빼요

    def test_a_fact_paired_wrong_is_not_a_guide_fact(self):
        guide = "모래시계 식당 안내\n\n이용 안내\n포장 가능, 배달 불가\n좌석 28석, 창가 자리 6석\n평일 12:00~22:30, 주말 10:00~20:00\n\n작성 조건\n1,000자 이상"
        for right in ("평일에는 12:00부터 22:30까지 열어요.", "주말에는 10:00부터 20:00까지 열어요.", "평일에는 12:00부터 22:30까지 열고 주말에는 10:00부터 20:00까지 열어요.", "좌석은 28석이에요.", "창가 자리가 6석 있어요."):
            self.assertTrue(draft.tells_new_fact(right, [], guide), right)
        for wrong in ("포장도 배달도 가능해요.", "배달은 가능해요.", "창가 자리가 28석 있어요.", "좌석은 6석이에요.", "평일에는 10:00부터 20:00까지 열어요.", "주말에는 12:00부터 22:30까지 열어요."):
            self.assertFalse(draft.tells_new_fact(wrong, [], guide), wrong)

    def test_a_dropped_sentence_that_comes_back_is_dropped_by_code(self):
        guide = "조약돌 무선 키보드 안내\n\n제품 정보\n기기 세 대까지 연결\n다리를 세우면 높이 2단계\n\n작성 조건\n1,000자 이상"
        row = lambda t, by: {"kind": "text", "text": t, "parts": [{"text": t, "from": [by], "example": by == "example"}]}
        now, avoid = [row("기기 세 대까지 연결할 수 있습니다.", "guide")], ["기기는 세 대까지 등록해 둡니다.", "다리를 세우면 높이를 2단계로 바꿀 수 있습니다."]
        new = lambda: [row("기기는 세 대까지 등록해 둬요.", "example"), row("다리를 세우면 높이를 2단계로 바꿀 수 있어요.", "example"), row("키는 가로로 줄지어 놓여 있어요.", "example")]
        self.assertEqual(draft.sift(new(), now, None, "", doc(), guide_text=guide), [])
        self.assertEqual(draft.sift(new(), now, None, "", doc(), guide_text=guide, avoid=avoid), ["기기는 세 대까지 등록해 둬요."])      # 아직 없는 가이드 사실은 돌아와도 남아요
        hours = "평일에는 12:00부터 22:30까지 열어요."                 # 한 줄에 묶인 사실의 절반
        self.assertEqual(draft.sift([row(hours, "example")], now, None, "", doc(), guide_text=guide.replace("\n\n작성", "\n평일 12:00~22:30, 주말 10:00~20:00, 첫째 월요일 휴무\n\n작성"), avoid=[hours]), [])

    def test_a_scene_the_ai_took_out_does_not_come_back_with_the_next_fill(self):
        plain, _ = run(doc(), LONG, SCENES)
        checks = []
        with mock.patch.object(draft, "drop_odd", lambda *a: checks.append(1) or ([SCENES[0]] if len(checks) == 1 and not take_out(a[0], SCENES[0]) else [])):      # AI가 처음 한 번만 골라요
            got, fills = run(doc(size(plain, doc()) + 400), LONG, SCENES)
        self.assertGreater(len(fills), 1)
        self.assertNotIn(SCENES[0], [draft.unmark(p["text"]) for p in parts(got)])

    def test_a_late_check_still_gives_the_draft_while_the_screen_waits(self):
        """확인이 늦어도 화면이 기다리는 90초 안에 초안이 나와요. 확인하지 못한 [예시]는 빼고, 채우기 전의 초안을 돌려줘요 (2027-01-01 카티 결정. 12/30에는 확인하지 못한 것도 뒀어요)."""
        plain, _ = run(doc(), LONG, SCENES)
        c = doc(size(plain, doc()) + 40)
        for takes in ((40, 8, 0), (60, 14, 0)):                       # 둘째는 채울 시간이 확인할 시간을 빼고 7초예요
            clock = [0]
            got, fills = run(c, LONG, SCENES, odd="늦음", clock=clock, takes=takes)
            self.assertLess(clock[0], 90)
            self.assertEqual((len(fills), mine(got)), (1, mine(plain)))
            self.assertEqual([p for p in parts(got) if p["example"]], [])
            self.assertTrue(got["blocks"][0].get("fixed"))                # 협찬 줄 같은 코드의 일은 다 되어 있어요
        clock = [0]                                                   # 답이 늦게 와서 채운 것을 다 뺐는데 다시 채울 시간이 없어요
        got, fills = run(c, LONG, SCENES, odd=SCENES, clock=clock, takes=(60, 8, 20))
        self.assertLess(clock[0], 90)
        self.assertEqual((len(fills), mine(got)), (1, mine(plain)))
        self.assertEqual([p for p in parts(got) if p["example"]], [])

    def test_a_late_first_answer_is_returned_without_filling(self):
        """첫 초안이 늦게 오면 채우지 않고 그때까지의 초안을 줘요. 그래도 [예시]는 한 번 확인해요 (2027-01-01 카티 결정)."""
        plain, _ = run(doc(), LONG, SCENES)
        for first in (70, 74):
            clock, checks = [0], []
            with mock.patch.object(draft, "drop_odd", lambda *a: checks.append(a[4]) or []):
                got, fills = run(doc(size(plain, doc()) + 200), LONG, SCENES, clock=clock, takes=(first, 8, 2))
            self.assertEqual((clock[0], fills, mine(got)), (first, [], mine(plain)))
            self.assertEqual(checks, [draft.CHECK_LEAST])
            self.assertLess(first + checks[0], 90)
            self.assertTrue(got["blocks"][0].get("fixed"))

    def test_the_most_is_not_passed(self):
        plain, _ = run(doc(), LONG, SCENES)
        c = doc(size(plain, doc()) + 30, size(plain, doc()) + 60)
        got, _ = run(c, LONG, SCENES)
        self.assertTrue(c["conditions"][0]["params"]["min"] <= size(got, c) <= c["conditions"][0]["params"]["max"])

    def test_a_missing_keyword_is_asked_for_and_kept(self):
        key = {"id": "c2", "type": "keyword_count", "label": "키워드", "countable": True, "params": {"keywords": ["귤빛 골목"], "min": 1}}
        plain, _ = run(doc(), LONG, SCENES)
        c = doc(size(plain, doc()) - 10, None, key)                  # 글자 수는 찼는데 키워드가 모자라요
        got, fills = run(c, LONG, [*SCENES[:2], "귤빛 골목 끝에 우체통이 있어요.", *SCENES[2:]])
        self.assertIn(draft.STORY_KEYWORDS, fills[0])
        self.assertEqual(draft.keyword_gaps(got, c), [])
        self.assertEqual(sum(p["example"] for p in parts(got)), 1)   # 키워드가 든 문장 하나만 남아요
        _, fills = run(c, LONG, ["귤빛 골목에서 커피를 마셨어요."])      # 어긋나서 빠지면 다음에는 하나 더 부탁해요
        self.assertEqual([f'"times": {n}' in f for n, f in zip((1, 2), fills)], [True, True])

    def test_a_failed_fill_keeps_the_draft(self):
        plain, _ = run(doc(), LONG, SCENES)
        got, fills = run(doc(size(plain, doc()) + 200), LONG, SCENES, fail=True)
        self.assertEqual((len(fills), mine(got)), (2, mine(plain)))      # 둘로 나눈 요청이 모두 끊겼어요

    def test_a_large_gap_is_asked_in_two_halves(self):
        """많이 모자라면 쓸 칸을 나눠 둘을 같이 부르고, 하나가 끊기면 받은 것만 써요 (2027-01-01 카티 결정)."""
        plain, _ = run(doc(), LONG, SCENES)
        asks = lambda short: run(doc(size(plain, doc()) + short), LONG, SCENES)[1]
        for half, text in zip(draft.FILL_HALVES, asks(draft.HALF_LEAST + 50)):
            self.assertIn(half, text)
        self.assertFalse(any(h in t for t in asks(40)[:1] for h in draft.FILL_HALVES))      # 조금 모자라면 전처럼 하나예요
        para, use = lambda t: {"after": 1, "parts": [{"text": t, "from": ["example"]}]}, {"input_tokens": 1, "output_tokens": 2}

        def send(broken):
            def one(half):
                if half in broken:
                    raise TimeoutError
                return {"paragraphs": [para(f"{half}")]}, use
            return one
        both, used = draft.send_halves(send(()))
        self.assertEqual(([p["parts"][0]["text"] for p in both["paragraphs"]], used), (["0", "1"], {"input_tokens": 2, "output_tokens": 4}))
        for half in (0, 1):
            self.assertEqual(draft.send_halves(send((half,))), ({"paragraphs": [para(f"{1 - half}")]}, use))
        self.assertRaises(TimeoutError, draft.send_halves, send((0, 1)))

    def test_a_filled_line_does_not_pick_another_best(self):
        """답에서 제일을 꼽았으면 채운 [예시]가 다른 것을 꼽지 않아요 (2027-01-01)."""
        row = lambda: [{"kind": "text", "text": "", "parts": [{"text": "가장 오래 기억에 남는 건 창가 자리예요.", "from": ["example"], "example": True}]}]
        for memo, gone in (("귤 화채가 제일 기억에 남아요", 1), ("귤 화채를 먹었어요", 0)):
            self.assertEqual(len(draft.sift(row(), [], memo, "", doc())), gone, memo)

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
        for line in ("1. 창가 자리와 화채", "2) 귤 화채", "그릇에 담은 모습", "화채 이야기"):
            self.assertIsNotNone(draft.TOPIC_LINE.fullmatch(line), line)


if __name__ == "__main__":
    unittest.main()
