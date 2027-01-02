"""블로거가 적지 않은 경험을 지어내지 않기, 첫 문단, 협찬 문구 (2026-12-19 카티 결정). 실행: python -m unittest tests.draft.test_answers_first

AI API를 부르지 않아요. 글·가이드·답은 전부 지어낸 것이에요.
"""
import re
import unittest
from pathlib import Path
from unittest import mock

from packages.checker import engine, phrases
from packages.draft import draft, own
from packages.extractor import extract, facts
from packages.reader import reader, slots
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
        for lead in re.findall(r": '([^']+)'", re.search(r"const SENT_AS = \{(.+?)\};", js, re.S).group(1)):
            self.assertEqual(draft.LEADS.sub("", f"{lead}: 어제"), "어제")

    def test_screen_asks_from_the_parts_and_the_server_knows_the_picked_answers(self):
        """질문 창의 "더 떠올리게 묻는 질문"은 칸 표에 있는 칸이고 첫째가 중심 칸이에요. 고르거나 적은 때와 사람은 서버가 고른 답으로 알아봐요 (2026-12-30 카티 결정)."""
        js = (ROOT / "apps/web-legacy/draft.js").read_text(encoding="utf-8")
        asked = re.findall(r"'([^'|]+)\|(\w+)': '([^']+,[^']+)'", js[js.index("const NUDGE = {"):js.index("function nudgeOf")])
        self.assertEqual({(kind, meet) for kind, meet, _ in asked}, set(slots.SLOTS))
        for kind, meet, names in asked:
            table = {s.name: s for s in slots.of(kind, meet)}
            self.assertLessEqual(set(names.split(",")), set(table), (kind, meet))
            self.assertTrue(table[names.split(",")[0]].core, (kind, meet))
            self.assertTrue(all(f"'{n}': ['" in js for n in names.split(",")), (kind, meet))
        for said in ("주말에 묵었어요", "점심에 먹어 봤어요", "간식으로 먹어 봤어요", "제가 먹었어요", "가족이 먹었어요", "한 달 안에 듣기 시작했어요", "오늘 처음 들었어요", "제가 들었어요", "강아지가 써 봤어요", "강아지에게 줬어요", "강아지와 같이 갔어요",
                     "묵은 때: 지난 연휴", "먹어 본 때: 어제 저녁", "먹은 사람: 할머니", "듣기 시작한 때: 지난달", "들은 사람: 동생", "준 대상: 앵무새"):
            self.assertEqual([r["pick"] for r in own.rows_of(said, False, "goods")], [] if said.startswith("제가") else [True], said)      # "제가 먹었어요"는 초안에 쓸 말이 없어요
        for said in ("이웃에게 줬어요", "떡을 먹었어요", "두 개를 먹어 봤어요", "새소리가 들었어요", "빵 냄새가 좋았어요"):
            self.assertEqual([r["pick"] for r in own.rows_of(said, False, "goods")], [False], said)
        self.assertEqual([own.rows_of(x, False, "goods")[0]["said"] for x in ("먹은 사람: 할머니", "묵은 때: 지난 연휴", "준 대상: 앵무새")], ["할머니가 먹었어요", "지난 연휴에 묵었어요", "앵무새에게 줬어요"])
        self.assertEqual(own._when_who("주말에 묵었어요", "친구와 같이 갔어요"), "주말에 친구와 같이 묵었어요")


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
    """"가장 기억에 남는 순간" (2026-12-20 카티 결정): 첫 문장은 그 순간으로 가게·제품을 소개하는 한 줄, 다음 줄은 언제·누구와,
    겪은 장면은 내용이 맞는 문단에 지난 일 꼴로. 12/19에는 답을 첫 문단 맨 앞에 그대로 둬서 겪은 순간이 다녀온 때보다 먼저 나왔어요."""
    NAME = "솔방울 베이커리 카페"
    MEMO = "다녀온 때: 주말 오전\n같이 간 사람: 동생\n첫 문단에 쓸 경험: 빵을 자르자마자 무화과 향이 확 올라왔어요"
    INTRO, WHEN, SCENE = "빵을 자르는 순간 무화과 향이 확 퍼지던 곳, 솔방울 베이커리 카페예요.", "주말 오전에 동생과 다녀왔어요.", "빵을 자르자마자 무화과 향이 확 올라왔어요."
    TOLD = "주말 오전에 동생과 다녀왔어요."      # 때와 사람 문장은 답마다 정해진 꼴로 바뀌어요 (voice.trip)
    BREAD = "[예시] 무화과 깜빠뉴를 골랐어요."

    def make(self, blocks, guide="솔방울 베이커리 카페 체험단", memo=MEMO, doc=NONE):
        sent = []
        with mock.patch.object(draft, "call_llm", lambda r: (sent.append(r), ({"title": "빵집", "blocks": blocks}, None))[1]):
            made = draft.make({**doc, "suggested_chars": 1}, None, memo=memo, product=self.NAME, guide_text=guide)
        return [b["text"] for b in made["blocks"] if b["kind"] == "text" and not b.get("fixed")], sent[0]["messages"][0]["content"]

    def test_intro_line_then_when_and_the_scene_stays_in_its_paragraph(self):
        bread = block("text", part("무화과 깜빠뉴를 골랐어요.", "example"), part(self.SCENE, "memo"))
        texts, asked = self.make([block("text", part(self.INTRO, "memo"), part(self.WHEN, "memo")), bread])
        self.assertEqual(texts, [f"{self.INTRO} {self.TOLD}", f"{self.BREAD} {self.SCENE}"])      # 소개 줄에 [예시]가 없고, 장면은 되풀이로 빠지지 않아요
        self.assertIn(draft.MOMENT_RULE, asked)
        self.assertLessEqual(set(re.findall(r'"([^"]+)"', draft.MOMENT_RULE)), {draft.MOMENT_LEAD, "memo"})      # 지시문에 베낄 보기 문장이 없어요
        # 끝이 바뀐 낱말("켜자"와 "켜는", "물들었어요"와 "물드는")도 답의 말이에요. 제품도 같아요
        memo = "쓰기 시작한 때: 지난달 초\n첫 문단에 쓸 경험: 불을 켜자 책상이 노을빛으로 물들었어요"
        for said in ("불을 켜는 순간 책상이 노을빛으로 물드는 조명이에요.", "노을빛으로 책상이 물드는 달무리 스탠드를 소개해요."):      # 둘째는 실제 AI가 쓴 꼴
            made = draft.tidy({"title": "", "blocks": [block("text", part(said, "memo"))]}, NONE, None, memo, "달무리 스탠드")
            self.assertEqual([p["example"] for p in made["blocks"][0]["parts"]], [False], said)

    def test_an_intro_line_may_end_with_a_place_but_not_with_a_new_person(self):
        memo = "첫 문단에 쓸 경험: 주인이 접시마다 이름표를 꽂아 두어서 고르는 재미가 있었어요"
        for said, mark in (("솔방울 베이커리 카페는 주인이 접시마다 이름표를 꽂아 두어서 고르는 재미가 있는 곳입니다.", False),
                           ("솔방울 베이커리 카페는 손님이 접시마다 이름표를 꽂아 두어서 고르는 재미가 있는 곳입니다.", True)):
            made = draft.tidy({"title": "", "blocks": [block("text", part(said, "memo"))]}, NONE, None, memo, self.NAME)
            self.assertEqual([p["example"] for p in made["blocks"][0]["parts"]], [mark], said)

    def test_an_intro_line_with_made_up_facts_keeps_the_mark(self):
        for made_up in ("무화과 향이 확 올라오는 빵과 달콤한 크림이 있는 솔방울 베이커리 카페예요.", "빵을 자르면 무화과 향이 확 올라오는 30년 된 솔방울 베이커리 카페예요.",
                        "빵을 자르면 무화과 향이 확 올라오고 주차장과 테라스도 넓은 솔방울 베이커리 카페예요."):
            texts, _ = self.make([block("text", part(made_up, "memo"), part(self.WHEN, "memo")), block("text", part(self.SCENE, "memo"))])
            # 지어낸 수와 주차는 [예시]로도 두지 않고 빼요 (2027-01-02 카티 결정). 나머지는 [예시]예요
            self.assertEqual((made_up in "\n".join(texts), texts[0].startswith(draft.EXAMPLE_MARK)), (True, True) if "크림" in made_up else (False, False), made_up)

    def test_sentences_that_only_borrow_answer_words_keep_the_mark(self):
        """답의 낱말을 빌린 지금 꼴 문장은 소개 줄이 아니에요: 글의 첫 문장이어도, 본문에 있어도 [예시]예요."""
        borrowed = ("올해 자주 가는 무화과 빵집이에요.", "무화과 향이 올라오는 빵을 자주 사 먹는 편이에요.")
        for said in borrowed:
            self.assertTrue(self.make([block("text", part(said, "memo"), part(self.WHEN, "memo"))])[0][0].startswith(draft.EXAMPLE_MARK), said)
        texts, _ = self.make([block("text", part(self.INTRO, "memo"), part(self.WHEN, "memo")), block("text", part(self.SCENE, "memo"), *[part(s, "memo") for s in borrowed])])
        self.assertTrue(texts[1].startswith(f"{self.SCENE} {draft.EXAMPLE_MARK}{borrowed[0]}"), texts)
        self.assertNotIn(borrowed[1], " ".join(texts).replace(draft.EXAMPLE_MARK + borrowed[1], ""))      # 같은 답을 되풀이한 문장은 전처럼 빠지거나 [예시]예요

    def test_the_scene_does_not_come_before_when_and_who(self):
        """AI가 전처럼 겪은 순간을 맨 앞에 써도 언제·누구와 줄 뒤로 가요."""
        texts, _ = self.make([block("text", part(self.SCENE, "memo"), part(self.WHEN, "memo")), block("text", part("무화과 깜빠뉴를 골랐어요.", "example"))])
        self.assertEqual(texts, [f"{self.TOLD} {self.SCENE}", self.BREAD])
        texts, _ = self.make([block("text", part(self.INTRO, "memo"), part(self.SCENE, "memo"), part(self.WHEN, "memo"))])
        self.assertEqual(texts, [f"{self.INTRO} {self.TOLD} {self.SCENE}"])

    def test_a_scene_the_ai_left_out_goes_after_the_second_line(self):
        first = block("text", part(self.INTRO, "memo"), part(self.WHEN, "memo"), part("가게를 찾고 있었어요.", "example"))
        self.assertEqual(self.make([first])[0], [f"{self.INTRO} {self.TOLD} {self.SCENE} [예시] 가게를 찾고 있었어요."])
        alone = "첫 문단에 쓸 경험: 빵을 자르자마자 무화과 향이 확 올라왔어요"      # 언제·누구와를 적지 않았으면 둘째 줄 뒤, 한 줄뿐이면 그 뒤
        self.assertEqual(self.make([block("text", part("가게를 찾고 있었어요.", "example"))], memo=alone)[0], [f"[예시] 가게를 찾고 있었어요. {self.SCENE}"])
        own = "이 글은 업체로부터 빵을 제공받아 작성한 후기예요."      # AI가 따로 쓴 협찬 줄 문단은 첫 문단이 아니에요
        self.assertEqual(self.make([block("text", part(own, "guide")), first])[0][-1], f"{self.INTRO} {self.TOLD} {self.SCENE} [예시] 가게를 찾고 있었어요.")

    def test_the_guide_first_paragraph_wins(self):
        first = block("text", part("가게를 찾고 있었어요.", "example"))
        texts, asked = self.make([first, block("text", part(self.SCENE, "memo"))], "첫 문단에는 가게 이름을 소개해 주세요")
        self.assertTrue(texts[0].startswith("[예시] 가게를 찾고 있었어요."))
        self.assertNotIn(draft.MOMENT_RULE, asked)
        self.assertNotIn(draft.MOMENT_RULE, self.make([first], memo="혼자 갔어요")[1])


