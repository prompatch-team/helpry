"""한 요청 안에서만 기억하는 것(packages/draft/once.py)과 답의 문장 수 한도. 실행: python -m unittest tests.draft.test_once"""
import re
import unittest
from pathlib import Path

from packages.draft import once, own, short

SCREEN = (Path(__file__).resolve().parents[2] / "apps/web-legacy/draft.js").read_text(encoding="utf-8")


class Once(unittest.TestCase):
    def test_it_remembers_only_inside_and_forgets_after(self):
        """적은 답을 나눈 결과가 요청이 끝난 뒤 서버에 남지 않아요."""
        seen = []

        @once.once
        def split(text, names=()):
            seen.append(text)
            return text.split()
        split("창가 자리"), split("창가 자리")
        self.assertEqual(len(seen), 2)                      # 요청 밖에서는 기억하지 않아요
        with once.remembering():
            with once.remembering():
                split("창가 자리", ["가게"]).append("더한 말")
            self.assertEqual(split("창가 자리", ["가게"]), ["창가", "자리"])      # 받은 쪽이 고쳐도 기억한 것은 그대로예요
            self.assertEqual(len(seen), 3)
            split("창가 자리", ["다른 가게"])
            self.assertEqual(len(seen), 4)
        self.assertIsNone(once._kept.by)
        with self.assertRaises(KeyError), once.remembering():
            split("창가 자리")
            raise KeyError
        self.assertIsNone(once._kept.by)

    def test_sentences_are_not_kept_by_the_longer_memory(self):
        """요청이 끝나도 남는 기억(lru_cache)에는 낱말만 두어요."""
        for name, fn in {**vars(own), **vars(short)}.items():
            if hasattr(fn, "cache_info"):
                self.assertIn(name, {"_forms", "_roots", "_nouns_of", "_sounds", "_root_sounds", "kin"})


class Pieces(unittest.TestCase):
    def test_ordinary_long_answers_are_taken(self):
        for memo in (None, "", "창가 자리가 좋았어요", "\n".join(f"{i}번째 접시에는 다른 무늬가 그려져 있었어요. 3.5센치쯤 됐어요!" for i in range(50))):
            self.assertFalse(own.many(memo), memo)

    def test_lines_marks_and_bare_endings_all_count(self):
        for memo in ("라떼\n", "라떼. ", "라떼! ", "라떼를 마셨음 ", "라떼를 마셨어요 "):
            self.assertFalse(own.many(memo * own.PIECES_MAX), memo)
            self.assertTrue(own.many(memo * (own.PIECES_MAX + 1)), memo)

    def test_the_screen_uses_the_same_number(self):
        self.assertEqual(int(re.search(r"MEMO_PIECES = (\d+)", SCREEN).group(1)), own.PIECES_MAX)


if __name__ == "__main__":
    unittest.main()
