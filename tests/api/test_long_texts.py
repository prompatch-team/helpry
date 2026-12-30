"""긴 글도 금방 점검하고, 점검은 서버가 다른 요청을 받는 자리와 떨어진 스레드에서 해요. 글은 모두 지어냈고 AI를 부르지 않아요.
실행: python -m unittest tests.api.test_long_texts"""
import asyncio
import json
import threading
import time
import unittest
from unittest import mock

from apps.api import server
from packages.checker import engine
from packages.draft import draft
from packages.extractor import extract
from packages.reader import promreader, reader
from packages.reader.subengines.click import checks as click_checks, own as click_own
from tests.api.test_draft_api import DOC as DRAFT_DOC, REQUEST as DRAFT_REQUEST
from tests.api.test_server import ServerCase, load

DRAFT, GUIDE = 60_000, 20_000      # 화면이 받는 가장 긴 글
SLOWEST = 3                        # 초 (우리 기준. 느린 기기에서도 흔들리지 않게 넉넉히 둬요)
UNITS = {"숫자": "1", "숫자와 쉼표": "1,", "숫자 줄": "1\n", "금액": "1원 ", "빈 줄": "\n", "빈칸 줄": " \n", "빈칸": " ", "탭": "\t",
         "보이지 않는 글자": "\u200b", "보이지 않는 글자 줄": "\u200b\n", "이어 주는 글자": "\u2060", "기호": "*", "기호 줄": "*\n", "섞인 기호": "*-~!?#·",
         "마침표": ".", "괄호": "(", "괄호 줄": "(\n", "이모지": "😀", "이모지 줄": "😀\n", "이어진 이모지": "👨\u200d👩\u200d👧", "글자": "가", "글자 줄": "가\n",
         "낱말": "최고", "태그": "#가 ", "사진 줄": "[사진]\n", "제목": "제목 ", "배송": "배송 "}
CONDS = load("packages/contracts", "conditions.example.json")
CHECK = load("packages/contracts", "check-request.example.json")


