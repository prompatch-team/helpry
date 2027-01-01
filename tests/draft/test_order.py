"""지어낸 [예시]의 차례, 추천할 사람 한 번, 메뉴 이름과 되풀이, 센 수, 모자란 만큼 채우기 (2026-12-30 카티 결정). 글과 가이드는 모두 지어냈어요. AI API를 부르지 않아요."""

import json
import time
import unittest
from unittest import mock

from packages.draft import draft, order, own, short

part = lambda text, by="example": {"text": ("[예시] " if by == "example" else "") + text, "from": [by], "example": by == "example"}
post = lambda *paragraphs: {"title": "", "blocks": [{"kind": "text", "text": " ".join(p["text"] for p in ps), "parts": list(ps)} for ps in paragraphs]}
texts = lambda d: [draft.unmark(p["text"]) for b in d["blocks"] for p in b.get("parts") or []]
SAID = ["금요일에 다녀왔어요.", "호두죽을 시켰어요.", "그릇 뚜껑을 여니까 김이 났어요.", "죽을 한 숟갈 떠먹으니 고소했어요.", "주차장은 넓었어요."]
ROWS = own.rows_of("\n".join(SAID), False)


class Order(unittest.TestCase):
    def sort(self, *made, said=SAID, rows=ROWS, kind="visit"):
        """맨 뒤 답 앞에 놓인 [예시]들을 옮긴 글과, 뺀 문장."""
        d = post(*([part(s, "memo")] for s in said[:-1]), *([part(s)] for s in made), [part(said[-1], "memo")])
        gone = order.in_order(d, rows, kind)
        return texts(d), gone

    def test_waiting_and_serving_come_before_the_first_look(self):
        got, gone = self.sort("기다리는 동안 창밖을 봤어요.", "주문하기 전에 메뉴를 한참 훑어봤어요.", "죽이 상에 놓였을 때 그릇이 묵직해 보였어요.")
        at = got.index
        self.assertLess(at("주문하기 전에 메뉴를 한참 훑어봤어요."), at(SAID[1]))
        self.assertLess(at(SAID[1]), at("기다리는 동안 창밖을 봤어요."))
        self.assertLess(at("기다리는 동안 창밖을 봤어요."), at("죽이 상에 놓였을 때 그릇이 묵직해 보였어요."))
        self.assertLess(at("죽이 상에 놓였을 때 그릇이 묵직해 보였어요."), at(SAID[2]))
        self.assertEqual(gone, [])
        self.assertEqual([s for s in got if s in SAID], SAID)          # 답의 차례는 그대로예요

    def test_deciding_mixing_and_leaving_have_their_time(self):
        said = ["금요일에 다녀왔어요.", "국수를 시켰어요.", "첫 입은 심심했어요.", "김가루가 많았어요.", "양은 혼자 먹기에 맞았어요."]
        got, _ = self.sort("대표 메뉴라서 국수를 먹어 보기로 했어요.", "젓가락으로 면을 조심스럽게 비볐어요.", "가게를 나서면서 다음에는 점심에 와 보고 싶다는 생각이 들었어요.", said=said, rows=own.rows_of("\n".join(said), False))
        self.assertLess(got.index("대표 메뉴라서 국수를 먹어 보기로 했어요."), got.index(said[2]))
        self.assertLess(got.index("젓가락으로 면을 조심스럽게 비볐어요."), got.index(said[2]))
        self.assertEqual(got[-1], "가게를 나서면서 다음에는 점심에 와 보고 싶다는 생각이 들었어요.")

    def test_the_box_is_opened_before_the_thing_is_used(self):
        said = ["2주 동안 써 봤어요.", "허리가 뻐근해서 등받이를 골랐어요.", "의자에 끈으로 묶어 뒀어요.", "덮개는 손으로 빨았어요.", "운전할 때도 써요."]
        got, _ = self.sort("상자를 열고 꺼냈을 때 생각보다 얇아 보였어요.", said=said, rows=own.rows_of("\n".join(said), False, "goods"), kind="goods")
        self.assertEqual(got.index("상자를 열고 꺼냈을 때 생각보다 얇아 보였어요."), 2)

    def test_the_morning_comes_after_the_night(self):
        said = ["주말에 묵었어요.", "도착하자마자 창문을 열었어요.", "밤에 책을 읽다가 잤어요.", "베개가 낮았어요.", "수건은 두 장이었어요."]
        got, _ = self.sort("다음 날 아침에는 일찍 눈을 떴어요.", "체크인을 하고 신발을 벗었어요.", said=said, rows=own.rows_of("\n".join(said), False, "stay"), kind="stay")
        self.assertLess(got.index("체크인을 하고 신발을 벗었어요."), got.index(said[2]))
        self.assertLess(got.index(said[2]), got.index("다음 날 아침에는 일찍 눈을 떴어요."))

    def test_a_wait_with_no_place_is_dropped(self):
        said = ["금요일에 다녀왔어요.", "죽을 한 숟갈 떠먹으니 고소했어요. 끝까지 씹는 맛이 있었어요.", "주차장은 넓었어요."]
        d = post([part(said[0], "memo"), part("호두죽을 다 먹었어요.", "memo")], [part("죽을 한 숟갈 떠먹으니 고소했어요.", "memo")], [part("끝까지 씹는 맛이 있었어요.", "memo")], [part("음식이 나오면 먼저 냄새를 맡아 보기로 했어요.")], [part(said[2], "memo")])
        order.in_order(d, own.rows_of("\n".join(said), False), "visit")
        self.assertLess(texts(d).index("음식이 나오면 먼저 냄새를 맡아 보기로 했어요."), 3)      # 첫 숟갈보다 앞으로
        d["blocks"][0:2] = post([part(said[0], "memo")], [part("죽을 한 숟갈 떠먹으니 고소했어요.", "memo"), part("기다리는 동안 창밖을 봤어요.")])["blocks"]
        order.in_order(d, own.rows_of("\n".join(said), False), "visit")
        self.assertLess(texts(d).index("기다리는 동안 창밖을 봤어요."), texts(d).index("죽을 한 숟갈 떠먹으니 고소했어요."))

        mixed = ["금요일에 다녀왔어요.", "죽을 한 숟갈 떠먹으니 고소했어요.", "호두죽을 시켰어요.", "주문은 기계로 했어요.", "형은 단팥죽을 골랐어요.", "주차장은 넓었어요."]
        got, gone = self.sort("기다리는 동안 창밖을 봤어요.", said=mixed, rows=own.rows_of("\n".join(mixed), False))      # 답의 때가 뒤섞여 어디에 둬도 어긋나면 빼요
        self.assertEqual((got, gone), (mixed, ["기다리는 동안 창밖을 봤어요."]))

    def test_a_description_or_a_tip_has_no_time(self):
        for text in ("그릇은 두툼한 도자기예요.", "메뉴를 고를 때는 양을 먼저 보면 돼요."):
            d = post([part(SAID[0], "memo")], *([part(s, "memo")] for s in SAID[1:]), [part(text)], [part("또 올 것 같아요.", "memo")])
            was = texts(d)
            self.assertEqual((order.in_order(d, ROWS, "visit"), texts(d)), ([], was))

    def test_nothing_is_tasted_right_after_it_was_not_eaten(self):
        d = post([part(SAID[0], "memo")], [part("호두죽은 형이 다 먹어서 저는 못 먹었어요.", "memo")], [part("고소한 맛이 오래 남았어요."), part("창밖을 한참 봤어요.")], [part("단팥 빙수를 시켰어요.", "memo"), part("씹는 맛이 좋았어요.")])
        self.assertEqual(order.not_tasted(d), ["고소한 맛이 오래 남았어요."])
        self.assertIn("씹는 맛이 좋았어요.", texts(d))

    def test_whom_it_suits_is_said_once(self):
        two = [part("조용한 곳을 찾는 사람에게는 잘 맞을 것 같아요."), part("혼자 오는 사람이라면 편하게 즐길 만해요.")]
        d = post([part(SAID[0], "memo")], [part("부모님과 가기 좋은 집 같아요.", "memo")], [dict(p) for p in two])
        self.assertEqual(len(order.one_whom(d)), 2)                    # 답이 말했으면 [예시]는 모두 빼요
        self.assertEqual(texts(d), [SAID[0], "부모님과 가기 좋은 집 같아요."])
        d = post([part(SAID[0], "memo")], [dict(p) for p in two])
        self.assertEqual(len(order.one_whom(d)), 1)
        self.assertEqual(texts(d)[-1], draft.unmark(two[1]["text"]))
        d = post([part(SAID[0], "memo")], [part("다음에는 단팥 빙수를 먹어 보고 싶어요.")], [part(SAID[1], "memo")], [part("다음에 오면 창가에 앉아 볼 생각이에요.")])
        self.assertEqual(order.one_whom(d), ["다음에는 단팥 빙수를 먹어 보고 싶어요."])      # "다음에는"도 한 번만
        self.assertIsNone(order.WHOM.search("다른 사람들은 창가에 앉아 있었어요."))

    def test_long_text_is_quick(self):
        for text in ("사람은 " * 6000, "다음에 " * 6000, "사진으로 보 " * 4000, "저처럼 " * 6000, "음식이 " * 6000, "미리" * 9000, "가" * 20000):
            start = time.perf_counter()
            for kind in ("visit", "stay", "goods"):
                order.when(text, kind)
            self.assertLess(time.perf_counter() - start, 2, text[:6])


