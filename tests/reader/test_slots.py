"""업종 칸 (packages/reader/slots.py, 2026-12-30 카티 결정). 가이드와 답은 모두 지어냈어요. AI를 부르지 않아요."""
import json
import re
import unittest

from packages.draft import draft
from packages.extractor import facts, industry
from packages.reader import promreader, slots
from tests.draft.test_draft import CARD

GUIDE = """달무리 카페 체험단
[매장 안내]
- 주소: 달빛로 12
- 영업시간: 매일 10:00~21:00
- 건물 뒤에 주차 3대까지 돼요
- 주말에는 20분쯤 대기가 있어요
- 밤라떼 6,500원, 음료는 선불이에요"""
ANSWERS = (
    "주차장이 넓어서 바로 세웠어요. 창가에 앉아 밤라떼를 마셨어요. 두 시간 동안 책을 읽었어요.",
    "진열대에서 케이크를 골랐어요. 한 입 먹으니 고소했어요. 남은 건 포장해 왔어요.",
    "밤라떼가 달지 않고 고소했어요. 창가 자리는 햇빛이 길게 들었어요. 주문은 키오스크로 했어요.",
)
SIDES = {"shape": "story", "time": "save", "read": "full"}


def doc(kind="카페·디저트", meet="visit", *conditions):
    return {"version": "0.6", "industry": {"kind": kind, "meet": meet, "by": "ai"}, "conditions": list(conditions)}


LONG = ({"type": "length", "params": {"min": 1000}}, {"type": "photo_count", "params": {"min": 12}})


def layout(memo, guide=GUIDE, d=None, **sides):
    d = d or doc("카페·디저트", "visit", *LONG)
    kind, meet = industry.of(d)
    return promreader.assemble({"kind": kind, "meet": meet, "claims": "none"}, {**SIDES, **sides}, d, {}, "", "", False, guide, promreader.rows_of(d, guide, memo))["layout"]


def mine(rows):
    names = {s.name for s in slots.of("카페·디저트", "visit")}
    return [b["part"] for b in rows if b["part"] in names]


class Table(unittest.TestCase):
    def test_every_pair_has_slots_and_nothing_that_cannot_happen(self):
        """받아서 쓰는 글에 가게 칸이, 직접 가는 글에 상자 칸이, 반려동물에 맛이, 병원에 결과가 없어요."""
        pairs = {(k, m) for k in industry.KINDS for m in industry.MEETS.values() if industry.fits(k, m)}
        self.assertEqual(set(slots.TABLE), pairs)
        for (kind, meet), row in slots.SLOTS.items():
            words = " ".join(x for s in row for x in (s.name, *s.shots))
            never = {"visit": r"상자|받은 모습|설치", "ship": r"들어가는 길|가는 길|간판|입구$|객실|창가 자리", "online": r"간판|상자|가는 길"}[meet]
            self.assertIsNone(re.search(never, words), (kind, meet, words))
            if kind in ("반려동물", "병원"):
                self.assertIsNone(re.search(r"(?<![가-힣])맛" if kind == "반려동물" else r"결과|전후|나아|효과", words), words)
            self.assertGreaterEqual(sum(s.basis for s in row), 3, (kind, meet))
            for s in row:
                self.assertEqual(len(s.shots), 2, (kind, meet, s.name))
                self.assertTrue(all(len(x) <= 30 and not any(rx.search(x) for rx in (draft.PRIVATE_SCENE, draft.EFFICACY, draft.NOT_SHOT, draft.SHOT_ORDER)) and not any(w in x for w in draft.CLAIMS)
                                    for x in s.shots), s)                            # 초안이 버리는 사진 이름이 아니에요
                self.assertTrue(any(rx.search(p) for p in slots.pieces(s.name) for rx, _ in slots.SAYS), (kind, meet, s.name))      # 답과 사실이 어느 칸 이야기인지 알 수 있어요
                self.assertTrue(not s.asked or s.name in slots.OPTIONAL, s.name)


