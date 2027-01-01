"""클릭 서브 엔진 테스트. 실행: python -m unittest tests.reader.test_click

AI API를 부르지 않아요. AI 자리에 가짜 응답을 넣어요. 가이드와 가게·제품 이름은 전부 지어낸 것이에요 (samples/reader/).
2026-12-05에 tests/reader/test_reader.py에서 옮겼어요. 가짜 답과 돌리는 함수는 그 파일 것을 같이 써요.
"""
import unittest
from unittest import mock

from packages.draft import draft, own as own_text
from packages.reader import reader
from packages.reader.subengines.click import checks, own, prompt
from tests.reader.test_reader import GUIDE, SIDE_LINE, Fake, answer, conds, run


class Click(unittest.TestCase):
    def test_a_word_three_times_in_the_title_is_sent_back_and_cleaned(self):
        title = "시장 백반 맛집 노을빛백반, 혼밥 백반으로 딱이에요"
        fake = Fake(answer(title=title), answer(title=title))
        out = run(fake, product_name="노을빛백반")
        self.assertIn("'백반'이 세 번 넘게 나와요", fake.calls[1]["messages"][0]["content"])
        # 다시 불러도 세 번 넘으면 그 제목을 빼고, 하나도 안 남으면 이름과 키워드로 하나 만들어요 (2026-12-22 카티 결정). 코드가 낱말을 지워서 고치지 않아요 (2026-12-06 밤 카티 결정: 지워서 어색해지는 것보다 빼는 쪽)
        made = "노을빛백반 후기, 시장 백반 맛집 찾는 분께"
        self.assertEqual((out["click"]["title"]["text"], out["click"]["titles"]), (made, [{"text": made, "marks": []}]))
        twice = "시장 백반 맛집, 바쁜 점심에 먹어 본 점심 한 상"                             # 두 번은 그대로 둬요 (낱말을 지우면 문장이 깨져요)
        self.assertEqual(run(Fake(answer(title=twice)))["click"]["titles"][0]["text"], twice)
        self.assertEqual(reader.too_many("백반 백반 백반집"), "백반")

    def test_evaluation_words_get_the_example_mark_but_keyword_words_do_not(self):
        cleaner = conds("무선 청소기 추천")
        out = run(Fake(answer(title="무선 청소기 추천 바람결 B2 써 본 이야기")), conditions=cleaner, product_name="바람결 B2")
        self.assertFalse(out["click"]["title"]["text"].startswith(reader.EXAMPLE))      # 키워드 속 "추천"은 평가가 아니에요
        out = run(Fake(answer(title="무선 청소기 추천 바람결 B2, 원룸에 제격")), conditions=cleaner, product_name="바람결 B2")
        self.assertTrue(out["click"]["title"]["text"].startswith(reader.EXAMPLE))

    def test_three_titles_each_with_the_main_keyword_and_the_first_one_is_the_default(self):
        """추천 제목은 셋이고 첫째가 기본이에요 (2026-12-06 밤 카티 결정). 메인 키워드가 빠진 제목은 까닭을 붙여 다시 부르고, 그래도 빠지면 그 제목만 빼요."""
        more = ["점심시간이 짧은 직장인의 시장 백반 맛집", "시장 백반 맛집, 반찬은 매일 바뀔까요?"]
        out = run(Fake(answer(more_titles=more)))["click"]
        self.assertEqual([t["text"] for t in out["titles"]], ["시장 백반 맛집에서 반찬 여섯 가지 점심", *more])
        self.assertEqual(out["title"]["text"], out["titles"][0]["text"])
        bad = answer(more_titles=["점심시간이 짧은 직장인의 백반집", more[1]])
        fake = Fake(bad, bad)
        left = run(fake)["click"]["titles"]
        self.assertIn("title마다 메인 키워드 '시장 백반 맛집'을 글자 그대로 넣어 주세요", fake.calls[1]["messages"][0]["content"])
        self.assertEqual([t["text"] for t in left], ["시장 백반 맛집에서 반찬 여섯 가지 점심", more[1]])
        same = run(Fake(answer(more_titles=["시장 백반 맛집에서 반찬 여섯 가지 점심", more[1], more[0], "시장 백반 맛집 넷째 제목"])))["click"]["titles"]
        self.assertEqual([t["text"] for t in same], ["시장 백반 맛집에서 반찬 여섯 가지 점심", more[0], more[1]])   # 같은 제목은 한 번, 빈 자리는 더 받은 제목으로 채워요 (질문형은 셋째)
        fixed = run(Fake(answer(more_titles=more)), guide=GUIDE + "\n제목 형식: [지역] 가게 이름 후기")["click"]
        self.assertEqual((fixed["titles"], fixed["title"]["locked"]), ([], True))        # 가이드가 제목을 정했으면 추천하지 않아요

    def test_title_keywords_follow_the_guide_and_the_main_keyword_is_enough_otherwise(self):
        """가이드가 제목 키워드를 정했으면 가이드대로 (하나를 고르라고 했으면 하나, 아니면 모두). 제목 키워드 항목이 없으면 본문 키워드의 첫째가 메인이에요."""
        ctx = lambda c, **req: reader.Ctx(c, {"guide_text": GUIDE, **req})
        item = lambda kind, words, **p: {"id": "c1", "type": kind, "label": "키워드", "countable": True, "params": {"keywords": words, **p}}
        doc = lambda *items: {"version": "0.4", "conditions": list(items)}
        self.assertEqual(checks.title_musts(ctx(doc(item("title_keyword", ["시장 백반", "혼밥 점심"], pick="any")))), [["시장 백반", "혼밥 점심"]])
        self.assertEqual(checks.title_musts(ctx(doc(item("title_keyword", ["시장 백반", "혼밥 점심"], pick="each")))), [["시장 백반"], ["혼밥 점심"]])
        body = doc(item("keyword_count", ["시장 백반", "혼밥 점심"], pick="each", scope="body", min=3))
        self.assertEqual(checks.title_musts(ctx(body)), [["시장 백반"]])                 # 본문 키워드뿐이면 첫째가 메인이에요
        self.assertEqual(checks.title_musts(ctx(doc(), keywords=["혼밥 점심"])), [["혼밥 점심"]])   # 가이드에 없으면 블로거가 적은 첫 키워드
        self.assertEqual(checks.title_musts(ctx(doc())), [])
        self.assertIsNone(checks.title_problem("혼밥 점심으로 간 곳", {}, ctx(doc(item("title_keyword", ["시장 백반", "혼밥 점심"], pick="any")))))
        self.assertIn("'시장 백반'", checks.title_problem("혼밥 점심으로 간 곳", {}, ctx(doc(item("title_keyword", ["시장 백반", "혼밥 점심"], pick="each")))))

    def test_when_the_guide_lets_one_of_several_title_keywords_the_retry_lists_them_all(self):
        """가이드가 제목 키워드 여럿 가운데 하나를 고르라고 했으면, 다시 부를 때 고를 수 있는 키워드를 모두 알려 줘요 (2026-12-06 밤 실제 AI 확인)."""
        doc = conds("시장 백반 맛집")
        doc["conditions"] = [{"id": "c8", "type": "title_keyword", "label": "제목 키워드", "countable": True,
                              "params": {"keywords": ["시장 백반 맛집", "노을빛 백반"], "pick": "any"}, "guide_quote": {"text": "제목", "start": 0, "end": 2}}]
        ctx = reader.Ctx(doc, {"guide_text": GUIDE})
        self.assertEqual(checks.title_problem("솥밥 점심 후기", {}, ctx),
                         "title마다 '시장 백반 맛집', '노을빛 백반' 가운데 하나를 글자 그대로 넣어 주세요 (비슷한 말이나 제품 이름으로 바꿔 쓰지 마세요)")
        self.assertIsNone(checks.title_problem("노을빛 백반 점심 후기", {}, ctx))
        # 처음 부를 때도 제목에 꼭 넣을 키워드를 따로 알려 줘요 (<title_keywords>)
        self.assertIn("<title_keywords>\n시장 백반 맛집, 노을빛 백반 (이 가운데 하나)\n</title_keywords>", reader.user_message(ctx))
        self.assertIn("<title_keywords>\n(없음)\n</title_keywords>", reader.user_message(reader.Ctx(doc, {"guide_text": GUIDE + "\n제목 형식: [지역] 가게 이름 후기"})))

    def test_a_sub_keyword_that_is_not_in_the_guide_is_sent_back(self):
        """서브 키워드는 가이드에 있는 말만 (2026-12-06 밤 카티 결정). AI가 서브 키워드라고 적은 말이 가이드에 없으면 다시 부르고, 그래도 있으면 그 제목을 빼요."""
        made_up = answer(title="시장 백반 맛집, 가성비 한식 뷔페 점심", sub_keywords=["가성비 한식 뷔페"])
        fake = Fake(made_up, made_up)
        out = run(fake)["click"]
        self.assertIn("'가성비 한식 뷔페'는 가이드에 없어요", fake.calls[1]["messages"][0]["content"])
        self.assertEqual([t["text"] for t in out["titles"]], ["시장 백반 맛집 후기"])       # 코드가 만든 제목이에요
        fine = run(Fake(answer(title="시장 백반 맛집, 반찬 여섯 가지 점심", sub_keywords=["반찬 여섯 가지"])))["click"]["titles"]
        self.assertEqual(len(fine), 1)                                                # 가이드에 있는 말은 서브 키워드로 써도 돼요

    def test_body_change_words_are_blocked_and_felt_change_is_only_marked(self):
        """병·치료·체중·재생·몸 기능·약과 견주는 말은 막고, 써 본 느낌과 생활의 변화는 고칠 자리로 표시만 해요 (2026-12-06 밤 카티 결정)."""
        for bad in ("시장 백반 맛집 한 달 먹고 3kg 감량", "시장 백반 맛집, 약 대신 챙기는 점심", "시장 백반 맛집으로 혈당 수치가 내려간 점심",
                    "시장 백반 맛집, 피부 재생에 좋은 반찬", "시장 백반 맛집으로 위염 예방", "시장 백반 맛집 먹고 체력이 좋아진 이야기"):
            asked = Fake(answer(title=bad), answer(title=bad))
            out = run(asked)["click"]
            self.assertEqual(([t["text"] for t in out["titles"]], len(asked.calls)), (["시장 백반 맛집 후기"], 2), bad)
        felt = answer(title="시장 백반 맛집, 2주 다니고 달라진 점심시간", guesses=["달라진 점심시간"])
        got = run(Fake(felt))["click"]
        spots = [got["titles"][0]["text"][m["start"]:m["end"]] for m in got["titles"][0]["marks"]]
        self.assertEqual(spots, ["2주", "달라진 점심시간"])
        self.assertTrue(got["title"]["text"].startswith(reader.EXAMPLE))               # 고칠 자리가 있으면 첫 제목은 [예시]로 시작해요

    def test_marks_cover_periods_counts_and_numbers_that_the_guide_does_not_have(self):
        ctx = reader.Ctx(conds("시장 백반 맛집"), {"guide_text": GUIDE, "product_name": "노을빛백반 2호점"})
        spots = lambda text, **data: [text[m["start"]:m["end"]] for m in checks.title_marks(text, data, ctx)]
        self.assertEqual(spots("시장 백반 맛집, 두 번 가 보고 한 달 뒤 또 간 곳"), ["두 번", "한 달"])
        self.assertEqual(spots("노을빛백반 2호점 시장 백반 맛집 3번째 방문"), ["3번"])      # 제품 이름 속 숫자는 가이드가 정한 말이에요
        self.assertEqual(spots("시장 백반 맛집에서 반찬 여섯 가지 점심"), [])
        self.assertEqual(spots("시장 백반 맛집, 든든했던 점심"), ["시장 백반 맛집, 든든했던 점심"])   # 자리를 못 짚은 경험 말은 제목 전체예요
        self.assertEqual(spots("시장 백반 맛집, 속이 편했던 점심", guesses=["속이 편했던", "없는 말"]), ["속이 편했던"])
        priced = run(Fake(answer(title="시장 백반 맛집, 9,000원 정식 3번 먹어 본 점심")))["click"]["titles"][0]
        self.assertEqual((priced["text"], [priced["text"][m["start"]:m["end"]] for m in priced["marks"]]),
                         ("시장 백반 맛집, ○○원 정식 3번 먹어 본 점심", ["3번"]))            # 값은 제품 사실이라 빈칸, 횟수는 고칠 자리

    def test_one_of_the_three_titles_is_a_question_and_a_missing_one_is_only_asked_again(self):
        """추천 제목 셋 가운데 하나는 질문·의문형이에요 (2026-12-06 밤 카티 결정): 가이드에 있는 사실을 물음으로 바꿔요.
        없는 것만으로는 다시 부르지 않고 받은 제목을 그대로 써요 (2027-01-01. 못 넘은 기준으로 적지 않아요). 다른 까닭으로 다시 부를 때는 같이 말해요."""
        self.assertIn("more_titles의 마지막 제목만 질문형으로 쓰고", prompt.RULE)
        plain = ["점심시간이 짧은 직장인의 시장 백반 맛집", "반찬이 매일 바뀌는 시장 백반 맛집"]
        asked = [plain[0], "시장 백반 맛집, 반찬 여섯 가지가 매일 바뀔까요?"]
        fake = Fake(answer(more_titles=[plain[0], plain[0]]), answer(more_titles=asked))      # 쓸 제목이 둘뿐이라 다시 불러요
        out = run(fake)
        self.assertIn("more_titles의 마지막 title은 질문형으로 써 주세요", fake.calls[1]["messages"][0]["content"])
        self.assertEqual(([t["text"] for t in out["click"]["titles"]][-1], out["failed"]), (asked[1], None))
        still = Fake(answer(more_titles=plain), answer(more_titles=plain))
        out = run(still)
        self.assertEqual((len(still.calls), len(out["click"]["titles"]), out["failed"], out["hypothesis"]["links"]["facts"]), (1, 3, None, "ok"))
        ctx = reader.Ctx(conds("시장 백반 맛집"), {"guide_text": GUIDE})
        self.assertEqual(checks.check_question(answer(), ctx), [])                      # 제목 하나뿐인 옛 답은 보지 않아요
        self.assertEqual(checks.check_question(answer(more_titles=asked), ctx), [])
        locked = reader.Ctx(conds("시장 백반 맛집"), {"guide_text": GUIDE + "\n제목 형식: [지역] 가게 이름 후기"})
        self.assertEqual(checks.check_question(answer(more_titles=plain), locked), [])      # 가이드가 제목을 정했으면 묻지 않아요
        # AI가 질문형을 첫째에 써도 코드가 뒤로 보내요: 고르지 않았을 때의 제목은 보통 제목이에요
        first = run(Fake(answer(title=asked[1], more_titles=[plain[0], plain[1]])))["click"]
        self.assertEqual(([t["text"] for t in first["titles"]], first["title"]["text"]), ([plain[0], plain[1], asked[1]], plain[0]))
        # 질문형이 둘 이상이면 하나만 남겨 셋째에 두고 나머지는 보통 제목으로 채워요. 보통 제목이 모자라면 받은 대로 써요 (2026-12-06 밤 카티 결정)
        other = "시장 백반 맛집, 점심에 한 상이 금방 나올까요?"
        texts = lambda **a: [t["text"] for t in run(Fake(answer(**a)))["click"]["titles"]]
        self.assertEqual(texts(title=asked[1], more_titles=[other, plain[0], plain[1]]), [plain[0], plain[1], asked[1]])
        self.assertEqual(texts(title=asked[1], more_titles=[plain[0], other]), [plain[0], other, asked[1]])
        # 질문형도 다른 제목과 같은 검사를 지나요: 메인 키워드가 없으면 빠지고, 가이드에 없는 숫자는 고칠 자리로 표시해요
        out = run(Fake(answer(more_titles=[plain[0], "시장 백반 맛집, 10분이면 한 상이 나올까요?"])))["click"]["titles"]
        self.assertEqual([out[-1]["text"][m["start"]:m["end"]] for m in out[-1]["marks"]], ["10분"])

    def test_four_titles_are_asked_and_a_vague_question_is_dropped(self):
        """AI에는 넷을 받아 셋을 보여 줘요. 숫자도 가이드의 낱말(꼭 넣을 키워드·제품 이름 말고)도 없는 질문형은 빼고
        보통 제목으로 채워요. 보통 제목이 모자라도 쓰지 않고 둘만 보여 줘요 (2026-12-06 밤 카티 결정)."""
        self.assertIn("추천 제목은 네 개야", prompt.RULE)
        plain = ["점심시간이 짧은 직장인의 시장 백반 맛집", "반찬이 매일 바뀌는 시장 백반 맛집"]
        fact, vague = "시장 백반 맛집, 반찬 여섯 가지가 매일 바뀔까요?", "시장 백반 맛집 노을빛백반, 가 보니 어땠을까요?"
        ctx = reader.Ctx(conds("시장 백반 맛집"), {"guide_text": GUIDE, "product_name": "노을빛백반"})
        self.assertEqual([checks.vague_question(t, ctx) for t in (fact, vague, plain[0], "시장 백반 맛집, 10분이면 나올까요?")], [False, True, False, False])
        first = "시장 백반 맛집에서 반찬 여섯 가지 점심"
        texts = lambda *calls: [t["text"] for t in run(Fake(*calls), product_name="노을빛백반")["click"]["titles"]]
        self.assertEqual(texts(answer(more_titles=[*plain, fact])), [first, plain[0], fact])                   # 넷을 받으면 보통 둘과 질문형 하나
        # 두루뭉술한 질문형은 빼고 보통 제목 셋을 보여 줘요. 다시 부르지 않고, 못 넘은 기준으로 적지도 않아요
        fake = Fake(answer(more_titles=[*plain, vague]))
        out = run(fake, product_name="노을빛백반")
        self.assertEqual(([t["text"] for t in out["click"]["titles"]], out["failed"], len(fake.calls)), ([first, *plain], None, 1))
        # 보통 제목이 모자라도 두루뭉술한 질문형은 쓰지 않아요: 한 번 더 불러 보고 그래도 모자라면 둘만 보여 줘요 (2026-12-17. 전에는 다시 부르지 않았어요)
        short = Fake(answer(more_titles=[plain[0], vague]))
        self.assertEqual(([t["text"] for t in run(short, product_name="노을빛백반")["click"]["titles"]], len(short.calls)), ([first, plain[0]], 2))
        # 키워드와 제품 이름의 낱말은 가이드에 있어도 사실로 세지 않아요
        self.assertTrue(checks.vague_question("시장 백반 맛집 노을빛백반 백반, 어땠을까요?", ctx))
        self.assertTrue(checks.vague_question("시장 백반 맛집 노을빛백반 한번 볼까요?", ctx))      # "한번"은 숫자가 아니에요
        # 넷 가운데 하나가 걸려도 셋을 채웠으면 다시 부르지 않아요 (걸린 제목만 빠져요)
        one = Fake(answer(more_titles=[plain[0], "점심시간이 짧은 직장인의 백반집", fact]))
        self.assertEqual(([t["text"] for t in run(one, product_name="노을빛백반")["click"]["titles"]], len(one.calls)), ([first, plain[0], fact], 1))

    def test_a_picked_or_edited_title_is_checked_again_by_code(self):
        """둘째·셋째를 고르거나 제목을 직접 고치면 제목 쪽만 코드로 다시 봐요 (2026-12-06 밤 카티 결정): 메인 키워드, 막는 말, 가이드의 금지어."""
        doc = conds("시장 백반 맛집")
        doc["conditions"].append({"id": "c7", "type": "banned_terms", "label": "쓰면 안 되는 말", "countable": True, "params": {"terms": ["최고"]},
                                  "guide_quote": {"text": "최고", "start": 0, "end": 2}})
        ctx = reader.Ctx(doc, {"guide_text": GUIDE, "product_name": "노을빛백반"})
        codes = lambda title, c=ctx: [(x["code"], x["status"]) for x in checks.recheck(title, c)]
        self.assertEqual(codes("시장 백반 맛집에서 반찬 여섯 가지 점심"), [])
        self.assertEqual(codes("노을빛백반 반찬 여섯 가지 점심"), [("keyword", "missing")])
        self.assertIn("제목에 '시장 백반 맛집'이 없어요", checks.recheck("노을빛백반 점심", ctx)[0]["note"])
        self.assertEqual(codes("시장 백반 맛집 내돈내산 후기"), [("denial", "missing")])
        self.assertEqual(codes("시장 백반 맛집, 혈당 수치가 내려간 점심"), [("efficacy", "missing"), ("body", "missing")])
        self.assertEqual(codes("시장 백반 맛집 최고 점심"), [("banned", "missing")])
        loose = reader.Ctx({"version": "0.4", "conditions": []}, {"guide_text": GUIDE, "keywords": ["혼밥 점심"]})
        self.assertEqual(codes("시장에서 먹은 한 끼", loose), [("keyword", "hold")])              # 가이드가 정하지 않은 메인 키워드는 우리 기준이라 직접 볼 것

    def test_preview_uses_the_guide_sponsor_words_as_they_are(self):
        """가이드 협찬 문구가 분명하면 그 글자 그대로 한 줄, '체험단'만이면 고정 문구 한 줄이에요 (초안과 같아요. 2026-12-19)."""
        def with_phrase(phrase):
            c = conds("시장 백반 맛집")
            c["conditions"].append({"id": "c9", "type": "disclosure", "label": "협찬 문구", "countable": True, "params": {"phrase": phrase}})
            return c
        clear = run(Fake(answer()), conditions=with_phrase("노을빛백반에서 식사를 제공받아 썼어요."))["click"]["first_lines"]
        self.assertEqual([(x["text"], x["from"]) for x in clear["lines"]][0], ("노을빛백반에서 식사를 제공받아 썼어요.", "guide"))
        self.assertEqual(len(clear["lines"]), 2)
        fake = Fake(answer())
        vague = run(fake, conditions=with_phrase("체험단 후기"))["click"]["first_lines"]
        self.assertEqual(([x["from"] for x in vague["lines"]], vague["note"]), (["fixed", "guess"], None))
        self.assertIn("네가 쓸 줄 수: 1", fake.calls[0]["messages"][0]["content"])
        copied = run(Fake(answer(first_lines=["업체로부터 식사를 제공받아 작성했어요.", "반찬 여섯 가지가 매일 새로 나와요."])))["click"]["first_lines"]
        self.assertEqual([x["text"] for x in copied["lines"]][1:], ["반찬 여섯 가지가 매일 새로 나와요."])   # AI가 따라 쓴 협찬 줄은 버리고 다음 줄을 써요
        easy = run(Fake(answer(first_lines=["무게가 가벼워 들고 다니기 편해요."])))["click"]["first_lines"]["lines"][-1]["text"]
        self.assertTrue(easy.startswith("[예시]"), easy)   # 평가 말은 [예시]
        for bad in (["바르면 진정돼요."], ["역대급 반찬이에요."], ["반찬이 맛있다."], ["내돈내산 점심이에요."]):
            out = run(Fake(answer(first_lines=bad), answer(first_lines=bad)))["click"]["first_lines"]
            self.assertEqual([x["from"] for x in out["lines"]], ["fixed"], bad)       # 효능·낚시·해요체 아님·대가 부정 줄은 빼요


    def test_hypothesis_uses_the_reason_that_fits_the_first_reader_and_keeps_the_time_phrase_whole(self):
        dog = {**answer()["readers"][0], "who": "반려견과 나가는 사람", "situation": "주말에 쉬고 싶은", "alternative": "반려견 동반 가능한 다른 곳",
               "when": "주문 전 제형을 미리 찾아볼 때"}
        reasons = [{"text": "매일 새로 무친 반찬", "quote": ""}, {"text": "반려견 동반 테라스", "quote": ""}]
        out = run(Fake(answer(readers=[dog], reasons=reasons)), keywords=["반려견 나들이"])      # 첫 독자와 이어진 검색어가 있어야 "검색창에"를 써요 (#178)
        sentence = out["hypothesis"]["sentence"]
        self.assertIn("대신 반려견 동반 테라스 때문에", sentence)                       # 첫 독자와 이어지는 이유를 써요
        self.assertEqual([r["text"] for r in out["reasons"]], ["반려견 동반 테라스", "매일 새로 무친 반찬"])   # 차례는 USP가 정해요 (첫 독자와 이어지는 이유 먼저, #177)
        from packages.reader.subengines.usp import checks as usp_checks
        ctx = reader.Ctx(conds(), {"guide_text": GUIDE})
        self.assertEqual(out["reasons"], usp_checks.build(answer(readers=[dog], reasons=reasons), ctx))   # 클릭 엔진은 차례를 바꾸지 않아요
        self.assertIn("미리 찾아볼 때 검색창에", sentence)                              # 떼면 "미리 검색창에"로 깨져서 그대로 둬요
        self.assertIn("평일 점심 전에 검색창에", run(Fake(answer()), keywords=["혼밥 점심"])["hypothesis"]["sentence"])
        ended = {**answer()["readers"][0], "when": "주말 청소 전에 찾아봐요"}
        self.assertIn("주말 청소 전에 검색창에", run(Fake(answer(readers=[ended])), keywords=["혼밥 점심"])["hypothesis"]["sentence"])
        self.assertEqual(run(Fake(answer(reasons=reasons)))["hypothesis"]["sentence"].count("반찬 때문에"), 1)   # 겹치는 말이 없으면 첫째예요

    def test_hypothesis_uses_the_first_reason_even_when_another_reason_fits_the_first_reader(self):
        """가설은 결과의 맨 앞 이유(USP 차례)를 그대로 써요 (2026-12-08 카티 결정). 전에는 첫 독자와 겹치는 근거 없는 이유를 따로 골랐어요."""
        dog = {**answer()["readers"][0], "who": "반려견과 함께 나가는 사람", "situation": "반려견을 데리고 갈 곳이 필요한",
               "wants": "테라스에 반려견을 데려가도 되는지", "alternative": "다른 식당"}
        reasons = [{"text": "매일 새로 무친 반찬", "quote": SIDE_LINE}, {"text": "반려견 동반 테라스", "quote": ""}]
        out = run(Fake(answer(readers=[dog], reasons=reasons)))
        self.assertEqual([(r["text"], r["source"]) for r in out["reasons"]], [("매일 새로 무친 반찬", "guide"), ("반려견 동반 테라스", "guess")])
        self.assertIn("대신 매일 새로 무친 반찬 때문에", out["hypothesis"]["sentence"])   # 맨 앞 이유예요
        self.assertNotIn("테라스 때문에", out["hypothesis"]["sentence"])
        self.assertEqual(out["hypothesis"]["grade"], "holds")       # 등급은 원래 규칙대로예요: 맨 앞 이유에 가이드 근거가 있고 미리보기가 그 이유를 말해요

    def test_a_line_with_the_reason_comes_before_a_bare_call_to_look(self):
        lines = ["궁금하셨다면 아래에서 확인해 보세요.", "반찬 여섯 가지를 매일 새로 무쳐서 나와요."]
        shown = run(Fake(answer(first_lines=lines)))["click"]["first_lines"]["lines"]   # 협찬 줄 다음 남은 줄은 하나예요
        self.assertEqual([x["text"] for x in shown if x["from"] == "guess"], ["반찬 여섯 가지를 매일 새로 무쳐서 나와요."])

    def test_preview_without_the_reason_is_asked_again_then_kept(self):
        """#180 (2026-12-08 카티 결정): 협찬 줄 다음 AI 줄에 고를 이유 낱말이 없으면 한 번 다시 불러요. 그래도 없으면 받은 줄을 써요 (안내 문장으로 채우지 않아요, 2026-12-13)."""
        seen = Fake(answer(first_lines=["점심시간이 짧아도 든든히 먹을 수 있어요."]))      # 그 이유가 제목에 보이면 다시 부르지 않아요 (2027-01-01)
        run(seen)
        self.assertEqual(len(seen.calls), 1)
        bare = answer(title="시장 백반 맛집 점심 후기", first_lines=["점심시간이 짧아도 든든히 먹을 수 있어요."])
        fake = Fake(bare)
        out = run(fake)
        self.assertEqual(len(fake.calls), 2)
        self.assertIn(checks.PREVIEW_REASON, fake.calls[1]["messages"][0]["content"])
        self.assertIn("매일 새로 무친 반찬", fake.calls[1]["messages"][0]["content"])
        lines = out["click"]["first_lines"]
        self.assertEqual((lines["lines"][1]["text"], lines["note"]), (reader.EXAMPLE + "점심시간이 짧아도 든든히 먹을 수 있어요.", None))
        self.assertIsNone(out["failed"])                                   # 못 넘은 기준으로 세지 않아요
        fixed = run(Fake(bare, answer()))                                   # 다시 받은 줄에 이유가 있으면 알리지 않아요
        self.assertEqual(fixed["click"]["first_lines"]["note"], None)
        self.assertEqual(len(Fake(answer()).calls), 0)
        once = Fake(bare)                                                    # 첫 문단이 잠기면 보지 않아요
        run(once, guide=GUIDE + "\n글 첫 문단에는 가게 이름을 넣어 주세요")
        self.assertEqual(len(once.calls), 1)

    def test_hypothesis_is_tentative_when_the_title_and_preview_tell_another_reason(self):
        """#180: 가설은 첫 독자와 이어지는 이유를 그대로 대고, 제목·미리보기가 그 이유를 말하지 않으면 "임시"로 낮춰요."""
        holds = run(Fake(answer()), keywords=["혼밥 점심"])["hypothesis"]
        self.assertEqual(holds["grade"], "holds")
        off = run(Fake(answer(title="시장 백반 맛집 점심 후기", first_lines=["점심시간이 짧아도 든든히 먹을 수 있어요."])), keywords=["혼밥 점심"])
        self.assertEqual(off["hypothesis"]["grade"], "tentative")
        self.assertIn("근처 직장인", off["hypothesis"]["sentence"])                    # 첫 독자
        self.assertIn("매일 새로 무친 반찬 때문에", off["hypothesis"]["sentence"])     # 첫 독자와 이어지는 이유는 그대로

    def test_a_cut_off_hypothesis_is_written_again_without_the_time_phrase(self):
        """#180: 때(when)의 끝말이 검색 말과 부딪혀 "…를 검색창에"로 끊기면 때를 빼고 다시 써요."""
        cut = {**answer()["readers"][0], "when": "반찬 종류를"}
        sentence = run(Fake(answer(readers=[cut])))["hypothesis"]["sentence"]
        self.assertIsNotNone(sentence)
        self.assertNotIn("종류를 검색", sentence)
        self.assertIsNone(reader.BROKEN.search(sentence))
        self.assertIn("근처 직장인은 검색", sentence)

    def test_bind_eval_counts_on_the_saved_answers(self):
        from packages.reader.subengines.__main__ import SAMPLES
        from packages.reader.subengines.click.eval import bind
        last = bind.measure(SAMPLES / "answers")[-1]
        self.assertTrue(last.startswith("click 묶기: 사례 5개"), last)
        for zero in ("독자 어긋남 0/", "이유 어긋남 0/", "끊긴 문장 0/", "어긋났는데 성립 0/"):
            self.assertIn(zero, last)

    def test_measure_counts_on_the_saved_answers(self):
        from packages.reader.subengines.__main__ import SAMPLES
        from packages.reader.subengines.click import measure
        last = measure.measure(SAMPLES / "answers")[-1]
        self.assertTrue(last.startswith("click 맞물림: 사례 5개"), last)
        self.assertIn("가설 깨진 말 0개", last)

    def test_the_first_answer_is_kept_when_asking_again_fails_or_there_is_no_time(self):
        """다시 부르다 끊기거나 시간이 없으면 첫 답으로 이어 가요 (2027-01-01 카티 결정)."""
        few, calls = answer(more_titles=["점심시간이 짧은 직장인의 시장 백반 맛집"]), []

        def broken(request):
            calls.append(request)
            if len(calls) > 1:
                raise reader.client.AIError(reader.client.AI_TIMEOUT, "지어낸 시간 초과")
            return few, None
        out = run(broken)
        self.assertEqual((len(calls), len(out["click"]["titles"]), reader.last_call.failed), (2, 2, ("again", "AI_TIMEOUT")))
        self.assertTrue(all(0 < r["within"] <= reader.UNTIL for r in calls))
        once = Fake(few)
        with mock.patch.object(reader, "AGAIN_LEAST", reader.UNTIL + 1):
            self.assertEqual(len(run(once)["click"]["titles"]), 2)
        self.assertEqual(len(once.calls), 1)


