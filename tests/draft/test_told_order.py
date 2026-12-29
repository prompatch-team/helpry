"""글의 차례와 되풀이 (2026-12-29 카티 결정). 가이드와 글은 모두 지어냈어요. AI API를 부르지 않아요."""

import copy
import unittest

from packages.draft import draft, own
from tests.draft.test_answers_first import NONE
from tests.draft.test_draft import block, part
from tests.draft.test_own import Hand, written

# (첫 줄, 그 줄이 이미 다 말한 답, 비슷하지만 첫 줄에 없는 것이 있는 답)
SAID = (
    ("구름마루 공방은 유리를 불자 풍선처럼 부풀던 곳이에요.", "유리를 불자 풍선처럼 부풀었어요.", "유리를 불자 풍선처럼 부풀어서 무서웠어요."),
    ("창가에 앉자 바다가 한눈에 들어오던 은모래 찻집이에요.", "창가에 앉자 바다가 한눈에 들어왔어요.", "창가에 앉자 바다가 한눈에 안 들어왔어요."),
    ("동생이 연필 두 자루를 고른 소나무 문구점이에요.", "동생이 연필 두 자루를 골랐어요.", "동생이 연필 세 자루를 골랐어요."),
    ("동생이 연필 두 자루를 고른 소나무 문구점이에요.", "동생이 연필을 골랐어요.", "언니가 연필을 골랐어요."),
    ("바구니에 귤 30개를 담은 햇살 농장이에요.", "바구니에 귤 30개를 담았어요.", "바구니에 귤 20개를 담았어요."),
    ("저녁 7시까지 모닥불을 피우던 솔숲 야영장이에요.", "저녁 7시까지 모닥불을 피웠어요.", "저녁 7시부터 모닥불을 피웠어요."),
    ("친구와 떡을 고르는 보름달 떡집이에요.", "떡을 골랐어요.", "친구가 떡을 골랐어요."),
    ("김치전을 부치던 은모래 밥집이에요.", "김치전을 부쳤어요.", "김치찜을 부쳤어요."),
)


class SaidOnce(unittest.TestCase):
    def test_only_a_line_that_says_everything_counts(self):
        for line, told, more in SAID:
            self.assertTrue(draft.says_all(line, told), (line, told))
            self.assertFalse(draft.says_all(line, more), (line, more))

    def first(self, told, *parts):
        made = {"title": "", "blocks": [{"kind": "text", "text": "", "parts": [copy.deepcopy(p) for p in b]} for b in parts]}
        draft.moment_first(made, told, False, f"첫 문단에 쓸 경험: {told}\n지난주에 다녀왔어요")
        return [p["text"] for b in made["blocks"] for p in b["parts"]]

    def test_the_moment_is_not_told_right_after_the_line_that_told_it(self):
        when = {"text": "지난주에 다녀왔어요.", "from": ["memo"], "example": False}
        for line, told, more in SAID:
            intro = {"text": line, "from": ["memo"], "example": False}
            self.assertEqual(self.first(told, [intro, when]), [line, when["text"]])
            self.assertEqual(self.first(more, [intro, when]).count(more), 1, more)                    # 첫 줄에 없는 말이 있으면 적은 그대로 넣어요
            twice = {"text": told, "from": ["memo"], "example": False}
            self.assertEqual(self.first(told, [intro, when], [twice, {"text": "문이 파랬어요.", "from": ["example"], "example": True}]), [line, when["text"], "문이 파랬어요."])      # AI가 두 번 쓴 것
            self.assertIn(told, self.first(told, [intro, when], [when], [twice]))                      # 뒤 문단의 겪은 자리는 그대로예요
            self.assertIn(told, self.first(told, [{**intro, "example": True}, when]))                  # [예시]로 남은 줄은 블로거가 바꿀 문장이에요