class Names(unittest.TestCase):
    GUIDE = "- 호두죽 8,000원\n- 단팥 빙수 9,000원"
    SAID = "호두죽을 시켰고 바닥까지 긁어 먹었어요\n단팥 빙수는 안 시켰어요"

    def kept(self, *made):
        now = post([part("호두죽을 시켰고 바닥까지 긁어 먹었어요.", "memo")])["blocks"]
        new = post(*([part(s)] for s in made))["blocks"]
        draft.sift(new, now, self.SAID, "", {"conditions": []}, guide_text=self.GUIDE)
        return [draft.unmark(p["text"]) for b in new for p in b["parts"]]

    def test_the_same_menu_name_is_not_the_same_story(self):
        self.assertEqual(self.kept("호두죽부터 먹어 보기로 했어요."), ["호두죽부터 먹어 보기로 했어요."])
        self.assertEqual(self.kept("호두가 씹히는 죽이라서 숟가락을 크게 떴어요."), ["호두가 씹히는 죽이라서 숟가락을 크게 떴어요."])      # 이름의 조각
        self.assertEqual(self.kept("호두죽을 바닥까지 싹싹 긁어 먹었어요."), [])      # 이름을 뺀 나머지가 겹치면 되풀이예요

    def test_the_same_smell_is_told_once(self):
        self.assertTrue(short.clashes("그릇이 놓이자 참기름 향부터 올라와서 숨을 들이마셨어요.", own.rows_of("섞기 전에 참기름 냄새가 났음", False), [], set()))
        self.assertFalse(short.clashes("문 앞에서 호두 향이 은은하게 났어요.", own.rows_of("섞기 전에 참기름 냄새가 났음", False), [], set()))

    def test_a_menu_that_was_not_ordered_stays_out(self):
        self.assertEqual(self.kept("단팥 빙수를 한 숟갈 떠서 천천히 녹여 봤어요."), [])

    def test_other_people_hearsay_and_new_numbers_stay_out(self):
        self.assertEqual(self.kept("안쪽까지 사람들이 많았어요.", "다들 느긋하게 걷는 분위기였어요.", "가게가 북적여서 조금 놀랐어요.", "새벽에 끓인다는 말을 듣고 더 궁금해졌어요.", "7시쯤 느긋하게 나왔어요."), [])
        self.assertEqual(self.kept("8,000원이면 어떤 그릇에 담길지 궁금했어요."), ["8,000원이면 어떤 그릇에 담길지 궁금했어요."])      # 가이드에 있는 숫자

    def test_a_press_guide_still_takes_no_past_story(self):
        for kind, left in (("기자단", 0), ("방문형", 1)):
            new = post([part("창가에 앉아 창밖을 봤어요.")])["blocks"]
            draft.sift(new, post([part("가게는 1층이에요.", "guide")])["blocks"], None, "", {"campaign_type": kind, "conditions": []}, guide_text=self.GUIDE)
            self.assertEqual(sum(len(b["parts"]) for b in new), left, kind)

    def test_a_taste_that_was_denied_stays_out(self):
        rows = own.rows_of("국물은 안 매웠어요", False)
        self.assertTrue(short.opposite_state("국물이 얼큰해서 땀이 났어요.", rows))
        self.assertFalse(short.opposite_state("국물이 맵지 않아서 끝까지 떠먹었어요.", rows))

    def test_a_faint_taste_does_not_mean_it_was_not_had(self):
        rows = own.rows_of("거품이 많아서 처음에는 귤 맛이 거의 안 났음\n귤차는 두 잔 마셨음", False)
        self.assertEqual(short.undone_things(rows), set())
        self.assertTrue(short.opposite_state("첫 모금부터 귤 맛이 또렷했어요.", rows))
        self.assertTrue(short.opposite_state("귤은 생각보다 진한 편이었어요.", rows))
        self.assertFalse(short.opposite_state("귤차를 천천히 저어 봤어요.", rows))
        self.assertIn("귤차", short.undone_things(own.rows_of("귤차는 안 마셨음", False)))      # 안 마셨다는 답은 그대로 막아요