class MadeTitle(unittest.TestCase):
    """AI 제목이 모두 버려졌을 때 코드가 만드는 제목의 틀 (2027-01-01 카티 결정). 이름과 답은 모두 지어냈어요."""
    def made(self, memo, word="돌담길 공방", name="달그락"):      # 저장된 답마다 다른 틀이 나와서, 답을 여러 개 바꿔 가며 봐요
        return checks.made_title(reader.Ctx(conds(word), {"guide_text": GUIDE, "product_name": name, "memo": memo}))[0]["text"]

    def test_four_forms_and_the_same_answers_give_the_same_title(self):
        memos = [f"{when}에 다녀왔어요\n{who} 같이 갔어요" for when in ("평일 오전", "평일 오후", "주말 오전", "주말 오후") for who in ("친구와", "가족과", "연인과", "아이와")]
        got = [self.made(m) for m in memos]
        self.assertEqual(got, [self.made(m) for m in memos])
        forms = {t.replace(m.split("에 다녀")[0] + " " + m.splitlines()[1].split()[0], "때와 사람") for m, t in zip(memos, got)}
        self.assertEqual(forms, {"때와 사람 다녀온 달그락 후기, 돌담길 공방 찾는 분께", "돌담길 공방 찾는다면, 때와 사람 다녀온 달그락 후기",
                                 "돌담길 공방 달그락, 때와 사람 다녀온 후기", "달그락 후기, 때와 사람 다녀온 돌담길 공방"})

    def test_without_when_and_who_the_title_still_reads(self):
        got = {self.made(f"컵을 {n}개 만들었어요") for n in range(1, 40)}
        self.assertEqual(got, {"달그락 후기, 돌담길 공방 찾는 분께", "돌담길 공방 찾는다면, 달그락 후기", "돌담길 공방 달그락 후기", "돌담길 공방, 달그락 후기"})

    def test_a_dish_is_not_visited_and_words_do_not_double(self):
        got = {self.made(f"주말 오전에 다녀왔어요\n국물을 {n}번 떠먹었어요", "돌담길 국밥", "국밥집 두레솥") for n in range(1, 40)}
        self.assertEqual(got, {"주말 오전 다녀온 국밥집 두레솥 후기, 돌담길 국밥 찾는 분께", "돌담길 국밥 찾는다면, 주말 오전 다녀온 국밥집 두레솥 후기"})
        got = {self.made(f"감자를 {n}개 쪘어요", "햇감자", "별밭 감자") for n in range(1, 40)}
        self.assertEqual(got, {"별밭 감자 후기, 햇감자 찾는 분께", "햇감자 찾는다면, 별밭 감자 후기"})

    def test_a_notice_goes_last_for_a_short_answer_too(self):
        ctx = reader.Ctx(conds("돌담길 공방"), {"guide_text": GUIDE, "product_name": "달그락", "memo": "주말 오전에 다녀왔어요"})
        plain = ["돌담길 공방에서 접시 고른 날", "돌담길 공방 창가 자리 물레 앞"]
        for end in ("정리", "기록", "이야기", "기록이에요", "이야기예요", "정리했어요", "정리해 봤어요"):
            got = [t["text"] for t in checks.recommended({"title": f"돌담길 공방 컵 모양 {end}", "more_titles": plain}, ctx)]
            self.assertEqual(got, [*plain, f"돌담길 공방 컵 모양 {end}"])

    def test_a_title_that_guides_the_reader_goes_last_but_stays(self):
        guides = ("알아보기", "확인하기", "한눈에 보기", "살펴보기", "자세히 적어요", "자세히 남겨요", "알아 두면 좋아요", "함께 알아봐요", "확인해 보세요", "알려 드려요", "궁금하셨다면", "궁금하면", "어떠셨나요", "어떠신가요")
        for memo, ends in (("주말 오전에 다녀왔어요", guides), ("주말 오전에 다녀왔어요\n" + "물레 앞에서 컵 모양을 잡다가 흙이 두 번 무너져서 처음부터 다시 했어요. " * 8, guides[:2])):      # 답이 길면 답에 없는 말("한눈에")이 든 제목은 전부터 버려요
            ctx = reader.Ctx(conds("돌담길 공방"), {"guide_text": GUIDE, "product_name": "달그락", "memo": memo})
            for end in ends:
                one, plain = f"돌담길 공방 컵 모양 {end}", "돌담길 공방에서 흙이 무너진 날"
                self.assertEqual([t["text"] for t in checks.recommended({"title": one, "more_titles": [plain]}, ctx)], [plain, one])
        ctx = reader.Ctx(conds("돌담길 공방"), {"guide_text": GUIDE, "product_name": "달그락", "memo": "주말 오전에 다녀왔어요"})
        only = ["돌담길 공방 컵 모양 알아보기", "돌담길 공방 물레 자리 한눈에 보기"]      # 다른 제목이 없으면 그대로 써요
        self.assertEqual([t["text"] for t in checks.recommended({"title": only[0], "more_titles": only[1:]}, ctx)], only)
        for lived in ("컵 모양 직접 잡아 봤어요", "컵 모양 알아봤어요", "다시 보기 좋은 컵", "궁금하던 컵"):
            self.assertIsNone(checks.TITLE_NOTICE.search(f"돌담길 공방 {lived}"))
        for asked in ("어떠셨나요?", "어떠신가요?"):      # 물음표가 붙어도 같아요
            self.assertTrue(checks.TITLE_NOTICE.search(f"돌담길 공방 컵 모양 {asked}"))