class OrderFromAnswers(unittest.TestCase):
    def test_one_guide_and_three_answers_give_three_different_posts(self):
        """같은 카페 가이드라도 적은 일에 따라 칸의 종류와 차례가 달라요."""
        got = [mine(layout(a)) for a in ANSWERS]
        self.assertEqual(len({tuple(x) for x in got}), 3, got)                    # 차례
        self.assertGreater(len({frozenset(x) for x in got}), 1, got)              # 종류
        self.assertIn("포장", got[1])
        self.assertNotIn("포장", got[0])
        self.assertLess(got[2].index("대표 음료와 디저트"), got[2].index("자리"))      # 표에서는 자리가 먼저예요
        table = [s.name for s in slots.of("카페·디저트", "visit") if not s.asked]
        self.assertEqual(mine(layout("")), [n for n in table if n in mine(layout(""))])      # 답이 없으면 표의 차례

    def test_told_slots_keep_their_order_whatever_the_ai_says(self):
        d = doc()
        self.assertTrue(promreader.told_order(d, GUIDE, ANSWERS[2]))
        self.assertFalse(promreader.told_order(d, GUIDE, ""))
        base = layout(ANSWERS[2], shape="criteria")
        typed = {"layout": [dict(b) for b in base], "axes": [{"axis": "shape", "side": "criteria"}], "industry": {"kind": "카페·디저트", "meet": "visit"}}
        turned = mine(base)[::-1]
        self.assertEqual(promreader.arrange(typed, turned, True)["problems"], ["겪은 차례가 바뀜"])
        self.assertEqual(typed["layout"], base)
        self.assertEqual(promreader.arrange(typed, turned, False)["problems"], [])      # 답이 없는 항목별 글은 AI가 읽을 사람에 맞춰 옮겨요

    def test_more_slots_only_when_the_length_needs_them(self):
        """답도 가이드 사실도 없는 칸은 글자 수를 채우는 데 필요할 때만 둬요."""
        short, long = (slots.pick("생활·리빙", "ship", "", promreader.rows_of(doc("생활·리빙", "ship"), "", "가벼워서 한 손으로 들어 봤어요."), n)[0] for n in (300, 1500))
        self.assertLess(len(short), len(long))
        self.assertEqual(len(long), len([s for s in slots.of("생활·리빙", "ship") if not s.asked]))

    def test_the_moment_and_regrets_do_not_set_the_order(self):
        memo = "첫 문단에 쓸 경험: 라떼를 한 입 마시고 놀랐어요\n아쉬운 건 주차 자리가 좁았어요\n창가에 앉았어요. 케이크를 먹었어요."
        got = slots.told(promreader.rows_of(doc(), GUIDE, memo), [s.name for s in slots.of("카페·디저트", "visit")])
        self.assertEqual(got[0], "자리")
        self.assertNotIn("들어가는 길", got)


class FactsKeepAPlace(unittest.TestCase):
    """없앤 칸(계산, 기다림, 위치와 주차)에 들어가던 가이드 사실도 갈 칸이 있어요."""

    def places(self, kind="카페·디저트", meet="visit", guide=GUIDE, memo="", **sides):
        rows = layout(memo, guide, doc(kind, meet), **sides)
        return draft.fact_places({"layout": rows}, guide), [b["part"] for b in rows]

    def test_every_fact_line_has_a_part_of_this_post(self):
        want = {f["text"] for f in facts.guide_facts(GUIDE)}
        self.assertEqual(len(want), 5)
        for (kind, meet) in slots.TABLE:
            for memo in ("", *ANSWERS):
                for shape in ("story", "criteria"):
                    got, parts = self.places(kind, meet, memo=memo, shape=shape)
                    self.assertEqual({t for _, t in got}, want, (kind, meet, shape))
                    self.assertTrue(all(n in {draft.layout_key(p) for p in parts} for n, _ in got), (kind, meet, got))

    def test_parking_waiting_and_paying_go_where_they_happen(self):
        at = {text: name for name, text in self.places()[0]}
        self.assertEqual(at["건물 뒤에 주차 3대까지 돼요"], "들어가는 길")
        self.assertEqual(at["주소: 달빛로 12"], "들어가는 길")
        self.assertEqual(at["주말에는 20분쯤 대기가 있어요"], "주문")
        stay = {t: n for n, t in self.places("숙박·여행")[0]}
        self.assertEqual(stay["건물 뒤에 주차 3대까지 돼요"], "가는 길")

    def test_the_draft_is_told_where_each_fact_goes(self):
        rows = layout(ANSWERS[0])
        reader = {"who": "조용한 자리를 찾는 사람", "situation": "", "reasons": [], "order": [], "type": {"code": "QGVJ", "name": "x"}, "layout": rows}
        sent = lambda r: json.dumps(draft.build_request(doc(), CARD, reader=r, guide_text=GUIDE, product="달무리 카페")["messages"], ensure_ascii=False)
        for f in facts.guide_facts(GUIDE):
            self.assertRegex(sent(reader).split("<fact_places>")[-1], re.escape(f["text"]))
        self.assertNotIn("<fact_places>\\n-", sent(None))                 # 글 꼴이 없으면 전과 같아요
        self.assertIn("카페·디저트, 직접 가는 곳", sent(None))


if __name__ == "__main__":
    unittest.main()
