"""끝까지 읽기 서브 엔진 테스트. 실행: python -m unittest tests.reader.test_order

AI API를 부르지 않아요. AI 자리에 가짜 응답을 넣어요. 가이드와 가게·제품 이름은 전부 지어낸 것이에요 (samples/reader/).
2026-12-05에 tests/reader/test_reader.py에서 옮겼어요. 가짜 답과 돌리는 함수는 그 파일 것을 같이 써요.
2026-12-13 (#292): 글 차례는 하나예요. 글 꼴이 칸 목록을, 엔진 5가 그 칸의 차례를 정하고, 코드가 검사해서 통과하면 그 차례를 초안과 화면에 같이 써요.
"""
import json
import unittest

from packages.draft import draft
from packages.reader import promreader, reader, slots
from packages.reader.subengines.order import checks
from tests.reader.test_reader import GUIDE, LOCKED, ROOT, Fake, answer, run

CONDS = ROOT / "samples" / "reader" / "conditions"
FOOD = {**json.loads((CONDS / "01-visit-food.json").read_text(encoding="utf-8")), "industry": {"kind": "음식점", "meet": "visit", "by": "ai"}}        # 1,200자 · 사진 12장 · 지도는 글 하단

LIVED = {s.name for s in slots.of("음식점", "visit")}


def layout(out):
    return [b["part"] for b in out["promreader"]["layout"]]


def middle(parts):
    """앞뒤 고정 칸을 뺀 가운데 칸 (엔진 5가 차례를 정하는 칸)."""
    return [p for p in parts if p not in promreader.HEAD_FIXED and p not in promreader.TAIL_FIXED]


def ask(names, **more):
    return answer(shape="story", order=[{"part": n, "why": "읽는 사람이 먼저 궁금해해요"} for n in names], **more)


