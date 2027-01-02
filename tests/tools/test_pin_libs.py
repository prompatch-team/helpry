"""깔 라이브러리를 적은 파일(requirements.lock.txt). 실행: python -m unittest tests.tools.test_pin_libs (인터넷에 나가지 않아요)"""
import re
import unittest

from tools import pin_libs

PIN = re.compile(r"^([a-z0-9-]+)==([\w.]+)$")


class Lock(unittest.TestCase):
    def test_every_library_has_a_version_and_hashes(self):
        text = pin_libs.LOCK.read_text(encoding="utf-8").replace("\r\n", "\n").replace(" \\\n", " ")
        rows = [line.split() for line in text.splitlines() if line and not line.startswith("#")]
        for name, *marks in rows:
            self.assertRegex(name, PIN)
            self.assertTrue(marks and all(re.fullmatch(r"--hash=sha256:[0-9a-f]{64}", m) for m in marks), name)
        have = dict(PIN.match(row[0]).groups() for row in rows)
        for path in pin_libs.ASKED:                      # requirements.txt만 고치고 이 파일을 다시 만들지 않은 것을 잡아요
            for line in (pin_libs.ROOT / path).read_text(encoding="utf-8").splitlines():
                if line and not line.startswith("#"):
                    name, version = PIN.match(line).groups()
                    self.assertEqual(have.get(name), version, path)

    def test_github_installs_from_it(self):
        flow = (pin_libs.ROOT / ".github/workflows/tests.yml").read_text(encoding="utf-8")
        self.assertIn("pip install --require-hashes -r requirements.lock.txt", flow)
        self.assertEqual(re.findall(r"^permissions:\r?\n((?:  .*\r?\n)+)", flow, re.M), ["  contents: read\n"])


if __name__ == "__main__":
    unittest.main()
