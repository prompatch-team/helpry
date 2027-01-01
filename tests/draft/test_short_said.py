"""짧은 답(공백 빼고 200자 미만)의 뜻 지키기 (2026-12-29 카티 결정). 가이드와 답은 모두 지어냈어요. AI API를 부르지 않아요."""

import json
import re
import unittest
from unittest import mock

from packages.draft import draft, own, short
from tests.draft.test_draft import cond

GUIDE = "모래시계 식당 체험단\n- 귤 화채는 6,000원이에요."
TOLD = ("다녀온 때: 지난주", "문 앞에 풍경이 달려 있었어요")
PLAIN = {"version": "0.4", "campaign_type": "방문형", "conditions": [], "suggested_chars": 1}
TWISTED = (  # (적은 답, 뜻이 달라진 문장)
    ("한 시간 있었어요", "세 시간 있었어요."), ("세 명이 갔어요", "네 명이 갔어요."), ("석 달 전에 샀어요", "두 달 전에 샀어요."), ("일주일 써 봤어요", "이주일 써 봤어요."),
    ("커피는 못 마셨어요", "커피는 마셨어요."), ("다시 안 갈 것 같아요", "다시 갈 것 같아요."), ("줄이 없었어요", "줄이 있었어요."),
    ("집 것보다 덜 짰어요", "집 것보다 더 짰어요."), ("가끔 써요", "자주 써요."), ("조금 매웠어요", "아주 매웠어요."),
    ("친구가 밥을 사 줬어요", "친구에게 밥을 사 줬어요."), ("사장님께 귤을 드렸어요", "사장님이 귤을 주셨어요."), ("언니가 추천해 줬어요", "언니에게 추천해 줬어요."), ("이모와 갔어요", "고모와 갔어요."),
    ("점심에 갔어요", "저녁에 갔어요."), ("밥을 먹고 산책했어요", "산책하고 밥을 먹었어요."), ("국물이 식어 있었어요", "국물이 뜨거웠어요."), ("비빔국수를 시켰어요", "물국수를 시켰어요."),
    ("언니 집에 뒀어요", "제 집에 뒀어요."), ("제 방에서 써요", "동생 방에서 써요."), ("언니 집에 뒀어요", "집에 뒀어요."), ("엄마 책장 위에 뒀어요", "제 책장 위에 뒀어요."),
    ("귤 화채가 시원했어요", "귤 화채가 시원하고 달아서 두 그릇 먹었어요."), ("창가에 앉았어요", "창가에 앉아서 노을을 봤어요."),
)
SAME = (("언니 집에 뒀어요", "언니 집에 두었어요."), ("제 방에서 써요", "저는 제 방에서 써요."), ("한 시간 있었어요", "1시간 정도 있었어요."), ("커피는 못 마셨어요", "커피는 마시지 못했어요."), ("친구가 밥을 사 줬어요", "친구가 사 준 밥이에요."), ("이모와 갔어요", "이모랑 같이 다녀왔어요."), ("직원 친절", "직원분이 친절했어요."), ("지난달부터 써 봤어요", "지난달부터 써 봄."),
        ("이틀 써 봤어요", "2일 동안 써 봤어요."), ("국물이 식어 있었어요", "국물은 식어 있었어요."), ("동생한테 하나 선물했어요", "동생에게 하나 선물했어요."), ("도토리묵이 제일 맛있었어요", "제일 맛있었던 건 도토리묵이에요."))
JOINED = (("카페에 갔어요. 고양이가 있었어요", "카페에 갔는데 고양이가 있었어요."), ("카페에 감. 고양이가 있었음. 라떼 맛있었음", "카페에 갔는데 고양이가 있었고 라떼가 맛있었어요."), ("동생이 가져감. 다시 찾아옴", "동생이 가져갔다가 다시 찾아왔어요."),
          ("컵을 올려 둠. 안 흔들렸음", "컵을 올려 두었는데 흔들리지 않았어요."), ("감자전은 바삭했음. 감자전은 둘이 나눠 먹음", "감자전은 바삭했고 둘이 나눠 먹었어요."), ("안장이 낮았음. 직원이 올려 줌", "직원이 안장을 올려 줬어요."))