class Order(unittest.TestCase):
    def setUp(self):
        self.base = layout(run(Fake(ask([])), conditions=FOOD))       # 엔진 5가 차례를 안 냈을 때의 글 꼴 기본 차례

    def test_engine_five_order_is_used_when_every_part_is_there_and_the_lived_order_stays(self):
        """빠진 칸이 없고 겪은 차례 칸끼리 차례가 그대로면 엔진 5 차례예요. 초안이 받는 글 꼴(layout)과 화면의 글 차례가 같은 차례예요."""
        mid = middle(self.base)
        lived = [p for p in mid if p in LIVED]
        other = [p for p in mid if p not in lived]
        self.assertIn(promreader.PRACTICAL, other)
        wanted = other[::-1] + lived                                     # 다른 칸을 앞으로 (겪은 차례 칸끼리는 그대로)
        out = run(Fake(ask(wanted)), conditions=FOOD)
        self.assertEqual(middle(layout(out)), wanted)
        self.assertEqual(layout(out)[:3], self.base[:3])                 # 앞 고정 칸 그대로
        self.assertEqual(layout(out)[-2:], self.base[-2:])               # 지도(글 하단)와 마무리 그대로
        shown = [o["part"] for o in out["read_to_end"]["order"]]
        self.assertEqual(shown, ["협찬 표시", *layout(out)[1:]])          # 화면 차례 = 글 꼴 차례
        self.assertEqual(out["read_to_end"]["order"][-1]["why"], "")     # 엔진 5가 내지 않은 칸은 까닭이 비어요
        self.assertTrue(all(o["why"] == "읽는 사람이 먼저 궁금해해요" for o in out["read_to_end"]["order"] if o["part"] in wanted))

    def test_a_missing_part_is_put_back_after_its_part_in_the_layout_order(self):
        """엔진 5가 빠뜨린 칸은 코드가 기본 차례의 바로 앞 칸 뒤에 끼워 넣어요 (2026-12-13 카티 결정). 엔진 5가 낸 칸의 차례는 그대로예요."""
        mid = middle(self.base)
        lived = [p for p in mid if p in LIVED]
        other = [p for p in mid if p not in lived]
        names = [p for p in other[::-1] + lived if p != promreader.PRACTICAL]
        before = mid[mid.index(promreader.PRACTICAL) - 1]
        got = middle(layout(run(Fake(ask(names)), conditions=FOOD)))
        self.assertEqual([p for p in got if p != promreader.PRACTICAL], names)
        self.assertEqual(got.index(promreader.PRACTICAL), got.index(before) + 1)
        measured = checks.measure(ask(names), reader.Ctx(FOOD, {"guide_text": GUIDE}))
        self.assertEqual((measured["problems"], measured["inserted"], measured["changed"]), ([], 1, True))
        first = middle(layout(run(Fake(ask(mid[1:])), conditions=FOOD)))
        self.assertEqual(first, mid)                                      # 맨 앞 칸이 빠지면 맨 앞에 넣어요

    def test_a_broken_lived_order_falls_back_to_the_layout_order(self):
        """겪은 차례 칸끼리 차례가 바뀌면 글 꼴 기본 차례예요."""
        mid = middle(self.base)
        lived = [p for p in mid if p in LIVED]
        names = [*lived[::-1], *[p for p in mid if p not in lived]]
        self.assertEqual(layout(run(Fake(ask(names)), conditions=FOOD)), self.base)
        self.assertEqual(checks.misfits(ask(names), reader.Ctx(FOOD, {"guide_text": GUIDE})), ["겪은 차례가 바뀜"])
        same = checks.measure(ask(mid), reader.Ctx(FOOD, {"guide_text": GUIDE}))
        self.assertEqual((same["problems"], same["inserted"], same["changed"]), ([], 0, False))

    def test_names_outside_the_list_are_dropped_and_fixed_parts_cannot_move(self):
        """목록에 없는 이름과 고정 칸 이름은 버려요. 가운데 칸이 다 있으면 그 차례예요."""
        mid = middle(self.base)
        out = run(Fake(ask(["마무리 · 태그", "반찬과 백반", *mid, "총평"])), conditions=FOOD)
        self.assertEqual(layout(out), self.base)

    def test_shown_why_is_haeyo_and_plain(self):
        """화면에 보이는 문장은 해요체예요 (2026-12-04 카티 결정). 해요체가 아니거나 안쪽 말이 든 까닭은 비워요. 칸 이름은 코드가 준 이름이에요."""
        mid = middle(self.base)
        whys = {mid[0]: "처음 가는 사람이 헤매지 않게 위치를 먼저 짚는다", mid[1]: "글 꼴에 맞춰요", mid[2]: "고를 이유를 보여 줘요"}
        out = run(Fake(answer(shape="story", order=[{"part": p, "why": whys.get(p, "")} for p in mid])), conditions=FOOD)
        got = {o["part"]: o["why"] for o in out["read_to_end"]["order"]}
        self.assertEqual((got[mid[0]], got[mid[1]], got[mid[2]]), ("", "", "고를 이유를 보여 줘요"))
        sentence = out["hypothesis"]["sentence"]
        self.assertTrue(reader.haeyo(sentence), sentence)

    def test_no_downside_part_unless_the_guide_asks(self):
        """아쉬운 점 칸은 가이드가 적어 달라고 했을 때만 둬요 (2026-12-12 카티 결정). 엔진 5가 내도 글 꼴에 없으면 버려요."""
        parts = lambda guide: [o["part"] for o in run(Fake(ask(["아쉬운 점"])), guide=guide)["read_to_end"]["order"]]
        self.assertNotIn("아쉬운 점", parts(GUIDE))
        self.assertIn("아쉬운 점", parts(GUIDE + "\n- 아쉬운 점도 적어 주세요."))

    def test_the_guide_order_comes_first(self):
        """가이드가 글 차례를 정했으면 칸 목록을 보내지 않고 차례도 비워요 (가이드대로)."""
        fake = Fake(ask(["자리"]))
        out = run(fake, guide=LOCKED)
        self.assertEqual((out["read_to_end"]["order"], out["read_to_end"]["locked"], out["promreader"]["layout"]), ([], True, []))
        self.assertNotIn("<parts>", fake.calls[0]["messages"][0]["content"])

    def test_the_ai_gets_the_part_names_and_writes_the_order_after_shape_and_time(self):
        """엔진 5는 칸 이름 후보를 받고, 글 꼴·찾는 때를 낸 뒤에 차례를 내요 (#292)."""
        fake = Fake(ask([]))
        run(fake, conditions=FOOD)
        sent = fake.calls[0]["messages"][0]["content"]
        story = " → ".join(s.name for s in slots.of("음식점", "visit") if not s.asked)
        self.assertIn(f"업종 칸 (shape가 story면 이 차례 그대로, criteria면 옮겨도 돼): {story}", sent)
        self.assertIn("<industry>\n음식점, 직접 가는 곳\n</industry>", sent)
        self.assertIn(promreader.PRACTICAL, sent)
        required = reader.AI_SCHEMA["required"]
        self.assertGreater(required.index("order"), required.index("time"))
        self.assertGreater(required.index("order"), required.index("shape"))
        self.assertIn("order는 글 차례야: 문단을 그 차례대로 써", draft.READER_RULE)       # 초안은 그 차례를 그대로 따라요



