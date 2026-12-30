"""끝맺음을 말투 카드에 맞추기와 첫 소개 줄의 이름 (2026-12-29 카티 결정). 글과 카드는 모두 지어냈어요. AI API를 부르지 않아요."""

import time
import unittest

from packages.draft import draft, own
from tests.draft.test_own import written

CARDS = {
    "니다": {"tails": [{"form": "다", "share": 1}], "endings": [{"form": "니다", "share": 1}]},
    "음": {"tails": [{"form": "음", "share": 0.5}, {"form": "함", "share": 0.3}, {"form": "감", "share": 0.1}]},
    "": {"tails": [{"form": "음", "share": 0.5}, {"form": "요", "share": 0.5}]},
}
ENDS = (  # (적은 문장, "니다" 카드, "음" 카드)
    ("친구와 같이 다녀왔어요.", "친구와 같이 다녀왔습니다.", "친구와 같이 다녀왔음."), ("접시 3개를 골랐어요!", "접시 3개를 골랐습니다!", "접시 3개를 골랐음!"),
    ("단맛은 안 났어요", "단맛은 안 났습니다", "단맛은 안 났음"), ("혼자서는 못 들었어요.", "혼자서는 못 들었습니다.", "혼자서는 못 들었음."),
    ("계단이 좁은 점이에요.", "계단이 좁은 점입니다.", "계단이 좁은 점임."), ("새 가게가 아니에요.", "새 가게가 아닙니다.", "새 가게가 아님."),
    ("다음 주에 또 갈 거예요.", "다음 주에 또 갈 겁니다.", "다음 주에 또 갈 거임."), ("초보에게 추천해요.", "초보에게 추천합니다.", "초보에게 추천함."),
    ("누를 때마다 색이 바뀌어요.", "누를 때마다 색이 바뀝니다.", "누를 때마다 색이 바뀜."), ("모닥불을 피워요.", "모닥불을 피웁니다.", "모닥불을 피움."),
    ("국수와 김치가 나와요.", "국수와 김치가 나옵니다.", "국수와 김치가 나옴."), ("자리가 많아요ㅋㅋ", "자리가 많습니다ㅋㅋ", "자리가 많음ㅋㅋ"),
    ("벽 높이는 4.5m예요.", "벽 높이는 4.5m입니다.", "벽 높이는 4.5m임."), ("소금은 2%예요.", "소금은 2%입니다.", "소금은 2%임."),      # 단위 뒤, 르 줄기, 줄을 서다 (2026-12-30)
    ("발에 맞는 크기로 골라요.", "발에 맞는 크기로 고릅니다.", "발에 맞는 크기로 고름."), ("버튼을 눌러요.", "버튼을 누릅니다.", "버튼을 누름."), ("벽 앞에 줄을 서요.", "벽 앞에 줄을 섭니다.", "벽 앞에 줄을 섬."),
    ("소리가 나요.", "소리가 납니다.", "소리가 남."), ("한 시간이면 끝나요.", "한 시간이면 끝납니다.", "한 시간이면 끝남."), ("혼자 조립하기 쉬워요.", "혼자 조립하기 쉽습니다.", "혼자 조립하기 쉬움."),      # 낱말로 정한 끝 (2026-12-30)
    ("서랍에서 꺼내요.", "서랍에서 꺼냅니다.", "서랍에서 꺼냄."), ("생각보다 추워요.", "생각보다 춥습니다.", "생각보다 추움."), ("동생을 도와요.", "동생을 돕습니다.", "동생을 도움."),
    ("물을 부어요.", "물을 붓습니다.", "물을 부음."), ("날마다 만들어요!", "날마다 만듭니다!", "날마다 만듦!"), ("불을 꺼요.", "불을 끕니다.", "불을 끔."), ("화살표를 가리켜요.", "화살표를 가리킵니다.", "화살표를 가리킴."),
    ("오는 길에 잠깐 들러요.", "오는 길에 잠깐 들릅니다.", "오는 길에 잠깐 들름."), ("아이가 자주 놀라요.", "아이가 자주 놀랍니다.", "아이가 자주 놀람."), ("약하게 틀어요.", "약하게 틉니다.", "약하게 틂."),
    ("하나 더 시켜요.", "하나 더 시킵니다.", "하나 더 시킴."), ("주말마다 다녀요.", "주말마다 다닙니다.", "주말마다 다님."), ("거리가 길어요.", "거리가 깁니다.", "거리가 긺."), ("언니가 가져가요.", "언니가 가져갑니다.", "언니가 가져감."),
)
STAYS = ("공원에서 조금 걸어요.", "음악을 들어요.", "이건 제 꺼요.", "어떤 책이 있나요", "안녕히 계세요.", "불을 꺼 뒀대요.", "멀리서 왔네요.", "조금 비싸서요.", "이거 괜찮을까요?", "학생들이 만든 거래요.", "금방 식는대요.", "사장님이 직접 굽더라고요.", "한 번 가 보셔요.", "맛있잖아요.", "꼭 들러 보세요.",
         "여기 비싼가 봐요.", "사장님이 \"또 와요.\"", "의자", "[예시] 색은 ○○")


