"""블로거가 적지 않은 경험을 지어내지 않기, 첫 문단, 협찬 문구 (2026-12-19 카티 결정). 실행: python -m unittest tests.draft.test_answers_first

AI API를 부르지 않아요. 글·가이드·답은 전부 지어낸 것이에요.
"""
import re
import unittest
from pathlib import Path
from unittest import mock

from packages.checker import engine, phrases
from packages.draft import draft
from packages.extractor import extract, facts
from packages.reader import reader
from tests.draft.test_draft import block, cond, part

ROOT = Path(__file__).resolve().parents[2]
NONE = {"version": "0.4", "conditions": []}
CAT = {**cond("c1", "judgment", countable=False, question="고양이가 쓰는 모습이 있는가", about="photo"),
       "guide_quote": {"text": "고양이가 있는 분들은 고양이와 쓰는 모습도 넣어 주세요", "start": 0, "end": 28}}


def sentences(said, memo=None, guide=None):
    made = draft.tidy({"title": "", "blocks": [block("text", *[part(s, "example") for s in said])]}, NONE, None, memo, None, frozenset(), "", guide)
    return {p["text"].replace(draft.EXAMPLE_MARK, ""): p["example"] for b in made["blocks"] for p in b["parts"]}


class Life(unittest.TestCase):
    def test_circumstances_the_blogger_did_not_write_are_dropped(self):
        for s in ("우리 집 고양이는 처음에 한 발 물러났어요.", "남편이 먼저 써 봤어요.", "신혼집 거실에 두었어요.", "친구와 나눠 먹었어요."):
            self.assertEqual(sentences([s]), {}, s)
        self.assertEqual(sentences(["고양이와 지낼 곳을 찾는 분께 맞아요.", "책상 위에 올려 뒀어요."]), {"고양이와 지낼 곳을 찾는 분께 맞아요.": True, "책상 위에 올려 뒀어요.": True})
        self.assertIn("고양이가 발로 건드렸어요.", sentences(["고양이가 발로 건드렸어요."], "고양이 두 마리와 살아요"))
        # 가이드가 모두에게 말한 것은 [예시]로 남고, 그런 사정이 있는 사람에게만 한 말이거나 없다고 적었으면 빼요
        self.assertEqual(sentences(["고양이가 잘 먹었어요."], None, "고양이 간식 체험단"), {"고양이가 잘 먹었어요.": True})
        self.assertEqual(sentences(["고양이가 잘 먹었어요."], None, CAT["guide_quote"]["text"]), {})
        self.assertEqual(sentences(["고양이가 잘 먹었어요."], "고양이는 안 키워요", "고양이 간식 체험단"), {})

    def test_lines_only_for_some_people_do_not_reach_the_ai(self):
        doc = {**NONE, "conditions": [CAT, cond("c2", "photo_count", min=3)]}
        ids = lambda memo: [c["id"] for c in draft.for_blogger(doc, memo)["conditions"]]
        self.assertEqual((ids(None), ids("고양이는 안 키워요"), ids("고양이와 살아요")), (["c2"], ["c2"], ["c1", "c2"]))
        made = draft.tidy({"title": "", "blocks": [block("photo", part("고양이와 쓰는 모습", "guide"))]}, NONE, None, "고양이는 안 키워요")
        self.assertEqual(made["blocks"][0]["text"], f"[사진 1: {draft.COVER}]")

    def test_screen_uses_the_same_pattern_and_lead(self):
        js = (ROOT / "apps/web-legacy/draft.js").read_text(encoding="utf-8")
        self.assertEqual(re.search(r"const IF_HAVE = /(.+)/;", js).group(1), draft.IF_HAVE.pattern)
        self.assertEqual(re.search(r"const MOMENT_LEAD = '(.+): ';", js).group(1), draft.MOMENT_LEAD)
        for lead in re.findall(r": '([^']+)'", re.search(r"const SENT_AS = \{(.+)\};", js).group(1)):
            self.assertEqual(draft.LEADS.sub("", f"{lead}: 어제"), "어제")