class Unfit1222(unittest.TestCase):
    """답과 다른 내용, 안내 말, 낚시성 말이 든 추천 제목은 버려요 (2026-12-22 카티 결정). 제목과 답은 지어낸 것이에요."""

    MEMO = ("주말 오후에 다녀왔어요\n언니와 같이 갔어요\n고등어가 매콤해서 밥을 두 그릇 먹었어요. 창가 자리에 앉았고 반찬 그릇이 따뜻했어요. "
            + "보리차가 구수했어요. 된장국은 두부가 가득했어요. 나물은 다섯 가지였어요. " * 5)

    def test_unfit_words(self):
        full = reader.Ctx(conds(), {"guide_text": GUIDE, "memo": self.MEMO, "product_name": "노을빛백반"})
        bare = reader.Ctx(conds(), {"guide_text": GUIDE, "product_name": "노을빛백반"})
        for title in ("시장 백반 맛집 후기 32자 정리", "시장 백반 맛집, 모르면 아쉬운 점심", "시장 백반 맛집 꼭 알아둘 점"):
            self.assertTrue(checks.unfit(title, full) and checks.unfit(title, bare), title)
        for title in ("시장 백반 맛집 매콤하지 않아 좋았던 고등어", "시장 백반 맛집에서 들은 피아노 연주", "시장 백반 맛집 열두 번 가 본 후기 12번"):
            self.assertTrue(checks.unfit(title, full), title)
            self.assertIsNone(checks.unfit(title, bare), title)                      # 답을 안 적었으면 전처럼 고칠 자리로 표시해요
        for title in ("시장 백반 맛집에서 언니와 먹은 매콤한 고등어 후기", "시장 백반 맛집, 두부 가득한 된장국은 어땠을까요?", "시장 백반 맛집, 부담 없이 다녀온 후기"):
            self.assertIsNone(checks.unfit(title, full), title)

    def test_open_hours_in_the_guide_can_be_called_open_hours(self):
        self.assertIsNone(draft.off_topic("영업시간과 오픈 정보를 보며 정리한 후기", "밤 8시부터 새벽 1시까지 문을 열어요. 정보", True))
        self.assertEqual(draft.off_topic("영업시간 정리", "별을 보는 천문대예요.", True), "영업시간")

    def test_a_number_of_things_must_be_in_the_answers(self):
        told = "매점에서 코코아 두 개와 떡 한 조각을 샀어요."
        self.assertIsNone(draft.off_topic("매점 코코아 2개와 떡 한 조각 산 후기", told, True))
        self.assertEqual(draft.off_topic("매점 코코아 세 개와 떡 산 후기", told, True), "세 개")

    def test_words_that_only_frame_the_title_are_fine(self):
        """추천 제목은 되도록 셋 (2026-12-22 카티 결정): 틀 말과 가이드 낱말을 이은 말 때문에 버리지 않고, 비슷한 제목으로 채우지 않아요."""
        ctx = reader.Ctx(conds(), {"guide_text": GUIDE, "memo": self.MEMO, "product_name": "노을빛백반"})
        for title in ("시장 백반 맛집 된장국과 보낸 주말 오후 이야기를 전해요", "시장 백반 맛집에서 언니와 즐긴 고등어와 된장국"):
            self.assertIsNone(checks.unfit(title, ctx), title)
        told = "시장 백반 맛집 노을빛백반 된장국 고등어, 주말 오후 후기"
        self.assertIsNone(checks.title_problem(told, {"sub_keywords": ["된장국 고등어"]}, ctx))
        self.assertIn("서브 키워드", checks.title_problem("시장 백반 맛집 노을빛백반 바다전망 후기", {"sub_keywords": ["바다전망"]}, ctx))
        self.assertTrue(checks.alike("시장 백반 맛집 고등어와 된장국, 주말 오후 후기", "주말 오후 시장 백반 맛집 된장국과 고등어 이야기", ctx))
        self.assertFalse(checks.alike("시장 백반 맛집 고등어와 된장국, 주말 오후 후기", "시장 백반 맛집 창가 자리와 보리차 이야기", ctx))

    def test_a_keyword_the_answers_do_not_match(self):
        guide = GUIDE + "\n자전거체인 자전거안장 초등공예 중등공예"
        words = [{"word": w, "source": "guide"} for w in ("자전거체인", "자전거안장", "초등공예", "중등공예")]
        def ctx(memo):
            made = reader.Ctx(conds(), {"guide_text": guide, "memo": memo * 6, "product_name": "노을빛백반"})
            made.words = words
            return made
        bike = ctx("자전거를 맡기고 체인을 바꿨어요. 손잡이가 덜 흔들려서 편했어요. ")
        self.assertEqual(checks.untold_keyword("자전거안장 바꾼 후기", bike), "자전거안장")
        self.assertIsNone(checks.untold_keyword("자전거체인 바꾼 후기", bike))
        teen = ctx("중2 딸이 나무 접시를 깎았어요. 사포질이 재미있었대요. ")
        self.assertEqual(checks.untold_keyword("초등공예 다녀온 후기", teen), "초등공예")
        self.assertIsNone(checks.untold_keyword("중등공예 다녀온 후기", teen))
        self.assertIsNone(checks.untold_keyword("자전거안장 바꾼 후기", teen))        # 답에 맞는 키워드가 따로 없으면 그대로 둬요

    def test_one_title_is_made_from_the_answers(self):
        lure = answer(title="시장 백반 맛집, 모르면 아쉬운 점심")
        got = run(Fake(lure, lure), product_name="노을빛백반", memo=self.MEMO)["click"]
        self.assertEqual([t["text"] for t in got["titles"]], ["노을빛백반 후기, 주말 오후 언니와 다녀온 시장 백반 맛집"])


