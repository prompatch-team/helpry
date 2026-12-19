"""한 칸의 미션을 묶은 조건을 하나씩 세기 (2026-12-17): 초안의 "직접 확인할 것", AI 없는 점검, 글 AI의 판단. 가이드와 글은 모두 지어낸 것이에요."""
import json
import unittest

from packages.checker import engine, phrases
from packages.draft import draft
from packages.extractor import extract as ex, judge

LINES = ["하루 10분 분량으로 나뉜 교재 구성 소개", "QR코드로 듣는 원어민 음성 소개", "틀린 문제만 모아 보는 오답 노트 소개",
         "단어 카드 120장이 함께 온다는 점 소개", "혼자 공부하는 직장인에게 맞는 난이도 소개", "출판사 카페에서 받는 무료 학습표 소개"]
SAID = ["교재는 하루 10분 분량으로 나뉘어 있어요.", "QR코드를 찍으면 원어민 음성이 나와요.", "틀린 문제만 모아 보는 오답 노트가 있어요.",
        "단어 카드 120장이 함께 와요.", "혼자 공부하는 직장인에게 맞는 난이도예요.", "출판사 카페에서 무료 학습표를 받아요."]
TWINS = ["교재에 든 목차의 알찬 구성 소개", "교재에 든 부록의 알찬 구성 소개", "교재에 든 표지의 알찬 구성 소개"]
HELLO = "안녕하세요. 오늘은 책 이야기예요."


def built(lines):
    doc, _ = ex.build("[강조사항]\n" + "\n".join("- " + x for x in lines) + "\n", {"campaign_type": "제품", "product_category": None, "conditions": []})
    return doc


DOC = built(LINES)
ITEM = DOC["conditions"][0]


def made(*texts):
    return {"title": "교재 후기", "examples": 0, "blocks": [{"kind": "text", "text": t, "parts": [{"text": t, "from": ["guide"], "example": False}]} for t in (HELLO, *texts)]}


def checked(text, doc=DOC):
    return engine.check(doc, {"version": "0.4", "title": "교재 후기", "draft_text": text})


def listed(*texts, doc=DOC):
    d = made(*texts)
    return [x for x in draft.left(checked("\n".join(b["text"] for b in d["blocks"]), doc), d, doc) if x["label"].startswith("하루 10분")]


def fake(written, quotes=None, status="kept"):
    """AI가 written의 줄만 썼다고 답해요. 조건 하나의 판단(status)은 일부러 늘 kept예요: 코드가 이 값을 쓰지 않는지 보려고요."""
    def llm(request):
        llm.request = request
        rows = [{"n": n, "status": "kept" if n - 1 in written else "missing", "quote": (quotes or SAID)[n - 1] if n - 1 in written else ""} for n in range(1, 7)]
        return {"results": [{"id": ITEM["id"], "status": status, "quote": "", "reason": "소개했어요", "missions": rows}]}, None
    return llm


