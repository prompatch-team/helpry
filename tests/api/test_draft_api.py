"""AI 말투 초안 주소(/api/draft)와 개수 기록 주소(/api/event) 테스트. 실행: python -m unittest tests.api.test_draft_api

AI API를 부르지 않아요. AI 자리에 가짜 응답을 넣어요. 말투·가이드는 전부 지어낸 것이에요. 0.6부터 메모는 받지 않아요 (2026-12-02).
"""
import json
import unittest
from pathlib import Path
from unittest import mock

from packages.extractor import client as ai_client
from packages.draft import draft as ai_draft
from tests.api.test_server import ServerCase, captured, load, needs_server, server

ROOT = Path(__file__).resolve().parents[2]
SECRET_MEMO = "아무도몰라야하는표시글자"       # 기록에 새면 안 되는 표시 글자
DOC = load("packages/contracts", "conditions.example.json")
REQUEST = load("packages/contracts", "draft-request.example.json")


def part(text, *source):
    return {"text": text, "from": list(source)}


def answer():
    """가짜 AI가 돌려주는 초안: 예시 문장 셋(출처를 guide라고 잘못 적은 평가 하나, 출처 없는 것 하나), 가이드 안내 하나, 효능을 단정하는 문장 하나."""
    return {"title": "전포동 카페 하늘계단", "blocks": [
        {"kind": "text", "parts": [part("전포동 카페 하늘계단에서 라떼를 마셨어요.", "example"), part("직원분이 친절했어요.", "guide"), part("한참 쉬다 왔어요."),
                                   part("위치는 아래 지도에서 볼 수 있어요.", "guide"), part("피부 진정에도 좋아요.", "example")]},
        {"kind": "photo", "parts": [part("창가 자리", "example")]}]}


