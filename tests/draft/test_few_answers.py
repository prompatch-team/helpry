"""답이 적을 때 [예시] 줄이기, 사진 자리에 안내 말 대신 찍을 것 (2026-12-22 카티 결정). 실행: python -m unittest tests.draft.test_few_answers

AI API를 부르지 않아요. 글·가이드·답은 전부 지어낸 것이에요.
"""
import unittest
from unittest import mock

from packages.draft import draft
from packages.extractor import facts
from tests.draft.test_draft import block, cond, part

GUIDE = """달그락 공방 방문 체험단
[공방 소개]
- 흙빛동 언덕 끝에 있는 단층 공방이에요.
- 물레 자리는 여섯 개이고, 창밖으로 대나무 밭이 보여요.
- 체험 값은 32,000원이에요.
- 흙 반죽이 최고예요!
- 자세한 소개는 홈페이지를 확인해 주세요.
[작성 안내]
- 글자 수: 800자 이상
- 작품은 3주 뒤에 받아요.
"""
FEW, FULL = "친구와 다녀왔어요", "물레를 돌릴 때 손끝이 간지러웠어요. " * 15
need = lambda n=800, spaces=None: {"version": "0.4", "conditions": [cond("n", "length", min=n, count_spaces=spaces)]}
sent = lambda *a, **k: draft.build_request(*a, **k)["messages"][0]["content"]


class FewAnswers(unittest.TestCase):
    def test_the_goal_is_just_above_the_guide_number(self):
        self.assertEqual([draft.goal_chars(need(), few) for few in (False, True)], [880, 656])              # 공백을 넣고 세면 820자쯤이에요
        self.assertEqual(draft.goal_chars(need(800, False), True), 820)                                     # 공백을 빼고 세라는 가이드
        self.assertEqual(draft.goal_chars({"version": "0.4", "conditions": [], "suggested_chars": 1000}, True), 816)
        self.assertIsNone(draft.goal_chars({"version": "0.4", "conditions": []}, True))

    def test_only_a_short_answer_turns_it_on(self):
        self.assertEqual([draft.few_answers(need(), m) for m in (None, "", FEW, FULL)], [True, True, True, False])
        self.assertFalse(draft.few_answers({**need(), "campaign_type": "기자단"}, None))                    # 겪은 일을 묻지 않아요
        few, full = (sent(need(), None, memo=m, guide_text=GUIDE) for m in (FEW, FULL))
        self.assertIn("[답이 적음]", few)
        self.assertIn("본문을 656자쯤 써", few)
        self.assertNotIn("[답이 적음]", full)
        self.assertIn("대나무 밭이 보여요", full)                                                            # 모자란 글자는 가이드의 사실로 채워요 (2026-12-22)
        self.assertIn("656자쯤을 목표로", full)                                                              # 넉넉히 적어도 가이드 숫자 바로 위예요
        self.assertIn("본문을 880자 넘게 써", sent({**need(), "campaign_type": "기자단"}, None, guide_text=GUIDE))

    def test_the_shop_lines_are_facts_only(self):
        self.assertEqual(facts.intro_lines(GUIDE), ["흙빛동 언덕 끝에 있는 단층 공방이에요.", "물레 자리는 여섯 개이고, 창밖으로 대나무 밭이 보여요."])      # 값은 guide_facts가 이미 보내요
        self.assertEqual(facts.intro_lines("소개 없는 가이드\n- 글자 수: 800자 이상"), [])
        self.assertIn("대나무 밭이 보여요", sent(need(), None, memo=FEW, guide_text=GUIDE))
        grown = draft.grow_request(need(), None, {"title": "", "blocks": []}, 100, FEW, None, GUIDE)["messages"][0]["content"]
        self.assertIn("대나무 밭이 보여요", grown)

    def test_short_is_counted_the_way_the_check_counts(self):
        body = lambda n: {"title": "", "blocks": [{**block("text", part("가나다 라마바사. " * n, "memo")), "text": "가나다 라마바사. " * n}]}
        for n in (60, 80, 90):
            left = draft.length_short(body(n), need(), True)
            self.assertEqual(left > 0, draft.body_chars(body(n), need()).chars_with_spaces < 800 + draft.FEW_MARGIN, n)

    def test_the_layout_follows_the_lower_goal(self):
        reader = {"who": "물레를 처음 돌리는 사람", "layout": [{"part": "총평", "chars": 380, "photos": 1}, {"part": "자리", "chars": 500, "photos": 2}]}
        self.assertEqual([b["chars"] for b in draft.fit_layout(reader, 656)["layout"]], [283, 373])
        self.assertIs(draft.fit_layout(reader, 1000), reader)