class Parts(unittest.TestCase):
    def test_the_fill_is_told_the_center_and_no_photo_names(self):
        told = "\n".join(draft.center_parts({"industry": {"kind": "음식점", "meet": "visit"}}, {"layout": [{"part": "총평"}, {"part": "주문"}, {"part": "대표 메뉴"}]}))
        self.assertIn("<center>\n대표 메뉴", told)
        self.assertIn("<others>\n주문", told)
        self.assertNotIn("총평", told)
        for line in ("이름: 종이배 문구점", "제품명 : 물결 등받이"):
            self.assertTrue(draft.TOPIC_LINE.fullmatch(line), line)


class Kept(unittest.TestCase):
    def test_no_made_up_line_between_an_answer_and_the_one_that_points_at_it(self):
        rows = own.rows_of("숟가락 두 개를 받아서 나눠 먹었음\n죽 가장자리가 누룽지처럼 바삭했음. 이게 제일 기억에 남음", False)
        joined = "숟가락 두 개를 받아서 나눠 먹었는데 죽 가장자리가 누룽지처럼 바삭했어요."
        self.assertTrue(short.same_story(joined, "이게 제일 기억에 남아요.", rows))
        d = post([part("금요일에 다녀왔어요.", "memo")], [part("다 먹고 나서 그릇을 들여다봤어요.")], [part(joined, "memo")], [part("이게 제일 기억에 남아요.", "memo")], [part("창가에 앉았어요.", "memo")])
        order.in_order(d, rows, "visit")
        got = texts(d)
        self.assertEqual(got.index("이게 제일 기억에 남아요."), got.index(joined) + 1)

    def test_a_fact_already_told_is_not_repeated_as_an_example(self):
        d = post([part("색은 살구색과 회색 두 가지 가운데 고를 수 있어요.")], [part("종이등 색은 살구색, 회색이에요.", "guide")], [part("살구색과 회색 사이에서 한참 고민했어요.")])
        self.assertEqual(order.told_facts(d, ["종이등"]), ["색은 살구색과 회색 두 가지 가운데 고를 수 있어요."])
        self.assertEqual(texts(d), ["종이등 색은 살구색, 회색이에요.", "살구색과 회색 사이에서 한참 고민했어요."])