@needs_server
class DraftApi(ServerCase):
    def setUp(self):
        super().setUp()
        self.calls, self.grows = [], []

        def fake(request):
            if request["output_config"]["format"]["schema"] is ai_draft.GROW_SCHEMA:      # 글자 수가 모자라 부른 이어 쓰기 (2026-12-11). 초안 부름과 따로 세요
                self.grows.append(request)
                return {"paragraphs": []}, {"input_tokens": 100, "output_tokens": 10, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}
            if request["output_config"]["format"]["schema"] is ai_draft.ODD_SCHEMA:       # 맞지 않는 [예시]를 묻는 부름 (2026-12-30)
                return {"found": []}, None
            if request["output_config"]["format"]["schema"] in (ai_draft.own_text.SAY_SCHEMA, ai_draft.own_text.MEET_SCHEMA, ai_draft.own_text.JOIN_SCHEMA):      # 답의 말투를 다듬는 부름 (2026-12-23)
                return {}, None
            self.calls.append(request)
            return answer(), {"input_tokens": 3000, "output_tokens": 800, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}

        patcher = mock.patch.object(ai_draft, "call_llm", fake)
        patcher.start()
        self.addCleanup(patcher.stop)

    def draft(self, **more):
        return self.post("/api/draft", {"conditions": DOC, "request": {**REQUEST, **more}})

    def test_a_typed_person_to_recommend_is_a_sentence_everywhere(self):
        """직접 적은 추천할 사람은 AI, 초안, 알림이 모두 같은 문장으로 봐요 (2027-01-01 카티 결정)."""
        r = self.draft(memo="라떼를 마셨어요\n이런 사람에게 추천해요: 창밖 보기 좋아하는 사람")
        self.assertEqual(r.status_code, 200, r.text)
        for text in (self.calls[0]["messages"][0]["content"], json.dumps(r.json()["blocks"], ensure_ascii=False)):
            self.assertIn("창밖 보기 좋아하는 사람에게 추천해요", text)
            self.assertNotIn("이런 사람에게 추천해요:", text)
        self.assertEqual([x for x in r.json()["left"] if "창밖" in x["note"]], [])

    def test_too_many_short_answers_are_told_before_making(self):
        """답이 너무 잘게 나뉘었으면 말없이 빼지 않고 만들기 전에 알려요. AI도 부르지 않고 쓴 횟수로도 세지 않아요 (2027-01-02 카티 결정)."""
        many = "라떼\n" * (ai_draft.own_text.PIECES_MAX + 1)
        with captured() as logs:
            r = self.draft(memo=many)
        self.assertEqual((r.status_code, r.json()["error"], self.calls), (422, server.MANY_ANSWERS, []))
        self.assertIn("줄여 주세요", server.MANY_ANSWERS)
        self.assertEqual(server.limiters["draft"].count, 0)
        self.assertNotIn("라떼", "\n".join(logs.output))

    def test_draft_check_gets_the_confirmed_product_name(self):
        """초안 점검(고칠 것·남은 일)에도 블로거가 확인한 제품 이름이 가요. 키워드와 제품 이름이 나눈 낱말을 제목 반복으로 세지 않게요 (2026-12-10)."""
        seen = []
        real_left, real_fix = ai_draft.left, ai_draft.fixable
        with mock.patch.object(ai_draft, "left", lambda *a, **k: seen.append(("left", k.get("product"))) or real_left(*a, **k)), \
             mock.patch.object(ai_draft, "fixable", lambda *a, **k: seen.append(("fix", k.get("product"))) or real_fix(*a, **k)):
            self.assertEqual(self.draft().status_code, 200)
        self.assertEqual(sorted(seen), [("fix", REQUEST["product_name"]), ("left", REQUEST["product_name"])])

    def test_a_clinic_draft_tells_what_was_left_out(self):
        """병원 글 (2026-12-30 카티 결정): 형식 검사를 지나 "뺀 답"과 "병원에 확인할 것"이 화면까지 가고, 안쪽에서만 쓰는 칸은 나가지 않아요. 점검은 AI가 설명을 바꿔도 "병원에 확인해 주세요"가 남아요."""
        line = "시술 전후 사진을 넣어 주세요"
        doc = {**DOC, "version": "0.6", "industry": {"kind": "병원", "meet": "visit", "by": "blogger"}}
        doc["conditions"] = [*doc["conditions"], {"id": "c99", "type": "judgment", "label": "전후 사진", "countable": False, "params": {"question": "전후 사진이 있는가"}, "guide_quote": {"start": 0, "end": len(line), "text": line}}]
        r = self.post("/api/draft", {"conditions": doc, "request": {**REQUEST, "memo": "대기실이 넓었고 하나도 안 아팠어요", "guide_text": line}})
        self.assertEqual(r.status_code, 200, r.text)
        got = r.json()
        self.assertFalse({"told", "cut", "unseen"} & set(got))
        self.assertEqual([x["note"].split('"')[1] for x in got["left"] if x["label"] == "뺀 답"], ["하나도 안 아팠어요"])
        self.assertTrue([x for x in got["left"] if x["label"] == "병원에 확인할 것" and x["note"].endswith("병원에 확인해 주세요.")])
        self.assertIn("대기실이 넓었", ai_draft.text_of(got))
        lean = [{"condition_id": "c99", "label": "전후 사진", "status": "missing", "expected": None, "actual": None, "unit": None, "draft_spans": [], "note": "사진이 없어요"}]
        with mock.patch.object(server.ai_judge, "judge", lambda *a, **k: (lean, {"asked": 1, "unsupported": 0, "scope": 0, "usage": {}})):
            seen = self.post("/api/judge", {"conditions": doc, "request": load("packages/contracts", "check-request.example.json")})
        self.assertEqual(seen.status_code, 200, seen.text)
        self.assertTrue([r for r in seen.json()["results"] if r["condition_id"] == "c99"][0]["note"].endswith("병원에 확인해 주세요."))

    def test_an_error_in_the_retelling_still_gives_a_draft_and_logs_only_its_kind(self):
        """적은 답을 다듬다 오류가 나도 초안은 나와요. 기록에는 단계와 오류 종류만 남아요 (2026-12-24 카티 결정)."""
        memo = f"{SECRET_MEMO} 계단을 오르다가 숨이 차서 두 번 쉬었어요. " + "창가 자리에 앉아서 국물을 끝까지 마셨어요. 반찬을 더 달라고 했더니 바로 가져다주셨어요. " * 6

        def broken(*a, **k):
            raise KeyError(SECRET_MEMO)
        for name, step in (("finish", "finish"), ("Hand", "hand")):
            with mock.patch.object(ai_draft.own_text, name, broken), captured() as logs:
                r = self.draft(memo=memo)
            self.assertEqual(r.status_code, 200, r.text)
            self.assertTrue(r.json()["blocks"])
            self.assertEqual([(e["route"], e["step"], e["kind"]) for e in logs.events if e["event"] == "fallback"], [("draft", step, "KeyError")])
            self.assertNotIn(SECRET_MEMO, "\n".join(logs.output))
        with captured() as logs:
            self.assertEqual(self.draft(memo=memo).status_code, 200)
        self.assertFalse([e for e in logs.events if e["event"] == "fallback"])

    def test_a_title_set_in_the_guide_text_reaches_the_draft_but_not_the_ai(self):
        """가이드 글에만 "제목:" 줄이 있어도 초안은 가이드가 제목을 정한 것으로 봐요 (독자 엔진과 같은 답, 2026-12-10). 가이드 글은 AI로 가지 않아요."""
        guide = "리뷰 안내\n제목: 하늘계단표식 첫 방문 후기\n- 사진 10장 이상"
        for text, locked in (("리뷰 안내\n- 사진 10장 이상", False), (guide, True)):
            self.calls.clear()
            self.assertEqual(self.draft(guide_text=text).status_code, 200)
            asked = self.calls[0]["messages"][0]["content"]
            self.assertEqual(ai_draft.MAIN_KEYWORD_RULE not in asked, locked, text)
            self.assertNotIn("하늘계단표식", asked)

    def test_reader_goes_to_the_ai_but_not_the_logs(self):
        """글 방향 추천 (#155): 초안 요청에 실린 reader는 AI로만 가고 기록에 남지 않아요. 모양이 틀리면 422예요."""
        reader = {"who": "아무도몰라야하는독자", "situation": "점심시간이 짧은", "reasons": ["매일 새로 무친 반찬"], "order": ["반찬 소개"]}
        with mock.patch.dict("os.environ", {server.READER_ENV: "0"}):
            self.assertEqual(self.draft(reader=reader).status_code, 200)
        self.assertNotIn("<reader>", self.calls[-1]["messages"][0]["content"])      # 스위치를 끄면(PROMPATCH_READER=0) AI로 보내지 않아요
        self.calls.clear()
        switch = mock.patch.dict("os.environ", {server.READER_ENV: ""})          # 기본은 켜짐이에요 (2026-12-05)
        switch.start()
        self.addCleanup(switch.stop)
        with captured() as logs:
            r = self.draft(reader=reader)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertIn("<reader>", self.calls[0]["messages"][0]["content"])
        self.assertIn("아무도몰라야하는독자", self.calls[0]["messages"][0]["content"])
        self.assertNotIn("아무도몰라야하는독자", "\n".join(logs.output))
        self.assertEqual(self.draft(reader={"who": ""}).status_code, 422)

    def test_more_than_three_reasons_are_accepted_and_three_go_to_ai(self):
        """다시 보기로 고를 이유가 여섯까지 늘 수 있어요 (2026-12-12). 이미 깔린 확장은 모두 보내서, 서버가 받고 AI에는 앞의 셋만 줘요."""
        reader = {"who": "근처 직장인", "situation": "점심시간이 짧은", "reasons": [f"이유표식{n}" for n in range(6)], "order": ["메뉴"]}
        for send in (lambda: self.draft(reader=reader),):
            self.calls.clear()
            self.assertNotEqual(send().status_code, 422)
            sent = json.dumps(self.calls[0], ensure_ascii=False)
            self.assertEqual([f"이유표식{n}" in sent for n in range(6)], [True] * 3 + [False] * 3)
            self.assertLess(sent.index("이유표식0"), sent.index("이유표식1"))                              # 새로 들어온 이유가 맨 앞이에요 (카티 결정)
            self.assertTrue("reasons의 앞에 있는 것부터 먼저" in sent or "reasons의 첫째부터" in sent)
        self.draft()
        self.assertNotIn("<reader>", self.calls[-1]["messages"][0]["content"])

    def test_a_full_part_order_is_accepted(self):
        """엔진 5가 글 꼴의 칸을 모두 차례로 내서 글 차례가 여덟 칸을 넘어요 (#292. 실제 AI로 9~16칸). 초안 요청이 받아야 해요."""
        reader = {"who": "근처 직장인", "situation": "점심시간이 짧은", "reasons": ["매일 새로 무친 반찬"], "order": [f"칸{n}" for n in range(16)]}
        self.assertNotEqual(self.draft(reader=reader).status_code, 422)
        self.assertEqual(self.draft(reader={**reader, "order": reader["order"] + ["칸16"]}).status_code, 422)

    def test_returns_the_draft_contract_with_marks_and_a_progress_line(self):
        with captured() as logs:
            r = self.draft()
        self.assertEqual(r.status_code, 200, r.text)
        got = r.json()
        self.assertEqual(server.shape_errors("draft-result", got), [])
        self.assertEqual((got["model"], len(self.calls)), ("claude-sonnet-5-5", 1))
        marks = {p["text"]: p["example"] for b in got["blocks"] for p in b["parts"]}
        ex = ai_draft.EXAMPLE_MARK
        # 표시는 코드가 정해요. 예시 요청의 메모("…직원 친절…")와 맞는 문장은 [예시] 없이 (2026-12-02 저녁), guide라고 적어도 메모에 없으면 예시
        self.assertEqual((marks[ex + "전포동 카페 하늘계단에서 라떼를 마셨어요."], marks["직원분이 친절했어요."], marks[ex + "한참 쉬다 왔어요."],
                          marks["위치는 아래 지도에서 볼 수 있어요."]), (True, False, True, False))
        self.assertIn("<memo>", self.calls[0]["messages"][0]["content"])
        self.assertNotIn("진정", json.dumps(got, ensure_ascii=False))                                # 효능을 단정하는 말은 예시로도 쓰지 않아요
        self.assertEqual(got["blocks"][0]["text"], "업체로부터 음료를 제공받아 작성한 글입니다")      # 협찬 문구는 코드가 맨 위에
        self.assertEqual(sum(b["text"].count("전포동 카페") for b in got["blocks"]), 1)               # 모자란 키워드 횟수는 채우지 않아요 (2026-12-10)
        self.assertEqual(got["examples"], 2)                                                        # AI 예시 둘 (메모와 맞는 문장 하나는 빼요. 키워드·글자 수는 채우지 않아요)
        progress = got["progress"]
        self.assertEqual((progress["examples"], progress["photos"]), (got["examples"], 10))         # 사진은 가이드 10장까지 자리를 채워요
        self.assertLess(progress["kept"], progress["items"])
        # 글자 수는 채우지 않아요 (2026-12-10 카티 결정). 모자라면 "글 N자 더"로 남아요
        self.assertGreater(progress["chars_short"], 0)
        self.assertEqual(got["left"][0]["rule_id"], "p9")                # 남은 예시 문장이 맨 앞의 고칠 것이에요
        self.assertNotIn("예시 문장이 남아 있음", [f["label"] for f in got["fix"]])      # AI가 고칠 수 없어서 더 다듬기에는 넣지 않아요
        # 점검기로 본 결과도 같이 와요: 잘 지킨 것이 아닌 항목만. 더 다듬기에 넣는 것은 모두 여기에도 있어요
        self.assertTrue(all(x["status"] in ("missing", "hold") for x in got["left"]))
        self.assertTrue({f["label"] for f in got["fix"]} <= {x["label"] for x in got["left"]})
        self.assertEqual(len(got["left"]), next(e for e in logs.events if e["event"] == "draft")["left"])
        self.assertTrue(all(x["group"] in ("search", "click") and "tip_id" not in x for x in got["advice"]))      # 조언 카드 (판정 아님. 2026-12-02 밤)
        # 기록에는 숫자와 모델 이름만. 메모와 초안 글은 없어요
        event = next(e for e in logs.events if e["event"] == "draft")
        self.assertEqual((event["model"], event["fixing"], event["examples"]), ("claude-sonnet-5-5", False, got["examples"]))
        self.assertEqual(event["memo_chars"], len(REQUEST["memo"]))                              # 메모는 글자 수만 남겨요
        self.assertGreater(event["cost_krw"], 0)
        everything = "\n".join(logs.output)
        for text in ("라떼", "친절", "모카", "당근케이크", "고소했음", "주차는 불편", REQUEST["product_name"]):      # 제품 이름도 남기지 않아요 (#142)
            self.assertNotIn(text, everything)
        self.assertIn(f"<product>\n{REQUEST['product_name']}\n</product>", self.calls[0]["messages"][0]["content"])      # 확인한 이름은 AI로 가요

    def test_without_a_memo_every_experience_sentence_is_an_example(self):
        """메모를 안 적으면 지금과 같아요: 경험 문장은 모두 [예시]이고, AI에게 <memo>를 보내지 않아요."""
        bare = {k: v for k, v in REQUEST.items() if k != "memo"}
        r = self.post("/api/draft", {"conditions": DOC, "request": bare})
        self.assertEqual(r.status_code, 200, r.text)
        marks = {p["text"]: p["example"] for b in r.json()["blocks"] for p in b["parts"]}
        self.assertTrue(marks[ai_draft.EXAMPLE_MARK + "직원분이 친절했어요."])
        self.assertNotIn("<memo>", self.calls[-1]["messages"][0]["content"])
        self.assertEqual(self.draft(memo="가" * 3001).status_code, 422)                           # 메모는 3000자까지 (2026-12-22)

    def test_draft_is_checked_for_copied_guide_sentences_too(self):
        """2026-12-01 조사 기준: 초안도 "가이드와 같은 문장"(p8)으로 점검하고, 걸리면 "더 다듬기"에 넣어요."""
        label = "가이드와 같은 문장"
        self.assertNotIn(label, [f["label"] for f in self.draft().json()["fix"]])
        line = "사진은 매장 입구와 창가 자리가 잘 보이게 밝은 낮에 찍어 주세요"       # 지어낸 가이드 문장
        doc = json.loads(json.dumps(DOC))
        doc["conditions"].append({"id": "x1", "type": "judgment", "label": "사진 찍는 법", "countable": False, "params": {"question": "밝은 낮에 찍었는가"},
                                  "guide_quote": {"text": line, "start": 0, "end": len(line)}})
        copied = {"title": "전포동 카페 하늘계단", "blocks": [{"kind": "text", "parts": [part(line + ".", "example")]}]}
        with mock.patch.object(ai_draft, "call_llm", lambda request: (copied, None)):
            r = self.post("/api/draft", {"conditions": doc, "request": REQUEST})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertIn(label, [f["label"] for f in r.json()["fix"]])

    def test_reader_title_and_first_lines_go_to_the_ai(self):
        """2026-12-06 밤: 독자 엔진을 초안 전에 자동으로 돌려서, 추천 제목과 미리보기 첫 두 줄도 초안 요청에 실려 와요. 없으면 요청이 전과 같아요."""
        reader = {"who": "근처 직장인", "situation": "점심시간이 짧은", "reasons": ["매일 새로 무친 반찬"], "order": ["반찬 소개"]}
        self.assertEqual(self.draft(reader=reader).status_code, 200)
        self.assertNotIn(ai_draft.CLICK_RULE, self.calls[-1]["messages"][0]["content"])
        r = self.draft(reader={**reader, "title": "시장 백반 점심에 다녀온 이야기", "first_lines": ["점심시간이 짧은 날 다녀왔어요."]})
        self.assertEqual(r.status_code, 200, r.text)
        body = self.calls[-1]["messages"][0]["content"]
        self.assertIn(ai_draft.CLICK_RULE, body)
        self.assertIn('"title": "시장 백반 점심에 다녀온 이야기"', body)
        self.assertIn('"first_lines": ["점심시간이 짧은 날 다녀왔어요."]', body)
        self.assertEqual(self.draft(reader={**reader, "first_lines": ["가", "나", "다"]}).status_code, 422)      # 두 줄까지

    def test_a_crash_tells_to_make_again_not_to_reload(self):
        """초안을 만들다 서버가 멈추면 새로 고치라고 하지 않아요. 새로 고치면 적던 것을 잃을 수 있어요 (2026-12-30)."""
        with mock.patch.object(ai_draft, "left", side_effect=RuntimeError("지어낸 오류")):
            r = self.draft()
        self.assertEqual((r.status_code, r.json()["error"]), (500, '문제가 생겼어요. "다시 만들기"를 눌러 주세요.'))

    def test_the_removed_memo_rewrite_is_refused_before_the_ai(self):
        """메모로 다듬기는 없앴어요 (2026-12-18 카티 결정). 전에 열어 둔 화면이 fix 없이 지난 초안을 보내면 AI를 부르지 않고 새로 고치라고 알려요."""
        first = self.draft().json()
        self.calls.clear()
        for memo in ("창가 자리가 조용했음", "  "):
            r = self.draft(memo=memo, previous={"title": first["title"], "blocks": first["blocks"]})
            self.assertEqual((r.status_code, r.json()["error"]), (422, "문제가 생겼어요. 새로 고친 뒤 다시 해 주세요."), r.text)
        self.assertEqual(self.calls, [])

    def test_fixing_is_a_separate_request_and_happens_once(self):
        first = self.draft().json()
        r = self.draft(fix=first["fix"], previous={"title": first["title"], "blocks": first["blocks"]})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual((r.json()["fix"], len(self.calls)), ([], 2))                 # 고치기 결과에는 더 고칠 것을 싣지 않아요
        body = self.calls[1]["messages"][0]["content"]
        self.assertIn("<fix>", body)
        self.assertIn("<previous>", body)
        self.assertNotIn("제공받아 작성한 글입니다", body)                             # 코드가 넣은 문단은 AI에게 다시 보내지 않아요

    def test_guides_that_ban_generative_ai_are_refused_before_calling_the_ai(self):
        """2026-12-04 밤 카티 결정: 금지 캠페인도 막지 않아요. 다만 블로거가 경고를 보고 "알겠습니다"를 누른 요청(ban_ack)만 만들어요."""
        banned = json.loads(json.dumps(DOC))
        banned["ai_ban"] = {"banned": True, "quotes": [{"text": "생성형 AI 이용 불가", "start": 0, "end": 11}]}
        for not_yet in (REQUEST, {**REQUEST, "ban_ack": False}):
            with captured() as logs:
                r = self.post("/api/draft", {"conditions": banned, "request": not_yet})
            self.assertEqual((r.status_code, r.json()), (422, {"error": "이 캠페인은 AI 사용을 막고 있어요. 가이드를 확인하고 다시 눌러 주세요.", "ai_ban": banned["ai_ban"]}))
            self.assertEqual(self.calls, [])
            self.assertIn({"code": "AI_BANNED", "event": "refused"}, [{k: e[k] for k in ("code", "event") if k in e} for e in logs.events])
        self.assertIn("'이 캠페인은 AI 사용을 막고 있어요.'", (ROOT / "apps/web-legacy" / "draft.js").read_text(encoding="utf-8"))      # 화면의 경고와 같은 문장
        with captured() as logs:
            r = self.post("/api/draft", {"conditions": banned, "request": {**REQUEST, "ban_ack": True}})
        self.assertEqual((r.status_code, len(self.calls)), (200, 1), r.text)          # 확인했으면 보통 캠페인과 똑같이 만들어요
        self.assertIs(r.json()["ai_banned"], True)                                    # 금지 판단을 화면에 넘겨요: 초안 위 줄이 경고로 바뀌어요 (2026-12-11)
        self.assertNotIn("ban_ack", json.dumps(self.calls, ensure_ascii=False))       # 확인 칸은 AI로 가지 않고
        self.assertNotIn("ban_ack", json.dumps(logs.events, ensure_ascii=False))      # 기록에도 남지 않아요
        self.assertNotIn("refused", [e.get("event") for e in logs.events])
        self.calls.clear()
        self.assertEqual(self.post("/api/draft", {"conditions": banned, "request": {**REQUEST, "ban_ack": "yes"}}).status_code, 422)      # 형식에 안 맞는 값
        self.assertEqual(self.calls, [])
        # 코드가 만든 항목의 이름(틀의 칸 이름)은 금지로 보지 않아요: ai_ban 칸이 금지가 아니고 가이드 글도 금지가 아니면 막지 않아요
        named = json.loads(json.dumps(DOC))
        named["ai_ban"] = {"banned": False, "quotes": []}
        named["conditions"].append({"id": "x1", "type": "outside_draft", "label": "추가 안내사항 (생성형 AI 금지)", "countable": False, "source": "rule",
                                    "params": {"what": "추가 안내사항"}, "guide_quote": {"text": "추가 안내사항", "start": 0, "end": 7}})
        for request in (REQUEST, {**REQUEST, "guide_text": "추가 안내사항\n- 사진 10장 이상"}):
            r = self.post("/api/draft", {"conditions": named, "request": request})
            self.assertEqual((r.status_code, r.json()["ai_banned"]), (200, False), r.text)      # 금지가 아니면 false (화면은 지금 그대로)

    def test_the_server_judges_the_ban_again_from_the_guide(self):
        """2026-12-04 카티 결정: ai_ban 칸이 없으면 통과시키지 않고 같이 받은 가이드 글로 다시 판단해요. 칸과 다시 판단한 것 가운데 하나라도 금지면 금지예요.
        옛 저장 캠페인(칸이 없어요)도 가이드 글을 같이 보내면 같은 판단을 받아요. 가이드 글은 AI로 보내지 않고 기록하지 않아요."""
        old = {k: v for k, v in json.loads(json.dumps(DOC)).items() if k != "ai_ban"}
        line = "- 생성형 AI를 써서 만든 원고는 인정되지 않습니다"
        guide = f"리뷰 안내 하늘계단표식\n{line}\n- 사진 10장 이상"
        want = {"banned": True, "quotes": [{"text": line, "start": guide.index(line), "end": guide.index(line) + len(line)}]}
        for doc in (old, {**old, "ai_ban": {"banned": False, "quotes": []}}):          # 칸이 없어도, 칸이 금지가 아니라고 해도
            with captured() as logs:
                r = self.post("/api/draft", {"conditions": doc, "request": {**REQUEST, "guide_text": guide}})
            self.assertEqual((r.status_code, r.json()), (422, {"error": server.AI_BANNED, "ai_ban": want}))      # 금지로 본 까닭을 같이 돌려줘요
            self.assertNotIn("하늘계단표식", json.dumps(logs.events, ensure_ascii=False))
        self.assertEqual(self.calls, [])
        # 칸도 가이드 글도 없으면 금지인지 알 수 없어요: 통과시키지 않아요
        with captured() as logs:
            r = self.post("/api/draft", {"conditions": old, "request": REQUEST})
        self.assertEqual((r.status_code, r.json(), self.calls), (422, {"error": server.AI_BAN_UNKNOWN}, []))
        self.assertIn({"code": "AI_BAN_UNKNOWN", "event": "refused"}, [{k: e[k] for k in ("code", "event") if k in e} for e in logs.events])
        # 알 수 없을 때는 "알겠습니다"를 눌렀어도 만들지 않아요. 서버가 가이드 글에서 금지를 찾았으면 눌렀을 때만 만들어요 (2026-12-04 밤)
        r = self.post("/api/draft", {"conditions": old, "request": {**REQUEST, "ban_ack": True}})
        self.assertEqual((r.status_code, r.json(), self.calls), (422, {"error": server.AI_BAN_UNKNOWN}, []))
        r = self.post("/api/draft", {"conditions": old, "request": {**REQUEST, "guide_text": guide, "ban_ack": True}})
        self.assertEqual((r.status_code, len(self.calls)), (200, 1), r.text)
        self.assertNotIn("하늘계단표식", json.dumps(self.calls, ensure_ascii=False))
        self.calls.clear()
        # AI가 뽑은 항목의 이름이 금지를 말하면, 가이드 문장 규칙이 놓쳐도 금지예요 (안전망)
        named = json.loads(json.dumps(old))
        named["conditions"].append({"id": "x1", "type": "judgment", "label": "생성형 AI 사용 금지", "countable": False,
                                    "params": {"question": "직접 썼는가"}, "guide_quote": {"text": "리뷰 안내", "start": 0, "end": 5}})
        r = self.post("/api/draft", {"conditions": named, "request": {**REQUEST, "guide_text": "리뷰 안내\n- 사진 10장 이상"}})
        self.assertEqual((r.status_code, r.json()["ai_ban"]["banned"]), (422, True))
        # 금지가 아닌 가이드면 칸이 없어도 만들어요. 가이드 글은 AI로 가지 않아요
        r = self.post("/api/draft", {"conditions": old, "request": {**REQUEST, "guide_text": "리뷰 안내 하늘계단표식\n- 사진 10장 이상"}})
        self.assertEqual((r.status_code, len(self.calls)), (200, 1))
        self.assertNotIn("하늘계단표식", json.dumps(self.calls, ensure_ascii=False))
        r = self.post("/api/draft", {"conditions": old, "request": {**REQUEST, "guide_text": "가" * (server.MAX_GUIDE + 1)}})
        self.assertEqual(r.status_code, 413)
        # 판단만 따로: 칸이 금지면 가이드 글이 뭐라든 금지, 둘 다 없으면 알 수 없음
        self.assertEqual(server.judged_ban({**old, "ai_ban": want}, "리뷰 안내"), want)
        self.assertEqual(server.judged_ban(old, "리뷰 안내"), {"banned": False, "quotes": []})
        self.assertIsNone(server.judged_ban(old, None))

    def test_limits_are_settings_and_checked_before_the_ai(self):
        # 고치기 요청에 실어 보내는 지난 초안은 AI로 가는 글이라 한도가 있어요
        huge = {"title": "제목", "blocks": [{"kind": "text", "parts": [{"text": "가" * 600, "from": ["example"]}] * 30}]}       # 18,000자
        self.assertEqual(self.draft(fix=[{"label": "항목", "note": "설명"}], previous=huge).status_code, 413)
        self.assertEqual(self.calls, [])
        with mock.patch.object(server, "DRAFT_PER_IP", 2), mock.patch.object(server, "limiters", server.new_limiters()):
            codes = [self.draft().status_code for _ in range(3)]
        self.assertEqual((codes, len(self.calls)), ([200, 200, 429], 2))
        with mock.patch.object(server, "DRAFT_PER_DAY", 1), mock.patch.object(server, "limiters", server.new_limiters()):
            self.assertEqual([self.draft().status_code for _ in range(2)], [200, 429])   # 하루 전체 상한
        for bad in ({"memo": [{"kind": "what", "text": "가"}]}, {"version": "0.5"},          # 메모는 받지 않아요 (0.6), 옛 판도 받지 않아요
                    {"style_card": {"version": "0.5", "phrases": ["가" * 13], "endings": [], "sentence_length": {"median": 1}, "marks": {},
                                    "opening": "", "closing": ""}}, {"url": "https://example.invalid"}):
            self.assertEqual(self.draft(**bad).status_code, 422, bad)                  # 모양이 다르면 AI를 부르기 전에 거절
        env = (ROOT / ".env.example").read_text(encoding="utf-8")
        for name in ("PROMPATCH_DRAFT_MODEL", "PROMPATCH_DRAFT_PER_IP", "PROMPATCH_DRAFT_PER_DAY"):
            self.assertIn(name + "=\n", env + "\n")
        self.assertNotIn("PROMPATCH_DRAFT_MAX_MEMO", env)

    def test_ai_failure_gives_a_plain_message_and_logs_no_text(self):
        def broken(request):
            raise ai_client.AIError(ai_client.AI_TIMEOUT, "시간 초과") from ValueError(SECRET_MEMO)
        with mock.patch.object(ai_draft, "call_llm", broken), captured() as logs:
            r = self.draft(style_card={**REQUEST["style_card"], "opening": SECRET_MEMO})
        self.assertEqual((r.status_code, r.json()), (502, {"error": "초안을 만들지 못했어요. 잠시 뒤에 다시 해 주세요."}))
        self.assertNotIn(SECRET_MEMO, "\n".join(logs.output))
        with mock.patch.object(server.recorded, "active", lambda ready: True):
            self.assertEqual(self.draft().status_code, 503)                            # 저장된 응답 모드에는 AI가 없어요

    def test_the_suggested_length_is_used_only_without_a_guide_length(self):
        """가이드에 글자 수가 없으면 가이드를 읽을 때 AI가 정한 길이(suggested_chars, 2026-12-13)로 써요. 고칠 것에는 넣지 않아요.
        전에 읽어 둔 조건 목록에는 없어서 1,000자로 봐요. 옛 화면이 보낸 고른 길이와 "더 길게 쓰기"는 막지 않고 버려요."""
        bare = {**DOC, "conditions": [c for c in DOC["conditions"] if c["type"] != "length"]}
        said = lambda: self.calls[-1]["messages"][0]["content"]
        full = {**REQUEST, "memo": "창가 자리에 앉아 책을 읽었어요. " * 20}      # 답이 적으면 더 짧게 써요 (2026-12-22)
        r = self.post("/api/draft", {"conditions": {**bare, "suggested_chars": 1800}, "request": full})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertIn("1,456자쯤을 목표로", said())                       # 공백을 넣고 세면 1,820자쯤: 정한 길이 바로 위예요 (2026-12-22)
        self.assertEqual(r.json()["progress"]["chars_short"], 0)            # 가이드가 정한 글자 수가 아니라서 모자란다고 알리지 않아요
        r = self.post("/api/draft", {"conditions": bare, "request": {**full, "version": "0.7", "size": 2000, "grow": False}})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertIn("816자쯤을 목표로", said())
        self.post("/api/draft", {"conditions": {**DOC, "suggested_chars": 1800}, "request": full})      # 가이드 글자 수(450자)가 먼저예요
        self.assertNotIn("1,456자", said())
        self.assertIn("470자쯤을 목표로", said())
        r = self.post("/api/draft", {"conditions": DOC, "request": {**REQUEST, "memo": "친구와 갔어요"}})
        self.assertIn("[답이 적음]", said())
        self.assertEqual(r.json()["progress"]["goal"], 470)            # 화면에 보내는 목표도 같은 값이에요 (450 + 20)

    def test_refusal_falls_back_to_the_small_model_and_says_which(self):
        def refuse_sonnet(request):
            if request["output_config"]["format"]["schema"] is ai_draft.GROW_SCHEMA:
                return {"paragraphs": []}, None                      # 이어 쓰기는 초안을 만든 모델로 불러요
            self.calls.append(request)
            if request["model"] == "claude-sonnet-5-5":
                raise ai_client.AIError(ai_client.AI_REFUSAL, "거절")
            return answer(), None
        with mock.patch.object(ai_draft, "call_llm", refuse_sonnet):
            r = self.draft()
        self.assertEqual((r.status_code, r.json()["model"]), (200, "claude-haiku-5-5"))
        self.assertEqual([c["model"] for c in self.calls], ["claude-sonnet-5-5", "claude-haiku-5-5"])