class ToldInOrder(unittest.TestCase):
    def lines(self, memo, *blocks, kind="visit", names=()):
        made = {"title": "", "blocks": [{"kind": "text", "text": "", "parts": [{**p, "example": False} for p in b]} for b in blocks]}
        rows = own.rows_of(memo, False, kind)
        own.finish(made, rows, Hand(), None, list(names), NONE, None, True, kind)
        got = [p["text"] for b in made["blocks"] for p in b["parts"]]
        for r in rows:
            self.assertEqual(sum(own._share(r["said"], t) >= 0.85 for t in got), 1, (r["said"], got))      # 적은 답은 한 번씩 모두 있어요
        return got

    def order(self, got, *words):
        at = [next(i for i, t in enumerate(got) if w in t) for w in words]
        self.assertEqual(at, sorted(at), got)

    def test_an_answer_written_as_two_sentences_keeps_its_place(self):
        memo = "유리컵은 하늘색으로 정했어요.\n동생은 손잡이를 거꾸로 붙여서 다시 떼었는데 선생님이 웃으면서 도와주셨어요.\n식는 동안 귤차를 마셨어요.\n창밖에 염소가 지나갔어요."
        for lead in ("", "구름마루 유리 공방 체험에서 "):                    # AI가 답 앞에 끼워 넣은 키워드는 빼고 견줘요
            got = self.lines(memo, written("유리컵은 하늘색으로 정했어요."), written(lead + "동생은 손잡이를 거꾸로 붙여서 다시 떼었어요.", "선생님이 웃으면서 도와주셨어요."),
                             written("식는 동안 귤차를 마셨어요."), written("창밖에 염소가 지나갔어요."), names=["구름마루 유리 공방"])
            self.order(got, "하늘색", "손잡이를 거꾸로", "귤차", "염소")

    def test_stories_on_the_way_out_come_before_the_way_home(self):
        memo = "책은 창가에서 읽었어요.\n나올 때 엽서를 한 장씩 받았어요. 입구 옆에는 약도가 있어서 떡집도 알아 왔어요. 거기서 꿀떡을 사서 나눠 먹었어요.\n집에 오는 기차에서 책을 반쯤 읽었어요. 동생은 엽서를 보다가 잠들었어요."
        got = self.lines(memo, written("책은 창가에서 읽었어요."), written("나올 때 엽서를 한 장씩 받았어요."), written("집에 오는 기차에서 책을 반쯤 읽었어요."),
                         written("입구 옆에는 약도가 있어서 떡집도 알아 왔어요."), written("동생은 엽서를 보다가 잠들었어요."), written("거기서 꿀떡을 사서 나눠 먹었어요."))
        self.order(got, "나올 때", "약도", "꿀떡", "기차에서", "잠들었")

    def test_what_one_person_did_next_stays_together(self):
        memo = "귤은 상자째 받았어요.\n아랫집에도 한 봉지 드렸는데 어디서 샀는지 물어보셨어요. 다음 날 귤잼을 만들어서 한 병 가져다주셨어요.\n아쉬운 건 상자가 무거운 점이에요."
        got = self.lines(memo, written("귤은 상자째 받았어요."), written("아랫집에도 한 봉지 드렸는데 어디서 샀는지 물어보셨어요."), written("아쉬운 건 상자가 무거운 점이에요."),
                         written("다음 날 귤잼을 만들어서 한 병 가져다주셨어요."))
        at = next(i for i, t in enumerate(got) if "아랫집" in t)
        self.assertIn("귤잼", got[at + 1], got)

    def test_a_story_of_several_days_is_told_as_written(self):
        memo = "첫날에는 귤을 그냥 까서 먹었어요.\n다음 날에는 귤잼을 만들었어요. 빵에 발라서 아침으로 먹었어요.\n남은 귤은 베란다에 뒀어요."
        for guide in ("햇살 귤 한 상자 체험단", "은모래 카페 방문 체험단"):
            self.assertEqual(draft.told_kind(NONE, None, guide, memo), "goods", guide)                    # "다음 날"이 가게에서 나온 뒤의 일이 아니에요
        self.assertEqual(draft.told_kind(NONE, None, "은모래 카페 방문 체험단", "다음 날에는 귤잼을 먹었어요."), "visit")
        self.assertEqual(draft.told_kind(NONE, None, "솔숲 한옥 숙소 방문 체험단. 객실에서 하룻밤", memo), "stay")
        got = self.lines(memo, written("첫날에는 귤을 그냥 까서 먹었어요."), written("다음 날에는 귤잼을 만들었어요.", "빵에 발라서 아침으로 먹었어요."), written("남은 귤은 베란다에 뒀어요."), kind="goods")
        self.order(got, "첫날", "귤잼", "발라서", "베란다")

    def test_the_greeting_stays_after_the_recommendation(self):
        bye = "다음 기록에서 만나요."
        blocks = [block("text", part("창가에서 책을 읽었어요.", "memo")), block("text", part("귤차가 달았어요.", "memo")), block("text", part("의자가 폭신했어요.", "memo")),
                  block("text", part("다음에는 혼자 와 보려고 해요.", "memo"), part(bye, "style"))]
        memo = "창가에서 책을 읽었어요.\n귤차가 달았어요.\n의자가 폭신했어요.\n다음에는 혼자 와 보려고 해요.\n조용히 책 읽고 싶은 사람에게 추천해요"
        made = {"title": "", "blocks": [{**b, "parts": [{**p, "example": False} for p in b["parts"]]} for b in copy.deepcopy(blocks)]}
        draft.place_told(made, memo, NONE, "visit")
        got = [p["text"] for b in made["blocks"] for p in b["parts"]]
        self.assertEqual(got[-2:], ["조용히 책 읽고 싶은 사람에게 추천해요.", bye])
        self.assertEqual(made["blocks"][-1]["text"], bye)

    def test_the_way_out_comes_before_the_closing_words(self):
        bye = "다음 기록에서 만나요."
        memo = "창가에서 책을 읽었어요.\n귤차가 달았어요.\n나올 때 엽서를 한 장씩 받았어요.\n아쉬운 건 계단이 좁은 점이에요.\n다음에는 혼자 와 보려고 해요.\n조용히 책 읽고 싶은 사람에게 추천해요"
        made = {"title": "", "blocks": [{"kind": "text", "text": "", "parts": b} for b in copy.deepcopy([
            written("창가에서 책을 읽었어요."), written("나올 때 엽서를 한 장씩 받았어요.", "귤차가 달았어요."),
            [*written("아쉬운 건 계단이 좁은 점이에요.", "다음에는 혼자 와 보려고 해요."), {"text": bye, "from": ["style"], "example": False}]])]}
        draft.place_told(made, memo, NONE, "visit")
        got = [p["text"] for b in made["blocks"] for p in b["parts"]]
        self.order(got, "귤차", "엽서", "아쉬운", "다음에는", "추천", bye)
        self.assertEqual(len(got), 7)