class Numbers(unittest.TestCase):
    clash = lambda self, text, said: short.clashes(text, own.rows_of(said, False), [], set(), False)

    def test_small_everyday_numbers_are_not_a_different_count(self):
        for text, said in (("한 입 먹고 그릇을 다시 들여다봤어요.", "둘이서 두 시간 동안 먹었음"), ("한 번 더 먹어 봤어요.", "두 번 먹었음"), ("한 조각씩 떼어 먹었어요.", "떡을 세 조각 먹었음"),
                           ("몇 장 찍고 먹었어요.", "사진을 세 장 찍었음"), ("첫 입부터 고소했어요.", "두 번째 입부터 간이 맞았음"), ("한 모금 마시고 내려놨어요.", "한 시간 동안 마셨음")):
            self.assertFalse(self.clash(text, said), text)

    def test_the_same_unit_with_another_number_is_out(self):
        for text, said in (("세 시간 있었어요.", "두 시간 있었음"), ("셋이서 갔어요.", "둘이 갔음"), ("사흘 동안 써 봤어요.", "열흘 동안 써 봤음"), ("충전은 한 번만 했어요.", "충전은 두 번 했음"),
                           ("떡을 세 개 먹었어요.", "떡을 두 개 먹었음"), ("죽이 나올 때까지 30분 걸렸어요.", "죽이 나올 때까지 20분 걸렸음")):
            self.assertTrue(self.clash(text, said), text)

    def test_only_everyday_words_or_a_menu_name_in_common_is_another_scene(self):
        for a, b in (("다음에는 다른 메뉴도 시켜 보고 싶다는 생각이 들었어요.", "접시가 넓어서 한참 봐야겠다는 생각이 들었어요."), ("호두 단팥죽은 숟가락으로 저어 식혔어요.", "호두 단팥죽은 껍질이 씹혔고 뒷맛이 길었어요.")):
            self.assertFalse(short.alike(a, b, ["호두단팥죽"]), a)
        self.assertTrue(short.alike("처음 가는 곳이라 대표 메뉴부터 시켜 보자는 생각이 들었어요.", "처음 오는 가게라서 대표 메뉴부터 시켜 봐야겠다는 생각이 들었어요."))


