"""PromReader(packages/reader/promreader.py) 테스트. 실행: python -m unittest tests.reader.test_promreader

AI를 부르지 않아요. 가이드·가게·제품 이름은 모두 지어낸 것이에요.
"""
import itertools
import pathlib
import re
import unittest

from packages.reader import promreader as pr
from packages.reader import promreader_names as names
from packages.reader import slots

ROOT = pathlib.Path(__file__).resolve().parents[2]
NO_AI = {}


def conds(length=None, photos=None, kind=None, extra=()):
    out = []
    if length:
        out.append({"type": "length", "params": {"min": length}})
    if photos:
        out.append({"type": "photo_count", "params": {"min": photos}})
    out += [{"type": t, "params": p} for t, p in extra]
    return {"conditions": out, **({"campaign_type": kind} if kind else {})}


def decide(c=None, guide="", kind="음식점", locked=None, meet="visit", reason="반찬 여덟 가지", cover="", ai=None):
    return pr.decide({**(c or conds()), "industry": {"kind": kind, "meet": meet, "by": "ai"}}, guide, locked or {}, reason, cover, {**NO_AI, **(ai or {})})


def side(out, axis):
    return next(a for a in out["axes"] if a["axis"] == axis)


class Names(unittest.TestCase):
    def test_sixteen_types_with_unique_codes_and_names(self):
        sides = [[k for k in names.AXES[a] if k != "title"] for a in ("read", "time", "value", "shape")]
        keys = list(itertools.product(*sides))
        self.assertEqual(sorted(keys), sorted(names.TYPES))
        codes = {"".join(names.AXES[a][dict(zip(("read", "time", "value", "shape"), k))[a]][0] for a in names.ORDER) for k in keys}
        self.assertEqual(len(codes), 16)
        self.assertEqual(len({v[0] for v in names.TYPES.values()}), 16)
        for ko, _ in names.TYPES.values():
            self.assertTrue(ko.endswith("사람"), ko)           # 이름은 독자를 가리켜요

    def test_banned_words_are_nowhere(self):
        """화면과 코드 어디에도 쓰지 않는 두 낱말 (2026-12-05 카티 결정). 이 파일은 낱말을 쪼개 적어서 걸리지 않아요."""
        banned = re.compile("|".join(["MB" + "TI", "Patch" + "Type"]), re.IGNORECASE)
        hits = []
        for area in ("apps", "packages", "tests", "docs"):
            self.assertTrue((ROOT / area).is_dir(), area)       # 없는 폴더를 훑으면 오류 없이 0개라서, 폴더가 있는지 먼저 봐요
            for p in (ROOT / area).rglob("*"):
                if p.is_file() and p.suffix in (".py", ".js", ".json", ".md", ".html", ".css", ".txt") and "cache" not in p.parts:
                    if banned.search(p.read_text(encoding="utf-8", errors="ignore")):
                        hits.append(str(p.relative_to(ROOT)))
        self.assertEqual(hits, [])


