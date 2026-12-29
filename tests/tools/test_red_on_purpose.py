"""PR에 빨간 표시가 뜨는지 보려고 잠깐 넣은 테스트예요. 확인하면 바로 되돌려요."""
import os
import unittest


class RedOnPurpose(unittest.TestCase):
    def test_fails_only_on_github(self):
        self.assertNotIn("GITHUB_ACTIONS", os.environ, "일부러 실패시켰어요")