class FewTitles1217(unittest.TestCase):
    """2026-12-17: 추천 제목이 하나만 뜨고 두루뭉술한 질문형이 초안 제목이 된 일. 제목 키워드가 길고 두 개인 지어낸 가이드예요."""

    a, b = "해오름동 도자기 만들기 체험", "물빛공방 커플 원데이클래스"
    guide = ("물빛공방 원데이클래스 체험단\n[제공 내역]\n2인 이용권 (2시간, 머그컵 1개 만들기, 앞치마 대여)\n[제목 키워드]\n"
             f"{a}, {b}\n두 키워드를 모두 제목에 넣어 주세요\n[작성 안내]\n- 구운 컵은 3주 뒤 택배로 받아요\n- 물레로 컵을 빚는 과정을 적어 주세요")
    doc = {"version": "0.4", "campaign_type": "체험", "conditions": [{"id": "c1", "type": "title_keyword", "label": "제목 키워드", "countable": True,
           "params": {"keywords": [a, b], "min": 1, "pick": "each"}, "guide_quote": {"text": "", "start": 0, "end": 0}}]}
    ctx = reader.Ctx(doc, {"guide_text": guide, "product_name": "물빛공방"})
    plain = [f"{b}에서 머그컵을 빚은 {a} 기록", f"{a}을 {b}로 해 본 2시간", f"둘이 앞치마 두르고 빚은 컵, {a}과 {b} 이야기"]
    fact = f"{a}에서 {b}로 빚은 컵은 언제 받을까요?"
    vague = f"{a}, {b}에서 물레로 빚은 머그컵은 어땠을까요?"

    def titles(self, *calls):
        fake = Fake(*(answer(title=x[0], more_titles=list(x[1:])) for x in calls))
        out = run(fake, guide=self.guide, conditions=self.doc, product_name="물빛공방", title_length={"min": 20, "max": 60})
        return [t["text"] for t in out["click"]["titles"]], out, fake

    def test_a_question_that_asks_no_fact_is_vague_even_with_guide_words(self):
        for end in ("어땠을까요?", "어떨까요?", "괜찮을까요?", "어떨까", "어땠을까요", "어떤가요?", "좋을까요?"):
            self.assertTrue(checks.vague_question(f"{self.a} {self.b} 머그컵 2시간 {end}", self.ctx), end)
        for title in (self.fact, f"{self.a} {self.b} 머그컵은 어디에 두면 좋을까요?", f"{self.b} {self.a}는 2시간이면 충분할까요?", self.plain[0]):
            self.assertFalse(checks.vague_question(title, self.ctx), title)
        self.assertTrue(checks.is_question(self.fact.rstrip("?")))                      # 물음표 없이 "…까요"로 끝나도 질문형이에요

    def test_keywords_tacked_after_a_finished_sentence(self):
        for title in (f"2시간 동안 빚어 보니 어땠을까요? {self.a}와 {self.b}", f"머그컵 빚은 날, {self.a}, {self.b}", f"머그컵을 빚어 봤어요 {self.b} 후기",
                      f"구운 컵은 언제 올까요 {self.a}과 {self.b}", f"머그컵 빚은 이야기 | {self.a} {self.b}"):
            self.assertIsNotNone(checks.tacked(title, self.ctx), title)
        for title in (*self.plain, self.fact, f"머그컵 빚은 {self.a}와 {self.b}", f"{self.a}와 {self.b}", f"{self.a}, {self.b} 후기"):
            self.assertIsNone(checks.tacked(title, self.ctx), title)

    def test_short_lists_are_filled_from_one_more_call(self):
        tack = f"물레 앞에 앉아 보니 어땠을까요? {self.a}와 {self.b}"
        got, out, fake = self.titles([self.vague, tack, self.plain[0], self.fact], [self.plain[1], tack, self.vague, self.plain[2]])
        self.assertIn("쓸 수 있는 추천 제목이 2개뿐이에요", fake.calls[1]["messages"][0]["content"].split("<fix>")[1])
        self.assertEqual((len(fake.calls), len(got)), (2, 3))
        self.assertNotIn(checks.SHORT, out["failed"] or "")
        self.assertEqual(got[-1], self.fact)                                            # 질문형은 앞 답의 것을 써요
        self.assertTrue(set(got[:2]) <= set(self.plain))
        self.assertEqual(checks.check_short(answer(title=self.plain[0], more_titles=[*self.plain[1:], self.fact]), self.ctx), [])          # 셋을 채웠으면 다시 부르지 않아요

    def test_a_question_never_becomes_the_first_title(self):
        got, out, fake = self.titles([self.vague, self.fact])
        made = f"{self.a}과 {self.b} 찾는다면, 물빛공방 후기"
        self.assertEqual((len(fake.calls), got), (2, [made, self.fact]))                 # 코드가 만든 보통 제목이 첫째예요 (2026-12-22)
        self.assertEqual(out["click"]["title"]["text"], made)
        # 길이가 맞는 것이 질문형뿐이면 길이가 벗어난 보통 제목을 첫째에 둬요
        asks = [self.fact, f"{self.a}과 {self.b}는 2시간이면 충분할까요?"]
        long = f"{self.a}을 하러 간 날, {self.b}에서 앞치마를 두르고 물레 앞에 나란히 앉아 머그컵을 빚은 이야기"
        self.assertEqual(self.titles([*asks, long])[0][0], long)
        self.assertEqual(checks.offered([{"text": self.fact, "marks": []}]), [])
        none = self.titles([self.vague])[1]["click"]["title"]
        self.assertEqual((none["text"], none["note"]), (made, None))                    # 받은 것을 모두 버려도 하나는 있어요 (2026-12-22)
        fixed = run(Fake(answer(title="", more_titles=[])), guide=GUIDE + "\n제목 형식: [지역] 가게 이름 후기")["click"]["title"]
        self.assertTrue(fixed["locked"])                                                # 가이드가 제목을 정했으면 그 안내 그대로예요