JOINED_WRONG = (  # (적은 답들, 이으면서 뜻이 달라진 문장): 까닭, 사람, 차례, 수, 안·못, 보탠 말, 뒤섞임
    ("맛있었음. 또 갔음", "맛있어서 또 갔어요."), ("안장이 낮았음. 직원이 올려 줌", "안장이 낮아서 직원이 올려 줬어요."), ("제가 라떼 마심. 언니가 케이크 먹음", "언니가 라떼를 마셨고 제가 케이크를 먹었어요."),
    ("카페에 감. 라떼 마심", "라떼를 마시고 카페에 갔어요."), ("라떼 두 잔 마심. 쿠키 세 개 먹음", "라떼를 세 잔 마시고 쿠키를 두 개 먹었어요."), ("물 채움. 자기 전에 켬. 아침까지 안 꺼짐", "물을 채우고 자기 전에 켰는데 아침까지 꺼졌어요."),
    ("소파에 둠. 허리에 받침", "소파에 두고 허리에 받쳤는데 편했어요."), ("감자전은 바삭했음. 김치는 매웠음", "김치는 바삭했고 감자전은 매웠어요."))
squeeze = lambda s: re.sub(r"[\s.!]", "", s)


def made(answers, *paragraphs, conditions=None, card=None):
    """AI가 paragraphs를 냈을 때의 초안 문장들. 문장은 (글자, from)이에요."""
    reply = {"title": "모래시계 식당 후기", "blocks": [{"kind": "text", "parts": [{"text": t, "from": [by]} for t, by in ps]} for ps in paragraphs]}
    with mock.patch.object(draft, "call_llm", lambda request: (json.loads(json.dumps(reply)), {"input_tokens": 1, "output_tokens": 1})):
        out = draft.make(conditions or PLAIN, card, memo="\n".join(answers), product="모래시계 식당", guide_text=GUIDE)
    return [[p for p in b["parts"] if "제공받아" not in p["text"]] for b in out["blocks"] if b.get("parts")]


flat = lambda blocks: [p["text"] for b in blocks for p in b]
OPEN = [("문 앞에 풍경이 달려 있었어요.", "memo"), ("의자가 나무로 되어 있어요.", "example")]


