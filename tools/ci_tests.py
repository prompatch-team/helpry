"""GitHub에서 테스트를 돌려요 (.github/workflows/tests.yml). 저장소 맨 위 폴더에서: python -m tools.ci_tests 확장 (또는 나머지)

- 확장(tests/extension/)이 가장 오래 걸려서 둘로 나눠 동시에 돌려요. 확장이 아닌 것은 모두 "나머지"라서, 테스트 폴더가 늘어도 빠지지 않아요.
- 테스트 하나가 LIMIT초를 넘으면 멈춘 자리를 보여 주고 실패로 끝내요.
- 건너뛴 테스트와 하나도 돌지 않은 것은 통과로 치지 않아요. 브라우저가 없어서 건너뛰어도 실패예요.
"""
from __future__ import annotations

import faulthandler
import sys
import unittest

LIMIT = 360         # 초. 사진 확인 테스트가 브라우저를 60초, 결과를 240초까지 기다려서, 그보다 넉넉하게 둬요 (우리 기준)
SKIP_OK = ("criteria/measure.py가 없는 저장소예요",)      # 이 저장소에 없는 도구를 쓰는 테스트 하나


class Result(unittest.TextTestResult):
    def startTest(self, test):
        faulthandler.dump_traceback_later(LIMIT, exit=True)
        super().startTest(test)

    def stopTest(self, test):
        faulthandler.cancel_dump_traceback_later()
        super().stopTest(test)


def flat(suite):
    for t in suite:
        if isinstance(t, unittest.TestSuite):
            yield from flat(t)
        else:
            yield t


def run(part: str, tests, stream=None) -> bool:
    tests = [t for t in tests if t.id().startswith("tests.extension.") == (part == "확장")]
    got = unittest.TextTestRunner(stream=stream, resultclass=Result, verbosity=2, durations=5).run(unittest.TestSuite(tests))
    skipped = [f"{t.id()}: {why}" for t, why in got.skipped if why not in SKIP_OK]
    if skipped or not got.testsRun:
        print("건너뛴 테스트가 있어서 실패로 끝내요:\n" + "\n".join(skipped) if skipped else "테스트를 하나도 돌리지 못했어요.", file=stream or sys.stderr)
    return got.wasSuccessful() and not skipped and got.testsRun > 0


if __name__ == "__main__":
    if sys.argv[1:] not in (["확장"], ["나머지"]):
        sys.exit("python -m tools.ci_tests 확장|나머지")
    sys.exit(not run(sys.argv[1], flat(unittest.defaultTestLoader.discover("tests", top_level_dir="."))))