class Axes(unittest.TestCase):
    def test_all_four_come_from_the_ai_with_or_without_a_sentence(self):
        """2026-12-13 카티 결정: 네 축 모두 AI가 정해요. 글자 수, 키워드, 고를 이유의 낱말로 코드가 뒤집지 않아요. 문장이 없어도 값은 그대로예요."""
        for pick in itertools.product(*pr.SIDES.values()):
            ai = dict(zip(pr.SIDES, pick))
            out = decide(conds(1600), reason="접으면 폭 12cm", ai={**ai, "time_quote": "기념일 상차림 예약제로만 받아요"})
            self.assertEqual({a["axis"]: a["side"] for a in out["axes"]}, ai)
            self.assertEqual({a["by"] for a in out["axes"]}, {"ai"})
            self.assertEqual([a["quote"] for a in out["axes"]], [None, "기념일 상차림 예약제로만 받아요", None, None])

    def test_press_shape_is_fixed_and_a_broken_answer_gets_the_usual_side(self):
        press = side(decide(conds(kind="기자단"), ai={"shape": "story"}), "shape")
        self.assertEqual((press["side"], press["by"]), ("criteria", "rule"))
        bad = decide(ai={"shape": "nonsense", "read": None})
        self.assertEqual([(a["side"], a["by"]) for a in bad["axes"]], [("full", "code"), ("save", "code"), ("worth", "code"), ("story", "ref")])

    def test_industry_three_slots(self):
        """업종과 만나는 방법은 조건 목록의 값 그대로예요 (2026-12-30 카티 결정). 가이드의 낱말로 바꾸지 않아요."""
        self.assertEqual(decide(kind="뷰티·관리", meet="ship")["industry"], {"kind": "뷰티·관리", "meet": "ship", "claims": "body"})
        self.assertEqual(decide(kind="반려동물", meet="ship", guide="강아지 간식 맛집! 매장에 방문해 주세요. 방문 후기")["industry"], {"kind": "반려동물", "meet": "ship", "claims": "none"})
        self.assertEqual(pr.decide(conds(), "수분크림을 택배로 보내 드려요", {}, "", "", NO_AI)["industry"], {"kind": "기타", "meet": "visit", "claims": "body" if pr.BODY_WORDS.search("수분크림") else "none"})      # 옛 화면