@needs_server
class UiEvents(ServerCase):
    def test_counts_named_events_only(self):
        """화면 일은 정해진 이름으로 개수만 세요. 글이나 다른 칸이 있으면 받지 않아요."""
        with captured() as logs:
            ok = [self.post("/api/event", {"name": n}).status_code for n in ("skeleton_make", "draft_make", "draft_copy")]
            # 유료 안내 이름(로그인·플랜을 되살리지 않아서 없어요), 다른 칸이 딸린 것, 이름이 없는 것은 받지 않아요
            bad = [self.post("/api/event", b).status_code for b in ({"name": SECRET_MEMO}, {"name": "draft_copy", "email": "a@example.invalid"},
                                                                 {}, {"name": 3}, {"name": "pass_notify_click"})]
        self.assertEqual((ok, bad), ([200, 200, 200], [422, 422, 422, 422, 422]))
        self.assertEqual([e["what"] for e in logs.events if e["event"] == "ui"], ["skeleton_make", "draft_make", "draft_copy"])
        self.assertNotIn(SECRET_MEMO, "\n".join(logs.output))
        self.assertNotIn("example.invalid", "\n".join(logs.output))

    def test_shared_scripts_are_served_for_the_web_screen(self):
        """2026-11-29: 웹에도 보관함·말투 카드·초안이 있어서 확장과 같은 화면 파일을 내보내요. 확장만의 파일은 내보내지 않아요."""
        for path in ("/calendar.js", "/style.js", "/draft.js", "/store.js", "/vault.js", "/voice.js", "/web.js"):
            r = self.client.get(path)
            self.assertEqual((r.status_code, r.headers["content-type"].split(";")[0]), (200, "text/javascript"), path)
        r = self.client.get("/web.css")                                           # 웹 화면의 새 모양 (2026-12-01)
        self.assertEqual((r.status_code, r.headers["content-type"].split(";")[0]), (200, "text/css"))
        for path in ("/panel.js", "/background.js", "/selftest.js", "/plan.js", "/account.js", "/billing.js"):     # 로그인·결제·플랜 화면은 없어요
            self.assertEqual(self.client.get(path).status_code, 404, path)