class Marks(unittest.TestCase):
    MEMO = "다녀온 때: 지난주 수요일 저녁\n친구와 같이 갔어요\n국수가 나오기 전에 그릇 사진부터 찍었어요\n주방이 훤히 보여서 면 뽑는 모습을 구경했어요"

    def test_sentences_that_only_borrow_memo_words_stay_examples(self):
        made = sentences(["친구도 국수가 나오기 전에 그릇 사진을 여러 장 찍었어요.", "국수를 먹으며 친구와 저녁 늦게까지 떠들었어요."], self.MEMO)
        self.assertEqual(list(made.values()), [True, True])

    def test_guide_lines_turned_into_experience_are_examples(self):
        said = ["사진은 직접 본 화면을 썼어요.", "이렇게 쓰면 혼자서도 막히지 않아요.", "설명서가 상자에 들어 있어요."]
        made = draft.tidy({"title": "", "blocks": [block("text", *[part(s, "guide") for s in said])]}, NONE, None, guide="설명서가 상자에 들어 있습니다")
        self.assertEqual([p["example"] for p in made["blocks"][0]["parts"]], [True, True, False])

    def test_facts_written_in_the_guide_are_not_examples(self):
        guide = ("솔바람 찻집\n위치: 달빛역 3번 출구 앞 건물 2층\n쑥 라떼 6,500원, 밤 양갱 4,000원\n벽은 회벽과 원목의 조합입니다\n"
                 "양갱은 어린이도 먹기 괜찮은 무첨가 재료를 씁니다\n찻잎 봉투와 설명서가 상자에 함께 들어 있습니다")
        def marks(said):
            made = draft.tidy({"title": "", "blocks": [block("text", *[part(s, "guide") for s in said])]}, NONE, None, None, None, frozenset(), "", guide)
            return [p["example"] for p in made["blocks"][0]["parts"]]
        facts_ = ["쑥 라떼는 6,500원이었어요.", "가게는 달빛역 3번 출구 앞 건물 2층에 있었어요.", "메뉴는 쑥 라떼와 밤 양갱이 있었어요.", "벽은 회벽과 원목을 섞어서 꾸몄어요.",
                  "상자에는 찻잎 봉투와 설명서가 함께 들어 있었어요.", "양갱은 어린이도 괜찮은 무첨가 재료를 쓴다고 해요."]
        self.assertEqual(marks(facts_), [False] * len(facts_))
        lived = ["저는 쑥 라떼를 6,500원에 마셨어요.", "달빛역 3번 출구에서 금방 걸어갔어요.", "벽은 낡은 회벽이었어요.", "벽이 원목이라 아늑했어요.", "원목 벽 앞에 앉아 있었어요.", "건물 2층이 한적한 곳이었어요."]
        self.assertEqual(marks(lived), [True] * len(lived))

    def test_what_the_blogger_wrote_loses_the_mark(self):
        made = sentences(["지난주 수요일 저녁에 친구와 다녀왔어요.", "국수가 나오기 전에 그릇 사진부터 찍었어요.", "주방이 훤히 보였어요."], self.MEMO)
        self.assertEqual(list(made.values()), [False, False, False])


class Moment(unittest.TestCase):
    MEMO = "첫 문단에 쓸 경험: 문을 열자 나무 냄새가 먼저 났어요\n혼자 갔어요"

    def make(self, blocks, guide="찻집 체험단", memo=MEMO):
        sent = []
        with mock.patch.object(draft, "call_llm", lambda r: (sent.append(r), ({"title": "찻집", "blocks": blocks}, None))[1]):
            made = draft.make({**NONE, "suggested_chars": 1}, None, memo=memo, guide_text=guide)
        return [b["text"] for b in made["blocks"] if b["kind"] == "text" and not b.get("fixed")], sent[0]["messages"][0]["content"]

    def test_goes_first(self):
        first, then = block("text", part("찻집을 찾고 있었어요.", "example")), block("text", part("차를 골랐어요.", "example"), part("문을 열자 나무 냄새가 먼저 났어요.", "memo"))
        texts, asked = self.make([first, then])
        self.assertEqual(texts, ["문을 열자 나무 냄새가 먼저 났어요.", "[예시] 찻집을 찾고 있었어요. [예시] 차를 골랐어요."])
        self.assertIn(draft.MOMENT_RULE, asked)
        self.assertEqual(self.make([first])[0][0], "문을 열자 나무 냄새가 먼저 났어요.")      # AI가 빠뜨리면 적은 그대로
        texts, asked = self.make([first, then], "첫 문단에는 가게 이름을 소개해 주세요")       # 가이드가 첫 문단을 정했으면 가이드대로
        self.assertTrue(texts[0].startswith("[예시] 찻집을 찾고 있었어요."))
        self.assertNotIn(draft.MOMENT_RULE, asked)
        self.assertNotIn(draft.MOMENT_RULE, self.make([first], memo="혼자 갔어요")[1])