class Assembly(unittest.TestCase):
    def test_every_type_industry_and_lock_keeps_the_guide(self):
        extra = (("map", {"position": "bottom"}), ("required_phrase", {"phrase": "블로그 보고 왔어요"}), ("link", {"url": "주소"}))
        for (sort, meet), length, photos, kind, ai_shape, time, first, cover in itertools.product(
                slots.TABLE, (None, 500, 1000, 1600), (None, 3, 15), (None, "기자단"),
                ("story", "criteria"), ("now", "save"), (False, True), (False, True)):
            c = conds(length, photos, kind, extra)
            out = decide(c, kind=sort, meet=meet, reason="한 상 차림",
                         ai={"shape": ai_shape, "shape_quote": "장단점을 써 주세요", "time": time, "time_quote": "예약제로만 받아요"},
                         locked={"first": first, "cover": cover})
            layout, size = out["layout"], out["size"]
            label = (sort, meet, length, photos, kind, ai_shape, time, first, cover)
            self.assertIn(out["code"], {"".join(names.AXES[a][dict(zip(("read", "time", "value", "shape"), k))[a]][0] for a in names.ORDER)
                                        for k in names.TYPES}, label)
            self.assertEqual(layout[0]["part"], "협찬 문구", label)
            self.assertGreaterEqual(sum(b["chars"] for b in layout), length or 0, label)
            self.assertGreaterEqual(sum(b["photos"] for b in layout), photos or 0, label)
            self.assertEqual(size["chars_from"], "guide" if length else "ours")
            parts = [b["part"] for b in layout]
            for must in ("지도", "링크", "총평", "대표 사진"):
                self.assertIn(must, parts, label)
            self.assertEqual(next(b for b in layout if b["part"] == "대표 사진")["locked"], cover, label)
            self.assertEqual("가이드가 정한 첫 문단" in parts, first, label)
            self.assertEqual(sum(1 for p in parts if p.startswith(("정리", "한눈에 정리"))), 1, label)    # 정리는 한 번만
            self.assertTrue(all(len(b["part"]) <= 30 for b in layout), label)
            if kind == "기자단":
                self.assertEqual(side(out, "shape")["side"], "criteria")

    def test_food_and_cafe_visits_get_a_practical_info_part_before_the_location(self):
        """#292 (2026-12-13 카티 결정): 가서 쓰는 음식점·카페 글 꼴에 가격·메뉴판·영업시간·주차 자리가 있어요. 바로 갈 곳을 찾는 사람이면 업종 칸보다 앞, 아니면 위치 앞이에요 (2026-12-30).
        받아서 쓰는 글과 다른 업종에는 없어요."""
        for kind, time in itertools.product(("음식점", "카페·디저트"), ("now", "save")):
            parts = [b["part"] for b in decide(conds(1000, 10), kind=kind, ai={"time": time, "time_quote": "예약제로만 받아요"})["layout"]]
            self.assertEqual(parts.count(pr.PRACTICAL), 1, (kind, time))
            where = "위치" if time == "save" else next(s.name for s in slots.of(kind, "visit") if s.name in parts)
            self.assertLess(parts.index(pr.PRACTICAL), parts.index(where), (kind, time))
        for kind, meet in (("음식점", "ship"), ("생활·리빙", "visit"), ("뷰티·관리", "visit")):
            self.assertNotIn(pr.PRACTICAL, [b["part"] for b in decide(conds(1000, 10), kind=kind, meet=meet)["layout"]], (kind, meet))

    def test_locked_order_gives_no_block_order(self):
        out = decide(conds(1200, 12), locked={"order": True, "cover": True})
        self.assertEqual(out["layout"], [])
        self.assertTrue(out["order_locked"])
        self.assertEqual(out["shots"][0]["from"], "guide")
        self.assertEqual(out["size"], {"chars": 1320, "photos": 12, "chars_from": "guide", "photos_from": "guide"})      # 가이드보다 10% 넘게 (2026-12-10, 초안과 같은 목표)

    def test_subject_photos_are_not_the_total(self):
        c = conds(800, extra=(("photo_count", {"min": 1, "subject": "수강 화면 캡처"}), ("photo_count", {"min": 1, "subject": "완성한 그림"})))
        out = decide(c, kind="교육·도서", meet="online")
        self.assertEqual((out["size"]["photos"], out["size"]["photos_from"]), (5, "ours"))
        self.assertEqual([s["scene"] for s in out["shots"] if s["from"] == "guide"], ["수강 화면 캡처", "완성한 그림"])
        self.assertIn("가이드가 허락한 화면만 찍어 주세요", out["notes"])

    def test_example_four_shortlister(self):
        """12/3 기획 6-5의 ④ (지어낸 건조대): 500자 → 훑기, 받아서 씀 → 저장, 접은 폭 → 실속, 생활·리빙 → 기준별로."""
        out = decide(conds(500, 10, extra=(("link", {"url": "주소"}),)), kind="생활·리빙", meet="ship",
                     reason="접으면 폭 12cm", ai={"read": "skim", "time": "save", "value": "worth", "shape": "criteria"})
        self.assertEqual(out["code"], "QPVB")
        parts = [b["part"] for b in out["layout"]]
        self.assertLess(parts.index("한눈에 정리 표"), parts.index("조립과 놓기"))                   # 훑기: 정리를 앞에
        self.assertEqual(parts[-3:], ["구하는 길", "링크", "마무리 · 태그"])
        self.assertEqual(sum(b["photos"] for b in out["layout"]), 10)


class DraftPayload(unittest.TestCase):
    def test_the_draft_gets_the_type_only_when_it_came(self):
        """초안 요청: PromReader를 받았을 때만 글 꼴 규칙과 칸이 붙어요. 옛 추천이면 요청 글이 전과 같아요."""
        import json
        from packages.draft import draft
        keys = ("who", "situation", "reasons", "order", "type", "layout", "shots")
        old = {"who": "근처 직장인", "situation": "점심시간이 짧은", "reasons": ["매일 새로 무친 반찬"], "order": ["반찬 소개"]}
        before = f"{draft.READER_RULE}\n<reader>\n{draft.as_data(json.dumps(old, ensure_ascii=False))}\n</reader>"
        self.assertEqual(draft.reader_part(old, draft.READER_RULE, keys), before)
        new = {**old, "type": {"code": "QGVJ", "name": "지어낸 이름"}, "layout": [{"part": "총평", "chars": 50, "photos": 0}],
               "shots": [{"scene": "한 상 전체", "count": 1}]}
        sent = draft.reader_part(new, draft.READER_RULE, keys)
        self.assertIn(draft.PROMREADER_RULE, sent)
        self.assertIn('"code": "QGVJ"', sent)


