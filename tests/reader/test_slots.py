"""업종 칸 (packages/reader/slots.py, 2026-12-30 카티 결정). 가이드와 답은 모두 지어냈어요. AI를 부르지 않아요."""
import json
import random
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


def layout(memo, guide=GUIDE, d=None, wants="", **sides):
    d = d or doc("카페·디저트", "visit", *LONG)
    kind, meet = industry.of(d)
    return promreader.assemble({"kind": kind, "meet": meet, "claims": "none"}, {**SIDES, **sides}, d, {}, "", "", False, guide, promreader.rows_of(d, guide, memo), wants)["layout"]


def mine(rows, kind="카페·디저트", meet="visit"):
    names = {s.name for s in slots.of(kind, meet)}
    return [b["part"] for b in rows if names & {b["part"], *b["part"].split("·")}]


# 칸마다 그 칸 이야기로 들리는 말. 없는 칸은 칸과 사진 이름이 그대로 그 말이에요
SAID = {"양": "양이 많았어요", "맛보기": "한 입 먹어 봤어요", "받고 난 뒤": "끝나고 집에 왔어요", "체크아웃": "퇴실은 열 시였어요", "수업 방식": "순서대로 가르쳐 줬어요", "입거나 든 모습": "입어 봤어요",
        "우리 아이 반응": "꼬리를 흔들었어요", "둘러보기": "종류가 많았어요", "해 본 것": "직접 써 봤어요", "첫인상": "처음 봤을 때 예뻤어요"}
FRONT = ("들어가는 길", "찾아가는 길", "가는 길", "받은 모습")
BACK = ("체크아웃", "나온 뒤", "받고 난 뒤", "포장")


def placed(name):
    """카티가 정한 자리: 0 맨 앞, 1 체크인, 2 적은 차례, 3 맨 뒤."""
    return max(0 if x in FRONT else 1 if x == "체크인" else 3 if x in BACK or "보관" in x else 2 for x in name.split("·"))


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
            (core,) = [s for s in row if s.core]                                    # 중심 칸은 하나예요
            self.assertTrue(core.basis and not core.asked and slots.when(core.name) == 2, core)      # 어느 글에나 둘 수 있고, 겪는 가운데예요
            every = [x for s in row for x in s.shots]
            self.assertEqual([(a, b) for s in row for a in s.shots[2:] for b in every if a is not b and (a in b or b in a)], [], (kind, meet))      # 겹치는 이름은 초안이 버려요 (draft.name_photos)
            for s in row:
                self.assertEqual(len(s.shots), 4, (kind, meet, s.name))
                self.assertTrue(all(len(x) <= 30 and not any(rx.search(x) for rx in (draft.PRIVATE_SCENE, draft.EFFICACY, draft.NOT_SHOT, draft.SHOT_ORDER)) and not any(w in x for w in draft.CLAIMS)
                                    for x in s.shots), s)                            # 초안이 버리는 사진 이름이 아니에요
                self.assertTrue(any(rx.search(p) for p in slots.pieces(s.name) for rx, _ in slots.SAYS), (kind, meet, s.name))      # 답과 사실이 어느 칸 이야기인지 알 수 있어요
                self.assertTrue(not s.asked or s.name in slots.OPTIONAL, s.name)


