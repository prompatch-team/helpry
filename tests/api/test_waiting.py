"""기다리다 끊겼을 때 (2027-01-01 카티 결정). 실행: python -m unittest tests.api.test_waiting

AI API를 부르지 않아요. 글은 모두 지어낸 것이에요.
"""
import calendar
import json
import random
import threading
import time
import unittest
from unittest import mock

from tests.api import test_draft_api as draft_api, test_reader_api as reader_api
from tests.api.test_server import ServerCase, TestClient, captured, needs_server, server

ai_client, ai_draft, ai_reader = server.ai_client, server.ai_draft, server.ai_reader
TICKET = "0" * 32


@needs_server
class Waiting(ServerCase):
    def setUp(self):
        super().setUp()
        self.firsts, self.error, self.gate = [], None, lambda ask: None

        def fake(request):
            schema, ask = request["output_config"]["format"]["schema"], request["messages"][0]["content"]
            if schema not in (ai_draft.OUTPUT_SCHEMA, ai_reader.AI_SCHEMA):
                return ({"paragraphs": []} if schema is ai_draft.GROW_SCHEMA else {"found": []}), None
            self.firsts.append(ask)
            self.gate(ask)
            if self.error:
                raise ai_client.AIError(self.error, "지어낸 오류")
            n = 1000 if "가람 찻집" in ask else 2000
            use = {"input_tokens": n, "output_tokens": 1, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}
            if schema is ai_reader.AI_SCHEMA:
                return reader_api.answer(), use
            made = draft_api.answer()
            made["blocks"][0]["parts"] += [draft_api.part(f"{name}에서 차를 마셨어요.", "example") for name in ("가람 찻집", "나루 찻집") if name in ask]
            return made, use
        for target in (ai_draft, ai_reader):
            patcher = mock.patch.object(target, "call_llm", fake)
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = mock.patch.object(server, "again", server.Again())
        patcher.start()
        self.addCleanup(patcher.stop)

    def draft(self, ticket=None, **more):
        return self.post("/api/draft", {"conditions": draft_api.DOC, "request": {**draft_api.REQUEST, **more}, **({"ticket": ticket} if ticket else {})})

    def reader(self, ticket=None):
        return self.post("/api/reader", {"conditions": reader_api.DOC, "request": reader_api.REQUEST, **({"ticket": ticket} if ticket else {})})

    def test_the_same_screen_asking_again_gets_the_same_result(self):
        for ask in (self.draft, self.reader):
            self.firsts.clear()
            first = ask(TICKET)
            made = len(self.firsts)
            self.assertEqual((first.status_code, ask(TICKET).json(), len(self.firsts)), (200, first.json(), made))

    def test_asking_again_while_it_is_being_made_waits_for_it(self):
        going, go_on, out = threading.Event(), threading.Event(), []
        self.gate = lambda ask: (going.set(), go_on.wait(10))
        asks = [threading.Thread(target=lambda: out.append(self.draft(TICKET).json())) for _ in range(2)]
        asks[0].start()
        self.assertTrue(going.wait(10))
        asks[1].start()
        time.sleep(0.2)
        go_on.set()
        for t in asks:
            t.join(20)
        self.assertEqual((len(self.firsts), len(out)), (1, 2))
        self.assertEqual(out[0], out[1])

    def test_nothing_is_shared_unless_the_ticket_and_the_words_are_the_same(self):
        """똑같은 글을 보내도 번호가 없거나 다르면 따로 만들어요. 번호가 같아도 글이 다르면 따로예요."""
        for ticket, more in ((TICKET, {}), ("1" * 32, {}), (None, {}), (None, {}), ("짧음", {}), ("짧음", {}), (TICKET, {"memo": "창가에 앉았어요"})):
            with mock.patch.object(server, "limiters", server.new_limiters()):
                self.assertEqual(self.draft(ticket, **more).status_code, 200)
        self.assertEqual(len(self.firsts), 7)

    def test_a_result_is_forgotten_soon_and_a_failure_at_once(self):
        self.error = ai_client.AI_5XX
        with captured() as logs:
            self.assertEqual(self.draft(TICKET).status_code, 502)
        self.assertEqual(server.again.jobs, {})
        self.error = None
        with mock.patch.object(server.Again, "KEEP", 0.05), captured() as more:
            self.assertEqual(self.draft(TICKET).status_code, 200)
            time.sleep(0.4)
        self.assertEqual(server.again.jobs, {})
        self.assertNotIn(TICKET, "\n".join(logs.output + more.output))

    def test_our_failures_do_not_count(self):
        for name, ask in (("draft", self.draft), ("reader", self.reader)):
            with mock.patch.object(server, "DRAFT_PER_IP", 2), mock.patch.object(server, "limiters", server.new_limiters()):
                self.error = ai_client.AI_5XX
                self.assertEqual(ask().status_code, 502)
                self.error = None
                self.assertEqual([ask().status_code for _ in range(3)], [200, 200, 429], name)
            with mock.patch.object(server, "DRAFT_PER_IP", 2), mock.patch.object(server, "limiters", server.new_limiters()):
                self.error = ai_client.AI_5XX
                self.assertIn(429, [ask().status_code for _ in range(9)], name)       # 실패만 되풀이해도 끝이 있어요
                self.error = None
        with mock.patch.object(server, "DRAFT_PER_IP", 1), mock.patch.object(server, "limiters", server.new_limiters()):
            self.error = ai_client.AI_REFUSAL
            self.assertEqual([self.draft().status_code for _ in range(2)], [502, 429])      # AI가 글을 보고 거절한 것은 세요

    def test_a_day_starts_at_midnight_in_korea(self):
        at = lambda text: calendar.timegm(time.strptime(text, "%Y-%m-%d %H:%M")) - 9 * 3600
        limit = server.Limiter(100, 1)
        self.assertEqual([limit.allow("x", at(t)) for t in ("2027-01-01 23:59", "2027-01-02 00:01", "2027-01-02 09:01", "2027-01-03 00:00")], [True, True, False, True])

    def test_ip_records_go_away_without_another_request(self):
        """10분이 지나면 요청이 더 오지 않아도 IP 기록이 지워져요 (2027-01-01 카티 결정)."""
        limit = server.Limiter(5, 100)
        limit.allow("192.0.2.1", 1000)
        limit.give_back("192.0.2.1", 1000)
        limit.allow("192.0.2.2", 1300)
        limit.sweep(1000 + server.WINDOW)
        self.assertEqual((list(limit.by_ip), limit.returned), (["192.0.2.2"], {}))
        with mock.patch.object(server, "WINDOW", 0.2), mock.patch.object(server, "SWEEP", 0.05), mock.patch.object(server, "limiters", server.new_limiters()), \
                TestClient(server.app) as client:                 # with로 열면 서버가 켜질 때 하는 일도 해요
            client.post("/api/check", json={})
            self.assertTrue(server.limiters["check"].by_ip)
            until = time.monotonic() + 5
            while server.limiters["check"].by_ip and time.monotonic() < until:
                time.sleep(0.05)
            self.assertEqual(server.limiters["check"].by_ip, {})

    def test_one_person_has_a_daily_count_without_keeping_the_address(self):
        """한 사람의 하루 횟수는 날마다 새 값으로 섞은 해시로만 세고, 요청이 더 오지 않아도 자정에 지워요 (2027-01-02 카티 결정)."""
        night = calendar.timegm((2027, 1, 2, 14, 59, 0))                # 한국 시간 23:59
        limit = server.Limiter(100, 100, 2)
        self.assertEqual([limit.allow(ip, night - 7200 + n * 100) for n, ip in enumerate(("192.0.2.1", "192.0.2.1", "192.0.2.1", "192.0.2.2"))], [True, True, False, True])
        self.assertEqual((limit.one_full("192.0.2.1"), limit.one_full("192.0.2.2")), (True, False))
        limit.give_back("192.0.2.1", night - 7200 + 100)
        self.assertFalse(limit.one_full("192.0.2.1"))                   # 우리 쪽 오류로 실패한 것은 하루 횟수에서도 빼요
        kept, salt = dict(limit.by_one), limit.salt
        self.assertEqual(({type(k) for k in kept}, sorted(kept.values())), ({bytes}, [1, 1]))
        self.assertNotIn("192.0.2", repr(kept))
        limit.sweep(night)
        self.assertEqual((limit.by_ip, limit.by_one), ({}, kept))
        limit.sweep(night + 120)
        self.assertEqual(limit.by_one, {})
        self.assertNotEqual(limit.salt, salt)
        self.assertTrue(limit.allow("192.0.2.1", night + 121))
        self.assertNotEqual(set(limit.by_one), set(kept))
        off = server.Limiter(100, 100)
        off.allow("192.0.2.1", night)
        self.assertEqual(off.by_one, {})                                # 정하지 않았으면 해시도 만들지 않아요

    def test_the_daily_count_says_come_back_tomorrow(self):
        with mock.patch.object(server, "DRAFT_PER_IP_DAY", 1), captured() as logs:
            got = [self.draft() for _ in range(2)]
        self.assertEqual([r.status_code for r in got], [200, 429])
        self.assertEqual(got[1].json()["error"], server.ONE_DAY)
        self.assertEqual([(e["day"], e["one_day"]) for e in logs.events if e["event"] == "limited"], [(False, True)])
        with mock.patch.object(server, "DRAFT_PER_IP", 1), mock.patch.object(server, "limiters", server.new_limiters()):
            self.assertEqual([self.draft().json().get("error") for _ in range(2)], [None, server.BUSY])

    def test_clearing_records_does_not_change_what_is_blocked(self):
        pick, swept, plain = random.Random(7), server.Limiter(3, 400), server.Limiter(3, 400)
        now, got = 1_800_000_000.0, []
        for _ in range(3000):
            now += pick.choice((1, 20, 150, 700))
            ip, back = f"192.0.2.{pick.randrange(4)}", pick.random() < 0.2
            swept.sweep(now)
            got.append(swept.allow(ip, now))
            self.assertEqual(got[-1], plain.allow(ip, now))
            if back:
                swept.give_back(ip, now), plain.give_back(ip, now)
        self.assertEqual(set(got), {True, False})

    def test_two_requests_at_once_keep_their_own_values(self):
        """둘이 AI를 기다리는 때가 겹쳐도 글, 답 길이, 쓴 양이 서로 섞이지 않아요."""
        both, out = threading.Barrier(2), {}
        self.gate = lambda ask: both.wait(10)
        names = {"가람 찻집": ("가람 찻집에서 차를 마셨어요", 1000), "나루 찻집": ("나루 찻집에서 차를 마시고 한참 앉아 있었어요", 2000)}

        def ask(name):
            out[name] = self.draft(product_name=name, memo=names[name][0])
        with captured() as logs:
            asks = [threading.Thread(target=ask, args=(n,)) for n in names]
            for t in asks:
                t.start()
            for t in asks:
                t.join(20)
        seen = {e["memo_chars"]: e["input_tokens"] for e in logs.events if e["event"] == "draft"}
        self.assertEqual(seen, {len(memo): n for memo, n in names.values()})
        for name, other in (("가람 찻집", "나루"), ("나루 찻집", "가람")):
            self.assertEqual(out[name].status_code, 200)
            text = json.dumps(out[name].json(), ensure_ascii=False)
            self.assertIn(name, text)
            self.assertNotIn(other, text)


if __name__ == "__main__":
    unittest.main()
