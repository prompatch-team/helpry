"""조건 뽑기가 만든 조건 목록이 다음 단계(글 설계·초안·점검)의 크기 한도에 걸리지 않는지 (2026-12-17). 실행: python -m unittest tests.api.test_handoff_limits

#354가 미션 줄을 물음 하나로 묶으면서 서버의 200자 한도를 넘어, 글 설계·초안·점검이 모두 막혔어요. AI를 부르지 않아요. 가이드는 모두 지어낸 것이에요."""
import unittest
from unittest import mock

from packages.extractor import extract as ex
from packages.extractor import judge
from tests.api.test_server import ServerCase, load, needs_server, server

THINGS = ("코바늘", "도안 카드", "컵받침", "보관 주머니", "면 혼방 실", "돗바늘", "실 자르개")


def mission(i: int, width: int = 0) -> str:
    line = f"{i + 1}째 날 {THINGS[i % len(THINGS)]}을 꺼내 손에 익힐 때까지의 과정"
    return line + " 하나하나" * max(0, (width - len(line) - 10) // 5) + "을 소개해 주세요"


def guide_of(lines: list[str]) -> str:
    return "솜구름 뜨개 키트 체험단\n\n[강조사항]\n" + "\n".join(f"• {x}" for x in lines) + "\n"


def built(guide: str, conditions=()) -> dict:
    return ex.build(guide, {"campaign_type": "체험", "conditions": list(conditions)})[0]


@needs_server
class HandoffLimits(ServerCase):
    def test_what_the_extractor_may_make_fits_the_server(self):
        self.assertLessEqual(ex.MAX_ASK, server.MAX_ASK_CHARS)
        self.assertLessEqual(len(ex.ASK_HEAD) + ex.MAX_QUOTE, ex.MAX_ASK)                 # 가장 긴 미션 줄 하나도 물음 하나에 들어가요
        self.assertLessEqual(max(ex.MAX_VALUE * 2, ex.MAX_NOTE), server.MAX_ITEM_CHARS)
        self.assertLessEqual(ex.MAX_LIST, server.MAX_ITEMS)
        self.assertLess(ex.MAX_CONDITIONS, server.MAX_CONDITIONS)

    def test_every_mission_line_survives_and_passes(self):
        full = [mission(i) for i in range(1000)]
        while len(guide_of(full)) > server.MAX_GUIDE:
            full.pop()
        cases = {"둘": [mission(i) for i in range(2)], "여섯": [mission(i) for i in range(6)], "열넷": [mission(i) for i in range(14)],
                 "긴 줄": [mission(i, ex.MAX_QUOTE - 5) for i in range(5)], "가이드 한도까지": full}
        for name, lines in cases.items():
            for ai in ([], [{"type": "judgment", "label": x[:20], "quote": x, "question": x[:60]} for x in lines[:ex.MAX_CONDITIONS]]):      # AI가 통째로 빠뜨렸을 때와 줄마다 냈을 때
                with self.subTest(name, ai=len(ai)):
                    doc = built(guide_of(lines), ai)
                    server.require_small(doc)                                              # 글 설계·초안·점검·제목 점검·사진 확인이 같이 쓰는 한도
                    asked = [q for c in doc["conditions"] if c["type"] == "judgment" for q in judge.question(c).removeprefix(ex.ASK_HEAD).split(" / ")]
                    self.assertEqual(asked, lines)                                         # 빠지거나 잘리거나 겹친 줄이 없어요
                    spots = [(c["guide_quote"]["start"], c["guide_quote"]["end"]) for c in doc["conditions"]]
                    self.assertEqual(len(spots), len(set(spots)))                          # 화면이 자리로 항목을 알아봐요

    def test_six_missions_are_one_item_and_the_check_runs(self):
        doc = built(guide_of([mission(i) for i in range(6)]))
        self.assertEqual(len(doc["conditions"]), 1)
        self.assertGreater(len(doc["conditions"][0]["params"]["question"]), server.MAX_ITEM_CHARS)
        r = self.post("/api/check", {"conditions": doc, "request": load("packages/contracts", "check-request.example.json")})
        self.assertEqual(r.status_code, 200, r.text)

    def test_a_check_with_some_missions_written_names_the_rest(self):
        """일부만 쓴 글은 "지킨 것 같아요"가 아니에요. AI는 한 번만 부르고, 상태는 늘 직접 확인할 것이에요."""
        lines = [mission(i) for i in range(6)]
        doc, calls = built(guide_of(lines)), []
        text = "1째 날에는 코바늘을 꺼내 손에 익혔어요.\n2째 날에는 도안 카드를 보며 연습했어요."

        def two(request):
            calls.append(request)
            said = text.split("\n")
            return {"results": [{"id": doc["conditions"][0]["id"], "status": "kept", "quote": said[0], "reason": "소개했어요",
                                 "missions": [{"n": n, "status": "kept" if n < 3 else "missing", "quote": said[n - 1] if n < 3 else ""} for n in range(1, 7)]}]}, None
        with mock.patch.object(judge, "call_llm", two):
            r = self.post("/api/judge", {"conditions": doc, "request": {**load("packages/contracts", "check-request.example.json"), "draft_text": text}})
        self.assertEqual(r.status_code, 200, r.text)
        item, = r.json()["results"]
        self.assertEqual((len(calls), item["status"], item["group"]), (1, "hold", "look"))
        self.assertTrue(item["note"].startswith("빠진 것 같아요. 미션 6개 중 4개를 못 찾았어요: "), item["note"])
        self.assertTrue(item["note"].endswith("직접 확인해 주세요"))
        self.assertEqual([x in item["note"] for x in lines], [False, False, True, True, True, True])


if __name__ == "__main__":
    unittest.main()