class MissionCount(unittest.TestCase):
    def test_grouping_stays_one_item(self):
        self.assertEqual(len(DOC["conditions"]), 1)
        self.assertEqual(phrases.missions(ITEM), LINES)
        self.assertEqual(phrases.missions({"type": "judgment", "params": {"question": "매장을 소개했는가"}}), [])

    def test_a_slash_inside_a_line_does_not_split_it(self):
        lines = ["거실 / 안방 어디에나 어울리는 크기 소개", *LINES[:2]]
        self.assertEqual(len(phrases.missions(built(lines)["conditions"][0])), 3)

    def test_a_title_line_inside_the_list_is_not_a_mission(self):
        for title in ("글에서 강조 포인트", "후기 작성 내용", "- 필수 미션"):
            guide = "*글 안내*\n" + "\n".join([title, *(x.replace("소개", "강조") for x in LINES)]) + "\n"
            asked = [{"type": "judgment", "label": "강조 포인트 반영", "quote": title, "question": "강조 포인트를 적었는가"}]
            for ai in ([], asked):                                                     # AI가 제목 줄을 따로 내도 조건이 늘지 않아요
                with self.subTest(title, ai=len(ai)):
                    doc, _ = ex.build(guide, {"campaign_type": "제품", "product_category": None, "conditions": ai})
                    self.assertEqual([phrases.missions(c) for c in doc["conditions"]], [[x.replace("소개", "강조") for x in LINES]])
        for line in ("코스마다 다른 포함 사항", "가게에서 강조하는 육수", "선생님이 알려 주는 매듭 작성법 안내"):      # 무엇을 쓸지 있는 줄은 그대로 미션이에요
            self.assertFalse(ex.list_title(line), line)

    def test_the_draft_request_asks_for_every_mission(self):
        sent, = draft.brief(DOC, quotes=True)
        self.assertEqual((sent["guide_lines"], sent["how"]), (LINES, draft.MISSIONS_HOW))
        self.assertIn("묶음의 미션 줄을 모두 담아", draft.build_request(DOC, None)["messages"][0]["content"])
        self.assertNotIn("question", sent["params"])
        self.assertNotIn("guide_lines", json.dumps(draft.brief(DOC), ensure_ascii=False))      # 코드가 아는 사실을 볼 때는 전과 같아요
        plain = {**DOC, "conditions": [{**ITEM, "source": "ai", "params": {"question": "교재를 소개했는가"}}]}
        self.assertNotIn("guide_lines", json.dumps(draft.brief(plain, quotes=True), ensure_ascii=False))

    def test_draft_keeps_only_the_missions_not_written(self):
        for n in (0, 1, 2, 5):
            with self.subTest(n):
                row, = listed(*SAID[:n])
                self.assertEqual(row["label"], f"하루 10분 분량으로 나뉜 교재 구성 (6개 중 {6 - n}개 남음)")
                self.assertEqual([x in row["note"] for x in LINES], [i >= n for i in range(6)])
                self.assertEqual((row["status"], row["group"]), ("hold", "look"))
        self.assertEqual(listed(*SAID), [])

    def test_draft_does_not_count_examples_numbers_or_a_sibling_line(self):
        left = lambda *t: draft.missions_left(ITEM, made(*t))
        self.assertIn(LINES[0], left("[예시] " + SAID[0]))                             # 블로거가 바꿔 쓸 문장이에요
        self.assertIn(LINES[3], left("단어 카드 80장이 함께 와요."))                      # 숫자가 달라요
        self.assertIn(LINES[3], left("단어 카드 120장은 함께 오지 않아요."))                # 뜻이 반대예요
        twins = built(TWINS)["conditions"][0]
        self.assertEqual(draft.missions_left(twins, made("교재에 든 부록의 알찬 구성이 좋아요.")), [TWINS[0], TWINS[2]])      # 옆 줄과 같은 낱말만으로는 세지 않아요

    def test_the_whole_item_never_leaves_for_one_mission(self):
        """묶은 조건에 "코드가 만든 조건" 표시(source)가 있든 없든 같아요. 전에는 표시가 없으면 첫 미션만 담아도 항목이 통째로 빠졌어요."""
        for doc in (DOC, {**DOC, "conditions": [{k: v for k, v in ITEM.items() if k != "source"}]}):
            row, = listed(SAID[0], doc=doc)
            self.assertIn("6개 중 5개 남음", row["label"])
            self.assertEqual(listed(*SAID, doc=doc), [])

    def test_check_without_ai_lists_every_mission(self):
        r, = checked("\n".join([HELLO, *SAID]))["results"]
        self.assertEqual(r["status"], "hold")
        for line in LINES:
            self.assertIn(line, r["note"])

    def test_judge_passes_only_when_every_mission_is_written(self):
        for n in (0, 1, 3, 5, 6):
            with self.subTest(n):
                (r,), _ = judge.judge(DOC, "\n".join([HELLO, *SAID[:n]]), llm=fake(range(n)))
                self.assertEqual(r["status"], "kept" if n == 6 else "missing")
                self.assertEqual([x in r["note"] for x in LINES], [i >= n for i in range(6)])
                self.assertEqual(len(r["draft_spans"]), n)

    def test_judge_needs_a_real_quote_for_each_mission(self):
        text = "\n".join([HELLO, *SAID[:5]])
        (r,), _ = judge.judge(DOC, text, llm=fake(range(6)))                          # 여섯째는 글에 없는 문장을 댔어요
        self.assertIn("6개 중 1개", r["note"])
        mixed = f"{SAID[0]} [예시] {SAID[1]} {SAID[2]}\n" + "\n".join(SAID[3:])           # 한 문단에 예시가 섞인 초안
        (r,), _ = judge.judge(DOC, mixed, llm=fake(range(6)))
        self.assertEqual((r["status"], r["note"]), ("hold", judge.ONLY_EXAMPLE))           # [예시]로만 있는 줄은 못 찾은 것이 아니에요 (2026-12-19)
        (r,), _ = judge.judge(DOC, mixed.replace(SAID[5], ""), llm=fake(range(6)))
        self.assertEqual([x in r["note"] for x in LINES], [False] * 5 + [True])            # 정말 못 찾은 줄만 적어요

    def test_other_conditions_still_look_at_the_whole_line_for_examples(self):
        plain = {**DOC, "conditions": [{**ITEM, "params": {"question": "교재를 소개했는가"}}]}
        llm = lambda request: ({"results": [{"id": ITEM["id"], "status": "kept", "quote": SAID[0], "reason": "소개했어요"}]}, None)
        (r,), _ = judge.judge(plain, f"{SAID[0]} [예시] 재미있었어요.", llm=llm)
        self.assertEqual((r["status"], r["note"]), ("hold", judge.ONLY_EXAMPLE))

    def test_one_request_and_no_change_without_missions(self):
        llm = fake(range(6))
        judge.judge(DOC, "\n".join(SAID), llm=llm)
        sent = llm.request["messages"][0]["content"]
        self.assertEqual([m["text"] for m in json.loads(sent.split("<conditions>\n")[1].split("\n</conditions>")[0])[0]["missions"]], LINES)
        self.assertIn("[미션]", sent)
        plain = judge.build_request([{**ITEM, "params": {"question": "매장을 소개했는가"}}], "글")
        self.assertNotIn("missions", json.dumps(plain, ensure_ascii=False))
        self.assertIs(plain["output_config"]["format"]["schema"], judge.OUTPUT_SCHEMA)

    def test_no_answer_per_mission_leaves_the_code_result(self):
        llm = lambda request: ({"results": [{"id": ITEM["id"], "status": "kept", "quote": "", "reason": "소개했어요", "missions": []}]}, None)
        self.assertEqual(judge.judge(DOC, "\n".join(SAID), llm=llm)[0], [])


if __name__ == "__main__":
    unittest.main()