class Phrase(unittest.TestCase):
    """AI가 빠뜨린 꼭 넣을 문구 (2026-12-20 카티 결정): 낱말이 가장 많이 겹치는 문단에 넣고, 거의 같은 문장이 있으면 그 문장과 바꿔요.
    전에는 마지막 문단 끝에 붙여서 "추천하고 싶어요. 무화과 깜빠뉴는 매일 오전에 구워요."처럼 흐름이 끊겼어요."""
    NAME, SAID = "솔방울 베이커리 카페", "무화과 깜빠뉴는 매일 오전에 구워요."
    DOC = {**NONE, "conditions": [cond("r", "required_phrase", phrase=SAID, scope="body")]}
    FIRST, LAST = [("솔방울 베이커리 카페에 다녀왔어요.", "example"), ("무화과 빵이 궁금했어요.", "example")], [("또 가고 싶어요.", "example"), ("추천하고 싶어요.", "example")]

    def fill(self, *paragraphs, doc=DOC, memo=None):
        body = [block("text", *[part(s, source) for s, source in p]) for p in paragraphs]
        made = draft.fill_fixed(draft.tidy({"title": "x", "blocks": body}, doc, None, memo, self.NAME), doc, None, self.NAME)
        return [b["text"] for b in made["blocks"] if b["kind"] == "text" and not b.get("fixed")]

    def test_goes_into_the_paragraph_that_shares_the_most_words(self):
        texts = self.fill(self.FIRST, [("무화과 깜빠뉴를 골랐어요.", "example"), ("겉이 바삭했어요.", "example")], self.LAST)
        self.assertEqual(texts[1], f"[예시] 무화과 깜빠뉴를 골랐어요. {self.SAID} [예시] 겉이 바삭했어요.")
        self.assertEqual(texts[2], "[예시] 또 가고 싶어요. [예시] 추천하고 싶어요.")
        texts = self.fill(self.FIRST[:1], [("커피를 마셨어요.", "example"), ("자리가 편했어요.", "example")], self.LAST)      # 겹치는 문단이 없으면 전처럼 끝에
        self.assertTrue(texts[-1].endswith(f"추천하고 싶어요. {self.SAID}"), texts)

    def test_greeting_and_disclosure_paragraphs_do_not_count_as_the_first_paragraph(self):
        """앞에 인사 문단이나 AI가 따로 쓴 협찬 문단이 있어도 소개 줄이 있는 첫 문단에는 넣지 않아요 (실제 AI 답의 짜임)."""
        first = [(Moment.INTRO, "memo"), ("오전에 동생과 다녀왔어요.", "example")]
        bread = [("무화과 깜빠뉴를 골랐어요.", "example"), ("오전이라 빵이 따뜻했어요.", "example")]
        for opening in ([("안녕하세요 모카예요", "style")], [("이 글은 업체로부터 빵을 제공받아 작성한 후기예요.", "guide")]):
            body = [block("text", *[part(s, source) for s, source in p]) for p in (opening, first, bread, self.LAST)]
            card = {"version": "0.5", "made_from": 3, "opening": "안녕하세요 모카예요", "closing": ""}
            made = draft.fill_fixed(draft.tidy({"title": "x", "blocks": body}, self.DOC, card, Moment.MEMO, self.NAME), self.DOC, card, self.NAME)
            texts = [b["text"] for b in made["blocks"] if b["kind"] == "text" and not b.get("fixed")]
            self.assertNotIn(self.SAID, texts[1], opening)
            self.assertIn(f"무화과 깜빠뉴를 골랐어요. {self.SAID}", texts[2], opening)

    def test_takes_the_place_of_a_sentence_that_says_nearly_the_same(self):
        texts = self.fill(self.FIRST, [("무화과 깜빠뉴는 매일 오전에 굽는 대표 메뉴예요.", "guide"), ("겉이 바삭했어요.", "example")], self.LAST)
        self.assertEqual(texts[1], f"{self.SAID} [예시] 겉이 바삭했어요.")
        self.assertEqual(" ".join(texts).count("매일 오전"), 1)

    def test_blogger_answers_and_keyword_sentences_are_not_replaced(self):
        mine = "무화과 깜빠뉴는 매일 오전에 굽는다고 들었어요."
        texts = self.fill(self.FIRST, [(mine, "memo"), ("겉이 바삭했어요.", "example")], self.LAST, memo="무화과 깜빠뉴는 매일 오전에 굽는다고 들었어요")
        self.assertTrue(texts[1].startswith(f"{mine} {self.SAID}"), texts)
        counted = {**NONE, "conditions": [*self.DOC["conditions"], cond("k", "keyword_count", keywords=["동네 빵집"], min=1, pick="any", scope="body")]}
        keyword = "동네 빵집의 무화과 깜빠뉴는 매일 오전에 굽는 메뉴예요."
        texts = self.fill(self.FIRST, [(keyword, "guide"), ("겉이 바삭했어요.", "example")], self.LAST, doc=counted)
        self.assertIn("동네 빵집의 무화과 깜빠뉴는", texts[1])
        self.assertIn(self.SAID, texts[1])

    def test_the_first_paragraph_with_the_intro_line_is_not_picked(self):
        """소개 줄에 이름과 "무화과"가 있어도 문구는 빵 문단에 들어가요 (두 규칙을 같이 켠 초안)."""
        blocks = [block("text", part(Moment.INTRO, "memo"), part(Moment.WHEN, "memo")),
                  block("text", part("무화과 깜빠뉴를 골랐어요.", "example"), part(Moment.SCENE, "memo")), block("text", *[part(s, source) for s, source in self.LAST])]
        with mock.patch.object(draft, "call_llm", lambda r: ({"title": "빵집", "blocks": blocks}, None)):
            made = draft.make({**self.DOC, "suggested_chars": 1}, None, memo=Moment.MEMO, product=self.NAME, guide_text="솔방울 베이커리 카페 체험단")
        texts = [b["text"] for b in made["blocks"] if b["kind"] == "text" and not b.get("fixed")]
        self.assertEqual(texts[0], f"{Moment.INTRO} {Moment.TOLD}")
        self.assertEqual(texts[1], f"[예시] 무화과 깜빠뉴를 골랐어요. {self.SAID} {Moment.SCENE}")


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