class Disclosure(unittest.TestCase):
    FEE, BACK, BASE = phrases.DISCLOSURE_FEE, phrases.DISCLOSURE_PAYBACK, phrases.DISCLOSURE_EXAMPLE

    def test_fixed_phrase_follows_the_guide(self):
        for guide, want in (("원고료: 3만 원", self.FEE), ("내용이 모자라면 원고료가 지급되지 않을 수 있어요", self.FEE), ("구매 후 페이백 5,000원", self.BACK),
                            ("원고료 없음", self.BASE), ("원고료는 따로 드리지 않아요", self.BASE), ("원고료 2만 원\n구매 후 페이백", self.BASE), ("구매 금액 전액 페이백", self.BASE),
                            ("원고료 2만 원\n이번 회차는 원고료가 없어요", self.BASE), ("국수 2인분 제공", self.BASE), (None, self.BASE)):
            self.assertEqual(phrases.fixed_disclosure(guide), want, guide)

    def test_draft_reader_and_check_use_the_same_phrase(self):
        ask = {"version": "0.4", "draft_text": "x", "hashtags": [], "title": None, "draft_html": None, "counts": None, "guide_text": "원고료: 3만 원"}
        self.assertEqual(draft.disclosure_lead(NONE, None, "원고료: 3만 원")[0], [self.FEE])
        self.assertEqual(reader.Ctx(NONE, {"guide_text": "원고료: 3만 원"}).sponsor, [self.FEE])
        self.assertEqual(engine.check(NONE, ask)["disclosure_example"], self.FEE)
        self.assertNotIn("disclosure_example", engine.check(NONE, {**ask, "guide_text": "국수 제공"}))      # 화면의 기존 문구
        said = {**NONE, "conditions": [cond("c1", "disclosure", phrase="달맞이에서 원고료를 받아 썼어요", position="top")]}
        self.assertEqual(draft.disclosure_lead(said, None, "페이백 있음")[0], ["달맞이에서 원고료를 받아 썼어요"])      # 가이드 문구가 먼저
        for phrase in phrases.FIXED_DISCLOSURES:
            self.assertTrue(draft.clear_disclosure(phrase))


    def test_a_guide_phrase_that_hides_the_reward_is_not_used(self):
        """2026-12-19 카티 결정: "체험단으로 참여했습니다"는 받은 것을 밝히지 않아서 쓰지 않고, 가이드에 맞는 고정 문구를 써요. 점검도 그 문구를 지킨 것으로 봐요."""
        for phrase in ("솔바람 찻집 체험단으로 참여했습니다", "솔바람 서포터즈로 활동하고 있습니다"):
            for guide, want in (("국수 2인분 제공", self.BASE), ("원고료: 3만 원", self.FEE), ("구매 후 페이백 5,000원", self.BACK)):
                doc = {**NONE, "conditions": [cond("c1", "disclosure", phrase=phrase, position="top")]}
                made = draft.fill_fixed(draft.tidy({"title": "", "blocks": [block("text", part(phrase, "guide")), block("text", part("국물이 진했어요.", "example"))]}, doc, None), doc, guide_text=guide)
                self.assertEqual(made["blocks"][0]["text"], want)
                self.assertNotIn(phrase, draft.text_of(made))
                out = engine.check(doc, {**draft.to_request(made, conditions=doc), "guide_text": guide})
                self.assertEqual((out["results"][0]["status"], out.get("disclosure_example", self.BASE)), ("kept", want))      # 기본 문구는 화면이 갖고 있어서 싣지 않아요
        clear = "솔바람 체험단으로 차를 제공받아 썼습니다"      # 받은 것을 밝힌 문구는 그대로
        self.assertEqual(draft.disclosure_lead({**NONE, "conditions": [cond("c1", "disclosure", phrase=clear, position="top")]}, None, "원고료: 3만 원")[0], [clear])

    def test_hiding_phrase_read_as_a_required_phrase_becomes_the_disclosure(self):
        guide = "본문에 '솔바람 체험단으로 참여했습니다'를 적어 주세요"
        row = lambda phrase: [{"type": "required_phrase", "label": "꼭 넣을 문구", "countable": True, "params": {"phrase": phrase, "scope": "body"}, "guide_quote": {"text": guide, "start": 0, "end": len(guide)}}]
        kept = row("솔바람 체험단으로 참여했습니다")
        extract.fill_gaps(guide, kept, [])
        self.assertEqual(kept[0]["type"], "disclosure")
        kept = row("솔바람 체험단")
        extract.fill_gaps(guide, kept, [])
        self.assertEqual(kept[0]["type"], "required_phrase")