class CardEnds(unittest.TestCase):
    def test_only_the_ending_follows_the_card(self):
        for said, *want in ENDS:
            for kind, text in zip(("니다", "음"), want):
                self.assertEqual(own.card_kind(CARDS[kind]), kind)
                self.assertEqual(own.card_end(said, kind), text)
                self.assertEqual(own.card_end(text, kind), text)                         # 두 번 해도 그대로

    def test_a_formal_line_on_a_short_card(self):
        for said, want in (("혼자 조립하기 쉽습니다.", "혼자 조립하기 쉬움."), ("길이 좁습니다.", "길이 좁음."), ("자리가 있습니다.", "자리가 있음.")):
            self.assertEqual(own.card_end(said, "음"), want)

    def test_a_question_another_persons_words_and_unsure_ends_stay(self):
        for said in STAYS:
            for kind in ("니다", "음"):
                self.assertEqual(own.card_end(said, kind), said)

    def test_a_mixed_card_and_fixed_lines_change_nothing(self):
        part = lambda text, by: {"text": text, "from": [by], "example": False}
        made = lambda: {"title": "", "blocks": [{"kind": "text", "text": "", "parts": [part("안녕하세요 모래예요.", "style"), part("동생과 갔어요.", "memo"), part("예약은 전화로 받아요 ✌️", "guide")]}]}
        for card in (CARDS[""], None, {"tails": [{"form": "다", "share": 1}], "endings": [{"form": "했다", "share": 1}]}):
            d = made()
            own.match_ends(d, card, [])
            self.assertEqual(d, made())
        d = made()
        own.match_ends(d, CARDS["니다"], ["예약은 전화로 받아요"])
        self.assertEqual([p["text"] for p in d["blocks"][0]["parts"]], ["안녕하세요 모래예요.", "동생과 갔습니다.", "예약은 전화로 받아요 ✌️"])


