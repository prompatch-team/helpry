"""끝맺음을 말투 카드에 맞추기와 첫 소개 줄의 이름 (2026-12-29 카티 결정). 글과 카드는 모두 지어냈어요. AI API를 부르지 않아요."""

import unittest

from packages.draft import own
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
)
STAYS = ("이거 괜찮을까요?", "학생들이 만든 거래요.", "금방 식는대요.", "사장님이 직접 굽더라고요.", "생각보다 추워요.", "거리가 길어요.", "약하게 틀어요.", "하나 더 시켜요.", "한 번 가 보셔요.", "맛있잖아요.", "동생을 도와요.", "꼭 들러 보세요.",
         "여기 비싼가 봐요.", "사장님이 \"또 와요.\"", "의자", "[예시] 색은 ○○")


class CardEnds(unittest.TestCase):
    def test_only_the_ending_follows_the_card(self):
        for said, *want in ENDS:
            for kind, text in zip(("니다", "음"), want):
                self.assertEqual(own.card_kind(CARDS[kind]), kind)
                self.assertEqual(own.card_end(said, kind), text)
                self.assertEqual(own.card_end(text, kind), text)                         # 두 번 해도 그대로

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

    def test_an_added_or_missing_word_or_a_later_line_goes_back_to_the_answer(self):
        for line in ("은모래 책방은 책마다 주인이 쓴 쪽지가 끼워져 있어서 읽는 재미가 있는 조용한 곳이에요.", "은모래 책방은 책마다 쪽지가 끼워져 있어서 읽는 재미가 있는 곳이에요."):
            got = self.told(line, "주말에 다녀왔어요.")
            self.assertNotIn("은모래", " ".join(got))
            self.assertIn("책마다 주인이 쓴 쪽지가 끼워져 있어서 그걸 읽는 재미가 있었어요.", got)
        later = "은모래 책방 창가 자리에 앉아서 그림책 두 권을 읽었어요."
        self.assertNotIn("은모래", " ".join(self.told("책마다 주인이 쓴 쪽지가 끼워져 있어서 그걸 읽는 재미가 있었어요.", later)))


if __name__ == "__main__":
    unittest.main()
