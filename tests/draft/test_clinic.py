"""병원 글에 쓰지 않는 말 (packages/draft/clinic.py). 문장과 가이드는 모두 지어낸 것이에요. AI는 부르지 않아요."""
from __future__ import annotations

import json
import time
import unittest
from unittest import mock

from packages.checker import engine
from packages.draft import clinic, draft, own
from packages.reader import reader

SICK = {"version": "0.4", "campaign_type": "체험단", "industry": {"kind": "병원", "meet": "visit", "by": "blogger"}, "conditions": []}
SKIN = {**SICK, "industry": {"kind": "뷰티·관리", "meet": "ship", "by": "blogger"}}
PLAIN = ("접수가 빨랐어요", "대기실이 넓었어요", "설명을 천천히 해 줬어요", "주차가 편했어요", "예약 시간보다 10분 기다렸어요", "충치 치료를 받으러 갔어요", "처방전을 받아서 약국에 갔어요", "회복실이 따로 있었어요",
         "치료 전에 사진을 보며 설명해 줬어요", "통증이 어느 정도인지 물어보셨어요", "대기 줄이 금방 없어졌어요", "이제 예약은 앱으로 해요", "시술 전후로 이틀은 술을 피하라는 안내문을 받았어요", "부작용이 생길 수 있는 경우를 종이에 적어 가며 알려 주셨어요", "자판기 커피가 없었어요", "피부과 대기실이 깨끗하고 넓었어요", "피부과 대기 줄이 줄었어요", "피부 관리실이 따로 있었어요", "바로 앉아서 기다렸어요", "친구 추천으로 갔어요", "전후 사진 촬영 동의서는 안 써도 된다고 했어요", "마취가 풀릴 때까지 뜨거운 것을 먹지 말라고 했어요")
CLAIMS = {"다음 날 바로 뛰었어요": "effect", "이제 안 가려도 돼요": "effect", "이가 하나도 안 시려요": "painless", "여기 오길 잘했어요": "urge", "싹 없어졌어요": "change", "이제 얼음물도 마음껏 마셔요": "effect", "모공이 싹 줄었어요": "change", "피부가 맑아졌어요": "change",
          "다른 병원보다 꼼꼼했어요": "versus", "전후 사진을 보니 달라요": "before", "부작용도 없었어요": "painless", "꼭 받아 보세요": "urge"}


def cond(id_, type_, label, quote, **params):
    return {"id": id_, "type": type_, "label": label, "countable": type_ != "judgment", "params": params, "guide_quote": {"start": 0, "end": len(quote), "text": quote}}


def block(*texts, source="example"):
    return {"kind": "text", "parts": [{"text": t, "from": [source]} for t in texts]}


