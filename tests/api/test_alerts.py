"""팀 디스코드 알림(apps/api/alerts.py) 테스트. 실행: python -m unittest tests.api.test_alerts

진짜 디스코드에는 보내지 않아요. 이 컴퓨터에 띄운 가짜 주소로만 보내요. 글은 모두 지어냈어요.
"""
import contextlib
import json
import os
import socket
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest import mock

from tests.api.test_draft_api import DOC, REQUEST, answer
from tests.api.test_server import ANY_GUIDE, REAL_CALL_LLM, SECRET_DRAFT, ServerCase, ai_extract, ai_judge, captured, engine, fake_reader, load, needs_server, server

if server:
    from apps.api import alerts, events
    from packages.draft import draft as ai_draft
    from packages.extractor import client as ai_client
    from packages.reader import reader as ai_reader

SECRET = "솔바람찻집 비밀 문장"
NINE_KST = 1_767_225_600.0                   # 2026-01-01 09:00 (한국)


class Clock:
    now = NINE_KST

    def __call__(self):
        return self.now


@contextlib.contextmanager
def fake_discord(status=204, wait=0.0, **headers):
    """가짜 디스코드: 받은 본문을 모아요."""
    got = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            got.append((self.path, dict(self.headers), json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
            time.sleep(wait)
            with contextlib.suppress(OSError):
                self.send_response(status)
                for k, v in headers.items():
                    self.send_header(k, v)
                self.end_headers()

        def log_message(self, *a):
            pass

    live = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=live.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{live.server_port}/hook/"
    try:
        with mock.patch.object(alerts, "PREFIX", base), mock.patch.dict(os.environ, {alerts.WEBHOOK_ENV: base + "room-key"}):
            yield got
    finally:
        live.shutdown()
        live.server_close()


def until(test, seconds=5.0):
    end = time.monotonic() + seconds
    while not test() and time.monotonic() < end:
        time.sleep(0.01)
    return test()


@needs_server
class Words(unittest.TestCase):
    """기록 한 줄이 어떤 알림이 되는지."""

    def setUp(self):
        self.said, self.clock = [], Clock()
        self.desk = alerts.Desk(lambda text: (self.said.append(text), (True, None))[1], self.clock)

    def take(self, **record):
        before = len(self.said)
        with captured() as logs:
            self.desk.take(record)
        self.logs = logs.events
        return self.said[before:]

    def tick(self):
        with captured():
            self.desk.tick()

    def test_each_thing_has_its_own_words(self):
        for record, kind, feature in (
                ({"event": "ai_error", "route": "extract", "code": "AI_NO_KEY"}, "no_key", "가이드 읽기"), ({"event": "photos_error", "stage": "find", "code": "AI_4XX"}, "blocked", "사진 확인"),
                ({"event": "error", "kind": "KeyError", "path": "/api/title-check"}, "crash", "제목 다시 보기"), ({"event": "error", "kind": "KeyError", "path": "/extension.zip"}, "crash", "기타"),
                ({"event": "bad_shape", "what": "draft-result", "at": "title"}, "crash", "초안 만들기"), ({"event": "ai_error", "route": "draft", "code": "AI_TIMEOUT", "ai_ms": 92_400}, "cut", "초안 만들기"),
                ({"event": "ai_error", "route": "reader", "code": "AI_TIMEOUT", "ai_ms": 50_000}, "cut", "글 설계"),
                *(({"event": "draft", k: True, "ai_ms": 61_000}, k, "초안 만들기") for k in alerts.IN_DRAFT if k not in alerts.DAILY), ({"event": "limited", "route": "draft", "day": True}, "day_full", "초안 만들기"),
                ({"event": "photos_error", "code": "LIMITED", "day": True}, "day_full", "사진 확인")):
            self.setUp()
            (text,) = self.take(**record)
            title, means = alerts.KINDS[kind]
            self.assertEqual(text.splitlines()[:4], [f"⚠️ **{title}**", means, f"기능: {feature}", "시각: 1월 1일 09:00"], record)
            self.assertEqual("걸린 시간: " in text, kind == "cut" or record["event"] == "draft", record)
            self.assertEqual([(e["event"], e["kind"], e["sent"]) for e in self.logs], [("alert", kind, True)])      # 기록만 보고도 알 수 있어요

    def test_common_shortfalls_wait_for_the_daily_summary(self):
        """글자 수·키워드 모자람과 추천 제목 버림은 바로 보내지 않아요 (2027-01-01 카티 결정)."""
        for record in ({"event": "draft", "ai_ms": 60_000, "short": True, "keyword": True}, {"event": "draft", "ai_ms": 60_000, "short": True}, {"event": "reader", "no_titles": True}):
            self.assertEqual((self.take(**record), self.logs), ([], []), record)
        (text,) = self.take(event="draft", ai_ms=60_000, short=True, no_title=True)      # 같이 생긴 다른 일은 바로예요
        self.assertIn(alerts.KINDS["no_title"][0], text)
        self.clock.now += 86_400
        self.tick()
        for kind, n in (("short", 3), ("keyword", 1), ("no_titles", 1)):
            self.assertIn(f"- {alerts.DAILY[kind]}: {n}번", self.said[-1])

    def test_ordinary_things_are_quiet(self):
        for record in ({"event": "draft", "ai_ms": 1000, "short": False, "no_title": False}, {"event": "reader", "no_titles": False}, {"event": "limited", "route": "draft", "day": False},
                       {"event": "ai_error", "route": "draft", "code": "AI_REFUSAL"}, {"event": "photos_error", "code": "BAD_IMAGE"}, {"event": "bad_shape", "what": "draft-request"},
                       {"event": "error", "kind": "FEEDBACK_FULL", "path": "/api/feedback"}, {"event": "ui", "what": "draft"}, {"event": "check", "route": "check"}, {}):
            for _ in range(5):
                self.assertEqual(self.take(**record), [], record)

    def test_ai_failures_in_a_row(self):
        fail = {"event": "ai_error", "route": "judge", "code": "AI_5XX"}
        for _ in range(alerts.IN_A_ROW - 1):
            self.assertEqual(self.take(**fail), [])
        self.take(event="judge", asked=0)                        # AI를 안 부른 점검은 성공이 아니에요
        self.assertEqual(self.desk.row, alerts.IN_A_ROW - 1)
        self.take(event="extract")                               # 한 번 되면 다시 세요
        for _ in range(alerts.IN_A_ROW - 1):
            self.assertEqual(self.take(**fail), [])
        (text,) = self.take(event="ai_error", route="extract", code="AI_TIMEOUT", ai_ms=1)
        self.assertIn(alerts.KINDS["ai_down"][0], text)

    def test_the_same_alert_comes_once_with_a_count(self):
        crash = {"event": "error", "kind": "KeyError", "path": "/api/draft"}
        self.assertEqual(len(self.take(**crash)), 1)
        for _ in range(4):
            self.clock.now += 60
            self.assertEqual(self.take(**crash), [])
        self.assertEqual(len(self.take(event="error", kind="KeyError", path="/api/check")), 1)      # 다른 기능은 따로예요
        self.clock.now = NINE_KST + alerts.EVERY
        self.tick()
        self.assertEqual(self.said[-1].splitlines()[3:], ["마지막 시각: 1월 1일 09:04", "앞 알림 뒤로 4번 더 있었어요."])
        said = len(self.said)
        self.clock.now += alerts.EVERY * 2                          # 조용했으면 보내지 않고, 다음 것은 바로 보내요
        self.tick()
        self.assertEqual(len(self.said), said)
        self.assertEqual(len(self.take(**crash)), 1)

    def test_only_the_listed_things_are_sent(self):
        """받은 글, 비용, IP, 오류 문장이 어느 칸으로 와도 알림에 없어요."""
        bad = dict.fromkeys(("guide", "memo", "title", "kind", "what", "stage", "product_name", "ip", "message", "no_such"), SECRET) | {"cost_krw": 98765, "input_tokens": 43210}
        for event, code in (("draft", None), ("reader", None), ("error", None), ("ai_error", "AI_TIMEOUT"), ("ai_error", SECRET), ("limited", None), ("photos_error", "AI_4XX"), (SECRET, SECRET)):
            for where in ({"route": "draft"}, {"route": SECRET}, {"path": f"/api/{SECRET}"}, {"path": "/203.0.113.7"}):
                self.take(**bad | {"event": event, "code": code, "day": True, "ai_ms": SECRET, "no_titles": True, "short": True} | where)
        self.clock.now += 86_400
        self.tick()
        text = "\n".join(self.said)
        self.assertGreater(len(self.said), 5)
        for word in (SECRET, "솔바람", "98765", "43210", "203.0", "cost", "AI_"):
            self.assertNotIn(word, text)
        allowed = [*(x for row in alerts.KINDS.values() for x in row), *alerts.DAILY.values(), *alerts.FEATURES.values(), "기타", "기능", "마지막 시각", "시각", "걸린 시간", "앞 알림 뒤로", "더 있었어요", "어제", "헬프리", "만든 초안", "실패한 초안",
                   "이상한 일은 없었어요", "초안에 걸린 시간(가운데값)", "서버가", "에 켜져서 그 뒤의 일만 셌어요", "월", "일", "번", "개", "초"]
        for word in sorted(allowed, key=len, reverse=True):
            text = text.replace(word, " ")
        self.assertRegex(text, r"\A[\s\d:.()*⚠️📋-]*\Z")                 # 남는 것은 숫자와 기호뿐이에요

    def test_yesterday_in_one_message(self):
        self.assertEqual(alerts.Desk(None, self.clock).day[:3], (2026, 1, 1))
        for took in (40_000, 90_000, 60_000):
            self.take(event="draft", ai_ms=took, short=took == 90_000)
        self.take(event="draft", ai_ms=5_000, fixing=True)           # 고치기는 새 초안이 아니에요
        self.take(event="ai_error", route="draft", code="AI_TIMEOUT", ai_ms=99_000)
        self.take(event="error", kind="KeyError", path="/api/draft")
        said = len(self.said)
        self.clock.now = NINE_KST + 15 * 3600 - 1
        self.tick()
        self.assertEqual(len(self.said), said)
        self.clock.now += 1                                          # 한국 시간 밤 12시
        self.tick()
        self.assertEqual(self.said[-1].splitlines(), ["📋 **어제(1월 1일) 헬프리**", "만든 초안: 3개", "실패한 초안: 2개", "초안에 걸린 시간(가운데값): 60초", f"- {alerts.DAILY['short']}: 1번", f"- {alerts.KINDS['cut'][0]}: 1번",
                                                       f"- {alerts.KINDS['crash'][0]}: 1번", "서버가 1월 1일 09:00에 켜져서 그 뒤의 일만 셌어요."])
        self.clock.now += 86_400                                     # 아무 일도 없던 날은 보내지 않아요
        self.tick()
        self.assertEqual(len(self.said), said + 1)
        self.take(event="draft", ai_ms=30_000)
        self.clock.now += 86_400
        self.tick()
        self.assertEqual(self.said[-1].splitlines()[1:], ["만든 초안: 1개", "실패한 초안: 0개", "초안에 걸린 시간(가운데값): 30초", "이상한 일은 없었어요."])


@needs_server
class Sending(unittest.TestCase):
    def test_it_sends_only_words_and_says_who_it_is(self):
        with fake_discord() as got:
            self.assertEqual(alerts.poster(os.environ[alerts.WEBHOOK_ENV])("안녕하세요"), (True, None))
        (path, headers, body), = got
        self.assertEqual((path, body), ("/hook/room-key", {"content": "안녕하세요", "allowed_mentions": {"parse": []}}))
        self.assertNotIn("urllib", headers["User-Agent"])

    def test_failures_keep_the_address_out(self):
        with fake_discord(status=403) as got:
            self.assertEqual(alerts.poster(os.environ[alerts.WEBHOOK_ENV])("가"), (False, "HTTP_403"))
        with fake_discord(status=302, Location="http://127.0.0.1:9/other") as got:      # 다른 곳으로 따라가지 않아요
            self.assertEqual((alerts.poster(os.environ[alerts.WEBHOOK_ENV])("가"), len(got)), ((False, "HTTP_302"), 1))
        with fake_discord(wait=1.0), mock.patch.object(alerts, "SECONDS", 0.2):
            sent, why = alerts.poster(os.environ[alerts.WEBHOOK_ENV])("가")
        self.assertFalse(sent or "room-key" in why or "127" in why)
        with socket.socket() as s:                                   # 아무도 듣지 않는 주소
            s.bind(("127.0.0.1", 0))
            dead = f"http://127.0.0.1:{s.getsockname()[1]}/hook/"
        with mock.patch.object(alerts, "PREFIX", dead):
            self.assertEqual(alerts.poster(dead + "room-key")("가"), (False, "URLError"))

    def test_only_a_discord_webhook_address_is_used(self):
        """주소가 비었거나 디스코드 웹훅이 아니면 연결을 열지 않아요."""
        self.assertEqual(alerts.PREFIX, "https://discord.com/api/webhooks/")
        with mock.patch.object(socket, "create_connection", side_effect=AssertionError("연결을 열었어요")) as opened:
            self.assertEqual(alerts.poster("")("가"), (False, "OFF"))
            for bad in ("http://127.0.0.1:1/x", "http://discord.com/api/webhooks/1/a", "https://discord.com.example.invalid/api/webhooks/1/a", "https://example.invalid/?https://discord.com/api/webhooks/", "방"):
                self.assertEqual(alerts.poster(bad)("가"), (False, "BAD_ADDRESS"), bad)
        opened.assert_not_called()

    def test_the_example_has_only_the_name(self):
        lines = (server.ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
        self.assertIn(alerts.WEBHOOK_ENV + "=", lines)
        self.assertEqual(os.environ.get(alerts.WEBHOOK_ENV), "")     # 시험은 이 컴퓨터의 진짜 주소를 쓰지 않아요 (tests/__init__.py)


@needs_server
class WithServer(ServerCase):
    def setUp(self):
        super().setUp()
        self.addCleanup(alerts.stop)

        def fake(request):
            kind = request["output_config"]["format"]["schema"]
            return ({"paragraphs": []} if kind is ai_draft.GROW_SCHEMA else {"found": []} if kind is ai_draft.ODD_SCHEMA else {} if kind is not ai_draft.OUTPUT_SCHEMA else answer()), None
        for target, name, value in ((ai_draft, "call_llm", fake), (ai_reader, "call_llm", fake_reader), (alerts, "TICK", 0.05)):
            patcher = mock.patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def crash(self):
        with mock.patch.object(engine, "check", side_effect=RuntimeError(SECRET_DRAFT)):
            return self.post("/api/check", {"conditions": load("packages/contracts", "conditions.example.json"), "request": load("packages/contracts", "check-request.example.json")})

    def test_start_then_a_crash(self):
        with fake_discord() as got, captured() as logs:
            with self.client:                                         # 서버가 켜지고 꺼져요
                self.assertEqual(self.crash().status_code, 500)
                self.assertTrue(until(lambda: len(got) == 2), got)
                self.assertTrue(until(lambda: events.listener))
            self.assertIsNone(events.listener)
        first, second = (body["content"] for _, _, body in got)
        self.assertTrue(first.startswith("✅ **헬프리 서버가 켜졌어요**\n시각: "))
        self.assertIn(alerts.KINDS["crash"][0], second)
        self.assertIn("기능: 점검", second)
        self.assertEqual([(e["kind"], e["sent"]) for e in logs.events if e["event"] == "alert"], [("start", True), ("crash", True)])
        for word in (SECRET_DRAFT, "room-key", "127.0.0.1", "RuntimeError"):
            self.assertNotIn(word, first + second)
        for word in (SECRET_DRAFT, "room-key", "/hook/"):
            self.assertNotIn(word, "\n".join(logs.output))

    def test_a_slow_discord_does_not_slow_the_blogger(self):
        with fake_discord(wait=2.0) as got, mock.patch.object(alerts, "SECONDS", 3), captured(), self.client:
            self.assertTrue(until(lambda: got))                       # 켜졌다는 알림을 보내며 기다리는 중이에요
            began = time.monotonic()
            self.assertEqual([self.crash().status_code for _ in range(3)], [500] * 3)
            self.assertLess(time.monotonic() - began, 1.5)
            self.assertTrue(until(lambda: len(got) == 2, 10))
            time.sleep(2.2)                                           # 가짜 디스코드를 끄기 전에 마지막 답을 기다려요

    def test_a_full_line_or_a_broken_alert_does_not_fail_the_server(self):
        with captured() as logs, self.client:
            with mock.patch.object(alerts._inbox, "put_nowait", side_effect=alerts.queue.Full):
                self.assertEqual(self.crash().status_code, 500)
                self.assertEqual(self.client.get("/api/health").status_code, 200)
            with mock.patch.object(alerts.Desk, "take", side_effect=KeyError(SECRET)):
                events.log_event("error", kind="KeyError", path="/api/draft")
                self.assertTrue(until(lambda: '"broken"' in "".join(self.lines(logs))))
            events.log_event("error", kind="KeyError", path="/api/draft")      # 다음 알림은 그대로예요
            self.assertTrue(until(lambda: '"crash"' in "".join(self.lines(logs))))
        self.assertNotIn(SECRET, "\n".join(logs.output))

    def lines(self, logs):
        import sys
        return sys.stdout.getvalue().splitlines()                     # captured가 모으는 중인 표준 출력

    def test_without_an_address_the_log_still_tells(self):
        with captured() as logs, self.client:
            self.crash()
            self.assertTrue(until(lambda: '"crash"' in "".join(self.lines(logs))))
        self.assertEqual([(e["kind"], e["sent"], e["why"]) for e in logs.events if e["event"] == "alert"], [("start", False, "OFF"), ("crash", False, "OFF")])

    def drafted(self, **lacking):
        real = ai_draft.make

        def made(*a, **k):
            out = real(*a, **k)
            for key, value in lacking.items():
                out[key] = value(out) if callable(value) else value
            return out
        with mock.patch.object(ai_draft, "make", made), captured() as logs:
            r = self.post("/api/draft", {"conditions": DOC, "request": REQUEST})
        (event,) = [e for e in logs.events if e["event"] == "draft"]
        return r, {k for k in alerts.IN_DRAFT if event[k]}

    def test_a_draft_that_lacks_something_says_so_in_the_log(self):
        r, lacks = self.drafted()
        self.assertEqual(r.status_code, 200, r.text)
        self.assertFalse(lacks & {"no_title", "empty", "no_notice"})
        self.assertEqual("short" in lacks, ai_draft.below_least(r.json(), DOC))
        self.assertEqual("keyword" in lacks, bool(ai_draft.keyword_gaps(r.json(), DOC)))
        self.assertIn("no_title", self.drafted(title=" ")[1])
        self.assertIn("no_notice", self.drafted(blocks=lambda d: [b for b in d["blocks"] if not (b.get("fixed") and b["kind"] == "text")])[1])
        self.assertIn("empty", self.drafted(blocks=lambda d: [b for b in d["blocks"] if b.get("fixed")])[1])

    def test_all_titles_thrown_away_shows_even_when_code_makes_one(self):
        from packages.reader.subengines.click import checks
        from tests.api import test_reader_api as plan
        ask = {"conditions": plan.DOC, "request": {**plan.REQUEST, "title_length": {"min": 15, "max": 40}}}
        with mock.patch.object(server, "reader_on", lambda: True), mock.patch.object(ai_reader, "call_llm", lambda request: (plan.answer(), None)):
            for lost in (False, True):
                with captured() as logs, mock.patch.object(checks, "recommended", (lambda *a, **k: []) if lost else checks.recommended):
                    r = self.post("/api/reader", ask)
                self.assertEqual(r.status_code, 200, r.text)
                self.assertEqual([e["no_titles"] for e in logs.events if e["event"] == "reader"], [lost])

    def test_real_ai_failures_reach_the_alerts(self):
        """서버가 정말 남기는 기록으로 봐요: 진짜 부르는 함수(client.call)에서 난 오류가 기능마다 맞는 알림이 돼요."""
        from tests.api import test_reader_api as plan
        conditions, check = load("packages/contracts", "conditions.example.json"), load("packages/contracts", "check-request.example.json")
        asks = {"extract": {"guide": ANY_GUIDE}, "judge": {"conditions": conditions, "request": check}, "draft": {"conditions": DOC, "request": REQUEST}, "reader": {"conditions": plan.DOC, "request": plan.REQUEST}}
        for code, want in ((ai_client.AI_TIMEOUT, {"draft": "cut", "reader": "cut"}), (ai_client.AI_NO_KEY, dict.fromkeys(asks, "no_key")), (ai_client.AI_4XX, dict.fromkeys(asks, "blocked")), (ai_client.AI_5XX, {})):
            for route, body in asks.items():
                def fail(*a, **k):
                    raise ai_client.AIError(code, SECRET)
                with mock.patch.object(ai_client, "call", fail), mock.patch.object(ai_extract, "call_llm", REAL_CALL_LLM), mock.patch.object(ai_judge, "call_llm", fail), mock.patch.object(ai_draft, "call_llm", fail), \
                        mock.patch.object(ai_reader, "call_llm", fail), mock.patch.object(server, "reader_on", lambda: True), mock.patch.object(server, "limiters", server.new_limiters()), captured() as logs:
                    r = self.post(f"/api/{route}", body)
                self.assertIn(r.status_code, (502, 503), (route, r.text))
                self.assertNotIn(SECRET, "\n".join(logs.output))
                said = []
                with captured() as sent:
                    desk = alerts.Desk(lambda text: (said.append(text), (True, None))[1])
                    for record in logs.events:
                        desk.take(record)
                self.assertEqual([(e["kind"], e["route"]) for e in sent.events], [(want[route], route)] if route in want else [], (code, route))
                self.assertEqual((desk.row, desk.failed), (1, int(route == "draft")), (code, route))

    def test_the_log_tells_whose_limit_it_was(self):
        for per_ip, per_day, day in ((1, 50, False), (50, 1, True)):
            with mock.patch.dict(server.limiters, {"check": server.Limiter(per_ip, per_day)}), captured() as logs:
                self.crash()
                self.assertEqual(self.crash().status_code, 429)
            self.assertEqual([e["day"] for e in logs.events if e["event"] == "limited"], [day])


if __name__ == "__main__":
    unittest.main()