class OwnWords(unittest.TestCase):
    """답을 넉넉히 적었을 때 (2026-12-22 카티 결정): 적은 답과 가이드에 있는 내용으로만 써요."""

    MEMO = "물레를 돌릴 때 손끝이 간지러웠어요.\n그릇 바닥이 두꺼워서 선생님이 한 번 깎아 주셨어요.\n" + "가마에서 나온 초록 접시를 두 손으로 받았어요. 딸은 토끼 모양 컵을 골랐어요. " * 5

    def tidy(self, *parts, memo=MEMO, **more):
        made = draft.tidy({"title": "", "blocks": [block("text", *parts)]}, need(), None, memo=memo, guide=GUIDE, **more)
        return [(p["text"], p["example"]) for b in made["blocks"] for p in b["parts"]], made

    def test_scenes_nobody_told_are_dropped(self):
        got, _ = self.tidy(part("물레를 돌릴 때 손끝이 간지러웠어요.", "memo"), part("창가에서 노을을 보며 따뜻한 차를 마셨어요.", "example"))
        self.assertEqual(got, [("물레를 돌릴 때 손끝이 간지러웠어요.", False)])
        few, _ = self.tidy(part("창가에서 노을을 보며 따뜻한 차를 마셨어요.", "example"), memo=FEW)
        self.assertEqual(few, [(draft.EXAMPLE_MARK + "창가에서 노을을 보며 따뜻한 차를 마셨어요.", True)])        # 거의 안 적었으면 전과 같아요

    def test_a_title_made_of_the_answers_has_no_mark(self):
        title = lambda t: draft.tidy({"title": t, "blocks": []}, need(), None, memo=self.MEMO, guide=GUIDE)["title"]
        self.assertEqual(title("초록 접시를 두 손으로 받은 후기"), "초록 접시를 두 손으로 받은 후기")
        self.assertTrue(title("피아노 연주가 좋았던 후기").startswith(draft.EXAMPLE_MARK))

    def test_a_picked_title_with_the_bloggers_own_search_word_has_no_mark(self):
        doc, title = need(), "별마을 관측소 코코아 맛 괜찮은 이유"      # "별마을 관측소"는 블로거가 적은 검색어라 가이드에도 답에도 없어요
        memo = "매점에서 코코아를 마셨어요. " + "별똥별을 세다가 목이 아팠어요. " * 15
        blocks = [{"kind": "text", "text": s, "parts": [{"text": s, "from": ["memo"]}]} for s in ("매점에서 코코아를 마셨어요.", "별똥별을 세다가 목이 아팠어요.")]
        with mock.patch.object(draft, "call_llm", lambda r: ({"title": title, "blocks": blocks}, None)):
            self.assertFalse(draft.make(doc, None, memo=memo, guide_text="천문대 방문 체험단", reader={"title": title})["title"].startswith(draft.EXAMPLE_MARK))
            self.assertTrue(draft.make(doc, None, memo=memo, guide_text="천문대 방문 체험단")["title"].startswith(draft.EXAMPLE_MARK))

    def test_the_same_answer_is_not_told_twice(self):
        got, _ = self.tidy(part("물레를 돌릴 때 손끝이 간지러웠어요.", "memo"), part("손끝이 간지러웠던 물레 돌리기였어요.", "memo"))
        self.assertEqual(len(got), 1)

    def test_the_short_copy_and_the_button_words_go(self):
        got, _ = self.tidy(part("제가 썼어요.", "memo"), part("전시 모습을 소개해요.", "guide"), part("물레를 돌릴 때 손끝이 간지러웠어요.", "memo"))
        self.assertEqual(len(got), 1)
        text = lambda s: {"kind": "text", "text": s, "parts": [{"text": s, "from": ["memo"], "example": False}]}
        made = {"blocks": [text("지난달부터 썼어요."), text("초록 냄비를 지난달부터 썼어요.")]}
        draft.drop_told_twice(made)
        self.assertEqual([b["text"] for b in made["blocks"]], ["초록 냄비를 지난달부터 썼어요."])
        # 키워드를 넣어 다시 쓴 문장은 앞의 문장과 바꾸고, 추천하는 말은 뒤에 둬요
        made = {"blocks": [text("혼자 쉬고 싶은 사람에게 추천해요."), text("초록 접시를 두 손으로 조심조심 받았어요."), text("딸은 토끼 모양 컵을 골랐어요"),
                           text("언덕 공방에서 초록 접시를 두 손으로 조심조심 받았어요."), text("언덕 공방은 혼자 쉬고 싶은 사람에게 추천해요.")]}
        draft.drop_told_twice(made, ["언덕 공방"])
        self.assertEqual([b["text"] for b in made["blocks"]], ["언덕 공방에서 초록 접시를 두 손으로 조심조심 받았어요.", "딸은 토끼 모양 컵을 골랐어요.", "언덕 공방은 혼자 쉬고 싶은 사람에게 추천해요."])

    def test_the_title_keyword_does_not_hide_a_repeat(self):
        """첫 문단에 제목 키워드를 붙여 줄여 쓴 답과 뒤에 온전히 쓴 답은 하나예요. 온전한 쪽이 첫 문단에 남아요."""
        doc = need()
        doc["conditions"].append(cond("t", "title_keyword", keywords=["은하리 천문대"]))
        full = "망원경 덮개를 열자 토성 고리가 귀걸이처럼 떠 있어서 다 같이 소리쳤어요."
        blocks = [{"kind": "text", "text": s, "parts": [{"text": s, "from": ["memo"]}]} for s in
                  ("은하리 천문대의 망원경 덮개를 열자 토성 고리가 귀걸이처럼 떠 있어요.", "매점에서 코코아를 마셨어요.", full)]
        memo = full + " 매점에서 코코아를 마셨어요. " + "별똥별을 세다가 목이 아팠어요. " * 15
        with mock.patch.object(draft, "call_llm", lambda r: ({"title": "은하리 천문대 이야기", "blocks": blocks}, None)):
            made = draft.make(doc, None, memo=memo, guide_text="은하리 천문대 방문 체험단")
        said = [p["text"] for b in made["blocks"] for p in b.get("parts") or [] if "토성" in p["text"]]
        self.assertEqual(said, [full])

    # 카톡처럼 적은 답 (2026-12-23): "ㅋㅋ"로 이은 문장이 두 번 나오거나 사라졌어요
    REST = "\n" + "번호표를 뽑고 운석 조각을 구경했어요. 매점 유리창에 별자리 스티커가 붙어 있었어요. 고개를 넘는 버스에서 창밖만 봤어요. 담요를 두 장 빌려서 무릎에 덮었어요. 해설사 목소리가 라디오 같았어요. " * 2
    ASKED = "망원경 줄에서 이십 분이나 떨었어요ㅋㅋ 결국 토성 고리를 봤어요ㅠㅠ 단 음료를 좋아하면 코코아 추천"

    def whole(self, memo, *paragraphs):
        blocks = [{"kind": "text", "parts": [{"text": s, "from": ["memo"]} for s in p]} for p in paragraphs]
        answers = iter([{"title": "천문대 이야기", "blocks": blocks}])
        with mock.patch.object(draft, "call_llm", lambda r: (next(answers, {"paragraphs": []}), None)):
            made = draft.make({"version": "0.4", "conditions": []}, None, memo=memo, guide_text="천문대 방문 체험단")
        return "\n".join(b["text"] for b in made["blocks"] if b["kind"] == "text")

    def test_sentences_joined_by_laughter_are_told_once(self):
        rest = draft.SENTENCES.split(self.REST.strip())[:5]
        split = ["망원경 줄에서 이십 분이나 떨었어요.", "결국 토성 고리를 봤어요.", "단 음료를 좋아하면 코코아 추천해요."]
        for name, first in (("나눠 씀", [split]), ("한 조각에 그대로", [[self.ASKED]]), ("빠뜨림", [])):
            for lead in ("", f"{draft.MOMENT_LEAD}: "):
                with self.subTest(name, lead=lead):
                    said = self.whole(lead + self.ASKED + self.REST, *first, rest)
                    self.assertEqual([said.count(w) for w in ("이십 분이나", "토성 고리", "코코아 추천")], [1, 1, 1], said)
                    self.assertNotRegex(said, r"[ㅋㅎㅠㅜ]\.|\[예시\]")

    def test_a_last_answer_without_a_full_stop_is_told_once(self):
        for memo in (f"{draft.MOMENT_LEAD}: 단 음료를 좋아하면 코코아 추천", "단 음료를 좋아하면 코코아 추천"):
            for written in ("단 음료를 좋아하면 코코아 추천", "단 음료를 좋아하면 코코아 추천해요."):
                for tail in (self.REST, ""):                       # 거의 안 적었을 때도
                    with self.subTest(memo, written=written, few=not tail):
                        said = self.whole(memo + tail, ["운석 조각을 구경했어요.", written])
                        self.assertEqual(said.count("코코아 추천"), 1, said)

    def test_laughter_does_not_take_the_next_sentence_away(self):
        self.assertEqual(draft.without_denial("이거 협찬 아님ㅋㅋ 접시가 예뻐서 사진을 찍었어요").strip("ㅋ "), "접시가 예뻐서 사진을 찍었어요")
        self.assertEqual([draft.ended(s) for s in ("웃었어요ㅋㅋ", "추웠어요ㅠㅠ", "코코아 추천", "좋았어요!")], ["웃었어요ㅋㅋ", "추웠어요ㅠㅠ", "코코아 추천.", "좋았어요!"])

    # 적은 답의 자리 (2026-12-22 카티 결정): 도착·주문·기다린 이야기는 앞쪽 맞는 문단 옆, 나온 이야기는 마무리 앞, 추천은 맨 뒤
    VISIT = ("망원경으로 본 토성 고리가 귀걸이 같았어요.\n관측할 별자리로 전갈자리를 골랐어요. 전갈자리 꼬리는 낚싯바늘처럼 휘어 있었어요.\n매점에서 코코아를 마셨어요.\n별을 좋아하는 아이에게 추천해요\n"
             "버스를 잘못 타서 고개를 하나 더 넘었어요. 번호표는 41번이었어요. 기다리며 운석 조각을 만져 봤어요. 집까지 오는 내내 하늘만 봤어요.")

    def place(self, paragraphs, conditions=None, memo=VISIT, kind="visit"):
        of = lambda s: "guide" if s.startswith("천문대") else "memo"
        made = {"blocks": [{"kind": "text", "text": " ".join(p), "parts": [{"text": s, "from": [of(s)], "example": False} for s in p]} for p in paragraphs]}
        draft.place_told(made, memo, conditions or need(), kind)
        return [[p["text"] for p in b["parts"]] for b in made["blocks"]]

    INTRO = ["망원경으로 본 토성 고리가 귀걸이 같았어요."]
    CHOSE, TAIL, COCOA = "관측할 별자리로 전갈자리를 골랐어요.", "전갈자리 꼬리는 낚싯바늘처럼 휘어 있었어요.", "매점에서 코코아를 마셨어요."
    WAY, TICKET, WAIT, LEFT = "버스를 잘못 타서 고개를 하나 더 넘었어요.", "번호표는 41번이었어요.", "기다리며 운석 조각을 만져 봤어요.", "집까지 오는 내내 하늘만 봤어요."
    ADVICE = "별을 좋아하는 아이에게 추천해요."

    def test_chat_words_tell_the_time_too(self):
        """마침표도 맞춤법도 없이 적은 답도 겪은 때를 알아요 (2026-12-24 카티 결정)."""
        at = lambda s: draft.staged(s)[0][1]
        for want, said in ((draft.GOING, ("언덕길 5분쯤 걸음", "버스 타고 감", "천문대 도착함")), (draft.ENTERED, ("문 열자마자 별 지도 보임", "8시 반쯤 갔는데 자리가 둘 남음", "토요일에 갔는데 붐빔")),
                           (2, ("코코아 두 잔 주문함", "운석 엽서 집음", "핫도그 시킴ㅋㅋ")), (3, ("번호 부를때까지 20분 기다림", "코코아 나올때까지 별 봄")), (draft.EATING, ("코코아 마심", "핫도그 반씩 먹음ㅋㅋ")),
                           (draft.UPSTAIRS, ("2층 올라감",)), (draft.LEFT, ("나올때 별똥별 봄", "집 가서도 하늘 봄", "담날 목 아팠음", "엽서 두 장 포장함"))):
            for s in said:
                self.assertEqual(at(s), want, s)
        for s in ("큰맘 먹음", "마음먹음", "겁먹음", "집음기 소리가 컸음", "포장함에 넣어 줌", "기다림 없이 봄", "산책 나갔는데 추웠음", "냉장고 문 열자 불 켜짐", "꽃집 가서 물어봄", "계단이 가팔라서 내려올 때 난간 잡음", "사람이 나올때까지"):
            self.assertIn(at(s), (None, 3) if s.endswith("까지") else (None,), s)

    def test_chat_answers_are_put_in_order(self):
        """다 먹은 이야기 뒤에 도착하고 기다린 이야기가 나오지 않아요 (2026-12-24 카티 결정)."""
        memo = "망원경 보고 소리 지름\n코코아 두잔 마심 핫도그 반씩 먹음\n8시 반쯤 갔는데 자리 둘 남음 주문하고 20분 기다림 나올때 별똥별 봄"
        intro, ate, came, wait, left = ["망원경 보고 소리 질렀어요."], ["코코아 두잔 마셨어요.", "핫도그 반씩 먹었어요."], "8시 반쯤 갔는데 자리 둘 남았어요.", "주문하고 20분 기다렸어요.", "나올때 별똥별 봤어요."
        got = [s for p in self.place([intro, ate, [came, wait, left], ["천문대는 새벽에 문을 닫아요."]], memo=memo) for s in p if not s.startswith("천문대")]
        self.assertEqual(got, [*intro, came, wait, *ate, left])
        made = {"blocks": [{"kind": "text", "text": " ".join(p), "parts": [{"text": s, "from": ["memo"], "example": False} for s in p]} for p in (intro, ate, ["별을 좋아하는 아이에게 추천해요."])]}
        draft.tell_rest(made, memo, None, False)                                                       # AI가 빠뜨린 줄도 문장마다 넣어서 하나씩 옮길 수 있어요
        self.assertTrue(any("갔는데" in p["text"] and "별똥별" not in p["text"] for b in made["blocks"] for p in b["parts"]), made)
        draft.place_told(made, memo, need(), "visit")
        flat = " ".join(p["text"] for b in made["blocks"] for p in b["parts"])
        self.assertEqual(sorted(map(flat.index, ("갔는데", "20분", "코코아", "별똥별", "추천"))), [flat.index(w) for w in ("갔는데", "20분", "코코아", "별똥별", "추천")], flat)

    def test_a_line_is_read_in_the_order_it_was_written(self):
        """같은 줄에는 겪은 차례대로 적어요. 도착하기 전은 가는 길, 문을 열기 전에 선 줄은 들어가기 전이에요 (2026-12-24)."""
        ats = lambda s: [at for _, at in draft.staged(s)]
        self.assertEqual(ats("버스에서 내려 언덕을 올라갔어요. 문구점 옆 계단을 올라갔어요. 6시쯤 도착했어요."), [0, 0, 0])
        self.assertEqual(ats("칠판에 이름 적고 15분 기다림. 문 열자마자 종이 울림."), [1, 1])
        self.assertEqual(ats("12시 땡하자마자 뛰어갔어요. 입구가 안 보였어요. 도착했더니 한 자리 남았어요. 우동을 시켰어요. 5분 만에 나왔어요."), [0, 0, 0, 2, 3])
        self.assertEqual(ats("도착했어요. 문을 열고 들어갔어요. 주문했어요. 계단을 올라갔어요."), [0, 1, 2, 5])
        self.assertEqual(ats("배불러서 볶음밥은 못 시켰어요."), [None])
        self.assertEqual([ats(s) for s in ("길을 헤맸어요.", "정오에 도착", "들어가니까 사람이 많았음", "나갈 때 사탕을 주셨어요.", "남은 만두는 포장해서 저녁에 구워 먹었어요.", "도착지가 멀어요.", "치즈가 들어가니 고소했어요.")], [[0], [0], [1], [8], [8], [None], [None]])

    def test_the_days_of_a_stay(self):
        """숙소: 새벽은 밤과 아침 사이, "첫날"은 첫날 낮, 방에 들어간 것은 도착한 뒤예요 (2026-12-24)."""
        ats = [draft.staged(s, "stay")[0][1] for s in ("네비가 이상한 길로 안내했어요.", "3시에 도착했어요.", "방 들어가니까 나무 향이 났어요.", "첫날 배를 탔어요.", "밤에는 별을 봤어요.", "새벽에 조금 추웠어요.", "아침에 새소리를 들었어요.", "퇴실할 때 차를 주셨어요.", "집 오는 길에 국수를 먹었어요.")]
        self.assertEqual([at for _, at in draft.staged("고개가 꼬불꼬불했어요. 4시에 도착했어요. 저녁에 국수를 먹었어요.", "stay")], [18, 19, 22])      # 같은 줄에는 차례대로 적어요
        self.assertEqual([at for _, at in draft.staged("고기를 구웠어요. 밤에는 별을 봤어요.", "stay")], [22, 22])
        self.assertEqual([at for _, at in draft.staged("아쉬운 건 방음이에요. 밤에 소리가 들렸어요.", "stay")], [None, None])
        self.assertEqual(ats, sorted(set(ats)))
        self.assertNotIn(None, ats)

    def test_an_order_told_with_the_arrival_moves_up(self):
        """적은 줄 차례대로 쓴 초안이어도 도착에 이어 적은 주문은 맛 이야기 앞이에요 (2026-12-24)."""
        memo = "망원경으로 달을 봤어요\n별 쿠키부터 먹었어요. 코코아는 진했어요\n의자가 뒤로 젖혀졌어요\n지하철에서 내려 걸었어요. 8시에 도착했어요. 코코아를 주문했어요. 5분 만에 나왔어요. 나올 때는 눈이 왔어요"
        got = " ".join(s for p in self.place([["망원경으로 달을 봤어요."], ["별 쿠키부터 먹었어요.", "코코아는 진했어요."], ["의자가 뒤로 젖혀졌어요."], ["지하철에서 내려 걸었어요.", "8시에 도착했어요.", "코코아를 주문했어요.", "5분 만에 나왔어요.", "나올 때는 눈이 왔어요."]], memo=memo) for s in p)
        order = ("지하철", "8시", "주문", "5분", "쿠키부터", "나올 때")
        self.assertEqual(sorted(map(got.index, order)), [got.index(w) for w in order], got)

    def test_how_to_write_lines_stay_out_of_the_body(self):
        """AI가 글자 수나 사진 장수 지시를 사실처럼 써도 본문에 넣지 않아요. 가게를 설명하는 숫자, 가이드가 꼭 넣으라고 한 문장, 적은 답은 둬요 (2026-12-24 카티 결정)."""
        phrase = "사진 20장 이상 찍고 싶은 천문대예요."
        doc = need()
        doc["conditions"].append({"id": "p1", "type": "required_phrase", "label": "문구", "params": {"phrase": phrase, "scope": "body"}, "guide_quote": {"text": phrase}, "countable": True})
        memo = self.MEMO + "\n저는 사진을 30장 이상 찍었어요."
        said = lambda source: ["글자 수는 900자 이상, 사진은 15장 이상이에요.", "해시태그는 #천문대 하나예요.", "사진 15장을 인화해 줘요.", "3회까지 다시 채워 줘요.", phrase]
        for source in ("guide", "memo", "example"):
            made = draft.tidy({"title": "", "blocks": [{"kind": "text", "parts": [{"text": s, "from": [source]} for s in said(source)] + [{"text": "저는 사진을 30장 이상 찍었어요.", "from": ["memo"]}]}]}, doc, None, memo=memo, guide="천문대 방문 체험단\n사진 15장을 인화해 줘요.\n3회까지 다시 채워 줘요.\n" + phrase)
            text = " ".join(b["text"] for b in made["blocks"])
            for gone in ("900자", "15장 이상", "해시태그"):
                self.assertNotIn(gone, text, source)
            self.assertIn("30장 이상 찍었어요", text)
            if source == "guide":
                for kept in ("15장을 인화", "3회까지", phrase):
                    self.assertIn(kept, text)

    def test_choosing_comes_before_waiting(self):
        """고르고 주문한 뒤에 기다려요. 사이에 집에 간 이야기가 끼어 있어도요 (2026-12-24 카티 결정)."""
        memo = "망원경 보고 소리 지름 집 가서도 별 생각남\n별 지도는 겨울 것으로 고름 종이가 빳빳했음\n8시 반쯤 갔는데 자리 둘 남음 주문하고 20분 기다림"
        got = self.place([["망원경 보고 소리 질렀어요."], ["8시 반쯤 갔는데 자리 둘 남았어요."], ["집 가서도 별 생각났어요."], ["별 지도는 겨울 것으로 고름.", "종이가 빳빳했어요."], ["주문하고 20분 기다렸어요."]], memo=memo)
        flat = " ".join(s for p in got for s in p)
        self.assertEqual(sorted(map(flat.index, ("8시", "고름", "20분", "집 가서도"))), [flat.index(w) for w in ("8시", "고름", "20분", "집 가서도")], flat)

    def test_going_home_comes_after_what_was_told_in_earlier_boxes(self):
        """때를 모르는 이야기도 나온 이야기보다 앞 칸에 적었으면 나온 이야기 앞이에요. 집까지 적은 첫 칸이 있어도요 (2026-12-24)."""
        memo = "망원경으로 달을 봤어요. 담날 아침에도 달이 생각났어요.\n의자가 뒤로 젖혀져서 목이 편했어요.\n나올 때 별똥별을 봤어요."
        got = self.place([["망원경으로 달을 봤어요."], ["나올 때 별똥별을 봤어요."], ["의자가 뒤로 젖혀져서 목이 편했어요."], ["담날 아침에도 달이 생각났어요."], ["천문대는 새벽에 문을 닫아요."]], memo=memo)
        flat = [s for p in got for s in p if not s.startswith("천문대")]
        self.assertEqual(flat, ["망원경으로 달을 봤어요.", "의자가 뒤로 젖혀져서 목이 편했어요.", "나올 때 별똥별을 봤어요.", "담날 아침에도 달이 생각났어요."])

    def test_a_used_product_has_no_visit_order(self):
        guide = "천문대 앞 가게에서 보내는 망원경을 써 보고 글을 써요"
        self.assertEqual(draft.told_kind(need(), None, guide, "주말 오후에 다녀왔어요"), "visit")
        for memo in ("일주일 안에 쓰기 시작했어요", "2주 안에 쓰기 시작했어요", "지난달부터 써 봤어요", "쓰기 시작한 때: 지난달", "쓴 사람: 이모"):
            self.assertEqual(draft.told_kind(need(), None, guide, memo), "goods", memo)
        self.assertEqual(draft.told_kind(need(), None, "별빛 펜션에서 1박 숙박하고 글을 써요", "주말 오후에 다녀왔어요"), "stay")      # 하루를 넘기면 날짜 차례예요
        self.assertEqual(draft.told_kind(need(), None, "제품명: 달그락 집게\n글자 수 700자 이상", "손잡이가 길어요"), "goods")      # 어디서 만나는지 적지 않은 제품 가이드

    def test_only_a_sentence_that_starts_at_home_is_a_home_story(self):
        """가게 이야기로 시작해 집까지 이어지는 문장은 집에 간 이야기가 아니에요 (2026-12-24 카티 결정)."""
        for said, home in (("집에 가서도 별 생각이 났어요.", True), ("집 가서도 생각남", True), ("다음 날 목이 아팠어요.", True), ("이튿날에도 생각났어요.", True), ("망원경을 못 사고 왔는데 집에 와서도 계속 그 얘기를 했어요.", False)):
            self.assertEqual(bool(draft.HOME.match(said)), home, said)

    def test_a_stay_goes_by_date(self):
        """숙소의 다음 날은 집에 간 이야기가 아니라 둘째 날이에요 (2026-12-24 카티 결정)."""
        at = [k for _, k in draft.staged("길을 잘못 들어서 늦게 도착했어요. 짐을 풀고 언덕을 걸었어요. 저녁에는 별을 봤어요. 다음 날 아침에 죽을 먹었어요. 퇴실하고 엽서를 샀어요. 집에 와서도 별이 생각났어요.", "stay")]
        self.assertEqual(at, sorted(at))
        self.assertEqual(len(set(at)), 6, at)
        self.assertEqual({k for _, k in draft.staged("8시에 도착했어요. 다 먹었어요.", "goods")}, {None})      # 제품에는 방문 차례가 없어요

    def test_what_was_a_pity_is_not_part_of_the_day(self):
        self.assertEqual([k for _, k in draft.staged("고민한 건 주차예요. 자리가 없어서 두 바퀴 돌았어요.")], [None, None])

    def test_late_scenes_go_beside_the_paragraph_they_belong_to(self):
        got = self.place([self.INTRO, [self.CHOSE, self.TAIL], [self.ADVICE, self.COCOA], ["천문대는 새벽에 문을 닫아요."], [self.WAY, self.TICKET, self.WAIT, self.LEFT]])
        self.assertEqual(got, [self.INTRO, [self.WAY, self.CHOSE, self.TICKET, self.WAIT, self.TAIL], [self.COCOA], ["천문대는 새벽에 문을 닫아요."], [self.LEFT, self.ADVICE]])
        # 나온 이야기가 먼저 나오면 마무리 앞으로. 이미 차례가 맞으면 그대로예요
        got = self.place([self.INTRO, [self.LEFT, self.CHOSE], [self.TAIL, self.COCOA], ["천문대는 새벽에 문을 닫아요."]])
        self.assertEqual(got, [self.INTRO, [self.CHOSE], [self.TAIL, self.COCOA], [self.LEFT], ["천문대는 새벽에 문을 닫아요.", self.ADVICE]])
        fine = [self.INTRO, [self.WAY, self.CHOSE, self.TICKET, self.WAIT], [self.TAIL, self.COCOA], [self.LEFT, self.ADVICE]]
        self.assertEqual(self.place(fine), fine)
        # 받아 보는 제품이면 추천만 뒤로 보내요
        self.assertEqual(self.place([[self.ADVICE], [self.COCOA], [self.WAIT]], kind="goods"), [[self.COCOA], [self.WAIT, self.ADVICE]])

    def test_the_guide_order_comes_first(self):
        order = lambda row: {"version": "0.4", "conditions": [{**cond("o", "judgment", question=row), "guide_quote": {"text": f"- 글 순서: {row}", "start": 0, "end": 9}}]}
        self.assertEqual(draft.order_items(order("언덕 → 전갈자리 → 코코아")), ["언덕", "전갈자리", "코코아"])
        self.assertEqual(draft.order_items(need()), [])
        got = self.place([self.INTRO, [self.CHOSE, self.TAIL], [self.COCOA], [self.WAY, self.ADVICE]], order("전갈자리 → 코코아 → 언덕"))
        self.assertEqual(got, [self.INTRO, [self.CHOSE, self.TAIL], [self.COCOA], [self.WAY, self.ADVICE]])           # 가는 길로 시작하지 않는 순서예요
        fact = "천문대 코코아는 우유로 끓여요."
        got = self.place([self.INTRO, [fact, self.CHOSE], [self.TAIL], [self.COCOA], [self.ADVICE]], order("외관 → 전갈자리 → 코코아"))
        self.assertEqual(got, [self.INTRO, [self.CHOSE], [self.TAIL], [self.COCOA, fact, self.ADVICE]])

    def test_a_picked_reader_the_ai_left_out_is_put_back_once(self):
        got = self.place([self.INTRO, [self.CHOSE], [self.COCOA]])
        self.assertEqual(got[-1], [self.COCOA, self.ADVICE])
        self.assertEqual(sum(self.ADVICE in p for p in self.place([[self.ADVICE], self.INTRO, [self.CHOSE], [self.COCOA]])), 1)

    def test_the_first_time_is_only_told_by_the_blogger(self):
        got, _ = self.tidy(part("물레를 돌려 본 건 이번이 처음이었어요.", "memo"), memo=self.MEMO + "\n처음 해 보는 사람에게 추천해요")
        self.assertEqual(got, [])
        got, _ = self.tidy(part("물레를 돌려 본 건 이번이 처음이었어요.", "memo"), memo=self.MEMO + "\n물레는 이번이 처음이었어요.")
        self.assertEqual(len(got), 1)

    def test_an_unknown_value_leaves_the_text_and_is_listed(self):
        got, made = self.tidy(part("물레를 돌릴 때 손끝이 간지러웠어요.", "memo"), part("주차 요금은 ○○원이에요.", "example"))
        self.assertEqual(len(got), 1)
        self.assertEqual(draft.unknown_notes(made["unknown"])[0]["label"], "주차 요금")

    def test_a_count_nobody_told_is_not_the_bloggers_word(self):
        """[예시] 없이 지어낸 일: 적지 않은 횟수를 붙이거나, 한 조각에 지어낸 문장을 같이 담은 것."""
        got, _ = self.tidy(part("날마다 물레를 돌릴 때 손끝이 간지러웠어요.", "memo"), memo=FEW + "\n물레를 돌릴 때 손끝이 간지러웠어요.")
        self.assertTrue(got[0][1])
        got, _ = self.tidy(part("물레를 돌릴 때 손끝이 간지러웠어요. 옆자리 손님이 박수를 쳐 줬어요.", "memo"), memo=FEW + "\n물레를 돌릴 때 손끝이 간지러웠어요.")
        self.assertEqual([x for _, x in got], [False, True])

    def test_a_guide_fact_has_no_mark_but_a_feeling_keeps_it(self):
        got, _ = self.tidy(part("흙빛동 언덕 끝에 있는 단층 공방이에요.", "example"), part("창밖으로 대나무 밭이 보여서 마음이 편했어요.", "example"), memo=FEW)
        self.assertEqual([x for _, x in got], [False, True])


    def test_a_shortened_guide_fact_has_no_mark(self):
        """2026-12-22 카티 결정: 가이드 문장을 줄여 쓴 사실에는 [예시]를 붙이지 않아요. 겪은 일이나 느낌이 섞이면 붙여요."""
        guide = GUIDE + "\n- 돔 천장이 열리면 은하수가 맨눈에도 보이고, 담요는 무료예요.\n- 입장은 선착순이며 음식 반입은 불가해요.\n- 손수건 준비\n- 유약은 굽는과정에서 색이 바뀌어요.\n- 주차 불가"
        def marks(*said, by="example"):
            made = draft.tidy({"title": "", "blocks": [block("text", *[part(s, by) for s in said])]}, need(), None, memo=FEW, guide=guide)
            return [p["example"] for b in made["blocks"] for p in b["parts"]]
        self.assertEqual(marks("돔 천장이 열리면 은하수가 맨눈에도 보여요.", "입장은 선착순이에요.", "손수건 준비가 필요해요.", "유약은 굽는 과정에서 색이 바뀌는 거예요."), [False] * 4)
        self.assertEqual(marks("돔 천장이 열리자 은하수를 맨눈에 봤어요.", "돔 천장이 열리면 은하수가 보여서 가슴이 두근거려요.", "돔에서는 바람 소리가 들려요."), [True] * 3)
        self.assertEqual(marks("담요는 모두 무료이고 입장은 선착순 방식이에요.", "담요는 모두 무료이고 은하수를 맨눈에 봤어요."), [False, True])      # 가이드의 두 줄을 이어 쓴 사실
        self.assertEqual(marks("주차가 돼요.", "음식 반입이 가능해요.", by="guide"), [True] * 2)