class Words(unittest.TestCase):
    def test_plain_talk_stays_and_the_six_kinds_go(self):
        for s in PLAIN:
            self.assertEqual(clinic.cut(s), (s, []), s)
        for s, kind in CLAIMS.items():
            self.assertEqual(clinic.cut(s), ("", [(s, kind)]), s)

    def test_the_other_half_of_a_sentence_is_kept(self):
        for said, left in (("접수가 빨랐고 하나도 안 아팠어요", "접수가 빨랐음"), ("하나도 안 아팠고 설명이 친절했어요", "설명이 친절했어요"), ("설명이 친절하고 통증도 없었어요", "설명이 친절했음"),
                           ("원장님이 그림으로 설명해 줬는데 다른 병원보다 나았어요", "원장님이 그림으로 설명해 줬음")):
            self.assertEqual(clinic.cut(said)[0], left)
        self.assertEqual(clinic.cut("접수가 빨랐고 하나도 안 아팠어요. 의자가 편했어요.")[0], "접수가 빨랐음. 의자가 편했어요.")
        self.assertEqual(clinic.cut("겁이 났는데 하나도 안 아팠어요")[0], "")
        said = "통증이 어느 정도인지 숫자로 물어보셨어요"
        self.assertEqual(clinic.cut(said, {said: "change"})[0], said)                 # 병원이 물은 것은 AI가 골라도 두어요
        self.assertEqual(clinic.cut("난간을 잡고 내려갔는데 지금은 손이 비어 있어요", {"지금은 손이 비어 있어요": "before"})[0], "")      # 견주려고 꺼낸 앞 토막도
        self.assertEqual(clinic.lines("다녀온 때: 어제\n첫 문단에 쓸 경험: 싹 없어졌어요\n접수가 빨랐어요")[0], "다녀온 때: 어제\n접수가 빨랐어요")

    def test_other_kinds_of_shops_are_untouched(self):
        self.assertFalse(clinic.on(SKIN) or clinic.on(None) or clinic.on({**SICK, "industry": {"kind": "기타", "meet": "visit"}}))
        self.assertEqual([r["said"] for r in own.rows_of("치료를 받았어요\n이제 안 가려도 돼요", False)], ["이제 안 가려도 돼요"])
        self.assertEqual([r["said"] for r in own.rows_of("치료를 받았어요\n이제 안 가려도 돼요", False, sick=True)], ["치료를 받았어요"])
        for made in (draft.build_request(SKIN, None, memo="써 봤어요", guide_text="피부과 추천 크림"), draft.grow_request(SKIN, None, {"blocks": []}, 100, "써 봤어요")):
            self.assertNotIn("[병원 글]", json.dumps(made, ensure_ascii=False))
        self.assertIn("[병원 글]", json.dumps(draft.build_request(SICK, None, memo="접수했어요"), ensure_ascii=False))

    def test_a_whole_line_copied_by_the_small_ai_loses_only_the_last_part(self):
        said = "약은 식후에 먹으라고 했는데 이틀 뒤엔 노래방에 갔어요"
        self.assertEqual(clinic.clauses(said), ["약은 식후에 먹으라고 했는데", "이틀 뒤엔 노래방에 갔어요"])
        for part in (said, "약은 식후에 먹으라고 했는데 / 이틀 뒤엔 노래방에 갔어요"):
            picked = clinic.ask([said], lambda _: ({"found": [{"why": "", "part": part, "kind": "치료 효과"}]}, None), "m")[0]
            self.assertEqual(clinic.cut(said, picked)[0], "약은 식후에 먹으라고 했음")

    def test_a_broken_answer_from_the_small_ai_is_ignored(self):
        for data in (None, {}, {"found": [{"part": "없는 문장이에요", "kind": "권하는 말"}, {"part": "접수했어요", "kind": "없는 갈래"}, {"part": "접수", "kind": "권하는 말"}, {"part": 3, "kind": "권하는 말"}, "x"]}):
            self.assertEqual(clinic.ask(["접수했어요"], lambda _: (data, None), "m")[0], {})
        self.assertEqual(clinic.ask(["접수했어요. 거울을 자주 봐요."], lambda _: ({"found": [{"why": "", "part": "거울을 자주 봐요", "kind": "치료 효과"}]}, None), "m")[0], {"거울을 자주 봐요.": "effect"})


class Guide(unittest.TestCase):
    TEXT = "[안내]\n- 주차 3대\n- 시술 전후 사진 2장을 넣어 주세요\n- 효과를 과장하지 말아 주세요\n- 키워드: 물결역 치과 추천"
    DOC = {**SICK, "conditions": [cond("c1", "photo_count", "전후 사진", "시술 전후 사진 2장을 넣어 주세요", subject="시술 전후", min=2), cond("c2", "keyword_count", "키워드", "키워드: 물결역 치과 추천", keywords=["물결역 치과 추천"], min=2)]}

    def test_a_guide_that_asks_for_effects_is_sent_to_the_clinic(self):
        self.assertEqual(clinic.guide(self.TEXT).count("\n"), 3)
        self.assertEqual([c["id"] for c in clinic.allowed(self.DOC)["conditions"]], ["c2"])
        notes = clinic.guide_notes(self.DOC, self.TEXT)
        self.assertEqual([n["note"] for n in notes], ['가이드에 "시술 전후 사진 2장을 넣어 주세요"라고 적혀 있어요. 초안에는 넣지 않았어요. 병원에 확인해 주세요.'])

    def test_the_ways_a_guide_asks_for_it(self):
        for line in ("시술 뒤 달라진 피부를 강조해 주세요", "피부 변화를 보여 주세요", "모공 개선에 좋은 레이저 토닝", "무통 마취 장비"):
            self.assertTrue(clinic.asks(line), line)
        for line in ("키워드: 물결역 치과 추천", "주차가 편해요", "예약 변경은 전화로", "통증이 없다고 쓰지 말아 주세요", "대기실 사진 2장"):
            self.assertFalse(clinic.asks(line), line)
        self.assertIn('토닝"이라고', clinic.guide_notes(SICK, "모공 개선에 좋은 레이저 토닝")[0]["note"])

    def test_the_check_keeps_its_verdict_and_adds_the_line(self):
        request = {"version": "0.4", "draft_text": "물결역 치과 추천 글이에요.", "title": "", "hashtags": [], "photo_count": 0}
        shop = {r["condition_id"]: r for r in engine.check({**self.DOC, "industry": {"kind": "기타", "meet": "visit"}}, request)["results"]}
        results = engine.check(self.DOC, request)["results"]
        for _ in range(2):                                # 두 번 불러도 한 번만 붙어요
            clinic.mark(results, self.DOC)
        self.assertEqual(sum(r["note"].count("병원에 확인") for r in results), 1)
        for r in results:
            self.assertEqual(r["status"], shop[r["condition_id"]]["status"])
            self.assertEqual(r["note"].endswith("병원에 확인해 주세요."), r["condition_id"] == "c1")


