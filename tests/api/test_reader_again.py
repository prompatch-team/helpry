"""시험 기간이 끝난 뒤 열쇠 없이 열리는지와, 없앤 다시 보기(/api/reader의 again)를 거절하는지. 실행: python -m unittest tests.api.test_reader_again

AI API를 부르지 않아요. AI 자리에 가짜 응답을 넣어요. 가이드와 가게 이름은 지어낸 것이에요.
"""
import unittest
from unittest import mock

from packages.reader import reader as ai_reader
from tests.reader.test_reader import answer, conds
from tests.api.test_server import ServerCase, load, needs_server, server

DOC = conds("시장 백반 맛집")
REQUEST = load("packages/contracts", "reader-request.example.json")


@needs_server
class AgainApi(ServerCase):
    def setUp(self):
        super().setUp()
        self.calls = []

        def fake(request):
            self.calls.append(request)
            return answer(title="시장 백반 맛집 반찬 여섯 가지"), {"input_tokens": 2000, "output_tokens": 500}

        for target, value in ((ai_reader, ("call_llm", fake)), (server, ("reader_on", lambda: True)), (server, ("DRAFT_PER_IP", 100))):   # 한도는 초안과 같은 값이라 시험에서만 넉넉히
            patcher = mock.patch.object(target, *value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.old = self.post("/api/reader", {"conditions": DOC, "request": REQUEST}).json()

    def test_the_removed_second_look_is_refused_before_the_ai(self):
        """메모로 다시 보기는 없앴어요 (2026-12-18 카티 결정). 전에 열어 둔 화면이 보내도 AI를 부르지 않고 422예요."""
        self.calls.clear()
        for version in ("0.5", "0.6", "0.7"):
            old_screen = {**REQUEST, "version": version, "again": {"memo": "창가에서 호수가 보임", "keep": self.old}}
            self.assertEqual(self.post("/api/reader", {"conditions": DOC, "request": old_screen}).status_code, 422)
        self.assertEqual(self.calls, [])

    def test_everyone_gets_in_without_a_key(self):
        """2026-12-12 카티 결정: 시험 기간이 끝나서 열쇠, 동의, 좋아요, 다시 만들기가 없어요. 서버에 옛 스위치가 남아 있어도, 옛 화면이 열쇠를 보내도 그대로 열려요."""
        body = {"conditions": load("packages/contracts", "conditions.example.json"), "request": load("packages/contracts", "check-request.example.json")}
        with mock.patch.dict("os.environ", {"PROMPATCH_TEST_KEYS": "1"}):
            for headers in ({}, {"X-PromPatch-Key": "Zz9Zz9Zz"}):
                self.assertEqual(self.post("/api/check", body, headers=headers).status_code, 200)
                self.assertEqual(self.post("/api/reader", {"conditions": DOC, "request": REQUEST}, headers=headers).status_code, 200)
        for path in ("/api/key", "/api/reader-step"):
            self.assertIn(self.post(path, {}).status_code, (404, 405), path)
        old_screen = {"stage": "who", "reason": "fit", "card": "card0001", "keep": self.old}
        self.assertEqual(self.post("/api/reader", {"conditions": DOC, "request": {**REQUEST, "version": "0.3", "redo": old_screen}}).status_code, 422)


if __name__ == "__main__":
    unittest.main()