if __name__ == "__main__":
    unittest.main()


class SameMainKeyword(unittest.TestCase):
    """2026-12-08: 초안 제목과 제목 다시 점검이 같은 메인 키워드를 봐요 (draft.title_musts 하나). 지어낸 교재 가이드예요."""

    def test_product_name_is_the_main_keyword_when_nothing_else(self):
        from tests import textbook_case as tb
        ctx = lambda **req: reader.Ctx(tb.CONDITIONS, {"guide_text": tb.GUIDE, **req})
        self.assertEqual(checks.title_musts(ctx(product_name=tb.PRODUCT)), [[tb.PRODUCT]])             # 키워드가 없으면 제품 이름
        self.assertEqual(checks.title_musts(ctx(product_name=tb.PRODUCT, keywords=["우쿨렐레 독학"])), [["우쿨렐레 독학"]])   # 블로거 키워드가 먼저
        self.assertEqual(checks.title_musts(ctx()), [])
        missing = checks.recheck("우쿨렐레 독학 2주 후기", ctx(product_name=tb.PRODUCT))
        self.assertEqual([(x["code"], x["status"]) for x in missing], [("keyword", "hold")])
        self.assertEqual(checks.recheck(f"{tb.PRODUCT} 2주 후기", ctx(product_name=tb.PRODUCT)), [])


class GuideTitleLock1210(unittest.TestCase):
    """2026-12-10 감사: "아래 제목을 그대로 써 주세요"를 못 알아보고, "제목:" 뒤에 넣을 낱말 종류를 적은 줄은 잠갔어요. 가이드는 지어낸 것이에요."""

    def test_a_title_to_copy_locks_but_a_list_of_word_kinds_does_not(self):
        lock = lambda line: reader.locks(conds(), line)["title"]
        for line in ("2. 제목 (아래 제목을 그대로 써 주세요)", "제목은 그대로 써 주세요", "제목: 바람숲 캠핑장 1박 후기", "- 제목 형식: [동네] 솔방울 카페 + 자유 문구"):
            self.assertIsNotNone(lock(line), line)
        for line in ("제목: 가게 이름 + 지역 키워드 중 택 2", "제목: 브랜드 이름, 키워드 하나 골라서", "제목: 매장명과 제목 키워드", "제목 키워드: 시장 백반"):
            self.assertIsNone(lock(line), line)

    def test_a_copied_title_gets_no_recommended_titles_and_no_repeat_notice(self):
        given = "성수 카페 추천 구름정원 카페 루프탑 디저트 후기"
        guide = GUIDE + "\n2. 제목 (아래 제목을 그대로 써 주세요)\n" + given + "\n"
        out = run(Fake(answer(title=given, more_titles=[given + " 사진", given + " 구성", given + "?"])), guide=guide, conditions=conds(given))
        self.assertTrue(out["click"]["title"]["locked"])
        self.assertEqual(out["click"]["titles"], [])
        self.assertNotIn("같은 낱말이 너무 많아서", str(out))


