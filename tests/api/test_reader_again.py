"""메모 반영해서 다시 보기(/api/reader의 again)와, 시험 기간이 끝난 뒤 열쇠 없이 열리는지. 실행: python -m unittest tests.api.test_reader_again

AI API를 부르지 않아요. AI 자리에 가짜 응답을 넣어요. 가이드와 가게 이름은 지어낸 것이에요.
"""
import unittest
from unittest import mock

from packages.reader import reader as ai_reader
from tests.reader.test_reader import answer, conds
from tests.api.test_server import ServerCase, load, needs_server, server

DOC = conds("시장 백반 맛집")
REQUEST = load("packages/contracts", "reader-request.example.json")
SECRET_WORD = "솔바람골목비밀메모"              # 기록에 새면 안 되는 표시 글자


@needs_server
class AgainApi(ServerCase):
    def setUp(self):
        super().setUp()
        self.calls = []

        def fake(request):
            self.calls.append(request)
            more = {"reasons": [{"text": "창가에서 보이는 호수", "quote": "창가에서 호수가 보임", "replaces": 0}], "readers": []}      # 다시 보기의 답은 보탤 것만이에요 (2026-12-12)
            return more if "<now>" in request["messages"][0]["content"] else answer(title="시장 백반 맛집 반찬 여섯 가지"), {"input_tokens": 2000, "output_tokens": 500}

        for target, value in ((ai_reader, ("call_llm", fake)), (server, ("reader_on", lambda: True)), (server, ("DRAFT_PER_IP", 100))):   # 한도는 초안과 같은 값이라 시험에서만 넉넉히
            patcher = mock.patch.object(target, *value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.old = self.post("/api/reader", {"conditions": DOC, "request": REQUEST}).json()

    def own(self, **more):
        part = {"memo": f"{SECRET_WORD} 창가에서 호수가 보임", "keep": self.old, **more}
        return self.post("/api/reader", {"conditions": DOC, "request": {**REQUEST, "version": "0.5", "again": {k: v for k, v in part.items() if v is not None}}})

    def test_again_with_the_bloggers_facts(self):
        """메모 반영해서 다시 보기 (2026-12-12): 메모에서 나온 이유만 더하고, 적은 글은 기록에 글자 수만 남아요."""
        self.calls.clear()
        with mock.patch.object(server, "log_event") as log:
            r = self.own()
        self.assertEqual(r.status_code, 200, r.text)
        got = r.json()
        self.assertEqual((got["reasons"][0]["source"], got["reasons"][1:], got["readers"]), ("memo", self.old["reasons"], self.old["readers"]))      # 나머지는 그대로
        self.assertEqual({k: got[k] for k in ("click", "promreader", "read_to_end")}, {k: self.old[k] for k in ("click", "promreader", "read_to_end")})
        self.assertIn(SECRET_WORD, self.calls[0]["messages"][0]["content"])
        self.assertNotIn(SECRET_WORD, str(log.call_args_list))
        self.assertEqual(log.call_args_list[-1].kwargs["memo_chars"], len(f"{SECRET_WORD} 창가에서 호수가 보임"))
        with mock.patch.object(server, "allow", lambda *a, **k: False):
            self.assertEqual(self.own().status_code, 429)                                              # 요청 한도는 첫 추천과 같이 써요

    def test_again_is_refused_when_it_should_be(self):
        self.calls.clear()
        self.assertEqual(self.own(memo="내돈내산이에요").status_code, 422)                              # 쓸 수 있는 말이 없으면 AI를 부르지 않아요
        self.assertEqual(self.own(memo=None).status_code, 422)
        self.assertEqual(self.own(keep={**self.old, "version": "0.4"}).status_code, 422)
        self.assertEqual(self.calls, [])
        banned = {"conditions": DOC, "request": {**REQUEST, "version": "0.5", "guide_text": REQUEST["guide_text"] + "\n- 생성형 AI 이용 불가",
                                                 "again": {"said": "들기름 묵은지", "keep": self.old}}}
        self.calls.clear()
        self.assertEqual((self.post("/api/reader", banned).status_code, self.calls), (422, []))       # 금지 캠페인은 지금 규칙 그대로
        banned["request"]["ban_ack"] = True
        self.assertEqual(self.post("/api/reader", banned).status_code, 200)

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
        self.assertEqual(self.own(card="card0001", stages=["who"]).status_code, 200)                 # 열어 둔 옛 화면의 다시 보기는 받아요


if __name__ == "__main__":
    unittest.main()
