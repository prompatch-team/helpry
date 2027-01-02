"""하루 AI 비용의 끝 (2027-01-02 카티 결정). 실행: python -m unittest tests.api.test_spending

AI API를 부르지 않아요. 금액은 모두 지어낸 것이에요.
"""
import calendar
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from apps.api import alerts, spending
from tests.api import test_draft_api as draft_api, test_reader_api as reader_api
from tests.api.test_photos import picture
from tests.api.test_server import ANY_GUIDE, REAL_CALL_LLM, ServerCase, ai_judge, captured, load, needs_server, server

ai_client, ai_draft, ai_reader, ai_extract, ai_photos = server.ai_client, server.ai_draft, server.ai_reader, server.ai_extract, server.ai_photos
NOON = calendar.timegm((2027, 1, 2, 3, 0, 0))           # 한국 시간 낮 12시
ASK = {"model": "claude-haiku-5-5", "max_tokens": 1000, "messages": [{"role": "user", "content": "가람 찻집 " * 50}]}


class Counting(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.folder, self.now = Path(tmp.name) / "day", NOON

    def purse(self, limit=100):
        with captured() as logs:
            made = spending.Purse(limit, self.folder, lambda: self.now)
        return made, [e["state"] for e in logs.events]

    def spend(self, purse, krw):
        with captured() as logs:
            took = purse.hold(krw)
            if took:
                purse.settle(krw, krw)
        return took, [e["state"] for e in logs.events]

    def test_warns_once_then_stops_and_opens_again_at_midnight(self):
        purse, _ = self.purse()
        self.assertEqual([self.spend(purse, n) for n in (70, 10, 10, 15, 5)], [(True, []), (True, ["near"]), (True, []), (True, ["full"]), (False, [])])
        self.now = NOON + 12 * 3600 - 1
        self.assertEqual(self.spend(purse, 1), (False, []))
        self.now += 1                                       # 한국 시간 밤 12시
        self.assertEqual(self.spend(purse, 90), (True, ["near"]))

    def test_a_restart_goes_on_counting_and_does_not_warn_again(self):
        purse, _ = self.purse()
        self.spend(purse, 85)
        self.assertEqual(json.loads((self.folder / "ai-day.json").read_text(encoding="utf-8")), {"day": "2027-01-02", "krw": 85})
        self.assertEqual([p.name for p in self.folder.iterdir()], ["ai-day.json"])
        again, said = self.purse()
        self.assertEqual((said, self.spend(again, 5), self.spend(again, 20), self.spend(again, 1)), ([], (True, []), (True, ["full"]), (False, [])))
        self.assertTrue(purse.hold(7))                      # 부르는 중에 꺼져도 어림한 금액이 남아요
        self.assertEqual(json.loads(purse.file.read_text(encoding="utf-8"))["krw"], 92)
        self.now += 86_400
        self.assertEqual(self.purse()[0].spent, 0)          # 어제 것은 이어 세지 않아요

    def test_a_broken_file_does_not_stop_anything_but_tells(self):
        self.folder.mkdir()
        for text in ("", "{", "[]", "null", '{"day": "2027-01-02"}', '{"day": "2027-01-02", "krw": "많이"}', '{"day": "2027-01-02", "krw": NaN}', '{"day": "2027-01-02", "krw": -5}', '{"day": 3, "krw": 5}'):
            (self.folder / "ai-day.json").write_text(text, encoding="utf-8")
            purse, said = self.purse()
            self.assertEqual((said, self.spend(purse, 10)), (["no_file"], (True, [])), text)
            self.assertEqual(self.purse()[0].spent, 10)     # 그 뒤로는 새로 적은 것을 읽어요

    def test_a_folder_we_cannot_write_to_tells_once(self):
        self.folder.write_text("폴더가 아니에요", encoding="utf-8")
        purse, said = self.purse()
        self.assertEqual((said, self.spend(purse, 10), purse.spent), (["no_file"], (True, []), 10))

    def test_many_at_once_do_not_go_far_over(self):
        purse, _ = self.purse()
        start, took = threading.Barrier(40), []

        def go():
            start.wait(10)
            if purse.hold(9):
                took.append(1)
                time.sleep(0.05)
                purse.settle(9, 9)
        with captured():
            asks = [threading.Thread(target=go) for _ in range(40)]
            for t in asks:
                t.start()
            for t in asks:
                t.join(20)
        self.assertEqual((len(took), purse.spent, purse.held), (12, 108, 0))      # 한 번에 부른 것 하나만큼만 넘어요

    def test_without_an_amount_nothing_stops_and_the_start_tells(self):
        purse, said = self.purse(0)
        self.assertEqual((said, self.spend(purse, 10 ** 9), self.folder.exists()), (["no_limit"], (True, []), False))

    def test_the_example_has_only_the_names(self):
        lines = (server.ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
        for name in ("PROMPATCH_AI_DAY_KRW", "PROMPATCH_AI_DAY_DIR", "PROMPATCH_DRAFT_PER_IP_DAY", "PROMPATCH_EXTRACT_PER_IP_DAY"):
            self.assertIn(name + "=", lines)


def reply(stop="end_turn", text="{}", usage=(1000, 100)):
    use = SimpleNamespace(input_tokens=usage[0], output_tokens=usage[1], cache_read_input_tokens=0, cache_creation_input_tokens=0) if usage else None
    return SimpleNamespace(stop_reason=stop, usage=use, content=[SimpleNamespace(type="text", text=text)])


class EveryCall(unittest.TestCase):
    """AI를 부르는 한 곳(client.call_once)에서 세는 것."""

    def called(self, send, request=ASK):
        purse = mock.Mock(hold=mock.Mock(return_value=True))
        with mock.patch.dict("os.environ", {ai_client.KEY_ENVS[0]: "x"}), mock.patch.object(ai_client, "purse", purse), mock.patch.object(ai_client, "send", send):
            try:
                ai_client.call_once(request)
            except ai_client.AIError:
                pass
        ((held,), _), ((guess, real), _) = purse.hold.call_args, purse.settle.call_args
        self.assertEqual((held, purse.settle.call_count), (guess, 1))
        return guess, real

    def test_what_is_counted(self):
        known = ai_client.cost_krw({"input_tokens": 1000, "output_tokens": 100}, ASK["model"])
        for made in (reply(), reply("max_tokens"), reply("refusal"), reply(text="JSON이 아니에요")):
            self.assertEqual(self.called(lambda request: made)[1], known, made.stop_reason)      # 쓰지 못한 답도 돈이 들었어요

        def failed(code, status=None):
            def send(request):
                raise ai_client.AIError(code, "지어낸 오류", status)
            return send
        for code, status in ((ai_client.AI_TIMEOUT, None), (ai_client.AI_CONNECTION, None), (ai_client.AI_5XX, 529)):
            guess, real = self.called(failed(code, status))
            self.assertTrue(0 < guess == real, code)                                             # 모르고 끝나면 어림한 금액
        self.assertEqual(self.called(lambda request: reply(usage=None))[1], self.called(failed(ai_client.AI_TIMEOUT))[0])
        for status in (400, 401, 429):
            self.assertEqual(self.called(failed(ai_client.AI_4XX, status))[1], 0)                # 받지 않은 요청에는 돈이 안 들어요

    def test_a_model_without_a_price_is_counted_as_the_dearest(self):
        new = {**ASK, "model": "claude-new-1"}
        dearest = max(ai_client.cost_krw({"input_tokens": 1000, "output_tokens": 100}, m) for m in ai_client.PRICES)
        self.assertEqual(self.called(lambda request: reply(), new)[1], dearest)

    def test_the_guess_covers_what_was_sent(self):
        """어림은 글의 글자 수보다 넉넉하고, 사진은 보낸 글자의 길이로 세지 않아요."""
        picture = {"type": "image", "source": {"type": "base64", "data": "A" * 400_000}}
        small, one = ai_client.guess_krw(ASK), ai_client.guess_krw({**ASK, "messages": [{"role": "user", "content": [picture]}]})
        self.assertGreater(small, ai_client.cost_krw({"input_tokens": len(ASK["messages"][0]["content"])}, ASK["model"]))
        self.assertLess(one, ai_client.cost_krw({"input_tokens": 50_000}, ASK["model"]))

    def test_nothing_is_sent_after_the_end(self):
        purse, send = mock.Mock(hold=mock.Mock(return_value=False)), mock.Mock()
        with mock.patch.dict("os.environ", {ai_client.KEY_ENVS[0]: "x"}), mock.patch.object(ai_client, "purse", purse), mock.patch.object(ai_client, "send", send), \
                self.assertRaises(ai_client.AIError) as why:
            ai_client.call(ASK)
        self.assertEqual((why.exception.code, purse.hold.call_count, send.call_count, purse.settle.call_count), (ai_client.AI_DAY_FULL, 1, 0, 0))


@needs_server
class OnTheServer(ServerCase):
    def test_every_ai_feature_stops_with_the_same_words_and_checking_goes_on(self):
        conditions, check = load("packages/contracts", "conditions.example.json"), load("packages/contracts", "check-request.example.json")
        full = mock.Mock(hold=mock.Mock(return_value=False))
        for module in (ai_judge, ai_draft, ai_reader, ai_photos):
            self.enterContext(mock.patch.object(module, "call_llm", ai_client.call))
        self.enterContext(mock.patch.object(ai_extract, "call_llm", REAL_CALL_LLM))
        self.enterContext(mock.patch.object(ai_client, "purse", full))
        self.enterContext(mock.patch.dict("os.environ", {ai_client.KEY_ENVS[0]: "x"}))
        asks = {"extract": {"guide": ANY_GUIDE}, "judge": {"conditions": conditions, "request": check}, "draft": {"conditions": draft_api.DOC, "request": draft_api.REQUEST},
                "reader": {"conditions": reader_api.DOC, "request": reader_api.REQUEST}, "photos": {"version": "0.4", "stage": "find", "pictures": [picture(1)]}}
        with captured() as logs:
            for route, body in asks.items():
                r = self.post(f"/api/{route}", body)
                self.assertEqual((r.status_code, r.json()["error"]), (503, "오늘 만들 수 있는 양을 다 썼어요. 내일 다시 해 주세요."), route)
            self.assertEqual(self.post("/api/check", {"conditions": conditions, "request": check}).status_code, 200)
            self.assertEqual(self.post("/api/extract", {"guide": ANY_GUIDE, "ai": False}).status_code, 200)
        self.assertEqual([e["route"] for e in logs.events if e["event"] == "ai_stopped"], list(asks))
        self.assertEqual([e for e in logs.events if e["event"] in ("ai_error", "photos_error", "error")], [])
        self.assertEqual([limit.by_ip.get("testclient") for name, limit in server.limiters.items() if name in asks], [[]] * 5)      # 쓴 횟수로 세지 않아요
        said = []
        desk = alerts.Desk(lambda text: (said.append(text), (True, None))[1])
        with captured():
            for record in logs.events:
                desk.take(record)
        self.assertEqual((said, desk.row, desk.failed), ([], 0, 0))

    def test_alerts_come_once_without_the_amount(self):
        said = []
        with captured() as logs:
            purse = spending.Purse(7777, Path(self.tmp.name) / "day")
            for _ in range(12):
                if purse.hold(777):
                    purse.settle(777, 777)
            spending.Purse(0, Path(self.tmp.name) / "day")
        desk = alerts.Desk(lambda text: (said.append(text), (True, None))[1])
        with captured():
            for record in logs.events:
                desk.take(record)
        self.assertEqual([text.splitlines()[0] for text in said], [f"⚠️ **{alerts.KINDS[k][0]}**" for k in ("near", "full", "no_limit")])
        self.assertNotIn("777", "".join(said) + "".join(logs.output))
        self.assertNotIn("기능:", "".join(said))

    def test_the_server_counts_while_it_is_on(self):
        self.addCleanup(alerts.stop)
        for limit, states in ((0, ["no_limit"]), (1000, [])):
            with mock.patch.object(server, "AI_DAY_KRW", limit), captured() as logs, self.client:
                self.assertEqual((ai_client.purse.limit, ai_client.purse.file.parent), (limit, server.AI_DAY_DIR))
            self.assertIsNone(ai_client.purse)
            self.assertEqual([e["state"] for e in logs.events if e["event"] == "ai_day"], states)


if __name__ == "__main__":
    unittest.main()