class VideoSlotTest(unittest.TestCase):
    """동영상을 넣으라는 조건이 있으면 글 구성 끝 칸에 "동영상"을 둬요 (#359, 2026-12-22 카티 결정). 조건은 지어낸 거예요."""

    def cond(self, *items):
        return {"conditions": [{"type": t, "params": p} for t, p in items]}

    def test_wants_video(self):
        from packages.reader import promreader
        self.assertTrue(promreader.wants_video(self.cond(("video_count", {"min": 1}))))
        self.assertTrue(promreader.wants_video(self.cond(("photo_count", {"min": 1, "gif": True, "include_video": True}))))   # "움짤 or 동영상"
        self.assertFalse(promreader.wants_video(self.cond(("photo_count", {"min": 1, "gif": True}))))                       # 움짤만
        self.assertFalse(promreader.wants_video(self.cond(("photo_count", {"min": 15}), ("map", {}))))

    def test_tail_order(self):
        """끝 칸 차례: 동영상 → 지도 → 링크 → 마무리 · 태그 (초안도 글 끝에 지도·링크·동영상 자리를 모아요)."""
        from packages.reader import promreader
        self.assertEqual(promreader.TAIL_FIXED[:2], ("동영상", "지도"))


class RealScoreTest(unittest.TestCase):
    """실제 가이드 O1 채점 규칙 (#359, packages/reader/subengines/order/eval/real.py). 글 차례는 지어낸 칸 이름이에요."""

    PARTS = ["협찬 문구", "대표 사진", "가", "나", "다", "라", "마", "바", "사", "지도", "링크", "마무리 · 태그"]     # 12칸

    def test_where(self):
        from packages.reader.subengines.order.eval import real
        ok = lambda part, where: real.kept(self.PARTS, {"part": part, "where": where})
        self.assertTrue(ok("협찬 문구", "first"))
        self.assertTrue(ok("해시태그", "last"))             # 정답지 이름 → 글 꼴 이름 "마무리 · 태그"
        self.assertTrue(ok("지도", "bottom"))
        self.assertFalse(ok("지도", "top"))
        self.assertTrue(ok("대표 사진", "top"))
        self.assertFalse(ok("링크", "first"))
        self.assertTrue(ok("링크", "present"))
        self.assertFalse(ok("동영상", "present"))            # 이 글 차례(PARTS)에는 동영상 칸이 없어요

    def test_half(self):
        """반으로 나눠요: 12칸이면 0~5번째가 top, 6~11번째가 bottom. 홀수면 가운데 칸은 bottom이에요."""
        from packages.reader.subengines.order.eval import real
        five = ["협찬 문구", "가", "지도", "나", "링크"]
        self.assertTrue(real.kept(five, {"part": "지도", "where": "bottom"}))
        self.assertFalse(real.kept(five, {"part": "지도", "where": "top"}))


if __name__ == "__main__":
    unittest.main()