if __name__ == "__main__":
    unittest.main()


class TextbookAndGuidePhotos(unittest.TestCase):
    """2026-12-08: 무료강의를 함께 주는 교재가 "강의"에 걸려 수업 틀(교실, 과제와 피드백)로 나왔어요. 지어낸 교재 가이드로 봐요."""

    def setUp(self):
        from tests import textbook_case as tb
        from packages.reader import reader
        self.tb = tb
        self.locked = reader.locks(tb.CONDITIONS, tb.GUIDE)

    BOOK = {"industry": {"kind": "교육·도서", "meet": "ship", "by": "ai"}}

    def test_guide_photo_conditions_come_first_and_the_ban_is_a_note(self):
        out = pr.decide({**self.tb.CONDITIONS, **self.BOOK}, self.tb.GUIDE, self.locked, "혼자 공부하기 쉬움", "", NO_AI)
        scenes = [s["scene"] for s in out["shots"]]
        self.assertEqual([s["from"] for s in out["shots"][1:4]], ["guide"] * 3)        # 대표 사진 바로 다음이 가이드 사진이에요
        self.assertEqual(scenes[1:4], ["창틀에 교재를 세워 둔 사진", "거실에서 무료강의 박자에 손뼉 치는 장면", "무료강의 신청 카드를 든 사진"])   # 가이드 문장 그대로
        self.assertFalse([s for s in scenes if re.search("교실|수업 장면|피드백|유료 강의", s)], scenes)
        self.assertIn("가이드: 유료 강의 악보는 넣지 마세요.", out["notes"])              # 넣지 말라는 조건은 찍을 사진이 아니라 주의예요
        with_count = {"conditions": [{"type": "photo_count", "params": {"min": 2, "subject": "펼친 내부 페이지"}}]}
        got = pr.decide({**with_count, **self.BOOK}, "", {}, "", "", NO_AI)
        self.assertEqual((got["shots"][1]["scene"], got["shots"][1]["count"], got["shots"][1]["from"]), ("펼친 내부 페이지", 2, "guide"))


