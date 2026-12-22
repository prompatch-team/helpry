"""가이드가 태그를 글 맨 아래에 넣으라고 했을 때와, 이름이 다른 링크를 둘 이상 넣으라고 했을 때의 점검 (2026-12-22).
실행: python -m unittest tests.checker.test_tag_place. 가이드와 글은 모두 지어냈어요."""
import unittest

from packages.checker import engine
from tests.checker.test_engine import cond, req, run

BODY = "흙을 만지는 소리가 좋았어요. 컵이 손에 잘 맞아요.\n" * 8
TAGS = ["#달그락공방", "#물레체험"]
LINE = " ".join(TAGS)


def tag(quote, text, params=None, **more):
    c = cond("hashtag", params or {"tags": TAGS, "pick": "each"})
    c["guide_quote"] = {"text": quote, "start": 0, "end": len(quote)}
    return run([c], req(text, **{"hashtags": TAGS, **more}))["results"][0]


class TagPlace(unittest.TestCase):
    def test_tags_away_from_the_end_are_not_fine(self):
        for quote in ("해시태그는 글 맨 아래에 다 달아 주세요", "포스팅 하단에 태그 두 개", "마지막 줄에 해시태그", "글 끝에 태그를 달아 주세요"):
            top = tag(quote, LINE + "\n\n" + BODY)
            self.assertEqual((top["status"], top["note"], top["group"]), ("hold", engine.TAG_PLACE, "look"), quote)
            for text in (BODY + "\n" + LINE, BODY + "\n" + LINE + "\n[사진]\n[지도]", LINE + "\n" + BODY + "\n" + LINE):
                self.assertEqual(tag(quote, text)["status"], "kept", quote)

    def test_only_some_tags_at_the_end(self):
        self.assertEqual(tag("글 맨 아래에 태그", TAGS[0] + "\n" + BODY + "\n" + TAGS[1])["status"], "hold")
        self.assertEqual(tag("글 맨 아래에 태그", TAGS[0] + "\n" + BODY + "\n" + TAGS[1], {"tags": TAGS, "pick": "any"})["status"], "kept")

    def test_the_tag_box_is_the_end(self):
        for text in (BODY, LINE + "\n\n" + BODY):      # 본문 위에 같은 태그가 또 있어도 태그 칸에 있으면 돼요
            self.assertEqual(tag("글 맨 아래에 태그", text, tag_area=TAGS)["status"], "kept")

    def test_count_only(self):
        for text, status in ((LINE + "\n" + BODY, "hold"), (BODY + "\n" + LINE, "kept")):
            self.assertEqual(tag("글 하단에 태그 2개 이상", text, {"tags": [], "pick": "each", "min": 2})["status"], status)

    def test_other_guides_are_as_before(self):
        for quote in ("태그를 다 달아 주세요", "맨 아래에 지도, 태그 달기", "하단에 적힌 태그를 달아 주세요", "글 맨 위나 맨 아래에 태그"):
            self.assertEqual(tag(quote, LINE + "\n\n" + BODY)["status"], "kept", quote)
        self.assertEqual(tag("글 맨 아래에 태그", BODY, hashtags=[])["status"], "missing")


class TwoLinks(unittest.TestCase):
    def check(self, labels, count):
        conds = [{**cond("link", {"min": 1, "url": None}, cid=f"c{i}"), "label": x} for i, x in enumerate(labels, 1)]
        return [r["status"] for r in run(conds, req(BODY, links=[{"url": f"https://example.com/{i}"} for i in range(count)]))["results"]]

    def test_one_link_does_not_cover_two_names(self):
        two = ["컵 구매 링크", "공방 유튜브 링크"]
        self.assertEqual([self.check(two, n) for n in (0, 1, 2)], [["missing"] * 2, ["hold"] * 2, ["kept"] * 2])

    def test_one_name_needs_one(self):
        self.assertEqual(self.check(["컵 구매 링크"], 1), ["kept"])
        self.assertEqual(self.check(["링크 넣기", "컵 구매 링크"], 1), ["kept", "kept"])


if __name__ == "__main__":
    unittest.main()
