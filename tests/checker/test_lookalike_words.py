"""비슷해 보이지만 뜻이 다른 말 (2027-01-01). 걸려야 하는 보기와 걸리면 안 되는 보기를 같은 수로 둬요. 보기는 모두 지어낸 것이에요."""
import unittest

from packages.checker import engine, phrases, photo_rules
from packages.extractor import extract

BODY = "\n\n점심에 국수를 먹으러 갔어요. 육수가 맑았어요.\n\n자리는 창가였어요."


def req(text: str, **more) -> dict:
    return {"version": "0.4", "input_mode": "html", "counts_source": "parsed", "title": "달빛국수 후기", "draft_text": text, "photo_count": None,
            "video_count": None, "has_map": None, "links": [], "hashtags": [], "media": [], **more}


def check(text: str, *conds, **more) -> dict:
    return engine.check({"version": "0.4", "conditions": list(conds)}, req(text, **more))


def cond(kind: str, label: str, params: dict, countable: bool, quote: str) -> dict:
    return {"id": "c1", "type": kind, "label": label, "countable": countable, "params": params, "guide_quote": {"text": quote, "start": 0, "end": len(quote)}}


SHOWN = cond("disclosure", "협찬 문구", {"phrase": None, "position": "top"}, True, "협찬 문구를 글 맨 위에 넣어 주세요")
FIXED = cond("disclosure", "협찬 문구", {"phrase": "본 글은 제품을 제공받아 썼습니다", "position": "top"}, True, "본 글은 제품을 제공받아 썼습니다")
NO_CONS = cond("judgment", "부정적인 내용 쓰지 않기", {"question": "단점이나 아쉬운 점을 쓰지 않았는가"}, False, "부정적인 내용은 삼가 주세요")


class Each(unittest.TestCase):
    def each(self, rows, look):
        for text in rows:
            with self.subTest(text=text):
                look(text)


class Disclosure(Each):
    def states(self, text, *conds, **more):
        out = check(text + BODY, *(conds or (SHOWN,)), **more)
        return out["results"][0]["status"], out["principles"][0]["status"]

    def test_saying_it_was_not_given_is_no_disclosure(self):
        self.each(("협찬 아니에요. 제가 샀어요.", "제품을 제공받지 않았어요.", "협찬은 전혀 안 받았어요.", "원고료 없이 쓴 글이에요.", "소정의 원고료를 받지 않았습니다.",
                   "이 글은 유료 광고가 아닙니다.", "무엇도 제공받은 적이 없어요.", "협찬 X"), lambda t: self.assertEqual(self.states(t), ("missing", "missing")))

    def test_what_was_given_still_counts(self):
        self.each(("원고료는 받지 않고 제품만 제공받아 썼어요.", "제품을 제공받았지만 좋게만 쓰지 않았어요.", "협찬이 아니었으면 몰랐을 가게예요.", "협찬받은 글이에요.", "소정의 원고료를 받아 썼습니다.",
                   "유료 광고예요.", "제공받은 그릇은 흰색이에요.", "협찬 글이지만 안 좋은 점도 적었어요."), lambda t: self.assertEqual(self.states(t), ("kept", "kept")))

    def test_the_title_and_pictures_follow_the_same_words(self):
        self.assertEqual(self.states("국수 이야기예요.", title="달빛국수 (협찬 아님)"), ("missing", "missing"))
        self.assertEqual(self.states("국수 이야기예요.", title="달빛국수 (협찬)"), ("kept", "kept"))
        self.assertEqual([photo_rules.is_disclosure(t, []) for t in ("협찬 아님", "제공받지 않음", "제품 협찬", "제공받아 작성")], [False, False, True, True])

    def test_unclear_words_are_left_to_the_blogger(self):
        self.each(("무료로 받아서 썼어요.", "업체에서 초대해 주셔서 다녀왔어요.", "사장님 초대로 갔어요.", "무료로 체험해 봤어요."),
                  lambda t: self.assertEqual(self.states(t), ("hold", "hold")))

    def test_other_visits_and_gifts_are_not_unclear(self):
        self.each(("주차는 무료로 이용했어요.", "친구가 초대해 줘서 다녀왔어요.", "가게에서 동생을 불러 같이 먹었어요.", "생일 선물로 받은 컵이에요."),
                  lambda t: self.assertEqual(self.states(t), ("missing", "missing")))

    def test_unclear_words_do_not_replace_what_the_guide_fixed(self):
        self.assertEqual(self.states("무료로 받아서 썼어요.", FIXED)[0], "missing")
        self.assertEqual(self.states("국수 이야기예요.\n\n끝으로, 무료로 받은 국수예요."), ("missing", "missing"))      # 밝히는 자리가 아니에요


class AiBan(Each):
    def test_a_penalty_for_using_ai_is_a_ban(self):
        self.each(("생성형 AI 활용 시 원고료 미지급", "자동 글쓰기 프로그램 사용 시 취소", "AI로 작성하면 선정이 취소됩니다", "AI 사용시 원고료가 지급되지 않아요", "챗GPT 사용이 확인된 경우 선정에서 탈락해요",
                   "생성형 AI 사용 시 체험이 취소돼요"), lambda t: self.assertTrue(extract.ai_ban(t)["banned"]))

    def test_other_cancellations_are_not(self):
        self.each(("챗봇 이용 시 예약 취소가 빨라요", "AI 사용 안내: 주문 취소는 전화로 해 주세요", "방문하지 않을 시 선정 취소", "리뷰를 안 올리면 원고료 미지급", "AI 활용 시 취소 수수료를 알려 줘요",
                   "AI 글쓰기 수업 후기예요. 결석 시 수강이 취소돼요"), lambda t: self.assertFalse(extract.ai_ban(t)["banned"]))


