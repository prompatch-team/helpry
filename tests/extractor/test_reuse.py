"""같은 가이드에 앞서 받은 AI 답을 다시 쓰는지 봐요 (packages/extractor/reuse.py). 실행: python -m unittest tests.extractor.test_reuse

saved/의 지어낸 가이드와 저장된 AI 답만 써요. AI를 부르지 않아요."""
import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from packages.extractor import extract as ex
from packages.extractor import reuse

SAVED = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((Path(__file__).parent / "saved").glob("*.json"))}
GUIDE, RAW = SAVED["craft"]["guide"], SAVED["craft"]["answers"][0]


def strings(value) -> list[str]:
    """저장한 값에 글자로 남은 조각 (칸 이름은 빼고)."""
    if isinstance(value, str):
        return [value]
    items = value.values() if isinstance(value, dict) else value if isinstance(value, list) else []
    return [s for v in items for s in strings(v)]


class Reuse(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "extracted"
        self.calls = 0
        self.answer = RAW
        for patcher in (mock.patch.object(ex, "call_llm", self.ai), mock.patch.dict(os.environ, {ex.MODEL_ENV: ""})):
            patcher.start()
            self.addCleanup(patcher.stop)

    def ai(self, guide, form=None):
        self.calls += 1
        return json.loads(json.dumps(self.answer))

    def read(self, guide=GUIDE, form=None):
        return reuse.extract(self.folder, guide, form)

    def test_the_same_guide_is_read_once(self):
        first, again = self.read(), self.read()
        self.assertEqual((self.calls, first[2], again[2]), (1, reuse.SAVED, reuse.REUSED))
        self.assertEqual(first[:2], again[:2])
        self.assertTrue(first[0]["conditions"])

    def test_any_change_reads_again(self):
        self.read()
        for n, change in enumerate((GUIDE + " ", GUIDE.replace("\n", "\n\n", 1), GUIDE[:-1], GUIDE.replace("요", "오", 1)), 2):      # 빈칸·줄바꿈 하나도
            self.assertEqual((self.read(change)[2], self.calls), (reuse.SAVED, n))
        with mock.patch.dict(os.environ, {ex.MODEL_ENV: "claude-haiku-5-5"}):
            self.read()
        self.assertEqual(self.calls, 6)
        with mock.patch.object(ex, "system_prompt", lambda model: "고친 지시문"):
            self.read()
        self.assertEqual(self.calls, 7)
        self.assertEqual((self.read()[2], self.calls), (reuse.REUSED, 7))

    def test_the_file_has_no_guide_text(self):
        for name, one in SAVED.items():
            for raw in one["answers"]:
                with self.subTest(guide=name):
                    self.assertTrue(reuse.save(self.folder, one["guide"], raw))
                    path = reuse.path_of(self.folder, one["guide"])
                    kept = json.loads(path.read_text(encoding="utf-8"))
                    for s in strings(kept):
                        self.assertFalse([s[i:i + 2] for i in range(len(s) - 1) if s[i:i + 2] in one["guide"]])
                    self.assertEqual(reuse.load(self.folder, one["guide"]), raw)      # 같은 가이드가 있으면 그대로 풀려요
                    self.assertNotEqual(reuse.show(kept, "가" * len(one["guide"])), raw)

    def test_odd_text_comes_back_as_it_was(self):
        for guide, value in (("", "글"), ("가나", "가"), ("가나다 가나라", "가나라가나다x가"), ("😀\n\t끝", ["😀\n", {"a": ["\t끝", 3, None, True]}, ""])):
            self.assertEqual(reuse.show(json.loads(json.dumps(reuse.hide(value, guide))), guide), value)

    def test_old_and_broken_files_are_not_used(self):
        self.read()
        path = reuse.path_of(self.folder, GUIDE)
        old = time.time() - (reuse.KEEP_DAYS + 1) * 86400
        os.utime(path, (old, old))
        self.read()
        self.assertEqual(self.calls, 2)
        for broken in ("", "{", '{"conditions": {"~": [[1]]}}', '{"conditions": {"~": 3}}'):
            path.write_text(broken, encoding="utf-8")
            self.assertEqual(self.read()[2], reuse.SAVED)
        self.assertEqual(self.calls, 6)

    def test_old_files_are_deleted_when_saving(self):
        self.read()
        path = reuse.path_of(self.folder, GUIDE)
        old = time.time() - (reuse.KEEP_DAYS + 1) * 86400
        os.utime(path, (old, old))
        self.read(GUIDE + " ")
        self.assertEqual([p.name for p in self.folder.iterdir()], [reuse.path_of(self.folder, GUIDE + " ").name])

    def test_empty_answers_are_not_kept(self):
        self.answer = {"campaign_type": "체험", "conditions": []}
        self.assertEqual((self.read()[2], self.read()[2], self.calls), (reuse.NOT_SAVED, reuse.NOT_SAVED, 2))

    def test_a_folder_that_cannot_be_written_does_not_stop_the_reading(self):
        self.folder.parent.joinpath("extracted").write_text("폴더가 아닌 파일", encoding="utf-8")
        doc, _, kept = self.read()
        self.assertTrue(doc["conditions"])
        self.assertEqual(kept, reuse.NOT_SAVED)

    def test_no_folder_means_no_reuse(self):
        self.folder = None
        self.assertEqual((self.read()[2], self.read()[2], self.calls), (reuse.NOT_SAVED, reuse.NOT_SAVED, 2))


class GroupedAsk(unittest.TestCase):
    def test_grouped_lines_from_the_ai_are_not_cut(self):
        """큰 모델은 한 칸의 줄을 물음 하나에 모두 옮겨 적어요. 설명 길이(MAX_NOTE)에서 자르지 않아요."""
        lines = [f"{i}번째로 소개할 나무 그릇의 좋은 점을 적어 주세요" for i in range(1, 9)]
        ask = ex.ASK_HEAD + " / ".join(lines)
        self.assertGreater(len(ask), ex.MAX_NOTE)
        self.assertEqual(ex._ask({"question": ask}), ask)
        self.assertEqual(len(ex._ask({"question": "그릇이 " * 100})), ex.MAX_NOTE)


if __name__ == "__main__":
    unittest.main()