class HotpotCase(unittest.TestCase):
    """2026-12-10: 단체 회식 훠궈 가게 가이드가 화장품 틀(손등 위 제형, 용기와 뚜껑)로 나왔어요. 가이드는 모두 지어낸 것이에요.
    음식점 낱말(훠궈·회식)이 사전에 없어서 가이드까지 내려갔고, 가이드의 "아이스크림" 안 "크림" 하나로 화장품이 됐어요."""

    def test_hotpot_guide_gets_restaurant_shots(self):
        guide = ("붉은솥 훠궈 체험단 안내 (지어낸 가이드)\n- 단체 회식 자리로 좋은 훠궈 가게예요.\n- 소스바와 아이스크림은 셀프예요.\n"
                 "- 옆 테이블 손님 얼굴이 사진에 나오지 않게 해 주세요.\n")
        out = decide(conds(1000, 10), guide)
        self.assertEqual(out["industry"]["kind"], "음식점")
        self.assertFalse([s for s in out["shots"] if re.search("제형|용기|덜어 쓰는", s["scene"])], out["shots"])

    def test_photo_cautions_are_notes_not_shots(self):
        said = ["옆 테이블 손님 얼굴이 사진에 나오지 않게 해 주세요.", "다른 테이블이 찍히지 않도록 해 주세요.", "빠지지 않게 전체 메뉴를 한 장에 담아 주세요."]
        c = {"conditions": [{"type": "judgment", "countable": False, "params": {"about": "photo"}, "guide_quote": {"text": t}} for t in said]}
        out = decide(c, "\n".join(said))
        scenes = [s["scene"] for s in out["shots"]]
        self.assertNotIn(said[0], scenes)
        self.assertNotIn(said[1], scenes)
        self.assertIn(said[2], scenes)                     # "빠지지 않게"는 넣으라는 말이라 찍을 사진이에요
        self.assertIn(f"가이드: {said[0]}", out["notes"])
        self.assertIn(f"가이드: {said[1]}", out["notes"])

    def test_the_cover_is_asked_once_and_by_its_scene(self):
        """가이드가 정한 대표 사진은 안내 말이 아니라 찍을 것으로 한 번만, 배너는 찍을 사진이 아니에요 (2026-12-22 카티 결정)."""
        line = "- 대표 사진은 접시 옆면으로 해 주세요."
        photo = lambda t: {"type": "judgment", "countable": False, "params": {"about": "photo"}, "guide_quote": {"text": t}}
        conds = {"conditions": [{"type": "photo_count", "params": {"min": 6}}, photo(line), photo("글 맨 위에 배너를 넣어 주세요.")]}
        shots = pr.assemble({"kind": "음식점", "meet": "visit", "claims": "none"}, {"shape": "story", "time": "now", "read": "full"}, conds, {"cover": "x"}, "", "", True, line)["shots"]
        self.assertEqual((shots[0]["scene"], shots[0]["from"]), ("접시 옆면", "guide"))
        self.assertFalse([s for s in shots[1:] if re.search("접시 옆면|주세요|배너", s["scene"])], shots)
        self.assertEqual(sum(s["count"] for s in shots), 6)
        # 무엇을 찍으라는지 못 읽은 줄이면 우리 추천("물레")을 대표 사진으로 말하지 않아요
        unread = pr.assemble({"kind": "음식점", "meet": "visit", "claims": "none"}, {"shape": "story", "time": "now", "read": "full"}, {"conditions": []}, {"cover": "x"}, "", "물레", True, "썸네일은 따로 드려요.")["shots"]
        self.assertEqual(unread[0]["scene"], "대표로 쓸 사진")


class NoNegativeContent(unittest.TestCase):
    """2026-12-12 카티 결정: "아쉬운 점" 블록은 가이드가 적어 달라고 했을 때만 둬요 (전에는 막았을 때만 뺐어요). 가이드는 지어낸 것이에요."""

    def test_no_downside_block_when_the_guide_bans_negative_content_and_its_share_goes_to_the_details(self):
        parts = lambda out: [b["part"] for b in out["layout"]]
        self.assertNotIn("아쉬운 점", parts(decide(conds(1000, 8), guide="반찬 이야기를 자세히 써 주세요.")))
        keep = decide(conds(1000, 8), guide="아쉬운 점도 적어 주세요.")
        drop = decide(conds(1000, 8), guide="광고 글이라 부정적인 이야기는 빼 주세요.")
        self.assertIn("아쉬운 점", parts(keep))
        self.assertNotIn("아쉬운 점", parts(drop))
        self.assertGreaterEqual(sum(b["chars"] for b in drop["layout"]), drop["size"]["chars"])        # 아쉬운 점 몫이 사라지지 않아요
        detail = lambda out: [b["chars"] for b in out["layout"] if b["part"] in {s.name for s in slots.of("음식점", "visit")}]
        self.assertTrue(all(a > b for a, b in zip(detail(drop)[1:], detail(keep)[1:])), (detail(drop), detail(keep)))   # 첫 블록에만 몰지 않아요
        # 가이드 항목(조건)만 있어도 봐요
        c = conds(1000, 8, extra=[("judgment", {"question": "부정적 이야기를 넣었는가"})])
        c["conditions"][-1]["label"] = "부정적 이야기 금지"
        self.assertNotIn("아쉬운 점", parts(decide(c)))
        self.assertIn("아쉬운 점", parts(decide(conds(1000, 8), guide="단점도 숨기지 말고 솔직하게 써 주세요.")))