class StuckAndTailKeyword1211b(unittest.TestCase):
    """2026-12-11 카티 결정: 키워드를 이어 붙인 제목(괄호 꼴 포함). 지어낸 가이드예요."""

    def test_a_tail_keyword_comes_off_only_if_the_keywords_still_hold(self):
        musts = [["시장 백반 맛집", "시장 점심 맛집"]]
        one = lambda pick: {"version": "0.4", "conditions": [{"id": "c1", "type": "title_keyword", "label": "제목 키워드", "countable": True,
                                                              "params": {"keywords": musts[0], "pick": pick}, "guide_quote": {"text": "제목 키워드", "start": 0, "end": 6}}]}
        c = one("any")
        self.assertEqual(draft.untack("시장 백반 맛집 찾는다면, 노을빛백반 반찬 여섯 가지 (시장 점심 맛집)", musts, c),
                         "시장 백반 맛집 찾는다면, 노을빛백반 반찬 여섯 가지")
        self.assertEqual(draft.untack("[예시] 시장 백반 맛집 노을빛백반 한 상 후기 | 시장 점심 맛집", musts, c), "[예시] 시장 백반 맛집 노을빛백반 한 상 후기")
        for title in ("노을빛백반 반찬 여섯 가지 (시장 점심 맛집)", "시장 백반 맛집 노을빛백반 후기 (반찬 여섯 가지)"):
            self.assertEqual(draft.untack(title, musts, c), title)              # 하나뿐인 키워드나 키워드가 아닌 괄호는 그대로
        both = "시장 백반 맛집 찾는다면, 노을빛백반 반찬 여섯 가지 (시장 점심 맛집)"
        for cond in (one("both"), one("each"), None):                          # 하나만인지 분명하지 않으면 떼지 않아요 (2026-12-11 카티 결정)
            self.assertEqual(draft.untack(both, musts, cond), both)
        out = run(Fake(answer(title="시장 백반 맛집 찾는다면, 노을빛백반 반찬 여섯 가지 (시장 점심 맛집)")), conditions=c)
        self.assertEqual(out["click"]["titles"][0]["text"], "시장 백반 맛집 찾는다면, 노을빛백반 반찬 여섯 가지")

    def test_side_by_side_keywords_are_asked_again_and_go_to_the_back(self):
        c = conds("시장 백반", "노을빛 점심")
        bad = "시장 백반 노을빛 점심 반찬 여섯 가지 후기"
        good = ["시장 백반 한 상으로 즐긴 노을빛 점심 반찬 여섯 가지", "노을빛 점심이 짧은 날 고른 시장 백반 반찬 여섯 가지"]
        ask = "시장 백반 반찬 여섯 가지는 노을빛 점심에 매일 바뀔까요?"
        fake = Fake(answer(title=bad, more_titles=[good[0], ask]), answer(title=good[1], more_titles=[good[0], ask]))
        out = run(fake, conditions=c)
        self.assertEqual(len(fake.calls), 2)
        self.assertIn("나란히 붙이지", fake.calls[1]["messages"][0]["content"].split("<fix>")[1])
        self.assertNotIn(bad, [t["text"] for t in out["click"]["titles"]])
        still = run(Fake(answer(title=bad, more_titles=[good[0], ask])), conditions=c)
        self.assertEqual([t["text"] for t in still["click"]["titles"]], [good[0], bad, ask])     # 셋 밑이면 빼지 않고 뒤로 (첫째가 초안 제목)


class TitleLength(unittest.TestCase):
    """2026-12-13 카티 결정: 추천 제목이 우리 제목 길이 조언에 걸렸어요. 추천, 처음 초안의 조언, 제목 다시 점검이 같은 범위를 써요. 지어낸 가이드예요."""

    good = ["점심시간이 짧은 직장인도 반찬 여섯 가지를 든든히 먹고 오는 시장 백반 맛집", "매일 아침 새로 무친 반찬 여섯 가지가 한 상에 나오는 시장 백반 맛집 점심",
            "혼자 가도 편하게 앉아서 반찬까지 골고루 먹고 나올 수 있는 시장 백반 맛집", "시장 백반 맛집의 반찬 여섯 가지는 정말 매일 아침 새로 무쳐서 나오는 걸까요?"]
    short = ["시장 백반 맛집 반찬 여섯 가지", "시장 백반 맛집에서 먹은 점심", "점심시간에 가는 시장 백반 맛집", "시장 백반 맛집 반찬은 여섯 가지일까요?"]

    def make(self, *lists, **req):
        fake = Fake(*(answer(title=x[0], more_titles=list(x[1:])) for x in lists))
        out = run(fake, **{"title_length": None, **req})
        return fake, [t["text"] for t in out["click"]["titles"]], out

    def asked(self, call):
        return call["messages"][0]["content"].split("<title_length>\n")[1].split("\n</title_length>")[0]

    def test_the_range_is_asked_and_short_titles_are_asked_again(self):
        goal = draft.title_goal(None, conds("시장 백반 맛집"), GUIDE)
        self.assertTrue(all(draft.title_fits(t, goal) for t in self.good) and not any(draft.title_fits(t, goal) for t in self.short))
        fake, titles, out = self.make(self.short, self.good)
        self.assertIn(f"{goal[0]}~{goal[1]}자", self.asked(fake.calls[0]))
        self.assertIn(f"'{self.short[0]}' {len(self.short[0])}자", fake.calls[1]["messages"][0]["content"].split("<fix>")[1])
        self.assertEqual((len(fake.calls), len(titles), out["failed"]), (2, 3, None))
        self.assertTrue(all(t in self.good for t in titles))
        self.assertEqual(len(self.make(self.good)[0].calls), 1)                        # 범위 안이면 다시 부르지 않아요
        self.assertEqual(len(self.make([*self.good[:2], self.short[1], self.good[3]])[0].calls), 1)   # 넷 가운데 셋이 맞으면 그 셋만 써요

    def test_titles_of_both_answers_are_put_together_and_never_run_out(self):
        fake, titles, out = self.make([self.good[0], *self.short[1:]], [self.good[1], *self.short[:3]])
        self.assertEqual((len(fake.calls), sorted(titles)), (2, sorted(self.good[:2])))      # 맞는 제목이 둘이면 벗어난 제목은 빼요
        fake, titles, out = self.make(self.short, self.short)
        self.assertEqual((len(titles), out["failed"]), (3, None))                      # 모두 벗어나도 추천이 비지 않아요

    def test_the_style_card_length_comes_first(self):
        fake, titles, _ = self.make(self.short, title_length={"min": 15, "max": 30})
        self.assertIn("15~30자", self.asked(fake.calls[0]))
        self.assertEqual((len(fake.calls), len(titles)), (1, 3))
        self.assertIn("17~27자", self.asked(self.make(self.short, title_length={"min": 22, "max": 22})[0].calls[0]))      # 제목이 하나뿐인 카드는 봐주는 만큼 넓혀요

    def test_no_length_when_the_guide_decides_the_title_or_its_length(self):
        for line in ("\n제목은 30자 이내로 써 주세요", "\n- 제목: 25~35자"):
            fake, titles, _ = self.make(self.short, guide=GUIDE + line)
            self.assertIn("가이드가 정했어", self.asked(fake.calls[0]), line)
            self.assertEqual(len(fake.calls), 1, line)
            self.assertEqual(checks.recheck_advice("짧은 제목", reader.Ctx(conds("시장 백반 맛집"), {"guide_text": GUIDE + line})), [], line)
        self.assertIsNotNone(draft.title_goal(None, None, "본문은 1,000자 이상\n제목에 키워드 2개, 본문 80자"))      # 본문 글자 수는 제목 길이가 아니에요
        fixed = GUIDE + "\n제목 형식: [지역] 가게 이름 후기"
        fake = Fake(answer(title="", more_titles=[]))
        run(fake, guide=fixed, title_length=None)
        self.assertNotIn("<title_length>", fake.calls[0]["messages"][0]["content"])
        self.assertEqual(checks.recheck_advice("짧은 제목", reader.Ctx(conds(), {"guide_text": fixed})), [])

    def test_the_recheck_says_the_same_as_the_first_draft(self):
        """처음 초안의 조언과 다시 점검한 조언은 글자까지 같아요. 바꾼 제목이 범위 안이면 조언이 없어요."""
        doc = conds("시장 백반 맛집")
        for size in (None, {"min": 30, "max": 34}):
            for title in (self.short[0], self.good[0], "가" * 75):
                ctx = reader.Ctx(doc, {"guide_text": GUIDE, "title_length": size})
                first = [n["note"] for n in draft.title_notes({"title": title, "blocks": []}, doc, {"title": {"length": size}} if size else None, GUIDE) if n["label"] == "제목 길이"]
                again = [n["note"] for n in checks.recheck_advice(title, ctx) if n["code"] == "length"]
                self.assertEqual(first, again, (size, title))
                self.assertEqual(bool(again), not draft.title_fits(title, ctx.title_goal), (size, title))
        ctx = reader.Ctx(doc, {"guide_text": GUIDE})
        self.assertIn(f"(지금 {len(self.short[1])}자)", checks.recheck_advice(self.short[1], ctx)[0]["note"])


class TackedKeyword1211(unittest.TestCase):
    """2026-12-11: 추천 제목 끝에 메인 키워드를 구분 기호나 끝난 문장 뒤에 덩그러니 붙인 꼴이 나왔어요.
    까닭을 붙여 한 번 다시 부르고, 그래도 그러면 그 제목을 빼요. 지어낸 가이드예요."""

    ctx = reader.Ctx(conds("시장 백반 맛집"), {"guide_text": GUIDE})
    good = ["점심시간이 짧은 직장인의 시장 백반 맛집", "시장 백반 맛집, 반찬 여섯 가지가 매일 바뀔까요?"]

    def test_only_the_narrow_shape_counts(self):
        for title in ("반찬 여섯 가지 매일 새로, 시장 백반 맛집", "점심 한 상 금방 나와요 시장 백반 맛집", "반찬 여섯 가지 | 시장 백반 맛집",
                      "혼밥도 편해요! 시장 백반 맛집", "반찬 여섯 가지 · 시장 백반 맛집"):
            self.assertEqual(checks.tacked(title, self.ctx), "시장 백반 맛집", title)
        for title in ("시장 백반 맛집에서 반찬 여섯 가지 점심", "점심시간이 짧은 직장인의 시장 백반 맛집", "반찬 여섯 가지 시장 백반 맛집",
                      "시장 백반 맛집, 반찬 여섯 가지가 매일 바뀔까요?", "바다 보이는 시장 백반 맛집"):
            self.assertIsNone(checks.tacked(title, self.ctx), title)

    def test_tacked_title_is_asked_again_and_always_dropped(self):
        bad = "반찬이 매일 바뀌어요, 시장 백반 맛집"
        fake = Fake(answer(more_titles=[bad, self.good[1]]), answer(more_titles=["반찬이 매일 바뀌는 시장 백반 맛집", self.good[1]]))
        out = run(fake)
        self.assertEqual(len(fake.calls), 2)
        self.assertIn("이어 붙이지", fake.calls[1]["messages"][0]["content"].split("<fix>")[1])
        self.assertNotIn(bad, [t["text"] for t in out["click"]["titles"]])
        self.assertIsNone(out["failed"])
        # 다시 불러도 그러면 셋 밑으로 줄어도 빼요 (2026-12-17 카티 결정. 전에는 남겼어요. 못 넘은 기준으로 적지 않아요)
        still = Fake(answer(more_titles=[bad, self.good[1]]))
        out = run(still)
        self.assertEqual((len(still.calls), [t["text"] for t in out["click"]["titles"]], out["failed"]), (2, ["시장 백반 맛집에서 반찬 여섯 가지 점심", self.good[1]], None))
        # 넷을 받아 깨끗한 셋이 남으면 다시 부르지 않고 그 제목만 빼요
        four = Fake(answer(more_titles=[bad, self.good[0], self.good[1]]))
        out = run(four)
        self.assertEqual(len(four.calls), 1)
        self.assertNotIn(bad, [t["text"] for t in out["click"]["titles"]])
        self.assertEqual(len(out["click"]["titles"]), 3)