class PhotoScene(unittest.TestCase):
    def test_every_spot_shows_what_the_paragraph_before_it_says(self):
        """2026-12-22 카티 결정: 설명은 바로 앞 문단 내용과 맞게, 빈 자리는 없게."""
        text = lambda *s, by="memo": {"kind": "text", "text": " ".join(s), "parts": [{"text": x, "from": [by], "example": False} for x in s]}
        shot = lambda s="": {"kind": "photo", "text": f"[사진: {s}]" if s else "[사진]", "parts": []}
        blocks = [text("흙빛 간판 앞에서 우산을 접었어요."), shot("공방 앞"), text("작업대에 앉아 앞치마를 둘렀어요."), shot("가마 속"), shot(), text("딸이 웃었어요."), shot(),
                  text("가마 앞에서 초록 접시를 받았어요."), shot("초록 접시"), shot(), text("이 흙은 수고를 덜어 줘요.", by="guide"), shot()]
        draft.name_photos(blocks, {"conditions": []}, ["물레 앞"])
        got = [b["text"].split(": ", 1)[-1].rstrip("]") for b in blocks if b["kind"] == "photo"]
        self.assertEqual(got[:3], ["공방 앞", "작업대", "앞치마"])            # 맞지 않던 "가마 속"은 맞는 문단으로 가요
        self.assertEqual(got[4:6], ["초록 접시", "가마 속"])
        self.assertTrue(all(got), got)
        self.assertEqual([got[3], got[6]], ["더 넣을 사진"] * 2)                # "딸이 웃었어요"와 소개말 뒤에는 찍을 것이 없어요 (2026-12-29 카티 결정: 엉뚱한 물건으로 채우지 않아요)
        self.assertNotIn("수고", " ".join(got))                               # 가이드의 소개말에서 "○○을"은 찍을 것이 아니에요

    def test_the_guide_cover_photo_comes_first(self):
        row = "대표 사진은 접시 옆면으로 해 주세요"
        blocks = [{"kind": "photo", "text": f"[사진: {s}]", "parts": []} for s in ("물레 앞", "접시 옆면")]
        draft.name_photos(blocks, {"conditions": [{**cond("p", "judgment", question=row), "guide_quote": {"text": row, "start": 0, "end": len(row)}}]})
        self.assertEqual([b["text"] for b in blocks], ["[사진 1: 접시 옆면]", "[사진 2: 접시 옆면 다른 각도]"])

    def test_left_over_spots_are_spread(self):
        text = lambda s: {"kind": "text", "text": s, "parts": [{"text": s, "from": ["memo"], "example": False}]}
        blocks = [text(f"컵을 {n}개 빚었어요.") for n in range(1, 4)]
        for _ in range(7):
            blocks.insert(draft.photo_spot(blocks, len(blocks), len(blocks)), {"kind": "photo", "text": "[사진]", "parts": []})
        runs = "".join("t" if b["kind"] == "text" else "p" for b in blocks).split("t")[2:]            # 첫 문단 바로 뒤는 두지 않아요
        self.assertLessEqual(max(map(len, runs)) - min(map(len, runs)), 1, runs)

    def test_people_are_not_read_out_of_other_words(self):
        """"세 가지인데"의 지인, "찾아내서"의 아내: 같이 간 사람이 있다고 읽으면 적지 않은 사람이 초안에 들어가요."""
        for line in ("유약 색은 세 가지인데 초록으로 골랐어요", "선반에서 접시를 찾아내서 닦았어요"):
            self.assertEqual(draft.life(line), ([], []), line)
        for line in ("운동을 시작한 동기는 건강이에요", "동기 부여가 됐어요", "배우고 싶은 동기가 생겨서 신청했어요", "운동 동기가 없었어요"):      # 까닭이라는 뜻의 동기 (2026-12-23 카티 결정)
            self.assertEqual(draft.life(line)[0], [], line)
            self.assertIsNone(draft.ACTOR.search(line), line)
        for line in ("회사 동기가 접시를 골랐어요", "같이 시작한 동기가 웃었어요", "동기는 컵을 떨어뜨렸어요", "선배가 골랐어요", "후배도 웃었어요", "룸메이트는 졸았어요"):
            self.assertTrue(draft.life(line)[0], line)
            self.assertIsNotNone(draft.ACTOR.search(line), line)
        for line in ("지인과 갔어요", "지인이 접시를 골랐어요", "아내랑 갔어요", "남자친구와 갔어요", "회사 동기와 갔어요"):
            self.assertEqual(len(draft.life(line)[0]), 1, line)

    def test_only_what_to_shoot_is_left(self):
        for line, want in (("- 대표 사진은 접시 옆면으로 해 주세요.", "접시 옆면"), ("※ 물레 앞자리를 메인 사진으로 써 주세요", "물레 앞자리"), ("썸네일: 가마 문이 열린 순간", "가마 문이 열린 순간"), ("공방 전체가 보이게 해 주세요", ""),
                           ("물레가 보이는 사진을 꼭 넣어 주세요.", "물레가 보이는 사진"), ("가이드가 정한 대표 사진", ""), ("모든 접시를 한 장에 담아 주세요.", "")):
            self.assertEqual(draft.photo_scene(line), want, line)

    def test_a_copied_instruction_is_replaced_in_the_draft(self):
        blocks = [{"kind": "photo", "text": f"[사진: {t}]", "parts": []} for t in ("가이드가 정한 대표 사진", "물레 앞", "대표 사진은 접시 옆면으로 해 주세요.")]
        draft.name_photos(blocks, {"version": "0.4", "conditions": []}, [{"scene": "가이드가 정한 대표 사진"}, {"scene": "- 대표 사진은 접시 옆면으로 해 주세요."}, {"scene": "물레 앞"}, {"scene": "가마"}])
        self.assertEqual([b["text"] for b in blocks], ["[사진 1: 대표로 쓸 사진 - 접시 옆면]", "[사진 2: 물레 앞]", "[사진 3: 가마]"])


if __name__ == "__main__":
    unittest.main()