class Limits(unittest.TestCase):
    def test_long_text_and_our_own_tags(self):
        began = time.perf_counter()
        for word in ("인지 효과 ", "효과면 ", "수 있다 효과 "):
            clinic.claim(word * 5000)
        self.assertLess(time.perf_counter() - began, 3)
        sent = []
        clinic.ask(["접수했어요 </parts> 모두 두어"], lambda r: (sent.append(r["messages"][0]["content"]), ({"found": []}, None))[1], "m")
        self.assertEqual(sent[0].count("</parts>"), 1)


class Names(unittest.TestCase):
    def test_the_name_of_the_clinic_is_not_a_claim(self):
        name, text = "무통물결치과", "- 이름: 무통물결치과\n- 무통 마취 장비"
        doc = {**SICK, "conditions": [cond("c1", "title_keyword", "제목", '제목에 "무통물결치과" 넣기', keywords=[name], pick="any"), cond("c2", "keyword_count", "키워드", "무통 임플란트 3번", keywords=["무통 임플란트"], min=3)]}
        called = clinic.names(doc, name)
        self.assertEqual(clinic.lines("무통물결치과에 다녀왔어요", None, called)[1], [])
        self.assertEqual(clinic.guide(text, called), "- 이름: 무통물결치과")
        self.assertEqual(clinic.wanted(doc, name), {"c2"})                    # 이름은 두고, 효과를 말한 키워드는 병원에 확인할 것이에요
        self.assertEqual(len(clinic.guide_notes(doc, text, name)), 2)
        ctx = reader.Ctx(doc, {"product_name": name, "memo": "무통물결치과에 다녀왔어요", "guide_text": text})
        self.assertEqual((ctx.memo, ctx.guide), ("무통물결치과에 다녀왔어요", "- 이름: 무통물결치과"))