class ShortSaid(unittest.TestCase):
    def test_a_twisted_sentence_goes_back_to_the_answer(self):
        for said, text in TWISTED:
            self.assertTrue(short.differs(text, said), (said, text))
            for by in ("memo", "example"):
                got = flat(made([*TOLD, said], OPEN, [(text, by)]))
                self.assertNotIn(text, got)                                               # [예시] 없이는 나가지 않아요
                self.assertTrue(any(squeeze(said) in squeeze(t) for t in got if "[예시]" not in t), (said, by, got))
                self.assertIsNone(draft.last_call.failed)

    def test_the_same_words_in_another_order_are_no_example(self):
        for said, text in SAME:
            self.assertEqual(short.differs(text, said), "", (said, text))
            self.assertFalse(any("[예시]" in t and "의자" not in t for t in flat(made([*TOLD, said], OPEN, [(text, "memo")]))))

    def test_an_answer_the_ai_left_out_goes_beside_what_was_told_with_it(self):
        got = made(["다녀온 때: 지난주", "문 앞에 풍경이 달려 있었어요. 풍경 소리가 작았어요", "혼자 먹는 분께 추천해요"], OPEN, [("그럼 다음에 또 만나요!", "style")], card={"closing": "그럼 다음에 또 만나요!"})
        self.assertEqual(flat(got), ["문 앞에 풍경이 달려 있었어요.", "풍경 소리가 작았어요.", "[예시] 의자가 나무로 되어 있어요.", "지난주에 다녀왔어요.", "혼자 먹는 분께 추천해요.", "그럼 다음에 또 만나요!"])

    def test_when_and_with_whom_come_back_in_one_line(self):
        got = flat(made(["다녀온 때: 지난주", "같이 간 사람: 동생", *TOLD[1:]], [("지난주 주말에 동생과 같이 다녀와서 즐거웠어요.", "example")], OPEN))
        self.assertEqual(got[0], "동생과 같이 지난주에 다녀왔어요.")      # 때와 사람 문장은 답마다 정해진 꼴이에요 (voice.trip)
        self.assertEqual(sum("동생" in t for t in got), 1)

    def test_an_answer_split_in_two_is_already_told(self):
        got = flat(made([*TOLD, "화채를 시켰는데 얼음이 많았어요"], OPEN, [("화채를 시켰어요.", "memo"), ("얼음이 많았어요.", "memo")]))
        self.assertEqual(got[-2:], ["화채를 시켰어요.", "얼음이 많았어요."])

    def test_an_answer_that_is_no_sentence(self):
        self.assertEqual([short.sentence_of(s) for s in ("라떼 고소", "분위기 굿", "양 넉넉", "화채 얼음", "라떼 안 고소")], ["라떼가 고소했어요.", "분위기가 좋았어요.", "양이 넉넉했어요.", "", "라떼 안 고소했어요."])
        self.assertIn("라떼가 고소했어요.", flat(made([*TOLD, "라떼 고소"], OPEN, [("라떼가 진하고 고소해서 두 잔 마셨어요.", "memo")])))
        self.assertIn("라떼가 고소했어요.", flat(made([*TOLD, "라떼 고소"], OPEN, [("라떼가 고소했어요.", "memo")])))
        self.assertIn("[예시] 화채 얼음", " ".join(flat(made([*TOLD, "화채 얼음"], OPEN))))         # 확실하지 않으면 [예시]

    def test_a_sentence_that_joins_answers_stays_when_each_is_right(self):
        rows = lambda told: own.rows_of(told, False)
        for told, text in JOINED:
            self.assertTrue(short.agrees(text, rows(told)), text)
            self.assertIn(text, flat(made([*TOLD, told], OPEN, [(text, "memo")])))
            self.assertIn(text, flat(made([*TOLD, told], OPEN, [(text, "example")])))         # 적은 답만 이은 [예시]는 적은 답이에요
        for told, text in JOINED_WRONG:
            self.assertFalse(short.agrees(text, rows(told)), text)
            self.assertNotIn(text, flat(made([*TOLD, told], OPEN, [(text, "memo")])))

    def test_answers_written_as_notes_become_sentences(self):
        for said, text in (("카페에 감", "카페에 갔어요."), ("자기 전에 켬", "자기 전에 켰어요."), ("물통 안은 닦기 불편", "물통 안은 닦기가 불편했어요."), ("아직 튼튼", "아직 튼튼해요."), ("맛은 별로", "맛은 별로였어요.")):
            self.assertEqual(short.sentence_of(said), text)
        told = [*TOLD[:1], "카페에 감. 라떼 고소"]
        mixed = {"tails": [{"form": "음", "share": 0.6}, {"form": "요", "share": 0.4}], "sentence_length": {"median": 3}}
        self.assertEqual(flat(made(told, [("카페에 감. 라떼 고소.", "memo")]))[:2], ["카페에 갔어요.", "라떼가 고소했어요."])
        self.assertEqual(flat(made(told, [("카페에 감. 라떼 고소.", "memo")], card=mixed))[:2], ["카페에 갔음.", "라떼가 고소했음."])      # 섞인 카드는 가장 많은 끝으로

    def test_an_intro_with_a_note_stuck_in_or_a_made_up_reason_is_an_example(self):
        for told, line in (("물 채움. 아침까지 안 꺼짐", "물 채움 모래시계 식당은 아침까지 안 꺼졌어요."), ("허리가 덜 아팠음", "허리가 덜 아프게 해 준 모래시계 식당을 소개해요.")):
            self.assertIn("[예시] " + line, flat(made([*TOLD, told], [(line, "memo")], OPEN)))

    def test_two_choppy_answers_are_joined(self):
        told, ai = [*TOLD, "카페에 갔어요. 고양이가 있었어요. 감자전은 바삭했어요. 감자전은 둘이 나눠 먹었어요"], [("카페에 갔어요.", "memo"), ("고양이가 있었어요.", "memo"), ("감자전은 바삭했어요.", "memo"), ("감자전은 둘이 나눠 먹었어요.", "memo")]
        card = lambda n: {"tails": [{"form": "요", "share": 1}], "sentence_length": {"median": n}}
        with mock.patch.object(draft, "where_to_join", lambda rows: {n: "는데" for n, r in enumerate(rows) if r["said"] == "카페에 갔어요."}) as _:
            got = flat(made(told, OPEN, ai))
            self.assertIn("카페에 갔는데 고양이가 있었어요.", got)
            self.assertIn("감자전은 바삭하더라고요.", got)                                     # 이은 문장이 잇달아 나오지 않아요. 네 문장이 이어져서 끝말만 바뀌어요 (2027-01-01)
            self.assertIn("감자전은 바삭했고 둘이 나눠 먹었어요.", flat(made(told, OPEN, ai[2:], ai[:1], ai[1:2])))      # 같은 말로 시작하면 AI가 고르지 않아도
        with mock.patch.object(draft, "where_to_join", side_effect=ValueError):
            self.assertIn("고양이가 있었어요.", flat(made(told, OPEN, ai)))
        long = [*TOLD, "골목 끝에 있는 작은 카페에 갔어요. 창가 자리에 고양이가 앉아 있었어요"]
        with mock.patch.object(draft, "where_to_join", lambda rows: {n: "는데" for n in range(len(rows))}):
            two = [("골목 끝에 있는 작은 카페에 갔어요.", "memo"), ("창가 자리에 고양이가 앉아 있었어요.", "memo")]
            self.assertIn(two[0][0], flat(made(long, OPEN, two, card=card(9))))                 # 짧게 쓰는 카드면 길게 잇지 않아요
            self.assertIn("골목 끝에 있는 작은 카페에 갔는데 창가 자리에 고양이가 앉아 있었어요.", flat(made(long, OPEN, two, card=card(30))))

    def test_a_list_of_short_answers(self):
        self.assertEqual(flat(made(["라떼 고소했음, 직원 친절, 주차는 불편"], [("직원분이 친절했어요.", "memo"), ("의자가 나무로 되어 있어요.", "example")])),
                         ["라떼 고소했어요.", "직원분이 친절했어요.", "주차는 불편했어요.", "[예시] 의자가 나무로 되어 있어요."])

    def test_the_intro_line_keeps_the_answer_words(self):
        for line in ("문 앞에 풍경이 달려 있던 모래시계 식당이에요.", "문 앞에 풍경이 달려 있던 모래시계 식당을 소개해요."):
            self.assertEqual(flat(made(TOLD, [(line, "memo"), *OPEN]))[0], line)
        self.assertNotIn("풍경이 없는 모래시계 식당이에요.", flat(made(TOLD, [("풍경이 없는 모래시계 식당이에요.", "memo"), *OPEN])))

    def test_the_same_answer_is_not_told_twice(self):
        got = flat(made([*TOLD, "한 시간 있었어요"], OPEN, [("한 시간 있었어요.", "memo"), ("의자가 편했어요.", "example")], [("한 시간 있었어요.", "memo")]))
        self.assertEqual(sum("한 시간" in t for t in got), 1)

    def test_fixing_an_old_draft_leaves_the_sentences_alone(self):
        with mock.patch.object(short, "settle") as seen:
            old = {"title": "", "blocks": [{"kind": "text", "text": "의자가 편했어요.", "parts": [{"text": "의자가 편했어요.", "from": ["memo"], "example": False}]}]}
            with mock.patch.object(draft, "call_llm", lambda request: (json.loads(json.dumps(old)), {"input_tokens": 1, "output_tokens": 1})):
                draft.make(PLAIN, None, fix=[{"label": "글자 수", "note": "모자라요"}], previous=old, memo="\n".join(TOLD), product="모래시계 식당", guide_text=GUIDE)
        seen.assert_not_called()

    def test_a_long_run_of_clauses_stays_small(self):
        self.assertLess(len(short.pieces(" ".join(f"{a}{b}고" for a in "가나다라마바사아자차" for b in "거너더러"))), 100)

    def test_a_draft_without_periods_gets_none(self):
        got = flat(made([*TOLD, "화채는 못 먹었어요"], [("문 앞에 풍경이 달려 있었음", "memo"), ("의자가 나무로 되어 있음", "example")], [("화채는 먹었음", "memo")], card={"tails": [{"form": "음", "share": 1}]}))
        self.assertIn("화채는 못 먹었음", got)

    def test_a_harmless_example_stays_when_the_guide_minimum_needs_it(self):
        want = {**PLAIN, "conditions": [cond("n", "length", min=33, count_spaces=True)]}
        rows = own.rows_of("귤 화채가 시원했어요", False, "visit")
        for text, stays in (("귤 화채가 정말 시원하고 새콤했어요.", True), ("귤 화채가 하나도 안 시원했어요.", False)):
            parts = [{"text": t, "from": [by], "example": by == "example"} for t, by in (("귤 화채가 시원했어요.", "memo"), (text, "example"), ("의자가 나무로 되어 있고 등받이가 높아요.", "guide"))]
            it = {"title": "", "blocks": [{"kind": "text", "text": "", "parts": parts}]}
            own._sync(it)
            self.assertEqual(draft.length_short(it, want, True), 0)
            short.settle(it, rows, want, None, [])
            self.assertEqual(any(text in t for t in flat([b["parts"] for b in it["blocks"]])), stays, text)

    def test_an_example_that_follows_an_answer_moves_with_it(self):
        got = flat(made([*TOLD, "귤 화채가 시원했어요"], [("귤 화채가 시원했어요", "memo"), ("의자는 편했어요", "guide")], [("귤 화채가 정말 시원했어요", "example"), ("그래서 한 그릇을 금방 비웠어요", "example")]))
        self.assertEqual(got[:2], ["귤 화채가 시원했어요", "[예시] 그래서 한 그릇을 금방 비웠어요"])

    def test_the_downside_comes_after_the_scenes(self):
        cons = "아쉬운 건 길이 좁은 점이에요"
        got = flat(made([*TOLD, "귤 화채가 시원했어요", cons, "혼자 먹는 분께 추천해요"], [("지난주에 다녀왔어요.", "memo"), ("길이 좁았어요.", "memo"), ("그래서 천천히 걸었어요.", "example")], [("문 앞에 풍경이 달려 있었어요.", "memo")], [("귤 화채가 시원했어요.", "memo")], [("혼자 먹는 분께 추천해요.", "memo")]))
        at = {k: next(i for i, t in enumerate(got) if k in t) for k in ("아쉬운 건", "천천히 걸었어요", "시원했어요", "추천해요")}
        self.assertLess(at["시원했어요"], at["아쉬운 건"], got)
        self.assertEqual(at["천천히 걸었어요"], at["아쉬운 건"] + 1, got)
        self.assertLess(at["천천히 걸었어요"], at["추천해요"], got)

    def test_an_opening_line_keeps_no_praise_of_its_own(self):
        rows = own.rows_of("귤 화채가 시원했어요", False, "visit")
        for text, want in (("귤 화채가 시원했던 멋진 모래시계 식당이에요.", "귤 화채가 시원했던 모래시계 식당이에요."), ("시원한 귤 화채가 매력인 모래시계 식당이에요.", "[예시] 시원한 귤 화채가 매력인 모래시계 식당이에요."), ("귤 화채가 시원했던 모래시계 식당을 소개해요.", "귤 화채가 시원했던 모래시계 식당을 소개해요.")):
            it = {"title": "", "blocks": [{"kind": "text", "text": "", "parts": [{"text": text, "from": ["memo"], "example": False}]}]}
            own._sync(it)
            short.settle(it, rows, PLAIN, None, ["모래시계 식당"])
            self.assertIn(want, flat([b["parts"] for b in it["blocks"]]))

    def test_an_opening_line_that_says_since_when_is_not_said_twice(self):
        rows = own.rows_of("지난달부터 써 봤어요", False, "item")
        for text, marked in (("지난달부터 써 본 모래 텐트 얘기예요.", False), ("지난달부터 매일 밤 써 본 모래 텐트 얘기예요.", True)):
            it = {"title": "", "blocks": [{"kind": "text", "text": "", "parts": [{"text": "[예시] " + text, "from": ["example"], "example": True}]}]}
            own._sync(it)
            short.settle(it, rows, PLAIN, None, ["모래 텐트"])
            got = flat([b["parts"] for b in it["blocks"]])
            self.assertEqual(got[0].startswith("[예시]"), marked, got)
            self.assertEqual(sum("지난달부터" in t for t in got), 2 if marked else 1, got)

    def test_a_keyword_sentence_stays_as_an_example_beside_the_answer(self):
        want = {**PLAIN, "conditions": [cond("k", "keyword_count", keywords=["귤 화채"], min=1, pick="any", scope="body")]}
        got = flat(made([*TOLD, "얼음이 많아서 시원했어요"], OPEN, [("귤 화채는 얼음이 많아서 시원하고 달았어요.", "memo")], conditions=want))
        self.assertIn("얼음이 많아서 시원했어요.", got)
        self.assertTrue(any("귤 화채" in t for t in got))
        self.assertNotIn("귤 화채는 얼음이 많아서 시원하고 달았어요.", got)

    def test_doing_it_twice_changes_nothing(self):
        for said, text in TWISTED:
            rows = own.rows_of("\n".join([*TOLD, said]), False, "visit")
            it = {"title": "", "blocks": [{"kind": "text", "text": "", "parts": [{"text": t, "from": [by], "example": by == "example"} for t, by in (*OPEN, (text, "memo"))]}]}
            short.settle(it, rows, PLAIN, None, ["모래시계 식당"])
            once = json.dumps(it, ensure_ascii=False)
            short.settle(it, rows, PLAIN, None, ["모래시계 식당"])
            self.assertEqual(json.dumps(it, ensure_ascii=False), once)

    def test_the_ends_follow_the_card(self):
        card = {"tails": [{"form": "다", "share": 1}], "endings": [{"form": "니다", "share": 1}]}
        self.assertIn("화채는 못 먹었습니다.", flat(made([*TOLD, "화채는 못 먹었어요"], OPEN, [("화채는 먹었습니다.", "memo")], card=card)))

    def test_it_gives_the_draft_back_when_it_breaks(self):
        with mock.patch.object(short, "settle", side_effect=ValueError):
            got = flat(made(TOLD, OPEN))
        self.assertIn("문 앞에 풍경이 달려 있었어요.", got)
        self.assertEqual(draft.last_call.failed, ("short", "ValueError"))


