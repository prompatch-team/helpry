"""가이드를 읽을 때 업종과 만나는 방법도 같이 답해요 (2026-12-30 카티 결정). 지어낸 예시만 쓰고 AI를 부르지 않아요."""
import json
import os
import re
import unittest
from pathlib import Path
from unittest import mock

from jsonschema import Draft202012Validator

from packages.extractor import extract, industry
from packages.extractor.prompt import OUTPUT_SCHEMA

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = json.loads((ROOT / "packages/contracts/conditions.schema.json").read_text(encoding="utf-8"))
GUIDE = "모래시계 식당 방문 체험단\n사진 10장 이상"


def build(**raw):
    return extract.build(GUIDE, {"campaign_type": "체험", "conditions": [], "suggested_chars": 1000, "product_name": "모래시계 식당", **raw})[0]


class Industry(unittest.TestCase):
    def test_a_known_pair_goes_into_one_place(self):
        doc = build(industry="음식점", meet="방문")
        self.assertEqual((doc["version"], doc["industry"]), ("0.6", {"kind": "음식점", "meet": "visit", "by": "ai"}))
        self.assertEqual(list(Draft202012Validator(SCHEMA).iter_errors(doc)), [])
        self.assertEqual(industry.of(doc), ("음식점", "visit"))

    def test_nothing_is_guessed_when_one_is_unknown_or_the_pair_cannot_be(self):
        for kind, meet in (("모름", "방문"), ("식품", "모름"), ("병원", "배송"), ("숙박·여행", "온라인"), ("음식점", "온라인"), ("없는 업종", "방문"), (None, None), (["식품"], {"a": 1})):
            doc = build(industry=kind, meet=meet)
            self.assertNotIn("industry", doc, (kind, meet))
            self.assertEqual(industry.of(doc), ("기타", "visit"))
        self.assertNotIn("industry", build())                         # 저장해 둔 옛 AI 답
        self.assertEqual(industry.of(None), ("기타", "visit"))

    def test_the_answer_does_not_change_the_conditions(self):
        plain = build()
        self.assertEqual({k: v for k, v in build(industry="식품", meet="배송").items() if k != "industry"}, plain)

    def test_no_other_name_is_left_in_the_code(self):
        """업종 이름을 열쇠로 쓰는 표와 화면의 단추가 모두 같은 13개예요 (2026-12-30). 하나라도 다르면 그 업종만 말없이 기본값이 돼요."""
        from packages.draft import draft
        from packages.reader import slots
        tone = json.loads((ROOT / "packages/draft/ai_tone.json").read_text(encoding="utf-8"))
        kinds = set(industry.KINDS)
        self.assertEqual(set(draft.FIELDS) - kinds, set())
        self.assertEqual(set(tone) - kinds, {"_about", "공통"})
        self.assertEqual({k for k, _ in slots.SLOTS}, kinds)
        app = (ROOT / "apps/web-legacy/app.js").read_text(encoding="utf-8")
        self.assertEqual(re.findall(r"'([^']+)'", re.search(r"const KINDS = \[(.*?)\];", app)[1]), list(industry.KINDS))
        self.assertEqual({m[1]: m[0] for m in re.findall(r"(\w+): '([^']+)'", re.search(r"const MEETS = \{(.*?)\};", app)[1])}, industry.MEETS)
        only, online = re.search(r"const meetsOf = kind => \(\[(.*?)\]\.includes\(kind\).*?kind === '(.*?)'", app).groups()
        self.assertEqual((tuple(re.findall(r"'([^']+)'", only)), (online,)), (industry.VISIT_ONLY, tuple(industry.ONLINE)))

    def test_every_list_is_the_same_list(self):
        ask = OUTPUT_SCHEMA["properties"]
        self.assertEqual(ask["industry"]["enum"], [*industry.KINDS, "모름"])
        self.assertEqual(ask["meet"]["enum"], [*industry.MEETS, "모름"])
        self.assertEqual(list(ask)[-2:], ["industry", "meet"])        # 조건을 다 적은 뒤에 답해요
        box = SCHEMA["properties"]["industry"]["properties"]
        self.assertEqual(box["kind"]["enum"], list(industry.KINDS))
        self.assertEqual(box["meet"]["enum"], list(industry.MEETS.values()))
        self.assertEqual(sum(industry.fits(k, m) for k in industry.KINDS for m in industry.MEETS.values()), 25)
        for model in ("claude-sonnet-5-5", "claude-haiku-5-5"):
            with mock.patch.dict(os.environ, {extract.MODEL_ENV: model}):
                told = extract.build_request(GUIDE)["system"][0]["text"]
            self.assertTrue(told.endswith(industry.RULE))
            self.assertTrue(all(f"- {k}: " in told for k in industry.KINDS))


if __name__ == "__main__":
    unittest.main()