class GrownOnce(unittest.TestCase):
    OLD = [{"kind": "text", "text": "", "parts": [{"text": "조카가 나비연을 골랐어요.", "from": ["memo"], "example": False}, {"text": "무게는 4.1kg이에요.", "from": ["guide"], "example": False}]}]

    def kept(self, text, example=True, need=()):
        added = {"blocks": [{"kind": "text", "text": text, "parts": [{"text": ("[예시] " if example else "") + text, "from": ["example" if example else "guide"], "example": example}]}, {"kind": "photo", "text": "[사진]"}]}
        draft.drop_again(added, self.OLD, list(need))
        self.assertEqual(added["blocks"][-1]["kind"], "photo")
        return len(added["blocks"]) == 2

    def test_a_new_paragraph_does_not_tell_it_again(self):
        self.assertFalse(self.kept("결국 조카가 고른 건 나비연이었어요."))
        self.assertFalse(self.kept("무게는 4.1kg이에요.", False))
        self.assertTrue(self.kept("조카가 나비연을 들고 뛰었어요."))
        self.assertTrue(self.kept("조카가 노란 꼬리와 긴 얼레를 보고 나비연을 골랐어요."))                       # 새 장면이 더 있으면 남겨요
        self.assertTrue(self.kept("나비연의 무게는 ○○이에요."))
        self.assertTrue(self.kept("무게는 4.5kg이에요.", False))
        self.assertTrue(self.kept("결국 조카가 고른 건 나비연이었어요.", need=["나비연"]))                   # 모자란 키워드가 든 문장은 남겨요


if __name__ == "__main__":
    unittest.main()