class Waves(unittest.TestCase):
    """문장 끝의 물결표는 카드가 쓰는 만큼만 (2026-12-30 카티 결정)."""

    def told(self, lines, rate, version="0.6", fixed=(), title="조용한 책방 후기~", **more):
        part = lambda x: {"text": x, "from": ["memo"], "example": False} if isinstance(x, str) else {"text": x[0], "from": [x[1]], "example": False}
        d = {"title": title, "blocks": [{"kind": "text", "text": "", "parts": [part(x)]} for x in lines]}
        own.waves(d, version and {"version": version, "marks": {"tilde_per_100": rate, **more}}, list(fixed))
        return d["title"], [b["parts"][0]["text"] for b in d["blocks"]]

    def test_only_as_often_as_the_card_and_never_twice_in_a_row(self):
        many = [f"{n}번째 책도 재미있었어요~~" for n in "가나다라마바사아자차카타파하거"]
        for rate, most in ((100, 3), (20, 3), (10, 1), (5, 0), (4, 0), (0, 0), (None, 0)):
            title, got = self.told(many, rate)
            at = [i for i, s in enumerate(got) if "~" in s]
            self.assertEqual((title, len(at)), ("조용한 책방 후기", most))
            self.assertTrue(all(b - a >= 5 for a, b in zip(at, at[1:])))
            self.assertFalse([s for s in got if "~~" in s or not s.endswith(("요~", "요."))])
        self.assertFalse([s for s in self.told(many, 100, "0.5")[1] + self.told(many, 0, None)[1] if "~" in s])      # 옛 카드의 숫자는 범위까지 센 것이라 안 써요
        self.assertEqual(self.told(many[:1], 0, period_per_100=0)[1], ["가번째 책도 재미있었어요"])

    def test_a_long_run_of_marks_is_quick(self):
        for unit in ("ㅎ~", "~", "요~ ", "가~", "!"):
            began = time.monotonic()
            self.told([(unit * 3000)[:3000] + "가"], 100)
            self.assertLess(time.monotonic() - began, 1, unit)

    def test_ranges_shop_facts_and_guide_phrases(self):
        lines = ["문은 10~21시에 열어요.", "10시~", "2~3명이 앉아요.", ("주차는 두 시간이에요~", "guide"), ("책 읽기 좋은 곳~", "head"), "은모래 책방에서 만나요~", ("안녕하세요 모래예요~~", "style"), "바로 다음 줄이에요~", "이제 끝~! 책을 샀어요.", "책이 많아요~~ 의자도 편해요.", "처음~~ 십 분은 조용했어요."]
        got = self.told(lines, 100, fixed=["은모래 책방에서 만나요"])[1]
        self.assertEqual(got, ["문은 10~21시에 열어요.", "10시~", "2~3명이 앉아요.", "주차는 두 시간이에요.", "책 읽기 좋은 곳", "은모래 책방에서 만나요.", "안녕하세요 모래예요~~", "바로 다음 줄이에요.", "이제 끝~! 책을 샀어요.", "책이 많아요. 의자도 편해요.", "처음~ 십 분은 조용했어요."])
        self.assertEqual(self.told([*"가나다라", "책을 샀어요~", ("또 올게요~", "style")], 100)[1][4:], ["책을 샀어요.", "또 올게요~"])      # 마무리 인사와 이어지지 않게
        self.assertEqual(self.told([*"가나다라", "은모래 책방이 조용했어요~"], 100, fixed=["은모래 책방"])[1][4:], ["은모래 책방이 조용했어요~"])      # 키워드가 가운데에 있으면 괜찮아요
        self.assertEqual(self.told(["은모래에서 만나요~"], 0, fixed=["은모래에서 만나요~"])[1], ["은모래에서 만나요~"])      # 문구에 든 물결표는 문구 그대로

    def test_the_ai_hears_about_it_only_when_the_card_uses_it(self):
        card = {"version": "0.6", "made_from": 1, "tails": [{"form": "요", "share": 1}], "marks": {"tilde_per_100": 30}}
        self.assertIn("물결표(~): 문장 5개에 하나까지", draft.describe(card))
        self.assertIn("5개에 하나까지만", own.tone_line(card))
        for other in ({**card, "version": "0.5"}, {**card, "marks": {"tilde_per_100": 4}}, {**card, "marks": {"tilde_per_100": None}}):
            self.assertNotIn("물결", draft.describe(other))
            self.assertNotIn('"~"는', own.tone_line(other))