def grown(unit: str, size: int) -> list[str]:
    """같은 글자만 이어진 글과, 앞뒤에 다른 말이 있는 글."""
    head, tail = "오늘은 카페에 갔어요\n", " 끝이에요"
    many = unit * (size // len(unit) + 1)
    return [many[:size], head + many[:size - len(head) - len(tail)] + tail]


def terms() -> dict:
    """예시 조건에 흔한 금지어와 키워드를 더한 것."""
    doc = json.loads(json.dumps(CONDS))
    quote = doc["conditions"][0]["guide_quote"]
    for kind, params in (("banned_terms", {"terms": ["최고", "1", "가"], "scope": "title_and_body"}),
                         ("keyword_count", {"keywords": ["카페", "가", "1"], "min": 2, "pick": "each", "scope": "body"})):
        doc["conditions"].append({"id": f"c{len(doc['conditions']) + 1}", "type": kind, "label": "조건", "countable": True, "params": params, "guide_quote": quote})
    return doc


class LongTexts(unittest.TestCase):
    def quick(self, run, size: int, texts=slice(None)):
        for name, unit in UNITS.items():
            for text in grown(unit, size)[texts]:
                with self.subTest(name):
                    started = time.perf_counter()
                    run(text)
                    self.assertLess(time.perf_counter() - started, SLOWEST)

    def test_draft_check(self):
        doc = terms()
        for mode in ("html", "text"):
            req = {**CHECK, "input_mode": mode, "title": "동네 카페 후기", "media": [], "links": [], "hashtags": []}
            self.quick(lambda text: (engine.count_posts(text), engine.check(doc, {**req, "draft_text": text})), DRAFT, slice(None) if mode == "html" else slice(1, 2))

    def test_guide_reading(self):
        self.quick(lambda text: extract.build(text, {"campaign_type": None, "conditions": []}), GUIDE)

    def test_guide_sent_with_a_draft(self):
        def run(text):
            extract.ai_ban(text, CONDS["conditions"])
            engine.check(CONDS, {**CHECK, "guide_text": text}, title_guide=text)
            ctx = reader.Ctx(CONDS, {"version": "0.2", "title": "동네 카페 후기", "guide_text": text})
            click_checks.recheck("동네 카페 후기", ctx)
            promreader.candidates(CONDS, text, text[:2000])
            click_own._menus(text)
            draft.blank_facts("커피는 5,000원이에요", text)
            draft.same_price({"blocks": []}, text)
        self.quick(run, GUIDE)


class SameAnswers(unittest.TestCase):
    """빠르게 고친 자리의 결과가 그대로인지."""

    def test_numbers_with_commas_dots_and_spaces(self):
        for text, want in (("1,000원", ["1,000원"]), ("1.5시간", ["1.5시간"]), ("5,3개", ["5,3개"]), (",5개", ["5개"]), ("2026.12.29일", ["2026.12.29일"]),
                           ("123 4개", ["4개"]), ("3 층", ["3 층"]), ("1  2개", ["2개"]), ("1,,2장 .5kg", ["1,,2장", "5kg"]), ("123", [])):
            self.assertEqual([m.group(1) for m in engine.NUM_UNIT.finditer(text)], want, text)

    def test_heading_at_the_length_limit(self):
        for size, found in ((29, True), (30, True), (31, False)):
            head = "가" * (size - 1) + "♡"
            d = engine.Draft({**CHECK, "input_mode": "html", "draft_text": f"[사진]\n\n{head}\n\n커피가 고소하고 자리가 넓어서 오래 앉아 있었어요."})
            self.assertEqual(len(engine.head_lines(d)), int(found), size)

    def test_word_around_a_term(self):
        text = "최고예요 최고기온 역대최고 최고"
        words = engine.Words(text)
        self.assertEqual([words.around(s, 2) for s in engine.find_all(text, "최고")], [None, "최고기온", "역대최고", None])

    def test_last_text_line(self):
        d = engine.Draft({**CHECK, "input_mode": "html", "draft_text": "첫 줄\n끝 줄\n\n[사진]\n#태그 #둘"})
        self.assertEqual([engine.is_bottom(d, {"field": "body", "start": s, "end": s + 1}) for s in (0, 4, 9)], [False, True, True])


class Threads(ServerCase):
    def test_checks_run_away_from_the_event_loop(self):
        seen = []

        def spy(module, name):
            real = getattr(module, name)

            def run(*args, **kw):
                try:
                    asyncio.get_running_loop()
                    seen.append((name, "loop"))
                except RuntimeError:
                    seen.append((name, "thread"))
                return real(*args, **kw)
            patcher = mock.patch.object(module, name, run)
            patcher.start()
            self.addCleanup(patcher.stop)
        for module, name in ((server.engine, "check"), (server.engine, "count_posts"), (server.ai_extract, "build"), (server.click_checks, "recheck")):
            spy(module, name)
        answer = {"title": "하늘계단 카페", "blocks": [{"kind": "text", "parts": [{"text": "라떼가 고소했어요.", "from": ["example"]}]}]}
        with mock.patch.object(draft, "call_llm", lambda request: (json.loads(json.dumps(answer)), None)):
            sent = [self.post(path, body).status_code for path, body in (
                ("/api/check", {"conditions": CONDS, "request": CHECK}), ("/api/judge", {"conditions": CONDS, "request": CHECK}),
                ("/api/extract", {"guide": "솔바람 찻집 체험단 안내\n사진은 15장 이상 올려 주세요.", "ai": False}),
                ("/api/title-check", {"conditions": CONDS, "request": {"version": "0.2", "title": "동네 카페 후기"}}),
                ("/api/draft", {"conditions": DRAFT_DOC, "request": DRAFT_REQUEST}))]
        self.assertEqual(sent, [200] * 5)
        self.assertEqual({name for name, _ in seen}, {"check", "count_posts", "build", "recheck"})
        self.assertEqual({where for _, where in seen}, {"thread"})


class OwnCounts(unittest.TestCase):
    def test_two_requests_keep_their_own_token_counts(self):
        """동시에 온 두 요청의 토큰 수가 섞이지 않아요."""
        together, got = threading.Barrier(2), {}

        def ask(count: int):
            def call(request):
                together.wait(5)
                return {"campaign_type": None, "conditions": []}, {"input_tokens": count}
            calls[threading.get_ident()] = call
            extract.call_llm("사진 15장 이상")
            together.wait(5)
            got[count] = extract.last_call.usage["input_tokens"]
        calls = {}
        with mock.patch.object(extract.client, "call", lambda request: calls[threading.get_ident()](request)):
            threads = [threading.Thread(target=ask, args=(n,)) for n in (1000, 2000)]
            [t.start() for t in threads]
            [t.join(10) for t in threads]
        self.assertEqual(got, {1000: 1000, 2000: 2000})

    def test_other_threads_do_not_change_the_last_call(self):
        for module in (extract, draft, reader):
            module.last_call.usage = {"input_tokens": 1000}
            other = threading.Thread(target=lambda: setattr(module.last_call, "usage", {"input_tokens": 2000}))
            other.start()
            other.join()
            self.assertEqual(module.last_call.usage, {"input_tokens": 1000}, module.__name__)


if __name__ == "__main__":
    unittest.main()