class LivedTitles(unittest.TestCase):
    """답을 넉넉히 적었으면 제목에 적은 경험이 하나 들어요 (2026-12-23 카티 결정)."""
    GUIDE = "흙빛동 공방은 물레 수업을 해요. 주차는 다섯 대까지 할 수 있어요.\n- 제목과 본문에 '흙빛동 공방' 넣기"
    MEMO = ("주말 오전에 다녀왔어요\n동생과 같이 갔어요\n골목이 두 번 꺾여서 간판 보고 찾았어요. 물레를 돌리다가 흙이 튀어서 앞치마를 다시 입었어요.\n"
            "완성한 컵은 받침이 안 휘었어요. " + "선생님이 옆에서 손목을 잡아 주셨어요. " * 8 + "\n석 달 안에 쓰기 시작했어요")
    DOC = {"version": "0.4", "conditions": [{"id": "c1", "type": "title_keyword", "label": "제목 키워드", "countable": True, "params": {"keywords": ["흙빛동 공방"], "pick": "any"}}]}

    def setUp(self):
        self.ctx = reader.Ctx(self.DOC, {"guide_text": self.GUIDE, "memo": self.MEMO, "product_name": "달그락"})
        self.assertTrue(draft.own_words(self.DOC, self.MEMO))

    def told(self, text):
        return own.told(text, own_text.rows_of(self.MEMO, True), ["흙빛동 공방", "달그락"], self.GUIDE)

    def test_a_title_uses_the_words_of_one_answer_in_order(self):
        for ok in ("완성한 컵은 받침이 안 휜 흙빛동 공방", "물레를 돌리다가 흙이 튀어서 앞치마를 다시 입은 흙빛동 공방, 동생과 다녀온 주말 오전 후기", "흙이 튀어서 앞치마를 다시 입은 흙빛동 공방 물레 수업"):
            self.assertTrue(self.told(ok), ok)
        for bad in ("두 번 찾은 흙빛동 공방, 동생과 다녀온 후기",                  # 두 번 꺾인 골목이지 두 번 간 것이 아니에요
                    "간판 보고 앞치마를 입은 흙빛동 공방",                         # 두 답을 섞은 것
                    "앞치마가 귀여웠던 흙빛동 공방, 동생과 다녀온 후기", "받침이 휜 흙빛동 공방 후기", "컵은 받침이 안 휜 흙빛동 공방, 앞치마 흙",
                    "흙이 튀어서 앞치마를 다시 입은 흙빛동 공방, 동생과 후기", "동생과 다녀온 흙빛동 공방 후기"):
            self.assertFalse(self.told(bad), bad)

    def test_doubled_words_shop_facts_and_a_wrong_period_are_not_recommended(self):
        for bad in ("앞치마 입고 간 흙빛동 공방 후기 이야기", "흙빛동 공방, 주차 다섯 대까지", "흙빛동 공방 컵 석 달 써 보니"):
            self.assertTrue(checks.dull(bad, self.ctx), bad)
        self.assertIsNone(checks.dull("물레 돌리다가 흙이 튀어서 앞치마를 다시 입은 흙빛동 공방 후기", self.ctx))
        few = reader.Ctx(self.DOC, {"guide_text": self.GUIDE, "memo": "동생과 같이 갔어요"})
        self.assertIsNone(checks.dull("흙빛동 공방, 주차 다섯 대까지", few))                 # 답이 적으면 전과 같아요

    def test_only_what_was_told_is_recommended(self):
        guide = self.GUIDE + "\n- 유약은 48가지 가운데 직접 고르실 수 있어요. 수업은 90분이에요."
        memo = self.MEMO + "\n동생이 졸다가 웃었어요. 문을 열어 두면 덜 답답하다고 하셨어요. 컵을 떨어뜨릴 뻔했어요. 키가 작아서 발판을 놨어요. 유약은 파란색으로 골랐어요."
        ctx = reader.Ctx(self.DOC, {"guide_text": guide, "memo": memo, "product_name": "달그락"})
        good = ("완성한 컵은 받침이 안 휜 흙빛동 공방, 동생과 다녀온 주말 오전 후기", "흙빛동 공방 물레 수업 후기", "흙빛동 공방 수업은 몇 분일까요?")
        bad = ("48가지 유약을 직접 맡아 고른 흙빛동 공방",                     # 답보다 센 말
               "키 작은 사람도 선반까지 닦은 흙빛동 공방", "졸다가 웃은 흙빛동 공방",      # 답에 없는 행동, 동생이 한 일
               "문을 열어 둔 흙빛동 공방", "컵을 떨어뜨린 흙빛동 공방",                    # 안 한 일
               "흙빛동 공방 손이 덜 가요", "흙빛동 공방, 물레 직접 써 본 후기 48가지")
        for t in good:
            self.assertTrue(own.fair(t, ctx), t)
        for t in bad:
            self.assertFalse(own.fair(t, ctx), t)
        got = checks.build({"title": bad[0], "more_titles": [good[0], *bad[1:3]]}, ctx)["titles"]
        self.assertEqual([t["text"] for t in got], [good[0]])
        made = checks.build({"title": bad[0], "more_titles": list(bad[1:4])}, ctx)["titles"]      # 하나도 안 남으면 이름, 키워드, 고른 때와 사람으로만
        self.assertEqual([t["text"] for t in made], ["흙빛동 공방 찾는다면, 주말 오전 동생과 다녀온 달그락 후기"])

    def test_what_someone_else_did_is_not_told_as_the_bloggers(self):
        memo = self.MEMO + ("\n동기가 흙을 더 사겠다고 했는데 팔이 떨려서 컵을 떨어뜨렸어요. 선배는 옆에서 유약을 세 번 발랐어요. 뒤에서 보던 초등학생이 손 말고 발로 돌리라고 알려 줬어요. "
                            "운동을 시작한 동기를 떠올리면서 접시를 두 장 구웠어요.")
        ctx = reader.Ctx(self.DOC, {"guide_text": self.GUIDE, "memo": memo, "product_name": "달그락"})
        for bad in ("팔이 떨려서 컵을 떨어뜨린 흙빛동 공방, 동생과 다녀온 주말 오전 후기", "옆에서 유약을 세 번 바른 흙빛동 공방", "발로 돌리라고 알려 준 흙빛동 공방"):
            self.assertFalse(own.fair(bad, ctx), bad)
        self.assertTrue(own.fair("선배는 옆에서 유약을 세 번 바른 흙빛동 공방", ctx))                 # 누가 했는지 있으면 괜찮아요
        self.assertTrue(own.fair("접시를 두 장 구운 흙빛동 공방", ctx))                               # 까닭이라는 뜻의 동기는 사람이 아니에요

    def test_the_keyword_comes_first_and_the_scene_keeps_its_meaning(self):
        """검사를 지난 제목의 차례만 바꿔요: "키워드 이름, 장면" (2026-12-24 카티 결정)."""
        guide = ("[매장 소개] 솔길동 다과점은 유과와 식혜를 파는 가게예요. 꿀유과 4,000원, 매실차 5,000원, 단호박식혜 4,500원. 체험단은 매장에 방문해 드시고 후기를 써 주세요.\n- 제목과 본문에 '솔길동 다과점' 넣기")
        memo = ("토요일 오후에 다녀왔어요\n누나와 같이 갔어요\n문 앞에 나무 말이 나란히 서 있었어요. 매실차는 잔 밑에 자갈이 깔려 있었어요. 단호박식혜는 다 팔려서 못 샀어요. 꿀유과는 통깨가 빼곡하게 붙어 있었어요. 매실차를 얼음까지 싹싹 비웠어요. 식혜를 저어 보니 잣이 가득 차 있었어요.\n"
                "누나가 창가에서 엽서를 한 장 썼어요. 돌아오는 버스에서 누나가 유과 봉지를 안고 잠들었어요.\n" + "벽에는 떡살이 가득 걸려 있었어요. " * 6 + "\n혼자 책 읽기 좋아하는 사람에게 추천해요")
        doc = {"version": "0.4", "conditions": [{"id": "c1", "type": "title_keyword", "label": "제목 키워드", "countable": True, "params": {"keywords": ["솔길동 다과점"], "pick": "any"}}]}
        ctx = reader.Ctx(doc, {"guide_text": guide, "memo": memo, "product_name": "다과점 달소반"})
        self.assertTrue(draft.own_words(doc, memo))
        turn = lambda *titles: [t["text"] for t in own.turned([{"text": t, "marks": []} for t in titles], {}, ctx)]
        for before, after in (("매실차는 잔 밑에 자갈이 깔려 있던 솔길동 다과점, 누나와 다녀온 토요일 오후 후기", "솔길동 다과점 달소반, 잔 밑에 자갈이 깔려 있던 매실차, 누나와 다녀온 토요일 오후"),
                              ("통깨가 빼곡하게 붙어 있던 솔길동 다과점, 누나와 다녀온 토요일 오후 후기", "솔길동 다과점 달소반, 통깨가 빼곡하게 붙어 있던 꿀유과, 누나와 다녀온 토요일 오후"),
                              ("잣이 가득 차 있던 솔길동 다과점, 누나와 다녀온 토요일 오후 후기", "솔길동 다과점 달소반, 잣이 가득 차 있던 식혜, 누나와 다녀온 토요일 오후"),
                              ("문 앞에 나무 말이 나란히 서 있던 솔길동 다과점, 누나와 다녀온 토요일 오후 후기", "솔길동 다과점 달소반, 문 앞에 나무 말이 나란히 서 있던 곳, 누나와 다녀온 토요일 오후"),
                              ("누나가 창가에서 엽서를 한 장 쓴 솔길동 다과점, 누나와 다녀온 토요일 오후 후기", None)):                  # "누나"가 두 번이라도 누가 했는지는 빼지 않아요
            self.assertTrue(own.fair(before, ctx), before)
            got = turn(before)[0]
            self.assertEqual(got, after) if after else self.assertIn("누나가 창가에서 엽서를 한 장 쓴", got)
        self.assertEqual(turn("누나가 창가에서 엽서를 한 장 쓴 솔길동 다과점 후기"), ["솔길동 다과점 달소반, 누나가 창가에서 엽서를 한 장 쓴 토요일 오후"])      # 짧으면 언제나 누구를 붙여요
        self.assertIsNone(own_text.advice("사장님께 추천받은 유과를 골랐어요"))                               # 추천받은 것은 겪은 일이에요
        away = "돌아오는 버스에서 누나가 유과 봉지를 안고 잠든 솔길동 다과점, 토요일 오후 꿀유과 후기"
        self.assertEqual(turn(away), [away])                                                                     # 그 장소에서 일어난 일이 아니면 그대로예요
        three = turn(away, *(f"{x} 솔길동 다과점, 누나와 다녀온 토요일 오후 후기" for x in ("문 앞에 나무 말이 나란히 서 있던", "벽에는 떡살이 가득 걸려 있던")))
        self.assertTrue(three[0].startswith("솔길동 다과점 달소반, ") and three[-1] == away, three)              # 키워드가 앞에 있는 것이 1번
        for t in three[:-1]:
            self.assertFalse([n for n in draft.title_shape_notes(t, doc, "다과점 달소반", guide) if "붙은" in n["label"]], t)
        for bad in ("혼자 책 읽기 좋은 솔길동 다과점, 누나와 다녀온 토요일 오후 후기", "솔길동 다과점, 책 읽기 좋아하는 사람 후기"):      # 추천할 사람 줄의 낱말
            self.assertFalse(own.fair(bad, ctx) or own.told(bad, own_text.rows_of(memo, True), ["솔길동 다과점"], guide), bad)
        # 답에 적은 가족은 써도 돼요. 답에 없는 사람과, 그 사람이 하지 않은 일은 막아요
        good = "문 앞에 나무 말이 나란히 서 있던 솔길동 다과점, 누나와 다녀온 토요일 오후 후기"
        got = [t["text"] for t in checks.build({"title": good, "more_titles": ["누나가 써본 솔길동 다과점, 토요일 오후 후기", good.replace("누나", "이모부와 할머니"), "단호박식혜는 다 팔려서 못 산 솔길동 다과점, 누나와 다녀온 토요일 오후 후기"]}, ctx)["titles"]]
        self.assertEqual(got, ["솔길동 다과점 달소반, 문 앞에 나무 말이 나란히 서 있던 곳, 누나와 다녀온 토요일 오후"])      # 마지막 것은 아쉬운 장면이라 빼요
        self.assertEqual((checks.stranger("누나와 간 곳", ctx), checks.stranger("할머니와 간 곳", ctx)), (None, "할머니"))
        few = reader.Ctx(doc, {"guide_text": guide, "memo": "누나와 같이 갔어요"})
        self.assertEqual(checks.stranger("누나와 간 곳", few), "누나")                                          # 답을 적게 적었으면 전과 같아요

    def test_food_ends_with_its_name_and_a_product_with_how_long(self):
        """"곳"은 그 장소에서 일어난 일일 때만. 음식 이야기는 음식 이름으로, 제품은 쓰기 시작한 때로 끝내요 (2026-12-24 카티 결정)."""
        def turn(keyword, name, guide, memo, title, extra=(), industry=("카페·디저트", "visit")):
            doc = {"version": "0.6", "industry": {"kind": industry[0], "meet": industry[1], "by": "ai"}, "conditions": [{"id": "c1", "type": "title_keyword", "label": "제목 키워드", "countable": True, "params": {"keywords": [keyword], "pick": "any"}}, *extra]}
            ctx = reader.Ctx(doc, {"guide_text": guide, "memo": memo, "product_name": name})
            self.assertTrue(draft.own_words(doc, memo))
            return own.turned([{"text": title, "marks": []}], {}, ctx)[0]["text"]
        guide = "솔길동 카페는 음료와 빵을 파는 카페예요. 매장에 방문해 드시고 후기를 써 주세요.\n- 살구 타르트 6,000원, 보리 라떼 5,500원, 매실차(4,000원)\n- 제목과 본문에 '솔길동 카페' 넣기"
        memo = ("일요일 낮에 다녀왔어요\n동생과 같이 갔어요\n살구타르트를 잘랐는데 살구가 층층이 쌓여 있었어요.\n보리 라떼와 매실차를 시켰어요. 크림이 컵 밖으로 흘렀어요.\n" + "창가 화분에 이름표가 붙어 있었어요. " * 14)
        cafe = lambda scene, extra=(): turn("솔길동 카페", "토닥 베이커리 카페", guide, memo, f"{scene} 솔길동 카페, 동생과 다녀온 일요일 낮 후기", extra)
        self.assertEqual(cafe("살구가 층층이 쌓여 있던"), "솔길동 카페 토닥 베이커리, 살구가 층층이 쌓여 있던 타르트, 동생과 다녀온 일요일 낮")
        self.assertEqual(cafe("크림이 컵 밖으로 흐른"), "크림이 컵 밖으로 흐른 솔길동 카페, 동생과 다녀온 일요일 낮 후기")      # 어느 메뉴인지 몰라서 그대로
        exact = {"id": "c2", "type": "exact_phrase", "label": "가게 이름 표기", "countable": True, "params": {"allowed": "토닥 베이커리 카페"}}
        self.assertTrue(cafe("창가 화분에 이름표가 붙어 있던", [exact]).startswith("솔길동 카페 토닥 베이커리 카페, 창가 화분에"))      # 가이드가 이름을 그대로 넣으라고 했으면 빼지 않아요
        guide = "[배송형 체험단]\n제품명: 도톰 매트\n- 두께 2cm\n- 제목과 본문에 '접이식 요가매트' 넣기"
        for told, want in (("한 달 안에 쓰기 시작했어요", "한 달 후기"), ("일주일 안에 쓰기 시작했어요", "일주일 후기"), ("한 달 넘게 써 봤어요", "매트"), ("오늘 처음 써 봤어요", "매트"), ("쓰기 시작한 때: 지난가을", "매트")):      # 장면 뒤에 바로 붙지 않는 때는 쓰지 않고 물건 이름으로 끝내요
            memo = f"{told}\n이모와 같이 썼어요\n돌돌 접으니 안방 옷장 맨 아래 서랍에 쏙 들어갔어요. 바닥에 두면 밀리지 않았어요. 전에는 매트가 자꾸 말려서 책으로 눌렀는데 이건 바로 펴졌어요.\n아쉬운 건 냄새예요. 베란다에 이틀 걸어 뒀어요.\n" + "물걸레로 닦으니 금방 말랐어요. " * 16
            self.assertEqual(turn("접이식 요가매트", "도톰 매트", guide, memo, "돌돌 접으니 안방 옷장 맨 아래 서랍에 쏙 들어간 접이식 요가매트, 도톰 매트 후기", industry=("생활·리빙", "ship")), f"접이식 요가매트 도톰, 돌돌 접으니 안방 옷장 맨 아래 서랍에 쏙 들어간 {want}")
        ctx = reader.Ctx({"version": "0.4", "conditions": []}, {"guide_text": guide, "memo": memo, "product_name": "도톰 매트"})
        self.assertTrue(own.fair("접으니 안방 옷장 맨 아래 서랍에 쏙 들어간 도톰 매트 후기", ctx))
        for bad in ("매트가 자꾸 말려서 책으로 누른 도톰 매트 후기", "베란다에 이틀 걸어 둔 도톰 매트 후기"):      # 전에 쓰던 것 이야기와 아쉬운 점 칸에 이어 적은 말
            self.assertFalse(own.fair(bad, ctx), bad)

    def test_a_title_names_everyone_or_no_one_and_no_dish_from_the_complaints(self):
        """같이 간 사람이 여럿이면 다 쓰거나 빼고, 아쉬운 점에만 나온 메뉴는 붙이지 않아요 (2026-12-24 카티 결정)."""
        guide = "솔길동 카페는 음료와 빵을 파는 카페예요.\n- 살구 타르트 6,000원, 보리 라떼 5,500원, 매실차(4,000원)\n- 제목과 본문에 '솔길동 카페' 넣기"
        doc = {"version": "0.4", "conditions": [{"id": "c1", "type": "title_keyword", "label": "제목 키워드", "countable": True, "params": {"keywords": ["솔길동 카페"], "pick": "any"}}]}
        def fair(title, who):
            memo = (f"일요일 낮에 다녀왔어요\n{who} 같이 갔어요\n종이 울리자 조카가 손뼉을 쳤어요. 창가 화분에 이름표가 붙어 있었어요.\n살구 타르트는 층층이 쌓여 있었어요. 매실차는 다 팔려서 못 마셨어요.\n"
                    "아쉬운 건 보리 라떼가 늦게 나온 점이었어요.\n" + "창밖으로 기차가 지나갔어요. " * 12)
            return own.fair(title, reader.Ctx(doc, {"guide_text": guide, "memo": memo, "product_name": "토닥 베이커리"}))
        scene = "창가 화분에 이름표가 붙어 있던 솔길동 카페"
        for who in ("이모와 조카와", "이모, 조카와", "이모 조카와"):
            self.assertTrue(fair(f"{scene}, 이모와 조카와 다녀온 일요일 낮 후기", who), who)
            self.assertTrue(fair(f"{scene}, 일요일 낮 살구 타르트 후기", who), who)
            self.assertTrue(fair("종이 울리자 조카가 손뼉을 친 솔길동 카페, 일요일 낮 후기", who), who)                # 그 사람이 한 일은 괜찮아요
            for tail in ("조카와 다녀온 일요일 낮 후기", "이모와 살구 타르트 후기", "일요일 낮 보리 라떼 후기", "일요일 낮 매실차 후기"):
                self.assertFalse(fair(f"{scene}, {tail}", who), (who, tail))
        self.assertTrue(fair(f"{scene}, 조카와 다녀온 일요일 낮 후기", "조카와"))
        self.assertTrue(fair(f"{scene}, 사촌 동생과 다녀온 일요일 낮 후기", "사촌 동생과"))

    def test_a_keyword_and_a_shop_name_are_not_stuck_keywords(self):
        doc = {"version": "0.4", "conditions": [{"id": "c1", "type": "title_keyword", "label": "제목 키워드", "countable": True, "params": {"keywords": ["흙빛동 공방", "물레 체험"], "pick": "all"}}]}
        stuck = lambda t, name="달그락": any("붙은" in n["label"] for n in draft.title_shape_notes(t, doc, name))
        self.assertFalse(stuck("흙빛동 공방 달그락, 앞치마를 다시 입은 곳"))
        self.assertTrue(stuck("흙빛동 공방 물레 체험, 앞치마를 다시 입은 곳"))
        self.assertTrue(stuck("흙빛동 공방 물레 체험 달그락, 앞치마를 다시 입은 곳"))
        self.assertTrue(stuck("흙빛동 공방 물레 체험, 앞치마를 다시 입은 곳", "물레 체험"))           # 이름이 키워드이기도 하면 키워드 둘이에요

    def test_titles_from_the_answers_come_first_and_the_engine_keeps_one_question(self):
        data = {"title": "흙빛동 공방 가는 길", "more_titles": ["흙빛동 공방 주차는 몇 대까지 될까요?", "흙빛동 공방 물레 수업"]}
        got = checks.titles_of(own.put_first(data, ["앞치마를 다시 입은 흙빛동 공방"]))
        self.assertEqual(got, ["앞치마를 다시 입은 흙빛동 공방", "흙빛동 공방 주차는 몇 대까지 될까요?", "흙빛동 공방 가는 길", "흙빛동 공방 물레 수업"])
        self.assertEqual(own.put_first(data, []), data)