class SafetyNet(unittest.TestCase):
    GUIDE = "- 1,000자 이상\n- 키워드: 호두죽 1회 이상\n- 매장명: 바람개비 죽집"
    RULE = {"version": "0.4", "campaign_type": "방문형", "conditions": [{"id": "c1", "type": "length", "label": "글자 수", "countable": True, "params": {"min": 1000}}]}

    def asked(self, clock=None):
        """채우기 요청을 차례대로. 채운 문장은 늘 모자라요."""
        asks = []

        def ai(request):
            text = request["messages"][0]["content"]
            if "paragraphs" not in json.dumps(request["output_config"]):
                return ({"found": []} if "found" in json.dumps(request["output_config"]) else {"title": "바람개비 죽집", "blocks": [{"kind": "text", "parts": [{"text": s, "from": ["memo"]}]} for s in SAID]}), {"input_tokens": 1, "output_tokens": 1}
            asks.append(text)
            return {"paragraphs": [{"after": 1, "parts": [{"text": f"{len(asks)}번 골목 어귀에서 이름표를 찾아봤어요.", "from": ["example"]}]}]}, {"input_tokens": 1, "output_tokens": 1}
        with mock.patch.object(draft, "call_llm", ai), mock.patch.object(draft.time, "monotonic", clock or time.monotonic):
            draft.make(json.loads(json.dumps(self.RULE)), None, product="바람개비 죽집", memo="\n".join(SAID), guide_text=self.GUIDE)
        return ["모습" if "<empty>\n" in a and "<center>\n" not in a else "이야기" for a in asks]

    def test_what_stories_leave_short_is_filled_with_looks_within_the_same_calls(self):
        self.assertEqual(self.asked(), ["이야기"] * 2 * draft.STORY_TIMES + ["모습"] * (draft.FILL_TIMES - draft.STORY_TIMES))

    def test_with_little_time_left_looks_come_first(self):
        now = [0.0]

        def clock():
            now[0] += 4
            return now[0]
        got = self.asked(clock)
        self.assertLess(len(got), draft.FILL_TIMES + draft.STORY_TIMES + 1)
        self.assertNotIn("이야기", got[-1:])


if __name__ == "__main__":
    unittest.main()