class GuideLines(unittest.TestCase):
    def test_notices_are_not_shop_facts(self):
        self.assertEqual(facts.guide_facts("현장 사정으로 대기 시간이 길어질 수 있으니 양해해 주세요"), [])
        self.assertEqual([f["text"] for f in facts.guide_facts("토요일 점심은 웨이팅 20분쯤이에요")], ["토요일 점심은 웨이팅 20분쯤이에요"])

    def test_pleas_are_not_conditions(self):
        for label in ("자연스러운 후기", "직접 방문한 자연스러운 리뷰 작성", "경험 기반 생생한 후기"):
            self.assertTrue(extract.plea(label), label)
        for label in ("나무 향을 자연스럽게 소개", "자연스러운 색감", "솔직한 후기", "사진 10장"):
            self.assertFalse(extract.plea(label), label)
        guide = "방문한 느낌 그대로 자연스러운 후기로 부탁해요"
        kept = [{"type": "judgment", "label": "자연스러운 후기", "countable": False, "params": {"question": "x"}, "guide_quote": {"text": guide, "start": 0, "end": len(guide)}}]
        extract.drop_plain_lines(guide, kept, [])
        self.assertEqual(kept, [])


class ReaderAnswers(unittest.TestCase):
    GUIDE = "고양이 빗 체험단\n고양이가 있는 분들은 빗는 모습을 넣어 주세요"

    def test_answers_reach_the_ai_and_denied_readers_are_dropped(self):
        ctx = reader.Ctx(NONE, {"guide_text": self.GUIDE, "memo": "고양이는 안 키워서 제 머리만 빗었어요\n내돈내산이에요"})
        sent = reader.user_message(ctx)
        self.assertIn("<answers>", sent)
        self.assertNotIn("내돈내산", sent)
        self.assertNotIn("<answers>", reader.user_message(reader.Ctx(NONE, {"guide_text": self.GUIDE})))
        self.assertEqual(reader.bad_words("고양이와 사는 사람", ctx), "answers")
        self.assertIsNone(reader.bad_words("긴 머리를 빗는 사람", ctx))
        self.assertIsNone(reader.bad_words("고양이와 사는 사람", reader.Ctx(NONE, {"guide_text": self.GUIDE, "memo": "고양이와 살아요"})))
        only_some = reader.Ctx(NONE, {"guide_text": self.GUIDE.split("\n")[1], "memo": "혼자 썼어요"})      # 가이드가 있는 사람에게만 말했고 답에 없어요
        self.assertEqual(reader.bad_words("고양이와 사는 사람", only_some), "answers")
        self.assertIsNone(reader.bad_words("고양이와 사는 사람", reader.Ctx(NONE, {"guide_text": self.GUIDE, "memo": "혼자 썼어요"})))
        who = {"situation": "", "when": "", "wants": "", "alternative": "", "quote": ""}
        data = {"readers": [{"who": "고양이와 사는 사람", **who}, {"who": "긴 머리를 매일 빗는 사람", **who}]}
        self.assertTrue(any("<answers>" in p for p in reader.problems(data, ctx)))
        self.assertEqual([r["who"] for r in reader.icp_checks.build(data, ctx)], ["긴 머리를 매일 빗는 사람"])


if __name__ == "__main__":
    unittest.main()