if __name__ == "__main__":
    unittest.main()


class ReaderSwitch(ServerCase):
    """독자 엔진 스위치: 켜져 있을 때만 점검과 가이드 읽기 답에 표시가 실려요."""

    def test_check_says_reader_only_when_the_switch_is_on(self):
        """독자 엔진 스위치 (#162): 보관함에서 다시 연 캠페인은 가이드를 다시 읽지 않아서 점검 답에도 표시를 실어요. 꺼져 있으면 답이 지금과 같아요."""
        doc = json.loads((ROOT / "packages/contracts" / "conditions.example.json").read_text(encoding="utf-8"))
        req = json.loads((ROOT / "packages/contracts" / "check-request.example.json").read_text(encoding="utf-8"))
        with mock.patch.dict("os.environ", {server.READER_ENV: "0"}):
            off = self.post("/api/check", {"conditions": doc, "request": req})
        with mock.patch.dict("os.environ", {server.READER_ENV: ""}):
            on = self.post("/api/check", {"conditions": doc, "request": req})
        self.assertEqual((off.status_code, on.status_code), (200, 200))
        self.assertNotIn("reader", off.json())
        got = on.json()
        self.assertIs(got.pop("reader"), True)
        self.assertEqual(got, off.json())

    def test_extract_says_reader_only_when_the_switch_is_on(self):
        """독자 엔진 스위치 (#155): 꺼져 있으면 가이드 읽기 답이 지금과 같고(reader 칸 없음), 켜면 reader: true가 붙어요."""
        guide = "지어낸 백반집 체험단 안내\n사진은 10장 이상 올려 주세요.\n"
        with mock.patch.dict("os.environ", {server.READER_ENV: "0"}):
            off = self.post("/api/extract", {"guide": guide, "ai": False})
        with mock.patch.dict("os.environ", {server.READER_ENV: ""}):
            on = self.post("/api/extract", {"guide": guide, "ai": False})
        self.assertEqual((off.status_code, on.status_code), (200, 200))
        self.assertNotIn("reader", off.json())
        got = on.json()
        self.assertIs(got.pop("reader"), True)
        self.assertEqual(got, off.json())
