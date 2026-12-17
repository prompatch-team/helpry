"""지어낸 가이드·정답지와 저장된 AI 답으로 조건 뽑기 전체를 재요 (2026-12-17). 실행: python -m unittest tests.extractor.test_saved_answers

saved/*.json: {"guide", "key"(answers.py의 정답지 모양), "answers"(그 가이드로 실제 AI가 낸 답, 빈 칸은 뺐어요)}. AI를 부르지 않아요.
답이 저마다 달라도(줄을 빠뜨림, 종류가 다름, 둘을 하나로 냄) 코드를 거친 조건은 정답지와 같아야 해요."""
import json
import unittest
from pathlib import Path

from packages.extractor import answers
from packages.extractor import extract as ex

SAVED = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((Path(__file__).parent / "saved").glob("*.json"))}


def conditions(name: str, raw: dict) -> list[dict]:
    return ex.build(SAVED[name]["guide"], raw)[0]["conditions"]


class SavedAnswers(unittest.TestCase):
    def test_every_saved_answer_matches_the_key(self):
        self.assertEqual(len(SAVED), 4)
        for name, one in SAVED.items():
            for i, raw in enumerate(one["answers"]):
                with self.subTest(guide=name, answer=i):
                    doc, _ = ex.build(one["guide"], raw)
                    wrong = [e for e in answers.compare(one["guide"], doc, one["key"]) if e["error"] in answers.ERRORS]
                    self.assertEqual(wrong, [])

    def test_lines_the_ai_left_out_come_back(self):
        """AI가 아무 조건도 내지 않아도 미션 묶음과 찍을 것은 코드가 가이드에서 읽어요."""
        got = conditions("craft", {"campaign_type": "체험", "conditions": []})
        groups = [c for c in got if c["params"].get("about") != "photo"]
        self.assertEqual([c["params"]["question"].count(" / ") + 1 for c in groups], [3, 4])
        shots = [c["label"] for c in got if c["params"].get("about") == "photo"]
        self.assertEqual(len(shots), 6)
        self.assertEqual(shots[:2], ["상자 겉모습 사진", "속 구성품 사진"])

    def test_a_line_that_need_not_be_done_is_never_a_condition(self):
        line = next(x for x in SAVED["craft"]["guide"].splitlines() if "않아도 돼요" in x)
        for extra in ({"type": "banned_terms", "terms": ["유료 강의"]}, {"type": "judgment", "question": "유료 강의 가격을 뺐는가"}, {"type": "banned_terms"}):
            raw = {"campaign_type": "체험", "conditions": [{"label": "유료 강의 가격 제외", "quote": line, **extra}]}
            doc, dropped = ex.build(SAVED["craft"]["guide"], raw)
            self.assertFalse([c for c in doc["conditions"] if "유료 강의" in c["guide_quote"]["text"]], extra)
            self.assertEqual([d["code"] for d in dropped], [ex.OPTIONAL_LINE if len(extra) > 1 else ex.SCHEMA_INVALID])

    def test_conditions_fit_the_contract_and_the_server_limits(self):
        from apps.api import server
        for name, one in SAVED.items():
            for raw in (*one["answers"], {"campaign_type": "체험", "conditions": []}):
                doc, _ = ex.build(one["guide"], raw)
                self.assertEqual(server.shape_errors("conditions", doc), [], name)
                server.require_small(doc)


if __name__ == "__main__":
    unittest.main()