class FixedPlaces(unittest.TestCase):
    """때가 정해진 칸은 답을 늦게 적었어도 제자리예요 (2026-12-30 카티 결정)."""

    def test_what_was_told_late_does_not_move_the_way_in_or_the_check_in(self):
        stay = mine(layout("욕실이 넓었어요. 늦게 도착해서 체크인을 밤에 했어요.", "", doc("숙박·여행", "visit", *LONG)), "숙박·여행")
        self.assertEqual(stay, ["가는 길", "체크인", "객실", "욕실"])
        food = mine(layout("김치부터 먹었어요. 국수 양이 많아서 남겼어요. 골목이 좁아서 헤맸어요.", "", doc("음식점", "visit", *LONG)), "음식점")
        self.assertEqual(food[0], "들어가는 길")
        self.assertLess(food.index("곁들임"), food.index("양과 가격"))      # 그 사이는 적은 차례예요
        whole = [s.name for s in slots.pick("숙박·여행", "visit", "", promreader.rows_of(doc("숙박·여행"), "", "욕실이 넓었어요. 체크인을 밤에 했어요."), 9000)[0]]
        self.assertEqual(whole, ["가는 길", "체크인", "객실", "욕실", "부대시설", "체크아웃"])      # 적지 않은 칸이 끌려가지 않아요

    def test_no_pair_is_turned_around_whatever_the_order_of_the_answers(self):
        """업종과 만나는 방법의 모든 짝에서 답을 섞어 넣고, AI가 칸을 옮겨도 봐요."""
        rng = random.Random(31)
        for (kind, meet), row in slots.SLOTS.items():
            told = {s.name: SAID.get(s.name) or " ".join((s.name, *s.shots)) for s in row}
            self.assertTrue(all(slots.heard(n, t) is not None for n, t in told.items()), (kind, meet))
            for _ in range(25):
                said = rng.sample(list(told.values()), rng.randint(0, len(told)))
                d = doc(kind, meet, {"type": "length", "params": {"min": rng.choice((500, 1000, 2500))}}, {"type": "photo_count", "params": {"min": rng.choice((4, 12))}})
                sides = {"shape": rng.choice(("story", "criteria")), "time": rng.choice(("now", "save"))}
                d["campaign_type"] = rng.choice((None, "기자단"))
                rows = layout(". ".join(said) + ".", "", d, **sides)
                names = [b["part"] for b in rows]
                typed = {"layout": rows, "axes": [{"axis": k, "side": v} for k, v in sides.items()], "industry": {"kind": kind, "meet": meet}}
                rng.shuffle(names)
                promreader.arrange(typed, names, promreader.told_order(d, "", ". ".join(said)))
                for at in (rows, typed["layout"]):
                    got = [placed(n) for n in mine(at, kind, meet)]
                    self.assertEqual(got, sorted(got), (kind, meet, said, mine(at, kind, meet)))
                    self.assertGreaterEqual(len(got), 3 - bool(d["campaign_type"]), (kind, meet, said))      # 기자단은 "받은 모습"을 두지 않아요
                    self.assertIn(CORE(kind, meet), [x for n in mine(at, kind, meet) for x in slots.pieces(n)], (kind, meet, said))      # 답이 무엇이든 중심 칸은 있어요

    def test_an_order_the_guide_fixed_comes_first(self):
        """가이드가 글 차례를 정했으면 칸을 두지 않아서, 엔진이 낸 차례도 자리 규칙도 가이드를 바꾸지 않아요."""
        d, memo = doc("숙박·여행", "visit", *LONG), "욕실이 넓었어요. 체크인을 밤에 했어요."
        out = promreader.assemble({"kind": "숙박·여행", "meet": "visit", "claims": "none"}, {"shape": "story", "time": "now", "read": "full"}, d, {"order": "객실 → 가는 길"}, "", "", rows=promreader.rows_of(d, "", memo))
        self.assertEqual((out["layout"], out["order_locked"]), ([], True))
        self.assertEqual(promreader.arrange(out, ["체크인", "욕실"], True)["changed"], False)
        self.assertEqual(out["layout"], [])

    def test_many_photos_use_more_names_and_not_more_parts(self):
        """사진이 많으면 칸을 더하지 않고 칸의 뒤쪽 이름 둘을 써요. 그래도 모자랄 때만 칸을 더해요 (2026-12-30 카티 결정)."""
        for (kind, meet, guide), answers in DIFFERENT.items():
            table = {s.name: s.shots for s in slots.of(kind, meet)}
            parts = {n: mine(layout(answers[0], guide, doc(kind, meet, LONG[0], {"type": "photo_count", "params": {"min": n}})), kind, meet) for n in (12, 15, 20, 60)}
            self.assertEqual((parts[15], parts[20]), (parts[12], parts[12]))
            self.assertEqual(len(parts[60]), min(8, sum(not s.asked for s in slots.of(kind, meet))))
            for n in (12, 15, 20):
                d = doc(kind, meet, LONG[0], {"type": "photo_count", "params": {"min": n}})
                out = promreader.assemble({"kind": kind, "meet": meet, "claims": "none"}, {"shape": "story", "time": "save", "read": "full"}, d, {}, "", "", False, guide, promreader.rows_of(d, guide, answers[0]))
                self.assertEqual(sum(s["count"] for s in out["shots"]), n)
                self.assertLessEqual(max(s["count"] for s in out["shots"]), 2, (kind, n, out["shots"]))      # 같은 물건은 두 장까지예요 (draft.name_photos)
                for b in out["layout"]:
                    if b["part"] in table:
                        used = [s["scene"] for s in out["shots"] if s["part"] == b["part"]]
                        self.assertEqual(used, list(table[b["part"]][:max(2, -(-b["photos"] // 2))][:b["photos"]]), b)      # 네 장까지는 앞의 두 이름이면 돼요

    def test_price_and_hours_come_early_for_someone_who_is_about_to_go(self):
        """바로 갈 곳을 찾는 사람에게는 가격과 영업시간이 앞쪽이고, "들어가는 길"이 있으면 끝의 "가는 길" 칸은 없어요. 숙소의 "가는 길"은 그대로예요."""
        for shape in ("story", "criteria"):
            base = layout(ANSWERS[0], time="now", shape=shape)
            names = [b["part"] for b in base]
            typed = {"layout": base, "axes": [{"axis": "shape", "side": shape}, {"axis": "time", "side": "now"}], "industry": {"kind": "카페·디저트", "meet": "visit"}}
            promreader.arrange(typed, [n for n in names if n != promreader.PRACTICAL] + [promreader.PRACTICAL], True)      # AI가 끝으로 보냈어요
            for parts in (names, [b["part"] for b in typed["layout"]]):
                self.assertLess(parts.index(promreader.PRACTICAL), parts.index("들어가는 길"), parts)
                self.assertNotIn("가는 길", parts)
        self.assertEqual([b["part"] for b in layout("", "", doc("숙박·여행"), time="now")].count("가는 길"), 1)
        self.assertNotIn("가는 길", promreader.candidates(doc(), GUIDE)["common"])


# 최소 1,000자에 서로 다른 답 셋씩. 읽을 사람은 모두 같아요
DIFFERENT = {
    ("음식점", "visit", "[매장 안내]\n- 주소: 솔방울로 8\n- 영업시간: 11:00~20:00\n- 들깨칼국수 9,000원"): (
        "국물이 걸쭉해서 숟가락으로 계속 떠먹었어요. 김치는 두 번 더 가져왔어요. 양이 많아서 조금 남겼어요.",
        "창가 자리에 앉았어요. 주문은 키오스크로 했는데 글씨가 커서 편했어요. 칼국수가 나오기까지 십 분 걸렸어요.",
        "골목 안쪽이라 간판을 한 번 지나쳤어요. 가격이 만 원이 안 돼서 만두도 시켰어요. 만두는 한 입에 넣기 컸어요."),
    ("카페·디저트", "visit", GUIDE): ANSWERS,
    ("생활·리빙", "ship", "[제품 정보]\n- 접은 폭 12cm, 무게 1.8kg\n- 가격 32,000원"): (
        "나사 네 개만 조이니 조립이 끝났어요. 베란다에 놓고 수건을 널어 썼어요.",
        "가벼워서 한 손으로 들었어요. 생각보다 폭이 좁아서 문 뒤에 들어갔어요. 젖은 걸레로 닦아 썼어요.",
        "상자가 커서 놀랐어요. 매일 아침 빨래를 널 때 써요. 비 오는 날에는 거실에서 썼어요."),
    ("식품", "ship", "[제품 정보]\n- 한 봉지 300g, 네 봉지\n- 냉동 보관"): (
        "국물이 진해서 밥을 말아 먹었어요. 한 봉지가 둘이 먹기에 딱 맞는 양이에요.",
        "냄비에 붓고 끓이는 데 오 분 걸렸어요. 냉동실에 세워서 넣어 뒀어요. 캠핑 갈 때 가방에 넣어 갔어요.",
        "포장이 꼼꼼했어요. 봉지째 데워서 그릇에 옮겼어요. 고기가 커서 씹는 맛이 있었어요."),
    ("반려동물", "ship", "[제품 정보]\n- 한 봉지 100g\n- 하루 두 개까지"): (
        "콩이가 봉지 소리를 듣고 뛰어왔어요. 산책 뒤에 하나씩 줬어요.",
        "알갱이가 손톱만 해서 작은 강아지도 먹기 좋아요. 뒷면에 원료가 적혀 있어요. 지퍼가 있어서 그대로 보관했어요.",
        "그릇에 담아 주니 처음에는 냄새만 맡았어요. 꼬리를 흔들며 다가왔어요. 남은 건 통에 옮겨 담았어요."),
}


def CORE(kind, meet):
    return next(s.name for s in slots.of(kind, meet) if s.core)


class CorePart(unittest.TestCase):
    """중심 칸 (2026-12-30 카티 결정): 답이 없어도 있고, 어느 칸 이야기인지 모르는 답과 메뉴·제품 이름이 나온 답이 가요."""

    def parts(self, kind, meet, memo, guide="", **more):
        return mine(layout(memo, guide, {**doc(kind, meet, *LONG), **more}), kind, meet)

    def test_an_answer_is_never_left_without_its_part(self):
        for kind, meet, memo, want in (
                ("음식점", "visit", "줄을 15분 섰어요. 비빔국수가 매콤했어요. 김치가 시원했어요.", "대표 메뉴"),
                ("반려동물", "ship", "강아지가 바로 달려왔어요. 봉지가 잘 안 뜯겼어요.", "우리 아이 반응"),
                ("반려동물", "ship", "크기가 커서 잘라 줬어요. 밀폐통에 옮겼어요.", "보관과 손질"),
                ("음식점", "visit", "", "대표 메뉴"), ("숙박·여행", "visit", "", "객실"), ("패션·잡화", "visit", "점원이 한 치수 작은 걸 권했어요.", "입거나 들어 보기")):
            self.assertIn(want, self.parts(kind, meet, memo), memo)
        got = self.parts("음식점", "visit", "줄을 15분 섰어요. 비빔국수가 매콤했어요. 김치가 시원했어요.")
        self.assertEqual(sorted(got, key=["주문", "대표 메뉴", "곁들임"].index) if len(got) == 3 else [n for n in got if n in ("주문", "대표 메뉴", "곁들임")], ["주문", "대표 메뉴", "곁들임"])      # 적은 차례예요

    def test_a_name_in_the_guide_points_to_the_core_part(self):
        guide = "[메뉴]\n- 곤드레솥밥 12,000원\n- 성인 15,000원\n- 대표 메뉴: 들깨칼국수, 도토리전"
        self.assertEqual(slots.dishes(guide), {"곤드레솥밥", "들깨칼국수", "도토리전"})
        self.assertTrue(slots.named("칼국수가 늦게 나왔어요", slots.dishes(guide)))      # 줄여 적은 것도요
        self.assertFalse(slots.named("성인 둘이 갔어요", slots.dishes(guide)))
        names = [s.name for s in slots.of("음식점", "visit")]
        told = lambda memo: slots.told(promreader.rows_of(doc("음식점"), guide, memo), names, "대표 메뉴", slots.dishes(guide))
        self.assertEqual(told("도토리전을 창가에서 받았어요. 김치를 더 가져왔어요."), ["자리", "대표 메뉴", "곁들임"])      # 다른 칸의 말이 있어도 중심 칸을 같이 둬요
        self.assertEqual(told("창가에 앉았어요. 벽에 낙서가 많았어요. 주문을 했어요. 한 입 먹고 놀랐어요."), ["자리", "주문", "대표 메뉴"])      # 중심 칸 이야기를 따로 했으면 그 차례예요
        self.assertEqual(told("김치를 더 가져왔어요. 친구랑 갔어요. 또 가고 싶어요."), ["곁들임"])      # 어느 칸의 말도 아니에요


class OrderFromAnswers(unittest.TestCase):
    def test_different_answers_give_different_posts_even_at_a_thousand_characters(self):
        for (kind, meet, guide), answers in DIFFERENT.items():
            for shape, photos in ((s, n) for s in ("story", "criteria") for n in (12, 15, 20)):
                rows = [layout(a, guide, doc(kind, meet, LONG[0], {"type": "photo_count", "params": {"min": photos}}), shape=shape) for a in answers]
                got = [tuple(mine(r, kind, meet)) for r in rows]
                self.assertEqual(len(set(got)), 3, (kind, meet, shape, got))
                for r in rows:
                    self.assertGreaterEqual(sum(b["chars"] for b in r), 1000)
                    self.assertEqual(sum(b["photos"] for b in r), photos)

    def test_a_part_with_nothing_to_say_is_added_one_by_one_and_what_the_reader_asks_comes_first(self):
        rows = promreader.rows_of(doc("생활·리빙", "ship"), "", "젖은 걸레로 닦았어요.")
        names = lambda chars, wants="", asked=(): [s.name for s in slots.pick("생활·리빙", "ship", "", rows, chars, wants=wants, asked=asked)[0]]
        self.assertEqual(names(300), ["조립과 놓기", "쓰는 장면", "손질과 보관"])                # 모자라지 않으면 셋이면 돼요
        self.assertEqual(len(names(1000)), 4)
        self.assertIn("크기와 무게", names(300, "가벼운 것을 찾는 사람"))
        self.assertEqual(promreader.asked_of({"conditions": [{"type": "judgment", "guide_quote": {"text": q}} for q in ("접은 모습을 보여 주세요", "상자는 찍지 마세요")]}), ["접은 모습을 보여 주세요"])
        self.assertIn("받은 모습", names(300, asked=["상자를 여는 모습을 찍어 주세요"]))             # 가이드가 말한 칸은 답이 없어도 둬요
        long = {b["part"]: b["chars"] for b in layout("젖은 걸레로 닦았어요.", "", doc("생활·리빙", "ship", *LONG))}
        self.assertGreaterEqual(long["손질과 보관"], long["쓰는 장면"] * 1.9)                    # 쓸 것이 있는 칸을 길게 써요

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
        self.assertLess(got[2].index("자리"), got[2].index("주문"))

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
                    got, parts = self.places(kind, meet, memo=memo, shape=shape, time="now" if memo else "save")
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
