"""GitHub에서 테스트를 돌리는 도구(tools/ci_tests.py)가 실패를 놓치지 않는지 봐요. 저장소 맨 위 폴더에서: python -m unittest tests.tools.test_ci_tests"""
import io
import subprocess
import sys
import unittest
from pathlib import Path

from tools import ci_tests

ROOT = Path(__file__).resolve().parents[2]


def case(body, name="tests.api.made_up"):
    return type("T", (unittest.TestCase,), {"test_it": body, "id": lambda self: name})("test_it")


class CiTests(unittest.TestCase):
    def ran(self, *tests, part="나머지"):
        return ci_tests.run(part, tests, io.StringIO())

    def test_only_a_full_pass_is_a_pass(self):
        self.assertTrue(self.ran(case(lambda t: None)))
        self.assertTrue(self.ran(case(lambda t: t.skipTest(ci_tests.SKIP_OK[0]))))
        self.assertFalse(self.ran(case(lambda t: t.fail("일부러"))))
        self.assertFalse(self.ran(case(lambda t: t.skipTest("크롬을 찾지 못했어요"))))
        self.assertFalse(self.ran())

    def test_every_test_is_in_exactly_one_part(self):
        ok, bad = case(lambda t: None), lambda name: case(lambda t: t.fail("일부러"), name)
        for name, part in (("tests.extension.test_x", "확장"), ("tests.new_folder.test_x", "나머지"), ("unittest.loader._FailedTest.tests.extension", "나머지")):
            here = case(lambda t: None, "tests.extension.ok") if part == "확장" else ok
            other = "확장" if part == "나머지" else "나머지"
            there = ok if other == "나머지" else case(lambda t: None, "tests.extension.ok")
            self.assertFalse(self.ran(here, bad(name), part=part), name)
            self.assertTrue(self.ran(there, bad(name), part=other), name)

    def test_a_stuck_test_is_stopped_and_shown(self):
        code = ("import time, unittest\nfrom tools import ci_tests\nci_tests.LIMIT = 1\n"
                "class T(unittest.TestCase):\n    def test_stuck(self): time.sleep(60)\nci_tests.run('나머지', [T('test_stuck')])")
        done = subprocess.run([sys.executable, "-X", "utf8", "-c", code], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("test_stuck", done.stderr)
        self.assertIn("Timeout", done.stderr)


if __name__ == "__main__":
    unittest.main()