class AnswerNotes(unittest.TestCase):
    """넣지 못한 답과 뺀 답을 "직접 확인할 것"에 (2026-12-29 카티 결정)."""

    def notes(self, answers, parts, **more):
        it = {"blocks": [{"kind": "text", "text": "", "parts": [{"text": t, "from": [by], "example": by == "example"} for t, by in parts]}]}
        return [(n["label"], n["note"], [p["text"] for p in n.get("places", [])]) for n in draft.answer_notes(it, {**PLAIN, **more}, "\n".join(answers), "모래시계 식당", GUIDE)]

    def test_what_was_left_out_on_purpose_and_why(self):
        got = self.notes([*TOLD, "피부가 진정됐어요. 내돈내산이에요"], [("문 앞에 풍경이 달려 있었어요.", "memo"), ("지난주에 다녀왔어요.", "memo")])
        self.assertEqual([g[:2] for g in got], [("뺀 답", f'"피부가 진정됐어요" {draft.EFFECT_OUT}'), ("뺀 답", f'"내돈내산이에요" {draft.DENIAL_OUT}')])

    def test_an_answer_that_is_not_there_shows_where_to_put_it(self):
        parts = [("문 앞에 풍경이 달려 있었어요.", "memo"), ("지난주에 다녀왔어요.", "memo")]
        self.assertEqual(self.notes([TOLD[0], TOLD[1] + ". 화채가 시원했어요"], parts), [("넣지 못한 답", '"화채가 시원했어요" 이 답은 넣지 못했어요. 누르면 넣기 좋은 자리로 가요.', ["문 앞에 풍경이 달려 있었어요."])])
        self.assertEqual(self.notes([*TOLD, "화채가 시원했어요"], parts)[0][1:], ('"화채가 시원했어요" 이 답은 넣지 못했어요. 어울리는 곳에 넣어 주세요.', []))
        self.assertEqual(self.notes([*TOLD, "화채 얼음"], [*parts, ("화채 얼음.", "example")]), [("문장으로 못 만든 답", '"화채 얼음" 이 답은 [예시]로 뒀어요. 문장으로 고쳐 주세요.', ["화채 얼음."])])

    def test_nothing_is_said_about_an_answer_that_is_there(self):
        for told, text in (("화채가 시원했어요. 두 그릇 먹었어요", "화채가 시원했는데 두 그릇 먹었어요."), ("저는 귤을 고르고 언니는 감을 골랐어요. 둘이 나눠 먹었어요", "저는 귤을 고르고 언니는 감을 골랐는데 둘이 나눠 먹었습니다."), ("문이 재밌었어요", "문이 재미있었어요.")):
            self.assertEqual(self.notes([*TOLD, told], [("문 앞에 풍경이 달려 있었어요.", "memo"), ("지난주에 다녀왔어요.", "memo"), (text, "memo")]), [], told)
        self.assertEqual(self.notes([*TOLD], [("지난주에 갔던 모래시계 식당은 문 앞에 풍경이 달려 있었어요.", "memo")]), [])      # 소개 줄에 든 답
        self.assertEqual(self.notes([*TOLD], [], campaign_type="기자단"), [])

    REWORDED = (("커피는 못마심", "커피는 못 마셨어요."), ("한 권은 동화이고 한 권은 만화책이에요", "한 권은 동화이고 한 권은 만화책입니다."), ("문 열자마자 강아지가 소리지름", "3시에 갔고 문을 열자마자 강아지가 소리를 질렀어요."),
                ("처음엔 물을 너무 많이 넣음", "처음에는 물을 너무 많이 넣었어요."), ("의자가 높아서 다리 아픔", "의자가 높아서 다리가 아팠어요."), ("세번째부턴 한번에 됨", "세 번째부터는 한 번에 됐어요."),
                ("앞 칸은 이미 찼고 한 칸만 남아 있었어요", "앞 칸은 이미 찼고 한 칸만 남아 있더라고요."), ("3년동안 한번도 안닦은거 들킴", "3년 동안 한 번도 안 닦은 걸 들켰어요."), ("가방 냄새 좀 났음", "가방 냄새가 조금 났는데 하루 뒀더니 빠졌어요."))

    def test_an_answer_with_only_its_ending_or_spacing_changed_is_there(self):
        """글에 들어간 답을 "넣지 못했어요"라고 알렸어요 (2026-12-31)."""
        parts = [("문 앞에 풍경이 달려 있었어요.", "memo"), ("지난주에 다녀왔어요.", "memo")]
        for told, text in self.REWORDED:
            self.assertEqual(self.notes([*TOLD, told], [*parts, (text, "memo")]), [], told)
        self.assertEqual(self.notes(["다녀온 때: 일요일 오전", "같이 간 사람: 동생", TOLD[1]], [parts[0], ("일요일 오전에 동생과 같이 다녀왔어요.", "memo")]), [])

    def test_an_answer_that_is_really_missing_is_still_told(self):
        """빠진 답과 뜻이 달라진 문장은 전처럼 알려요 (2026-12-31)."""
        parts = [("문 앞에 풍경이 달려 있었어요.", "memo"), ("지난주에 다녀왔어요.", "memo")]
        for told, _ in self.REWORDED:
            self.assertEqual([n[0] for n in self.notes([*TOLD, told], parts)], ["넣지 못한 답"], told)
        for told, text in (("커피는 못마심", "커피는 마셨어요."), ("커피를 마셨어요", "커피를 못 마셨어요."), ("커피를 마셨어요", "커피를 마시지 않았어요."), ("커피를 마셨어요", "친구가 커피를 마셨어요."),
                           ("커피를 마셨어요", "커피를 마시려고 했어요."), ("커피를 마셨어요", "커피를 마실 수 없었어요."), ("커피를 마셨어요", "커피를 마신 적이 없어요."), ("커피를 마셨어요", "커피를 마시다 말았어요."),
                           ("커피를 마셨어요", "커피를 마시기로 했어요."), ("커피를 마셨어요", "커피를 마실까 했어요."), ("커피를 마셨어요", "커피를 마셨으면 좋았을 거예요."), ("커피를 마셨어요", "커피를 마시고 싶었어요."),
                           ("커피를 마셨어요", "커피를 마시지는 못했어요."), ("귤을 세 개 샀어요", "귤을 두 개 샀어요."), ("앞 칸은 이미 찼어요", "뒤 칸은 이미 찼어요."), ("귤을 두 개 사서 하나는 남겼어요", "귤을 두 개 샀어요.")):
            self.assertFalse(short.told_as(told, text), (told, text))
        self.assertTrue(short.told_as("커피를 마셨어요", "커피를 마셨는데 케이크는 못 먹었어요."))      # 뒤에 이은 다른 이야기의 "못"이에요
        self.assertEqual([n[0] for n in self.notes([*TOLD, "커피를 마셨어요"], [*parts, ("커피를 마실 수 없었어요.", "memo")])], ["넣지 못한 답"])
        self.assertFalse(short.told_as("일요일 오전에 다녀왔어요", "일요일 오전에 삼촌과 같이 다녀왔어요.", "같이 간 사람: 동생"))
        self.assertEqual([n[0] for n in self.notes([*TOLD, "커피는 못마심"], [*parts, ("커피는 마셨어요.", "memo")])], ["넣지 못한 답"])

    def test_a_guide_keyword_with_an_effect_word_is_not_an_effect(self):
        doc = {"conditions": [{"id": "c1", "type": "keyword_count", "countable": True, "params": {"keywords": ["진정 크림"], "min": 1}}]}
        parts = [("진정 크림을 밤마다 듬뿍 발랐습니다.", "memo")]
        self.assertEqual(self.notes(["진정 크림을 밤마다 발랐어요"], parts, **doc), [])
        self.assertEqual([n[0] for n in self.notes(["진정 크림을 발랐더니 여드름이 가라앉았어요"], parts, **doc)], ["뺀 답"])

    def test_they_are_things_to_look_at_and_fit_the_result_shape(self):
        import json
        from pathlib import Path
        it = {"title": "", "blocks": [{"kind": "text", "text": "문 앞에 풍경이 달려 있었어요.", "parts": [{"text": "문 앞에 풍경이 달려 있었어요.", "from": ["memo"], "example": False}]}]}
        got = draft.left({"results": [], "principles": []}, it, PLAIN, "문 앞에 풍경이 달려 있었어요. 화채가 시원했어요\n내돈내산이에요", guide_text=GUIDE)
        mine = [g for g in got if g["label"] in ("뺀 답", "넣지 못한 답")]
        self.assertEqual([(g["label"], g["group"], g["status"], bool(g.get("places"))) for g in mine], [("뺀 답", "look", "hold", False), ("넣지 못한 답", "look", "hold", True)])
        shape = json.loads((Path(draft.__file__).parents[1] / "contracts" / "draft-result.schema.json").read_text(encoding="utf-8"))["properties"]["left"]["items"]
        for g in mine:
            self.assertLessEqual(set(g), set(shape["properties"]))
            self.assertLessEqual(set(shape.get("required") or []), set(g))

    def test_a_con_is_told_once(self):
        it = {"title": "", "blocks": [{"kind": "text", "text": "지난주에 다녀왔어요.", "parts": [{"text": "지난주에 다녀왔어요.", "from": ["memo"]}]}]}
        got = draft.left({"results": [], "principles": []}, it, PLAIN, "지난주에 다녀왔어요\n아쉬운 건 문이 좁은 점이에요", guide_text=GUIDE)
        self.assertEqual([g["label"] for g in got if "문이 좁은" in g["note"]], ["메모의 아쉬운 점"])


class WhoToWhom(unittest.TestCase):
    PAIRS = (("사장님이 귤을 주시던 모래시계 식당이에요.", "사장님께 귤을 드렸어요"), ("친구가 추천한 모래시계 식당이에요.", "친구에게 추천했어요"), ("언니에게 선물한 모래시계예요.", "언니가 선물했어요"))

    def test_the_opening_line_does_not_swap_giver_and_taker(self):
        for line, told in self.PAIRS:
            self.assertFalse(draft.says_all(line, told), (line, told))
        self.assertTrue(draft.says_all("친구가 추천한 모래시계 식당이에요.", "친구가 추천했어요"))

    def test_a_long_answer_does_not_either(self):
        self.assertFalse(own.same("친구가 밥을 사 줬어요.", "친구에게 밥을 사 줬어요"))
        self.assertFalse(own.same("언니에게 추천해 줬어요.", "언니가 추천해 줬어요"))
        self.assertTrue(own.same("친구가 밥을 사 줬어요.", "친구가 밥을 사 줬어요"))


if __name__ == "__main__":
    unittest.main()
