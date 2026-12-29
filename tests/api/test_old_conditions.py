"""기기에 저장해 둔 옛 조건 목록(0.4)이 계속 열리고, 최소·최대가 바로잡히는지 (2026-12-29). 지어낸 예시만 쓰고 AI를 부르지 않아요."""
import unittest

from tests.api.test_server import ServerCase, load, needs_server

LINE = "본문에 '솔길동 카페' 키워드는 5회 이하로 써 주세요"
OLD = {"version": "0.4", "platform": None, "campaign_type": "체험", "conditions": [
    {"id": "c1", "type": "keyword_count", "label": "본문 키워드 5번 이상", "countable": True, "params": {"keywords": ["솔길동 카페"], "pick": "any", "scope": "body", "min": 5},
     "guide_quote": {"text": LINE, "start": 0, "end": len(LINE)}}]}


@needs_server
class OldConditions(ServerCase):
    def test_the_name_is_fixed_without_the_ai(self):
        got = self.post("/api/conditions", {"conditions": OLD})
        self.assertEqual(got.status_code, 200)
        doc = got.json()["conditions"]
        self.assertEqual((doc["version"], doc["conditions"][0]["label"], doc["conditions"][0]["params"].get("min"), doc["conditions"][0]["params"]["max"]), ("0.5", "본문 키워드 5번 이하", None, 5))
        self.assertEqual(self.post("/api/conditions", {"conditions": doc}).json()["conditions"], doc)
        self.assertEqual(self.post("/api/conditions", {"conditions": {"version": "0.3", "conditions": []}}).status_code, 422)

    def test_check_uses_the_fixed_numbers_even_from_an_old_screen(self):
        req = {**load("packages/contracts", "check-request.example.json"), "draft_text": "솔길동 카페 좋아요. " * 3}
        (row,) = self.post("/api/check", {"conditions": OLD, "request": req}).json()["results"]
        self.assertEqual((row["status"], row["label"], row["expected"]), ("kept", "본문 키워드 5번 이하", 5))
        req["draft_text"] = "솔길동 카페 좋아요. " * 8
        (row,) = self.post("/api/check", {"conditions": OLD, "request": req}).json()["results"]
        self.assertEqual(row["status"], "missing")


if __name__ == "__main__":
    unittest.main()