class NoCons(Each):
    def test_guides_that_ask_for_only_good_words(self):
        self.each(("비방 금지", "욕설, 비방은 삼가 주세요", "긍정적으로 작성 부탁드려요", "긍정적인 글로 적어 주세요", "전체적으로 긍정적으로 써 주시기 바랍니다", "부정적인 내용은 빼 주세요"),
                  lambda t: self.assertTrue(phrases.NO_CONS.search(t)))

    def test_other_shops_and_honest_reviews(self):
        self.each(("타 업체 비방 금지", "경쟁사 비방은 하지 말아 주세요", "다른 가게를 비교하거나 비방하지 마세요", "긍정적인 후기만 바라는 것은 아니에요", "긍정적으로 검토 부탁드립니다", "비방 없이 솔직하게 써 주세요"),
                  lambda t: self.assertFalse(phrases.NO_CONS.search(t)))

    def result(self, text, c=NO_CONS):
        r = check("제품을 제공받아 썼어요." + "\n\n" + text, c)["results"][0]
        return r["status"], len(r["draft_spans"])

    def test_clear_complaints_are_shown_as_something_to_fix(self):
        self.each(("불친절해서 기분 나빴어요.", "맛이 없었어요.", "맛없어요.", "서비스가 최악이었어요.", "솔직히 실망했어요."), lambda t: self.assertEqual(self.result(t)[0], "missing"))

    def test_turned_around_complaints_are_not(self):
        self.each(("불친절하지 않았어요.", "맛이 없을 수가 없어요.", "맛없는 메뉴가 없었어요.", "전혀 불쾌하지 않았어요.", "실망할 일이 없었어요."), lambda t: self.assertEqual(self.result(t), ("hold", 0)))

    def test_words_that_may_be_about_something_else_are_only_shown(self):
        self.each(("더러웠어요.", "비쌌어요.", "시끄러웠어요.", "다른 가게는 맛이 없었어요.", "예전에 쓰던 컵은 실망스러웠어요."), lambda t: self.assertEqual(self.result(t), ("hold", 1)))

    def test_everyday_words_are_left_alone(self):
        self.each(("비싸지 않았어요.", "시끄럽지도 않고 좋았어요.", "불편한 점이 없었어요.", "아쉬운 점은 전혀 없었어요.", "국물이 맑았어요."), lambda t: self.assertEqual(self.result(t), ("hold", 0)))

    def test_a_guide_line_about_good_words_is_read_from_its_quote(self):
        said = cond("judgment", "긍정적인 리뷰 작성", {"question": "좋은 점을 적었는가"}, False, "긍정적으로 작성 부탁드려요")
        self.assertEqual(self.result("맛이 없었어요.", said)[0], "missing")
        photo = cond("judgment", "밝은 사진", {"question": "사진이 밝은가"}, False, "사진은 밝게, 비방 금지")
        self.assertEqual(self.result("맛이 없었어요.", photo), ("hold", 0))


class Healed(Each):
    def found(self, text):
        out = check("제품을 제공받아 썼어요." + "\n\n" + text)
        return [(p["status"], p["group"], len(p["draft_spans"])) for p in out["principles"] if p["rule_id"] == "p12"]

    def test_saying_an_illness_got_better_is_shown(self):
        self.each(("당뇨가 나았어요.", "통증이 없어졌어요.", "붓기가 빠졌어요.", "두통이 싹 사라졌어요.", "머리가 덜 빠져요.", "염증이 많이 가라앉았어요."),
                  lambda t: self.assertEqual(self.found(t), [("hold", "look", 1)]))

    def test_ordinary_feelings_are_not(self):
        self.each(("피부가 촉촉해요.", "머리가 금방 말라요.", "얼룩이 없어졌어요.", "물을 붓기가 편했어요.", "두통이 있는 날에 갔어요.", "통증이 없어졌으면 좋겠어요."),
                  lambda t: self.assertEqual(self.found(t), []))


class LongText(unittest.TestCase):
    def test_repeated_words_end_quickly(self):
        import time
        for piece in (" ", "\t", "비싸는", "협찬은", "는 ", "긍정적으로 작성 ", "비방 ", "AI 사용 시 ", "통증이 많이 ", "불편한한한", "업체에서 "):
            text, start = piece * (20000 // len(piece)), time.perf_counter()
            phrases.cons_said(text), phrases.NO_CONS.search(text), phrases.HEALED.search(text), phrases.MAYBE_GIVEN.search(text), extract.BAN_AFTER.match(text)
            [phrases.denied(text, i) for i in range(0, len(text), 50)]
            [phrases.cons_said(word + text + "뷁") for word in ("비싸는", "맛이 없었어요")]
            self.assertLess(time.perf_counter() - start, 2, piece)


if __name__ == "__main__":
    unittest.main()