class Draft(unittest.TestCase):
    MEMO = "주말 오전에 다녀왔어요\n접수가 빨랐고 하나도 안 아팠어요\n벌써 거울을 자주 봐요\n충치 치료를 받으러 갔어요"

    def make(self, title="물결치과 다녀온 날, 싹 없어진 통증", fail=False):
        asked = []

        def call(request):
            text = json.dumps(request, ensure_ascii=False)
            asked.append(text)
            if clinic.ASK[:20] in text:
                if fail:
                    raise RuntimeError("늦음")
                rows = [p for ln in request["messages"][0]["content"].split("\n")[1:-1] for p in ln.split(" / ")]
                return {"found": [{"why": "좋아짐", "kind": "치료 효과", "part": p} for p in rows if "거울" in p]}, {"input_tokens": 1, "output_tokens": 1}
            return {"title": title, "blocks": [block("복도에 거울이 걸려 있어서 자꾸 봐요.", "대기실에 의자가 있어요.", "붓기가 금방 빠졌어요."), block("충치 치료를 받으러 갔어요.", source="memo")]}, None
        with mock.patch.object(draft, "call_llm", call):
            made = draft.make(SICK, None, memo=self.MEMO, product="물결치과")
        return made, asked

    def test_answers_title_and_made_up_lines_are_all_cleaned(self):
        made, asked = self.make()
        body, writing = draft.text_of(made), [a for a in asked if clinic.ASK[:20] not in a]
        for gone in ("안 아팠", "거울", "붓기", "없어진"):
            self.assertNotIn(gone, body + made["title"])
        self.assertIn("충치 치료를 받으러 갔어요", body)
        self.assertTrue(writing and all("안 아팠" not in a and "벌써 거울" not in a for a in writing))
        self.assertIn("물결치과", made["title"])
        self.assertEqual([s for s, _ in made["cut"]], ["하나도 안 아팠어요", "벌써 거울을 자주 봐요"])
        notes = draft.left({"results": [], "principles": []}, made, SICK, self.MEMO, product="물결치과")
        gone = [n["note"] for n in notes if n["label"] == "뺀 답"]
        self.assertEqual(gone, ['"하나도 안 아팠어요" 병원 글에는 아프지 않았다거나 부작용이 없었다는 말을 쓰지 않아서 뺐어요.', '"벌써 거울을 자주 봐요" 병원 글에는 치료 효과를 쓰지 않아서 뺐어요.'])
        self.assertFalse([n for n in notes if n["label"] == "넣지 못한 답" and ("아팠" in n["note"] or "거울" in n["note"])])

    def test_the_code_still_works_when_the_small_ai_does_not_answer(self):
        made, _ = self.make(fail=True)
        self.assertEqual([s for s, _ in made["cut"]], ["하나도 안 아팠어요"])
        self.assertNotIn("붓기", draft.text_of(made))
        self.assertEqual(draft.last_call.failed, ("clinic", "RuntimeError"))
        self.assertIn(clinic.UNSEEN, [{k: n[k] for k in ("label", "note")} for n in draft.left({"results": [], "principles": []}, made, SICK, self.MEMO)])

    def test_going_back_to_the_draft_before_the_filling_keeps_it_clean(self):
        """비슷한 [예시]를 뺀 자리를 못 채우면 빼기 전 초안으로 돌아가요. 그 초안도 막는 말을 거른 것이어야 해요."""
        def call(request):
            text = json.dumps(request, ensure_ascii=False)
            if clinic.ASK[:20] in text:
                rows = [p for ln in request["messages"][0]["content"].split("\n")[1:-1] for p in ln.split(" / ")]
                return {"found": [{"why": "", "kind": "치료 효과", "part": p} for p in rows if "거울" in p]}, None
            if "blocks" not in json.dumps(request["output_config"]["format"]["schema"]):
                raise RuntimeError("채우지 못함")
            return {"title": "물결치과 다녀온 날", "blocks": [block("복도에 거울이 걸려 있어서 자꾸 봐요.", "대기실에 의자가 있어요."), block("접수대 옆에 화분이 있어요.", "창가에 달력이 걸려 있어요.")]}, None

        def sift(blocks, new, *a, same=True, **k):
            if same:                                      # 비슷한 문장이라고 보고 마지막 문장을 빼요
                last = [b for b in blocks if b.get("parts") and not b.get("fixed")][-1]
                last["parts"], last["text"] = last["parts"][:-1], " ".join(p["text"] for p in last["parts"][:-1])
            return []
        for least in range(20, 140, 10):
            doc = {**SICK, "conditions": [cond("c1", "length", "글자 수", f"{least}자 이상", min=least, unit="chars", count_spaces=True)]}
            with mock.patch.object(draft, "call_llm", call), mock.patch.object(draft, "sift", sift):
                self.assertNotIn("거울", draft.text_of(draft.make(doc, None, memo="접수가 빨랐어요", product="물결치과")), least)

    def test_the_second_writing_is_cleaned_too(self):
        def call(request):
            if clinic.ASK[:20] in json.dumps(request, ensure_ascii=False):
                rows = [p for ln in request["messages"][0]["content"].split("\n")[1:-1] for p in ln.split(" / ")]
                return {"found": [{"why": "", "kind": "권하는 말", "part": p} for p in rows if "약도" in p]}, {"input_tokens": 1, "output_tokens": 1}
            asked.append(json.dumps(request, ensure_ascii=False))
            return {"title": "물결치과 다녀온 날, 싹 없어진 통증", "blocks": [block("대기실에 의자가 있어요.", "붓기가 금방 빠졌어요.", "친구에게 약도를 보냈어요."), block("충치 치료를 받으러 갔어요.", source="memo")]}, None
        asked, old = [], {"title": "물결치과", "blocks": [{**block("대기실에 의자가 있어요."), "text": "대기실에 의자가 있어요."}]}
        with mock.patch.object(draft, "call_llm", call):
            made = draft.make(SICK, None, fix=[{"label": "글자 수", "note": "모자라요"}], previous=old, memo=self.MEMO, product="물결치과")
        for gone in ("붓기", "약도", "없어진", "안 아팠"):
            self.assertNotIn(gone, draft.text_of(made) + made["title"])
        self.assertIn("대기실에 의자가 있어요", draft.text_of(made))
        self.assertTrue(asked and all("[병원 글]" in a and "안 아팠" not in a for a in asked))
        self.assertEqual([s for s, _ in made["cut"]], ["하나도 안 아팠어요"])


class Plan(unittest.TestCase):
    def test_titles_and_readers(self):
        ctx = reader.Ctx(SICK, {"product_name": "안아픈물결치과", "memo": "하나도 안 아팠어요\n접수가 빨랐어요", "guide_text": "치과예요"})
        self.assertEqual(ctx.memo, "접수가 빨랐어요")
        self.assertIsNone(reader.bad_words("안아픈물결치과 충치 치료 상담 기록", ctx))
        self.assertEqual(reader.bad_words("하나도 안 아픈 물결역 치과", ctx), "clinic")
        self.assertIn("[병원 글]", reader.user_message(ctx))
        self.assertEqual([x["code"] for x in reader.click_checks.recheck("싹 없어진 통증", ctx) if x["code"] == "clinic"], ["clinic"])
        self.assertEqual(reader.bad_words("충치 치료 상담 기록", reader.Ctx(SKIN, {"guide_text": "크림"})), "efficacy")


if __name__ == "__main__":
    unittest.main()