class OpeningName(unittest.TestCase):
    MEMO = "첫 문단에 쓸 경험: 책마다 주인이 쓴 쪽지가 끼워져 있어서 그걸 읽는 재미가 있었어요.\n주말에 다녀왔어요\n창가 자리에 앉아서 그림책 두 권을 읽었어요."

    def told(self, *lines):
        rows = own.rows_of(self.MEMO, False)
        made = {"title": "", "blocks": [{"kind": "text", "text": "", "parts": written(*lines)}]}
        for p in made["blocks"][0]["parts"]:
            p["example"] = False
        own.retell(made, rows, {}, None, ["은모래 책방"])
        return [p["text"] for b in made["blocks"] for p in b["parts"]]

    def test_the_first_line_keeps_the_name(self):
        for line in ("은모래 책방은 책마다 주인이 쓴 쪽지가 끼워져 있어서 읽는 재미가 있는 곳이에요.", "은모래 책방에는 책마다 주인이 쓴 쪽지가 끼워져 있어서 그걸 읽는 재미가 있었어요."):
            self.assertIn(line, self.told(line, "주말에 다녀왔어요."))

    def test_greeting_then_the_first_line_then_when_then_the_rest(self):
        """소개 줄이 이름을 지켜도 인사가 먼저이고, 언제·누구와가 장면보다 먼저예요 (2026-12-20 카티 결정)."""
        memo = "첫 문단에 쓸 경험: 책마다 주인이 쓴 쪽지가 끼워져 있어서 그걸 읽는 재미가 있었어요. 쪽지 하나를 보고 시집을 샀어요.\n주말에 다녀왔어요\n친구와 같이 갔어요"
        hello, first = "안녕하세요 모래예요.", "은모래 책방은 책마다 주인이 쓴 쪽지가 끼워져 있어서 읽는 재미가 있는 곳이에요."
        rows, made = own.rows_of(memo, False), {"title": "", "blocks": [{"kind": "text", "text": "", "parts": [{"text": hello, "from": ["style"], "example": False}, *written(first, "주말에 다녀왔어요.")]}]}
        for p in made["blocks"][0]["parts"]:
            p["example"] = False
        own.retell(made, rows, {}, None, ["은모래 책방"])
        own.regroup(made, rows)
        self.assertEqual([p["text"] for b in made["blocks"] for p in b["parts"]], [hello, first, "주말에 다녀왔어요.", "친구와 같이 갔어요.", "쪽지 하나를 보고 시집을 샀어요."])

    def test_a_name_stuck_after_a_finished_sentence_is_bent(self):
        """끝난 문장 뒤에 가게 이름을 그대로 붙인 줄 (2026-12-30: "소리를 질렀어요 너럭바위 실내 클라이밍임")."""
        names = ["너럭바위 실내 클라이밍", "실내 클라이밍", "솔방울 목공방", "고요 침대 조명"]
        bent = {"팔이 떨려서 소리를 질렀어요 너럭바위 실내 클라이밍이에요.": "팔이 떨려서 소리를 질렀던 너럭바위 실내 클라이밍이에요.", "나무가 매끈해졌어요 솔방울 목공방": "나무가 매끈해졌던 솔방울 목공방이에요.",
                "불빛이 정말 좋아요 고요 침대 조명이에요.": "불빛이 정말 좋아요."}
        for text, want in bent.items():
            self.assertEqual(draft.bend_to_name(text, names), want)
        for text in ("남편이 안 깼던 고요 침대 조명이에요.", "제가 고른 고요 침대 조명이에요.", "주말에 솔방울 목공방에 다녀왔어요.", "자리가 있어요. 솔방울 목공방은 2층이에요."):
            self.assertEqual(draft.bend_to_name(text, names), text)

    def test_the_ai_line_is_bent_when_the_draft_is_read(self):
        said = "팔이 떨려서 소리를 질렀어요 너럭바위 실내 클라이밍이에요."
        got = draft.tidy({"title": "", "blocks": [{"kind": "text", "parts": [{"text": said, "from": ["memo"]}]}]}, {"version": "0.4", "conditions": []}, None, memo="팔이 떨려서 소리를 질렀어요", product="너럭바위 실내 클라이밍")
        text = " ".join(p["text"] for b in got["blocks"] for p in b.get("parts") or [])
        self.assertIn("소리를 질렀던 너럭바위 실내 클라이밍이에요.", text)

    def test_the_bent_first_line_stays_and_the_scene_is_told_once(self):
        memo = "첫 문단에 쓸 경험: 마지막 돌을 잡는 순간에 팔이 떨려서 소리를 질렀어요. 물병 뚜껑도 못 열었어요.\n지난 일요일에 다녀왔어요"
        first, names = "마지막 돌을 잡는 순간에 팔이 떨려서 소리를 질렀던 너럭바위 실내 클라이밍이에요.", ["너럭바위 실내 클라이밍", "실내 클라이밍", "너럭바위"]
        made = {"title": "", "blocks": [{"kind": "text", "text": "", "parts": [{**p, "example": False} for p in written(first, "지난 일요일에 다녀왔어요.", "마지막 돌을 잡는 순간에 팔이 떨려서 소리를 질렀어요.", "물병 뚜껑도 못 열었어요.")]}]}
        own.retell(made, own.rows_of(memo, False), {}, None, names)
        self.assertEqual([p["text"] for p in made["blocks"][0]["parts"]], [first, "지난 일요일에 다녀왔어요.", "물병 뚜껑도 못 열었어요."])

    def test_an_added_or_missing_word_or_a_later_line_goes_back_to_the_answer(self):
        for line in ("은모래 책방은 책마다 주인이 쓴 쪽지가 끼워져 있어서 읽는 재미가 있는 조용한 곳이에요.", "은모래 책방은 책마다 쪽지가 끼워져 있어서 읽는 재미가 있는 곳이에요."):
            got = self.told(line, "주말에 다녀왔어요.")
            self.assertNotIn("은모래", " ".join(got))
            self.assertIn("책마다 주인이 쓴 쪽지가 끼워져 있어서 그걸 읽는 재미가 있었어요.", got)
        later = "은모래 책방 창가 자리에 앉아서 그림책 두 권을 읽었어요."
        self.assertNotIn("은모래", " ".join(self.told("책마다 주인이 쓴 쪽지가 끼워져 있어서 그걸 읽는 재미가 있었어요.", later)))


if __name__ == "__main__":
    unittest.main()
