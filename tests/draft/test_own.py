"""적은 답으로 쓴 문장을 코드로 대조하기 (2026-12-23 카티 결정). 실행: python -m unittest tests.draft.test_own

AI API를 부르지 않아요. 글·가이드·답은 전부 지어낸 것이에요.
"""
import os
import re
import subprocess
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

from packages.draft import draft, own
from tests.draft.test_draft import block, cond, part

ROOT = Path(__file__).resolve().parents[2]
MEMO = """첫 문단에 쓸 경험: 물레 돌리는데 흙이 손끝에서 쑥 올라옴ㅋㅋ 나도 모르게 숨 참음
주말 오전에 다녀왔어요
동생과 같이 갔어요
선생님이 흙 세덩이 나눠주심! 첫번째는 옆으로 무너져서 다시 뭉침ㅠㅠ 두번째부터는 덜 흔들렸어요
유약은 초록이랑 파랑중에 고민하다가 초록으로 고름 동생은 파랑 골라서 나란히 두고 사진찍음ㅋㅋ
손으로 만드는 걸 좋아하는 사람에게 추천해요
주차할데 없어서 두바퀴 돌았어요 앞치마 끈이 짧아서 묶는데 좀 불편했음
구운 접시는 3주 뒤에 택배로 받음 생각보다 초록색이 진해서 상자 열고 한참 들여다봤어요"""
GUIDE = "달그락 공방\n- 흙빛동 언덕 끝에 있는 단층 공방이에요.\n- 체험 값은 32,000원이에요."
DOC = {"version": "0.4", "campaign_type": "방문형", "conditions": [cond("k", "keyword_count", keywords=["흙빛동 공방"], min=3)]}
CARD = {"tails": [{"form": "요", "share": 1}], "endings": [{"form": "어요", "share": 0.5}], "marks": {"laugh_per_100": 10, "cry_per_100": 0, "exclaim_per_100": 0, "period_per_100": 90}}


def written(*texts, kind="memo"):
    return [part(t, kind) for t in texts]


class SameWords(unittest.TestCase):
    def test_spacing_particles_and_endings_may_change(self):
        for text, said in (("흙이 손끝에서 쑥 올라왔어요.", "흙이 손끝에서 쑥 올라옴ㅋㅋ"), ("첫 번째는 옆으로 무너져서 다시 뭉쳤어요.", "첫번째는 옆으로 무너져서 다시 뭉침ㅠㅠ"),
                           ("선생님이 흙을 세 덩이 나눠 주셨어요!", "선생님이 흙 세덩이 나눠주심!"), ("가마 문을 닫아 뒀어요.", "가마 문 닫아둠"), ("손이 차가웠어요.", "손 차가움"),
                           ("초록으로 골랐고, 접시를 두 개 만들었어요.", "초록으로 고름 접시 두개 만듦"), ("비가 오는 날이었어요.", "비 오는 날이었음"), ("거친 것부터 문질렀어요.", "거친거부터 문지름"),
                           ("앞치마를 입으니 따뜻했어요.", "앞치마 입으니까 따뜻했음"), ("그런데 끈이 짧았어요.", "근데 끈이 짧았음"), ("집에 갈 때는 버스를 탔어요.", "집에 갈땐 버스 탐")):
            self.assertTrue(own.same(text, said), (text, said))

    def test_chat_shorthand_may_be_written_out(self):
        for text, said in (("너무 무거워서 처음에는 손목이 조금 아팠어요.", "넘 무거워서 첨엔 손목 쫌 아팠음"), ("다음 달에 또 오기로 했어요. 나올 때 비가 왔어요.", "담달에 또 오기로 나올때 비 옴"), ("흙이 잘 마르지는 않았어요.", "흙 잘 마르진않음"),
                           ("진짜 좋았어요.", "ㄹㅇ 좋았음"), ("동생이 고개를 끄덕이셨어요.", "동생 고개 끄덕임"), ("앞치마를 제가 고른 것은 초록이에요.", "앞치마 내가 고른건 초록임"), ("너무 추워서 문을 닫았어요.", "개추워서 문 닫음")):
            self.assertTrue(own.same(text, said), (text, said))
        for text, said in (("너무 좋았어요.", "좋았음"), ("진짜 좋았어요.", "좋았음"), ("흙이 잘 말랐어요.", "흙 잘 마르진않음"), ("손에 흙 묻음이 있었어요.", "손에 흙 묻음 거의없음")):
            self.assertFalse(own.same(text, said), (text, said))

        for text, said in (("동생이 계속 흙 얘기를 하더라고요.", "동생이 계속 흙 얘기"), ("다시 만져 보라고 해서 만졌어요.", "다시 만져보래서 만짐"), ("접시를 떨어뜨릴 뻔했어요.", "접시 떨어뜨릴뻔"), ("20분은 쓴 것 같아요.", "20분은 쓴듯")):
            self.assertTrue(own.same(text, said), (text, said))

    def test_nothing_may_be_added_dropped_or_turned_around(self):
        for text, said in (("흙이 손끝에서 부드럽게 올라왔어요.", "흙이 손끝에서 쑥 올라옴"), ("흙이 올라왔어요.", "흙이 손끝에서 쑥 올라옴"), ("그래서 다시 뭉쳤어요.", "다시 뭉침"),
                           ("두 번째부터는 흔들렸어요.", "두번째부터는 덜 흔들렸어요"), ("접시가 깨졌어요.", "접시 안깨짐"), ("가마 문이 닫혀 있었어요.", "가마 문 닫아둠"), ("네 덩이를 나눠 주셨어요.", "세덩이 나눠주심"),
                           ("동생이 저를 보고 웃었어요.", "제가 동생을 보고 웃음"), ("비가 와서 뛰었어요.", "비가 왔는데 뜀"), ("역에 왔어요.", "역에서 옴"), ("정말 좋았어요.", "좋았음"), ("", "좋았음"), ("좋았어요.", "")):
            self.assertFalse(own.same(text, said), (text, said))

    def test_only_given_names_may_be_put_in(self):
        said = "두바퀴 돌았어요"
        self.assertTrue(own.same("흙빛동 공방은 두 바퀴 돌았어요.", said, ["흙빛동 공방"]))
        self.assertTrue(own.same("흙빛동 공방만 다녀왔어요.", "이곳만 다녀옴", ["흙빛동 공방"]))
        self.assertFalse(own.same("흙빛동 공방은 두 바퀴 돌았어요.", said))
        self.assertFalse(own.same("흙빛동 공방 골목을 두 바퀴 돌았어요.", said, ["흙빛동 공방"]))

    def test_long_text_ends_quickly(self):
        at = time.perf_counter()
        own.same("가 " * 3000 + "봤어요.", "가 " * 3000 + "봄")
        own.sentences("음 " * 5000)
        own.tell("ㅋ" * 20000 + " 좋았음" + "ㅠ" * 20000)
        self.assertLess(time.perf_counter() - at, 3)


class Tell(unittest.TestCase):
    def test_the_ending_alone_changes(self):
        for said, want in (("겉옷 다시 입음ㅋㅋ", "겉옷 다시 입었어요."), ("15분 기다림!", "15분 기다렸어요!"), ("배부름", "배불렀어요."), ("초록 고름ㅠㅠ", "초록 골랐어요."), ("손 차가움", "손 차가웠어요."),
                           ("초록으로 감", "초록으로 갔어요."), ("접시 크기 괜춘", "접시 크기 괜찮았어요."), ("가마에 손 데임ㅠㅠ", "가마에 손 데였어요."), ("무거워서 울 뻔", "무거워서 울 뻔했어요."), ("흰옷 입고 가면 안됨", "흰옷 입고 가면 안돼요."), ("흙이 다 들어갔나봄", "흙이 다 들어갔나봐요."), ("3일 전 도착함", "3일 전 도착했어요."), ("고장 난 물레 바꿔주심", "고장 난 물레 바꿔주셨어요."), ("아기가 울 때 안아줌", "아기가 울 때 안아줬어요."),
                         ("돈 낼 때 민망함", "돈 낼 때 민망했어요."), ("젤 타입이라 흘러내림", "젤 타입이라 흘러내렸어요."), ("울 엄마가 좋아함", "우리 엄마가 좋아했어요."), ("매운데 난 좋았음", "매운데 나는 좋았어요."), ("아직 실수 없음", "아직 실수 없어요."), ("지금은 냄새 안남", "지금은 냄새 안나요."), ("이제 멀쩡함", "이제 멀쩡해요."), ("그때는 자리 없음", "그때는 자리 없었어요."), ("세개로 잘라씀", "세개로 잘라썼어요."), ("시계 찾느라 헤맴", "시계 찾느라 헤맸어요."), ("아직 미끌미끌ㅋㅋ", "아직 미끌미끌했어요."), ("20분 봄", "20분 봤어요."), ("이런 사람에게 추천", "이런 사람에게 추천해요."), ("맛있었어요ㅎㅎ", "맛있었어요."), ("버스가 한대라서..", "버스가 한대라서요."),
                           ("아쉬운건 짧은거", "아쉬운건 짧은거예요."), ("올라갔더니 해가 막 뜨는 중", "올라갔더니 해가 막 뜨는 중이었어요."), ("담엔 접시 만들까 얘기 중", "다음엔 접시 만들까 얘기 중이에요."), ("둘이 고개 끄덕임", "둘이 고개 끄덕였어요."), ("옆 사람과 눈 마주쳐서 웃음ㅋ", "옆 사람과 눈 마주쳐서 웃었어요."), ("넘 커서 젤 뒤에 둠", "너무 커서 제일 뒤에 뒀어요."), ("준비물은 앞치마랑 화장품", "준비물은 앞치마랑 화장품."), ("좋아하는 건 그림", "좋아하는 건 그림.")):
            self.assertEqual(own.tell(said), want)

    def test_a_casual_past_ending_gets_its_polite_form(self):
        """"걸었어", "쌓여 있었어"도 해요체로. 말투 카드가 반말이면 적은 그대로예요 (2026-12-24 카티 결정)."""
        for said, want in (("정류장까지 걸었어", "정류장까지 걸었어요."), ("창가가 좋았어!", "창가가 좋았어요!"), ("그릇이 쌓여 있었어ㅋㅋ", "그릇이 쌓여 있었어요."), ("아직 자리가 있었어", "아직 자리가 있었어요."), ("이거 얼마였어?", "이거 얼마였어?")):
            self.assertEqual(own.tell(said), want)
        said = "첫 문단에 쓸 경험: 그릇이 쌓여 있었어\n정류장까지 걸었어"
        for card, want in ((None, "정류장까지 걸었어요."), ({"tails": [{"form": "어", "share": 0.9}, {"form": "요", "share": 0.1}]}, "정류장까지 걸었어.")):
            rows = own.rows_of(said, False)
            own.retell({"blocks": [{"kind": "text", "text": "", "parts": [{"text": "정류장까지 걸었어", "from": ["memo"], "example": False}]}]}, rows, {}, card, [])
            self.assertEqual(rows[1]["say"], want)

    def test_a_smell_came_and_bread_was_left(self):
        """"향이 남"은 났다는 말, "빵이 남"은 남았다는 말 (2026-12-24 카티 결정)."""
        for said, want in (("후추향이 남", "후추향이 났어요."), ("빵 냄새가 남ㅋㅋ", "빵 냄새가 났어요."), ("단맛이 남", "단맛이 났어요."), ("빵이 남", "빵이 남았어요."), ("자리가 남", "자리가 남았어요."), ("빵이 많이 남", "빵이 많이 남았어요."), ("떡 두 개 남", "떡 두 개 남았어요."), ("향이 남았음", "향이 남았어요.")):
            self.assertEqual(own.tell(said), want)
        for ai, said, want in (("국물은 맑고 후추 향이 남았어요.", "국물은 맑고 후추향이 남", "국물은 맑고 후추 향이 났어요."), ("빵이 남았어요.", "빵이 남", "빵이 남았어요."), ("손에 향이 남았어요.", "손에 향이 남았음", "손에 향이 남았어요.")):
            self.assertEqual(own.aired(ai, said), want)
            rows = own.rows_of(said, False)
            own.retell({"blocks": [{"kind": "text", "text": "", "parts": [{"text": said, "from": ["memo"], "example": False}]}]}, rows, {0: {"say": ai}}, None, [])
            self.assertEqual(rows[0]["say"], want)

    def test_the_same_answer_twice_does_not_stop_the_order(self):
        """첫 문단에 쓸 경험에 고른 답과 같은 말을 적거나, 같은 답이 두 번 있거나, 답이 합쳐져 자리가 없어도 오류 없이 넘어가요 (2026-12-24)."""
        for memo in ("첫 문단에 쓸 경험: 혼자 갔어요\n혼자 갔어요\n빵을 골랐어요", "첫 문단에 쓸 경험: 토요일 점심에 다녀왔어요\n친구와 같이 갔어요\n창가에 앉았어요. 창가에 앉았어요",
                     "첫 문단에 쓸 경험: 빵을 골랐어요. 빵을 골랐어요\n혼자 갔어요\n집에 와서 빵을 먹었어요\n집에 와서 빵을 먹었어요"):
            for kind in ("visit", "goods", "stay"):
                for gone in (None, 0, 1, 2):                         # 다른 답과 합쳐져 자리가 없는 답
                    rows = own.rows_of(memo, False, kind)
                    parts = [{"text": r["said"] + ".", "from": ["memo"], "example": False, "row": i} for i, r in enumerate(rows) if i != gone]
                    d = {"blocks": [{"kind": "text", "text": "", "parts": [p]} for p in reversed(parts)]}
                    own.regroup(d, rows, True, kind)
                    self.assertEqual(sorted(p["row"] for b in d["blocks"] for p in b["parts"]), [p["row"] for p in parts], (memo, kind, gone))

    def test_a_sentence_that_recommends_changes_only_its_ending(self):
        """"세 번 가고 만 분께 추천해요"가 "세 번 갔어요. 만 분께 추천해요"가 되면 블로거가 한 일로 읽혀요 (2026-12-23 카티 결정)."""
        said = "물레를 사 놓고 세 번 돌리고 만 분께 추천해요"
        for bad in ("물레를 사 놓고 세 번 돌렸어요. 만 분께 추천해요.", "물레를 사 놓고 세 번 돌리고 만 분께 추천했어요.", "세 번 돌리고 만 분께 추천해요."):
            self.assertFalse(own.whole(bad, said), bad)
        self.assertTrue(own.whole("물레를 사 놓고 세 번 돌리고 만 분께 흙빛동 공방을 추천해요.", said))
        self.assertTrue(own.whole("친구한테 추천했어요.", "친구한테 추천함 했었음"))                 # 추천하는 문장이 아니면 보지 않아요
        for said, want in ((said, said + "."), ("흙 만지기 싫어하는 분들께 추천함ㅋㅋ", "흙 만지기 싫어하는 분들께 추천해요."), ("혼자 온 사람한테도 추천하고싶음", "혼자 온 사람한테도 추천하고 싶어요."),
                           ("조용한 거 찾는 분께 추천드림!", "조용한 거 찾는 분께 추천드려요!"), ("손톱 긴 분께는 추천 안함", "손톱 긴 분께는 추천 안 해요."), ("친구한테 추천했어요", "친구한테 추천했어요.")):
            self.assertEqual(own.tell(said), want)
        self.assertEqual(own.sentences("강남 사는 분께 추천해요"), ["강남 사는 분께 추천해요"])
        self.assertEqual(own.sentences("흙 재미있었음 친구한테 추천함"), ["흙 재미있었음", "친구한테 추천함"])
        asked = []

        def fake(request):
            asked.append(request["messages"][0]["content"])
            return {"rows": [{"n": 0, "say": "물레를 사 놓고 세 번 돌렸어요. 만 분께 추천해요."}, {"n": 1, "say": "없는 말이에요."}]}, None
        rows = [{"said": "물레를 사 놓고 세 번 돌리고 만 분께 추천해요"}, {"said": "앞치마 다시 입음"}]
        with mock.patch.object(draft, "call_llm", fake):
            self.assertEqual(own.ask_say([r["said"] for r in rows], 0, None)[0], {"rows": []})
        self.assertEqual(asked[1], "<answers>\n1: 앞치마 다시 입음\n</answers>")                   # 추천하는 문장은 다시 묻지 않아요: 코드가 맞춰요

    def test_run_on_answers_are_split_at_their_endings(self):
        self.assertEqual(own.sentences("난간 잡았어요 갈까말까 고민함 설명서 글씨 작아서 확대해서 읽음ㅋㅋ 화장품 냄새 예민한 동생도 괜찮다고 함"),
                         ["난간 잡았어요", "갈까말까 고민함", "설명서 글씨 작아서 확대해서 읽음ㅋㅋ", "화장품 냄새 예민한 동생도 괜찮다고 함"])
        for whole in ("앞치마에 흙 튐 거의 없음", "마르고 나서 갈라짐 하나도 없음!", "손에 까끌함 좀 남음"):      # 나누면 뜻이 뒤집혀요
            self.assertEqual(own.sentences(whole), [whole])
        self.assertEqual(own.sentences("하루 두면 더 단단해진대 집에 와서도 계속 만짐"), ["하루 두면 더 단단해진대", "집에 와서도 계속 만짐"])
        for whole in ("흙을 떼어 내니까 가루가 한 움큼 나왔어요.", "물을 한 모금 마시고 다시 앉았어요."):
            self.assertEqual(own.sentences(whole), [whole])
        self.assertEqual(own.sentences("선생님이 흙 한줌 더 넣어주심 물도 한 모금 마심"), ["선생님이 흙 한줌 더 넣어주심", "물도 한 모금 마심"])
        self.assertEqual(own.sentences("앞에 두팀 있어서 한 20분? 기다림 문이 작아서 지나침"), ["앞에 두팀 있어서 한 20분 기다림", "문이 작아서 지나침"])
        self.assertEqual(own.sentences("바지에 기름 다묻음 물레 처음 돌림 ㄷㄷ 선생님이 웃으심"), ["바지에 기름 다묻음", "물레 처음 돌림ㄷㄷ", "선생님이 웃으심"])
        self.assertEqual(own.sentences("의자에 등받이가 있음 좋았을듯"), ["의자에 등받이가 있으면 좋았을듯"])
        self.assertEqual([r["said"] for r in own.rows_of("흙이 옷에 튐ㅠㅠ 하", False)], ["흙이 옷에 튐ㅠㅠ"])
        self.assertEqual(own.sentences("옆에 앉아있음 덜 긴장한대서 동생이랑 나란히 앉음ㅋㅋ"), ["옆에 앉아있으면 덜 긴장한대서 동생이랑 나란히 앉음ㅋㅋ"])      # "~으면"을 줄인 말이에요
        self.assertEqual(own.sentences("바닥에 가루 떨어짐ㄷㄷ 집이었음 이거 다 내가 쓸었겠지"), ["바닥에 가루 떨어짐ㄷㄷ", "집이었으면 이거 다 내가 쓸었겠지"])
        self.assertEqual(own.sentences("흙 고르는데 오래 걸림 남편은 흰 흙 하자고 함"), ["흙 고르는데 오래 걸림", "남편은 흰 흙 하자고 함"])
        self.assertEqual(own.sentences("고요 조명은 지금 처음 봄에 샀어요."), ["고요 조명은 지금 처음 봄에 샀어요."])

    def test_only_the_spacing_is_taken_from_a_refused_line(self):
        self.assertEqual(own.respace("옆에서자던 동생 안깼어요.", "옆에서 자던 동생이 깼어요."), "옆에서 자던 동생 안깼어요.")


class Hand:
    """손질을 받은 셈 쳐요: {답 번호: 문장}."""
    usage = None

    def __init__(self, says=(), met=(), join=(), seen=()):
        self.how = (dict(join), set(seen))
        self.got = {n: {"n": n, "say": t, "join": ""} for n, t in dict(says).items()}
        self.facts, self.pairs = [x[1] for x in met], [(x[0], i, x[2]) for i, x in enumerate(met)]

    def met(self):
        return self.pairs

    def joined(self):
        return self.how

    def says(self):
        return self.got


class InPlace(unittest.TestCase):
    """초안의 경험 문장을 적은 답으로 바꿔요. 가이드의 사실 문장은 그대로예요."""
    BLOCKS = [written("물레를 돌리는데 흙이 손끝에서 쑥 올라와서 신기했어요.", "주말 오전에 다녀왔어요."), written("흙빛동 언덕 끝에 있는 단층 공방이에요.", kind="guide"),
              written("흙빛동 공방은 주차할데 없어서 두바퀴 돌았어요.", "선생님이 흙 세덩이 나눠주심!"),
              written("유약은 초록이랑 파랑중에 고민하다가 초록으로 고름", "주차할데 없어서 두바퀴 돌았어요") + written("체험 값은 32,000원이에요.", kind="guide")]
    ROWS = [r["said"] for r in own.rows_of(MEMO, False)]

    def lines(self, blocks=None, says=(), card=None, met=(), doc=DOC, join=(), seen=(), extra=(), memo=MEMO):
        made = {"title": "", "blocks": [{"kind": "text", "text": "", "parts": [{**p, "example": False} for p in b]} for b in blocks or self.BLOCKS] + list(extra)}
        own.finish(made, own.rows_of(memo, False), Hand(says, met, join, seen), card, ["흙빛동 공방", "달그락 공방"], doc, "달그락 공방")
        self.assertTrue(all(b["text"] == " ".join(p["text"] for p in b["parts"]) and not any("row" in p for p in b["parts"]) for b in made["blocks"] if not b.get("fixed")))
        self.said = [b["text"] for b in made["blocks"]]
        return [p["text"] for b in made["blocks"] for p in b.get("parts") or []]

    def test_every_answer_is_told_once_in_plain_words(self):
        lines = self.lines()
        self.assertEqual(len(self.ROWS), 14)
        for s in self.ROWS:
            if s not in self.ROWS[2:4]:                                      # 다녀온 때와 같이 간 사람은 한 문장이 돼요
                self.assertEqual(sum(own._share(s, t) >= 0.85 for t in lines), 1, (s, lines))
        self.assertIn("주말 오전에 동생과 같이 다녀왔어요.", lines)
        self.assertNotRegex(" ".join(lines), r"[ㅋㅠ]|신기|올라옴|고름|나눠주심")
        self.assertIn("체험 값은 32,000원이에요.", " ".join(lines))
        self.assertTrue(all(t.endswith((".", "!")) for t in lines), lines)

    def test_the_small_model_is_believed_only_word_for_word(self):
        at = next(i for i, s in enumerate(self.ROWS) if s.startswith("첫번째는"))
        good = "첫 번째는 옆으로 무너져서 다시 뭉쳤어요."
        self.assertIn(good, self.lines(says={at: good}))
        for bad in ("첫 번째는 옆으로 무너져서 속상했어요.", "그래서 첫 번째는 다시 뭉쳤어요.", "첫번째는 옆으로 무너져서 다시 뭉침", ""):
            lines = self.lines(says={at: bad})
            self.assertNotIn(bad, lines)
            self.assertEqual(sum("무너져서 다시 뭉쳤어요" in t for t in lines), 1, lines)

    def test_laughs_follow_the_card(self):
        lines = self.lines(card=CARD)
        self.assertEqual(sum("ㅋ" in t for t in lines), 2, lines)
        self.assertFalse(any("ㅠ" in t or "!" in t for t in lines), lines)
        self.assertTrue(all(re.search(r"올라왔어요|사진찍었어요", t) for t in lines if "ㅋ" in t), lines)

    def test_the_keyword_is_not_put_before_an_answer(self):
        """"실내 클라이밍은 아쉬운 건 …"처럼 되지 않게 적은 답 앞에는 키워드를 붙이지 않아요 (2026-12-24 카티 결정). 추천하는 문장에는 넣어요."""
        lines = self.lines()
        self.assertEqual([t for t in lines if "주차할데 없어서" in t], ["주차할데 없어서 두바퀴 돌았어요."], lines)
        self.assertIn("손으로 만드는 걸 좋아하는 사람에게 흙빛동 공방을 추천해요.", lines)

    def test_lines_that_lean_on_the_one_before_stay_together(self):
        lines = self.lines([written("주말 오전에 다녀왔어요.", "나도 모르게 숨 참음"), written("물레 돌리는데 흙이 손끝에서 쑥 올라옴", "선생님이 흙 세덩이 나눠주심!"), written("동생과 같이 갔어요.")])
        at = [next(i for i, t in enumerate(lines) if w in t) for w in ("올라왔", "숨 참", "주말 오전에 동생과 같이 다녀왔어요.")]
        self.assertEqual(at[1] - at[0], 1, lines)

    SCENE = ("가마 문을 열자 접시가 반짝였어요.", "접시를 들고 한참 웃었어요.", "차를 따라 마셨어요.", "동생과 한 시간 넘게 떠들었어요.", "집에 가서도 생각나서 컵을 하나 더 샀어요.", "다음 날 아침에 그 컵으로 물을 마셨어요.")
    DAY = ("언덕길을 10분쯤 걸었어요.", "번호표를 받고 20분 기다렸어요.")

    def scene(self, blocks, chat=False, **more):
        said = [s.replace("마셨어요.", "마심ㅋㅋ").replace("반짝였어요.", "반짝임ㅋㅋ").replace("샀어요.", "삼ㅋㅋ") for s in self.SCENE] if chat else self.SCENE
        memo = "첫 문단에 쓸 경험: " + " ".join(said) + "\n주말 오전에 다녀왔어요\n동생과 같이 갔어요\n앞치마 끈이 짧아서 두 번 묶었어요. 흙 세 덩이를 나눠 받았어요.\n" + " ".join(self.DAY)
        lines = self.lines(blocks, memo=memo, **more)
        for word in ("반짝", "웃었", "따라", "떠들", "하나 더", "그 컵으로", "언덕길", "20분", "끈이", "세 덩이"):
            self.assertEqual(sum(word in t for t in lines), 1, (word, lines))                         # 빠지거나 두 번 나오지 않아요
        self.assertTrue(all(self.said), self.said)                                                     # 빈 문단이 없어요
        return " ".join(self.said)

    def test_only_the_first_scene_opens_the_post(self):
        """첫 문단에 쓸 경험을 다 올리지 않아요. 집에 간 뒤의 이야기는 첫 문단에 두지 않아요 (2026-12-24 카티 결정)."""
        a, b, c, d, e, f = self.SCENE
        craft = written("앞치마 끈이 짧아서 두 번 묶었어요.", "흙 세 덩이를 나눠 받았어요.")
        for chat in (False, True):
            for blocks in ([written("주말 오전에 다녀왔어요.", a), written(*self.DAY), craft, written(b, c, d), written(e, f), written("공방은 월요일에 쉬어요.", kind="guide")],
                           [written("주말 오전에 다녀왔어요.", a, e, f), written(*self.DAY), craft, written(b, c, d), written("공방은 월요일에 쉬어요.", kind="guide")]):
                text = self.scene(blocks, chat)
                self.assertRegex(self.said[0], "다녀왔어요.*반짝")
                self.assertNotRegex(self.said[0], "떠들|하나 더|그 컵으로")
                at = [text.index(w) for w in ("반짝", "언덕길", "20분", "따라", "떠들", "하나 더", "그 컵으로")]
                self.assertEqual(at, sorted(at), text)

    def test_a_short_answer_goes_where_it_was_written(self):
        """짧은 답의 낱말이 다른 문장에도 들어 있으면 더 비슷한 문장의 자리에 둬요 ("물레자리 앉음"과 "물레자리 하나 남아 있었어요". 2026-12-24)."""
        way = "언덕길 정류장에서 내려서 7분쯤 걸음 3시쯤 갔는데 물레자리 하나 남아있었음"
        self.lines([written("흙을 만졌어요."), written(way), written("컵을 만들었어요."), written("물레자리에 앉았어요.", "앞치마 두꺼워서 옷에 흙 안묻었어요."), written("공방은 월요일에 쉬어요.", kind="guide")],
                   memo="물레자리 앉음 앞치마 두꺼워서 옷에 흙 안묻음\n" + way)
        text = " ".join(self.said)
        self.assertLess(text.index("남아"), text.index("앉았"), text)

    def test_a_product_story_opens_with_two_sentences(self):
        """받아 써 본 제품은 때를 보지 않아서, 뒷이야기가 있는 둘째 문장까지 첫 문단에 둬요 (2026-12-24)."""
        memo = "첫 문단에 쓸 경험: 컵에 이름을 거꾸로 찍었어요. 말리고 나서야 알고 다시 찍었어요. 틀린 컵은 연필꽂이로 써요.\n쓰기 시작한 때: 지난달\n도장은 손잡이가 길어서 잡기 편했어요."
        rows = own.rows_of(memo, False, "goods")
        made = {"title": "", "blocks": [{"kind": "text", "text": "", "parts": [{**p, "example": False} for p in b]} for b in (
            written("컵에 이름을 거꾸로 찍었어요."), written("도장은 손잡이가 길어서 잡기 편했어요."), written("도장 값은 9,000원이에요.", kind="guide"), written("말리고 나서야 알고 다시 찍었어요.", "틀린 컵은 연필꽂이로 써요."), written("공방은 월요일에 쉬어요.", kind="guide"))]}
        own.finish(made, rows, Hand(), None, [], DOC, None, kind="goods")
        self.assertRegex(made["blocks"][0]["text"], "거꾸로 찍었어요.*다시 찍었어요")
        self.assertNotIn("연필꽂이", made["blocks"][0]["text"])
        self.assertIn("연필꽂이", made["blocks"][1]["text"])                                              # 이어 적은 이야기는 제품 정보 앞, 바로 다음 문단이에요

    def test_a_stay_is_told_by_date(self):
        """숙소는 도착 → 첫날 → 밤 → 다음 날 아침 → 나온 뒤 차례예요. 줄을 섞어 적어도, 밤 이야기가 낮 이야기 문단에 붙지 않아요 (2026-12-24 카티 결정)."""
        came, day, night, morning, home = "길을 잘못 들어서 늦게 도착했어요.", "짐을 풀고 언덕을 걸었어요. 바람이 불어서 모자를 놓쳤어요.", "저녁에는 별을 봤어요. 담요를 두 장 덮었어요.", "다음 날 아침에 죽을 먹었어요.", "집에 와서도 별이 생각났어요."
        memo = "첫 문단에 쓸 경험: 새벽에 닭 소리에 깼어요. 창밖이 온통 안개였어요.\n" + "\n".join((morning, night, home, day, came))
        rows, cut = own.rows_of(memo, False, "stay"), lambda t: [x + "." for x in t.rstrip(".").split(". ")]
        made = {"title": "", "blocks": [{"kind": "text", "text": "", "parts": [{**p, "example": False} for p in b]} for b in (
            written("새벽에 닭 소리에 깼어요.", "창밖이 온통 안개였어요."), written(morning), written(*cut(night)), written("방은 세 개예요.", kind="guide") + written(home), written(*cut(day)), written(came), written("월요일은 쉬어요.", kind="guide"))]}
        own.finish(made, rows, Hand(), None, [], DOC, None, kind="stay")
        said = [b["text"] for b in made["blocks"]]
        text, order = " ".join(said), ("닭 소리", "도착", "언덕", "모자", "별을", "담요", "죽을", "생각났")
        self.assertEqual([text.count(w) for w in order], [1] * len(order), said)
        self.assertEqual(sorted(map(text.index, order)), [text.index(w) for w in order], said)
        self.assertFalse(any("언덕" in t and "별을" in t or "담요" in t and "죽을" in t for t in said), said)

    def test_a_stay_keeps_its_opening_night_together(self):
        """숙소: 첫 장면의 나머지는 바로 다음 문단, 때를 모르는 답은 도착한 뒤, 짐을 싼 이야기는 나온 때예요 (2026-12-24)."""
        memo = "첫 문단에 쓸 경험: 밤에 마당에서 처음 만난 분이 기타를 쳤어요. 동생과 저는 따라 불렀어요. 주인분이 밤에 귤을 더 내오셨어요. 동생이 그 노래를 흥얼거렸어요. 다음 날 아침에 그분이 차를 주셨어요.\n언덕에서 연을 날렸어요. 줄이 끊어졌어요.\n아침에 죽을 먹었어요. 10시에 짐을 싸서 나왔어요.\n배가 늦게 떠서 5시에 도착했어요. 돌아가는 배에서는 잠만 잤어요."
        rows, said = own.rows_of(memo, False, "stay"), []
        made = {"title": "", "blocks": [{"kind": "text", "text": "", "parts": [{**p, "example": False} for p in b]} for b in (
            written("밤에 마당에서 처음 만난 분이 기타를 쳤어요.", "동생과 저는 따라 불렀어요."), written("언덕에서 연을 날렸어요."), written("배가 늦게 떠서 5시에 도착했어요."), written("방은 세 개예요.", kind="guide") + written("줄이 끊어졌어요."),
            written("아침에 죽을 먹었어요.", "10시에 짐을 싸서 나왔어요."), written("돌아가는 배에서는 잠만 잤어요."), written("주인분이 밤에 귤을 더 내오셨어요.", "동생이 그 노래를 흥얼거렸어요.", "다음 날 아침에 그분이 차를 주셨어요."), written("월요일은 쉬어요.", kind="guide"))]}
        own.finish(made, rows, Hand(), None, [], DOC, None, kind="stay")
        said = [b["text"] for b in made["blocks"]]
        text, order = " ".join(said), ("기타", "따라", "귤을", "흥얼", "차를", "도착", "연을", "끊어", "죽을", "짐을", "잠만")      # "그분이"는 귤을 내온 사람이라 앞 이야기와 같이 있어요
        self.assertEqual([text.count(w) for w in order], [1] * len(order), said)
        self.assertEqual(sorted(map(text.index, order)), [text.index(w) for w in order], said)

    def test_a_sentence_that_points_back_stays_with_the_one_before(self):
        """"그분들이", "거기서", "덕분에"처럼 앞을 가리키는 말로 시작한 문장은 앞 문장과 떨어지지 않고, 옮겨도 같이 가요 (2026-12-24 카티 결정)."""
        for said in ("그분이 문을 잡아 주셨어요.", "그 직원이 우산을 접어 줬어요.", "거기서 도장을 찍었어요.", "덕분에 금방 끝났어요.", "나중에 그분들께 인사했어요."):
            memo = f"첫 문단에 쓸 경험: 접시를 꺼내자 다 같이 손뼉을 쳤어요.\n옆자리 손님이 흙을 나눠 주셨어요. {said}\n선반이 높았어요. 창문이 컸어요."
            got = self.lines([written("접시를 꺼내자 다 같이 손뼉을 쳤어요."), written("선반이 높았어요.", "창문이 컸어요."), written(said), written("공방은 언덕 끝에 있어요.", kind="guide"), written("옆자리 손님이 흙을 나눠 주셨어요.")], memo=memo)
            self.assertTrue(any(f"나눠 주셨어요. {said}" in x for x in self.said), (said, self.said))
        for said in ("그날은 비가 왔어요.", "그릇이 가벼웠어요.", "그늘이 넓었어요."):
            rows = own.rows_of(f"손님이 흙을 나눠 주셨어요. {said}", False, "visit")
            self.assertFalse(own._points(rows, 1), said)
        rows = own.rows_of("사장님이 흙을 주셨어요. 집에 와서도 그분 이야기를 했어요.", False, "visit")
        self.assertFalse(own._points(rows, 1))                                                          # 집 이야기는 뒤에 둬요

    def test_after_leaving_comes_home_then_the_next_day(self):
        """"포장해서 저녁에 …"는 "나올 때 …" 뒤, 다음 날 이야기 앞이에요. 이어 적은 문장도 같이 가요 (2026-12-24)."""
        memo = "첫 문단에 쓸 경험: 빵을 자르자 이모가 웃었어요. 남은 빵은 포장해서 저녁에 데워 먹었어요.\n선반이 높았어요. 창문이 컸어요.\n나올 때 사장님이 엽서를 주셨어요. 엽서에는 고래가 있었어요. 다음 날 아침에 이모가 또 가자고 했어요."
        self.lines([written("빵을 자르자 이모가 웃었어요."), written("선반이 높았어요.", "창문이 컸어요."), written("공방은 언덕 끝에 있어요.", "주차는 못 해요.", kind="guide"),
                    written("남은 빵은 포장해서 저녁에 데워 먹었어요.", "나올 때 사장님이 엽서를 주셨어요.", "엽서에는 고래가 있었어요.", "다음 날 아침에 이모가 또 가자고 했어요.")], memo=memo)
        text, order = " ".join(self.said), ("웃었", "선반", "엽서를", "고래", "데워", "또 가자고")
        self.assertEqual([text.count(w) for w in order], [1] * len(order), text)
        self.assertEqual(sorted(map(text.index, order)), [text.index(w) for w in order], text)

    def test_the_guide_does_not_cut_the_opening_story(self):
        """첫 문단에 있던 가이드 문장이 첫 장면과 바로 다음 문단의 뒷이야기 사이에 끼지 않아요 (2026-12-24)."""
        memo = "첫 문단에 쓸 경험: 밤에 마당에서 별을 봤어요. 옆방 손님이 노래를 불렀어요. 고마워서 밤에 감을 나눠 드렸어요. 밤이 깊도록 그 노래를 흥얼거렸어요.\n4시에 도착했어요.\n아침에 죽을 먹었어요."
        made = {"title": "", "blocks": [{"kind": "text", "text": "", "parts": [{**p, "example": False} for p in b]} for b in (
            written("숙소는 언덕 끝에 있어요.", kind="guide") + written("밤에 마당에서 별을 봤어요.", "옆방 손님이 노래를 불렀어요."), written("4시에 도착했어요."), written("고마워서 밤에 감을 나눠 드렸어요.", "밤이 깊도록 그 노래를 흥얼거렸어요."), written("아침에 죽을 먹었어요."), written("월요일은 쉬어요.", kind="guide"))]}
        own.finish(made, own.rows_of(memo, False, "stay"), Hand(), None, [], DOC, None, kind="stay")
        text, order = " ".join(b["text"] for b in made["blocks"]), ("별을", "노래를 불렀", "감을", "흥얼", "언덕", "도착", "죽을")
        self.assertEqual(sorted(map(text.index, order)), [text.index(w) for w in order], text)

    def test_a_pointing_sentence_is_not_cut_into_the_next_paragraph(self):
        """문단을 나눌 때도 "그걸로 …", "그래서 …"는 앞 문장과 같은 문단이에요. 제품의 첫 문단은 첫 장면 두 문장까지예요 (2026-12-24 카티 결정)."""
        memo = "첫 문단에 쓸 경험: 컵에 이름을 거꾸로 찍었어요. 그래서 한참 웃었어요. 그 컵은 연필꽂이로 써요.\n쓰기 시작한 때: 지난달\n혼자 썼어요\n도장은 손잡이가 길었어요. 잉크는 금방 말랐어요. 종이가 도톰했어요. 그걸로 봉투를 접었어요."
        made = {"title": "", "blocks": [{"kind": "text", "text": "", "parts": [{**p, "example": False} for p in b]} for b in (
            written("컵에 이름을 거꾸로 찍었어요.", "그래서 한참 웃었어요.", "그 컵은 연필꽂이로 써요."), written("혼자 썼어요."), written("도장은 손잡이가 길었어요.", "잉크는 금방 말랐어요.", "종이가 도톰했어요.", "그걸로 봉투를 접었어요."), written("공방은 월요일에 쉬어요.", kind="guide"))]}
        own.finish(made, own.rows_of(memo, False, "goods"), Hand(), None, [], DOC, None, kind="goods")
        said = [b["text"] for b in made["blocks"]]
        self.assertTrue(any("종이가" in t and "그걸로" in t for t in said), said)
        self.assertTrue("거꾸로" in said[0] and "그래서" in said[0] and "연필꽂이" not in said[0], said)

    def test_a_long_run_of_one_letter_does_not_take_long(self):
        start = time.perf_counter()
        for s in ("가" * 5000, "집에 " * 2000, " " * 5000, "그림이 " * 2000):
            own.SIGHT.match(s)
        self.assertLess(time.perf_counter() - start, 2)

    def test_the_letdown_waits_for_the_stories_written_before_it(self):
        """아쉬운 이야기는 먼저 적은 먹은 이야기 뒤, 나온 이야기 앞이에요. "고민한 건 …"은 그대로 둬요 (2026-12-24)."""
        memo = "첫 문단에 쓸 경험: 빵을 자르자 이모가 웃었어요.\n수프를 먹었는데 진했어요. 빵을 한 번 더 받았어요.\n아쉬운 건 옷걸이가 없는 점이었어요. 그래서 무릎에 올려 뒀어요.\n나올 때 줄이 길었어요. 집에 와서도 수프 이야기를 했어요."
        self.lines([written("빵을 자르자 이모가 웃었어요."), written("수프를 먹었는데 진했어요.", "아쉬운 건 옷걸이가 없는 점이었어요.", "그래서 무릎에 올려 뒀어요."), written("빵을 한 번 더 받았어요."),
                    written("공방은 언덕 끝에 있어요.", "주차는 못 해요.", kind="guide"), written("나올 때 줄이 길었어요."), written("집에 와서도 수프 이야기를 했어요.")], memo=memo)
        text, order = " ".join(self.said), ("웃었", "진했", "한 번 더", "옷걸이", "무릎", "줄이", "이야기를 했")
        self.assertEqual([text.count(w) for w in order], [1] * len(order), text)
        self.assertEqual(sorted(map(text.index, order)), [text.index(w) for w in order], text)
        self.assertTrue(any("나올 때" in t and "집에 와서도" in t and "주차" not in t for t in self.said), self.said)

    def test_the_letdown_comes_before_leaving(self):
        memo = "첫 문단에 쓸 경험: 빵을 자르자 이모가 웃었어요.\n수프를 먹었는데 진했어요.\n아쉬운 건 옷걸이가 없는 점이었어요. 그래서 무릎에 올려 뒀어요.\n나올 때 줄이 길었어요. 다음 날 아침에 또 생각났어요."
        self.lines([written("빵을 자르자 이모가 웃었어요."), written("수프를 먹었는데 진했어요."), written("나올 때 줄이 길었어요.", "다음 날 아침에 또 생각났어요."), written("아쉬운 건 옷걸이가 없는 점이었어요.", "그래서 무릎에 올려 뒀어요."), written("공방은 언덕 끝에 있어요.", kind="guide")], memo=memo)
        text, order = " ".join(self.said), ("웃었", "진했", "옷걸이", "무릎", "줄이", "또 생각")
        self.assertEqual(sorted(map(text.index, order)), [text.index(w) for w in order], text)

    def test_a_stay_moves_the_pair_together(self):
        """숙소를 날짜 차례로 옮길 때 가리키는 문장이 앞 문장을 따라가요 (2026-12-24 카티 결정)."""
        memo = "첫 문단에 쓸 경험: 새벽에 닭 소리에 깼어요.\n4시에 도착했어요.\n저녁에 옆방 손님이 옥수수를 주셨어요. 다음 날 아침에 그분들께 감을 드렸어요.\n아침에 죽을 먹었어요."
        for tail in (["다음 날 아침에 그분들께 감을 드렸어요."], ["저녁에 옆방 손님이 옥수수를 주셨어요."]):
            other = next(s for s in ("저녁에 옆방 손님이 옥수수를 주셨어요.", "다음 날 아침에 그분들께 감을 드렸어요.") if s not in tail)
            made = {"title": "", "blocks": [{"kind": "text", "text": "", "parts": [{**p, "example": False} for p in b]} for b in (
                written("새벽에 닭 소리에 깼어요."), written(other), written("방은 세 개예요.", "마당이 넓어요.", kind="guide"), written("4시에 도착했어요."), written("아침에 죽을 먹었어요."), written(*tail), written("월요일은 쉬어요.", kind="guide"))]}
            own.finish(made, own.rows_of(memo, False, "stay"), Hand(), None, [], DOC, None, kind="stay")
            text = " ".join(b["text"] for b in made["blocks"])
            self.assertIn("옥수수를 주셨어요. 다음 날 아침에 그분들께 감을 드렸어요.", text)
            self.assertLess(text.index("도착"), text.index("옥수수"), text)
            self.assertLess(text.index("감을"), text.index("죽을"), text)

    def test_the_companion_does_not_pick_the_closing_scene(self):
        """같이 간 사람 이름만 같은 문장은 추천 앞으로 옮기지 않아요. 아쉬운 이야기 다음의 다른 이야기는 새 문단이에요 (2026-12-24)."""
        memo = "첫 문단에 쓸 경험: 접시를 꺼내자 이모가 손뼉을 쳤어요.\n주말 오후에 다녀왔어요\n이모와 같이 갔어요\n유약은 초록이 고왔어요. 매실차는 새콤해서 이모가 다 드셨어요.\n아쉬운 건 버스였어요. 한 시간에 한 대였어요.\n나올 때는 비가 왔어요.\n이모와 특별한 하루를 보내고 싶은 사람에게 추천해요"
        blocks = [written("주말 오후에 다녀왔어요.", "이모와 같이 갔어요.", "접시를 꺼내자 이모가 손뼉을 쳤어요."), written("유약은 초록이 고왔어요.", "매실차는 새콤해서 이모가 다 드셨어요."),
                  written("아쉬운 건 버스였어요.", "한 시간에 한 대였어요.", "나올 때는 비가 왔어요."), written("이모와 특별한 하루를 보내고 싶은 사람에게 추천해요.")]
        got = self.lines(blocks, memo=memo)
        self.assertTrue(any("고왔어요" in t and "새콤" in t for t in self.said), self.said)
        self.assertFalse(any("한 대" in t and "나올 때" in t for t in self.said), self.said)

    def test_a_short_opening_story_is_not_split_by_the_guide(self):
        """첫 문단과 이어지는 장면 사이에 가이드 문장만 끼지 않아요 (2026-12-24)."""
        memo = "첫 문단에 쓸 경험: 동생이 물레 앞에서 안 움직였어요. 한참 보더니 접시가 몇 개인지 알려 줬어요. 자리에 앉아서도 계속 그 얘기를 했어요.\n앞치마 끈이 짧아서 두 번 묶었어요."
        self.lines([written("동생이 물레 앞에서 안 움직였어요.", "한참 보더니 접시가 몇 개인지 알려 줬어요."), written("공방은 언덕 끝에 있어요.", "주차는 못 해요.", kind="guide"), written("자리에 앉아서도 계속 그 얘기를 했어요."), written("앞치마 끈이 짧아서 두 번 묶었어요.")], memo=memo)
        text = " ".join(self.said)
        self.assertLess(text.index("계속 그 얘기"), text.index("언덕 끝"), self.said)

    def test_what_the_answer_already_told_is_cut_from_the_guide(self):
        """냄새, 간판, 풍경을 답에서 말했으면 가이드 쪽의 겹친 토막만 빼요. 값과 수, 정보, 꼭 넣을 문장은 남아요 (2026-12-24 카티 결정)."""
        told = ("문을 열자마자 흙냄새가 확 났어요.", "고래 간판 앞에서 사진을 찍었어요.", "앞이 다 대나무라 숲속 같았어요.", "앞치마 걸이를 못 찾았어요.")
        memo = MEMO + "\n" + " ".join(told)
        def facts(*said, doc=DOC):
            lines = self.lines([*self.BLOCKS, written(*told), written(*said, kind="guide")], memo=memo, doc=doc)
            for t in told:
                self.assertEqual(sum(t in x for x in lines), 1, (t, lines))
            return lines
        for fact, left in (("선반에는 구운 접시가 줄지어 놓여 있고, 공방에 은은한 흙 냄새가 나요.", "선반에는 구운 접시가 줄지어 놓여 있어요."),
                           ("언덕 끝에 있는 벽돌 건물이고, 입구 옆에 고래 간판이 있어요.", "언덕 끝에 있는 벽돌 건물이에요."),
                           ("언덕 끝에 있는 벽돌 건물이고, 입구 옆에 고래 간판이 있는 도자기 공방이에요.", "언덕 끝에 있는 벽돌 건물이고, 도자기 공방이에요."),
                           ("2층 물레 자리에서는 대나무 숲이 바로 앞에 보이고, 아이와 함께 앉을 수 있어요.", "2층 물레 자리에서는 아이와 함께 앉을 수 있어요.")):
            lines = facts(fact)
            self.assertIn(left, lines)
            self.assertNotIn(fact, lines)
        self.assertFalse(any("간판이 있" in t for t in facts("입구 옆에 고래 간판이 있어요.", "수업은 두 시간이에요.")))
        for fact in ("입구 옆에 고래 간판이 세 개 있어요.", "문 옆에 앞치마 걸이가 있어요.", "자리마다 대나무 숲이 앞에 보여요.", "뒷마당에 우물이 있어요.", "공방에 나무 냄새가 나요."):
            self.assertTrue(any(t.endswith(fact) for t in facts(fact)), fact)                             # 앞에 공방 이름이 붙을 수 있어요
        need = "언덕 끝 달그락 공방 입구 옆에는 고래 간판이 있어요."
        self.assertIn(need, facts(need, doc={**DOC, "conditions": DOC["conditions"] + [cond("p", "required_phrase", phrase=need)]}))
        self.assertTrue(any("고래 간판이 있어요" in t for t in facts("입구 옆에 고래 간판이 있어요.", "수업은 두 시간이에요.", doc={**DOC, "conditions": DOC["conditions"] + [cond("n", "length", min=5000)]})))      # 가이드 글자 수가 먼저예요

    def test_the_writer_is_polite_without_a_card(self):
        """말투 카드가 없으면 "나는", "내가"를 맞춰요. "김이 나는"은 그대로예요 (2026-12-24 카티 결정)."""
        for text, want in (("나는 파랑 동생은 초록을 골랐어요.", "저는 파랑 동생은 초록을 골랐어요."), ("동생은 컵을 만들자는데 나는 접시로 했어요.", "동생은 컵을 만들자는데 저는 접시로 했어요."), ("이걸 다 내가 치웠어요.", "이걸 다 제가 치웠어요."),
                           ("김이 나는 가마를 봤어요.", None), ("꽃집에서 나는 꽃향기를 맡았어요.", None), ("뚜껑을 열면 나는 냄새가 좋아요.", None), ("소리 나는 쪽을 봤어요.", None), ("흙냄새가 나는 방이에요.", None), ("시내가 가까워요.", None), ("동생이 내가 낼게 하더라고요.", None), ('동생이 "내가 할래" 했어요.', None)):
            self.assertEqual(own.polite_me(text), want or text)
        memo = MEMO + "\n나는 파랑 물감을 골랐어요."
        blocks = [*self.BLOCKS, written("나는 파랑 물감을 골랐어요.")]
        self.assertIn("저는 파랑 물감을 골랐어요.", self.lines(blocks, memo=memo))
        self.assertFalse(any("저는 파랑 물감" in t for t in self.lines(blocks, memo=memo, card=CARD)))

    def test_the_next_day_comes_after_leaving(self):
        """첫 문단에 있던 다음 날 이야기는 마무리 문단의 "나올 때" 뒤로 가요 (2026-12-24)."""
        memo = "첫 문단에 쓸 경험: 가마 문을 열자 접시가 반짝였어요. 다음 날 아침에 그 접시에 빵을 담았어요.\n주말 오전에 다녀왔어요\n앞치마 끈이 짧아서 두 번 묶었어요. 나올 때 비가 왔어요."
        self.lines([written("주말 오전에 다녀왔어요.", "가마 문을 열자 접시가 반짝였어요.", "다음 날 아침에 그 접시에 빵을 담았어요."), written("앞치마 끈이 짧아서 두 번 묶었어요."), written("흙을 만졌어요."), written("나올 때 비가 왔어요.") + written("공방은 월요일에 쉬어요.", kind="guide")], memo=memo)
        text = " ".join(self.said)
        self.assertEqual(sorted(map(text.index, ("반짝", "끈이", "나올 때", "다음 날"))), [text.index(w) for w in ("반짝", "끈이", "나올 때", "다음 날")], text)

    def test_the_tasting_scene_stays_with_the_taste(self):
        """첫 장면에 이어 먹은 이야기는 맛 이야기 뒤, 위층에 올라가기 전이에요. "3시쯤 갔는데"는 문을 연 뒤에 두어요 (2026-12-24 카티 결정: 먹음 → 자리)."""
        memo = ("첫 문단에 쓸 경험: 호두파이를 자르자 김이 올라왔어요. 따뜻할 때 한 조각 먹었어요. 남은 반은 천천히 먹었어요.\n주말 오후에 다녀왔어요\n문 열자마자 종이 울렸어요. 천장이 높았어요.\n"
                "호두파이는 속이 촉촉했어요. 호두가 바삭하게 씹혔어요.\n쟁반을 들고 2층에 올라갔어요. 창밖이 다 산이었어요.\n정류장에서 5분쯤 걸었어요. 3시쯤 갔는데 창가 자리가 하나 남아 있었어요.")
        self.lines([written("주말 오후에 다녀왔어요.", "호두파이를 자르자 김이 올라왔어요."), written("정류장에서 5분쯤 걸었어요."), written("문 열자마자 종이 울렸어요.", "천장이 높았어요.", "3시쯤 갔는데 창가 자리가 하나 남아 있었어요."),
                    written("호두파이는 속이 촉촉했어요.", "호두가 바삭하게 씹혔어요."), written("쟁반을 들고 2층에 올라갔어요.", "창밖이 다 산이었어요."), written("따뜻할 때 한 조각 먹었어요.", "남은 반은 천천히 먹었어요."), written("공방은 월요일에 쉬어요.", kind="guide")], memo=memo)
        text = " ".join(self.said)
        order = ("김이", "정류장", "종이", "3시쯤", "촉촉", "한 조각", "남은 반", "2층에")
        self.assertEqual(sorted(map(text.index, order)), [text.index(w) for w in order], self.said)

    def test_the_first_paragraph_keeps_only_the_first_scene(self):
        """첫 문단에 섞인 다른 칸의 답은 같은 칸의 답 옆으로 가고, 가는 길은 그보다 앞이에요 (2026-12-24 카티 결정)."""
        memo = ("첫 문단에 쓸 경험: 가마 문을 열자 접시가 반짝였어요.\n주말 오후에 다녀왔어요\n동생과 같이 갔어요\n골목 끝에 굴뚝이 보여서 목욕탕인 줄 알았어요. 고래 간판 앞에서 사진부터 찍었어요.\n"
                "앞치마 끈이 짧아서 두 번 묶었어요.\n차에서 내려서 5분쯤 걸었어요. 나올 때 비가 왔어요.")
        opening = written("주말 오후에 다녀왔어요.", "동생과 같이 갔어요.", "가마 문을 열자 접시가 반짝였어요.")
        intro, rest = written("공방은 언덕 끝에 있어요.", kind="guide"), [written("앞치마 끈이 짧아서 두 번 묶었어요."), written("나올 때 비가 왔어요."), written("공방은 월요일에 쉬어요.", kind="guide")]
        road, house, sign = "차에서 내려서 5분쯤 걸었어요.", "골목 끝에 굴뚝이 보여서 목욕탕인 줄 알았어요.", "고래 간판 앞에서 사진부터 찍었어요."
        for blocks in ([opening + written(house) + intro, written(road), written(sign)],                          # 같은 칸의 답이 뒤에 있을 때
                       [opening + written(house) + intro, written(sign), written(road)],                          # 가는 길이 그보다 뒤에 있을 때
                       [opening + written(house, sign) + intro, written(road)],                                   # 그 칸의 답이 모두 첫 문단에 있을 때
                       [opening + written(house, sign, road) + intro]):
            self.lines(blocks + rest, memo=memo)
            text, order = " ".join(self.said), ("반짝", "차에서", "굴뚝", "고래", "끈이", "나올 때")
            self.assertEqual([text.count(w) for w in order], [1] * len(order), text)
            self.assertEqual(sorted(map(text.index, order)), [text.index(w) for w in order], text)
            first = next(t for t in self.said if "반짝" in t)
            self.assertFalse([w for w in order[1:] if w in first], first)
        made = {"title": "", "blocks": [{"kind": "text", "text": "", "parts": [{**p, "example": False} for p in b]} for b in (opening + written(house), written(road), written(sign), *rest)]}
        own.finish(made, own.rows_of(memo, False), Hand(), None, [], DOC, None, opens=False)
        self.assertIn("굴뚝", next(b["text"] for b in made["blocks"] if "반짝" in b["text"]))                      # 가이드가 첫 문단을 정했으면 그대로예요

    def test_the_rest_of_the_eating_scene_waits_for_the_order(self):
        """첫 장면에 이어 먹은 이야기는 주문한 이야기보다 앞에 두지 않아요. 먹은 이야기가 아니면 맛 이야기 뒤로 당기지 않아요 (2026-12-24)."""
        memo = ("첫 문단에 쓸 경험: 호두파이를 한입 먹자마자 동생 눈이 동그래졌어요. 빵인지 떡인지 계속 물어봤어요. 마지막 하나는 서로 먹으라고 미루다가 식었어요.\n주말 오후에 다녀왔어요\n"
                "호두파이랑 수프를 시켰어요. 호두파이는 속이 촉촉했어요.\n창가 의자가 푹신했어요.\n정류장에서 5분쯤 걸었어요. 3시쯤 갔는데 앞에 두 팀 있었어요.")
        self.lines([written("주말 오후에 다녀왔어요.", "호두파이를 한입 먹자마자 동생 눈이 동그래졌어요.", "빵인지 떡인지 계속 물어봤어요."), written("정류장에서 5분쯤 걸었어요.", "3시쯤 갔는데 앞에 두 팀 있었어요."), written("마지막 하나는 서로 먹으라고 미루다가 식었어요."),
                    written("호두파이랑 수프를 시켰어요.", "호두파이는 속이 촉촉했어요."), written("창가 의자가 푹신했어요."), written("공방은 월요일에 쉬어요.", kind="guide")], memo=memo)
        text = " ".join(self.said)
        order = ("동그래", "정류장", "두 팀", "시켰", "촉촉", "마지막", "푹신")
        self.assertEqual(sorted(map(text.index, order)), [text.index(w) for w in order], self.said)

    def test_two_answers_in_one_sentence_keep_the_arrival_first(self):
        memo = MEMO + "\n창가 자리에 앉았어요. 의자가 낮았어요.\n6시 조금 넘어 도착했더니 창가 자리가 하나 비어 있었어요."
        self.lines([*self.BLOCKS[:1], written("6시 조금 넘어 도착했더니 창가 자리가 하나 비어 있었어요.", "의자가 낮았어요."), *self.BLOCKS[1:]], memo=memo)
        text = " ".join(self.said)
        self.assertLess(text.index("6시 조금"), text.index("창가 자리에 앉"), self.said)

    def test_smells_and_views_end_a_note(self):
        self.assertEqual(own.sentences("방 들어가니까 나무냄새 남 퇴실할때 허브티 주심"), ["방 들어가니까 나무냄새 남", "퇴실할때 허브티 주심"])
        self.assertEqual(own.sentences("테라스에서 별 봄 모기 없어서 좋았음"), ["테라스에서 별 봄", "모기 없어서 좋았음"])
        self.assertEqual(own.sentences("따뜻한 봄 날씨라 좋았음"), ["따뜻한 봄 날씨라 좋았음"])

    def test_a_pity_starts_its_own_paragraph(self):
        memo = MEMO + "\n고민한 것은 버스였어요. 한 시간에 한 대라 정류장에서 오래 서 있었어요."
        self.lines([*self.BLOCKS[:2], written("유약은 초록이랑 파랑중에 고민하다가 초록으로 골랐어요.", "동생은 파랑 골라서 나란히 두고 사진찍었어요.", "고민한 것은 버스였어요."), written("한 시간에 한 대라 정류장에서 오래 서 있었어요."), *self.BLOCKS[2:]], memo=memo)
        self.assertTrue(any(re.match("고민한 것은 버스였어요. 한 시간에", t) for t in self.said), self.said)

    def test_an_earlier_scene_is_not_pulled_behind_a_later_one(self):
        """앞으로 옮겨 둔 기다린 이야기가 같은 칸의 앞 문장을 따라 뒤로 가지 않아요 (2026-12-24 카티 결정)."""
        a, b, c, d, e, f = self.SCENE
        text = self.scene([written("주말 오전에 다녀왔어요.", a), written(self.DAY[1]), written("앞치마 끈이 짧아서 두 번 묶었어요.", "흙 세 덩이를 나눠 받았어요."), written(b, c, d), written(self.DAY[0]), written(e, f)])
        self.assertLess(text.index("20분"), text.index("따라"), text)

    def test_an_answer_that_starts_with_a_number_follows_the_one_before(self):
        """"2,500원은 동생이 냈어요"는 앞 문장이 있어야 무엇의 값인지 알 수 있어요 (2026-12-24 카티 결정)."""
        memo = MEMO + "\n가마 앞에서 엽서를 한 장 골랐어요. 2,500원은 동생이 냈어요. 버스를 놓쳐서 언덕을 걸어 내려왔어요."
        card, last = "가마 앞에서 엽서를 한 장 골랐어요.", written("2,500원은 동생이 냈어요.", "버스를 놓쳐서 언덕을 걸어 내려왔어요.")
        for some in ([written("주말 오전에 다녀왔어요."), written(card), *self.BLOCKS[1:], last],                               # 다른 문단에 떨어져 있어요
                     [written("주말 오전에 다녀왔어요."), *self.BLOCKS[1:3], written("월요일은 쉬어요.", "주차는 못 해요.", kind="guide") + written(card), last]):
            self.lines(some, memo=memo)
            self.assertEqual(sum("엽서를 한 장 골랐어요. 2,500원은 동생이 냈어요." in t for t in self.said), 1, self.said)      # 같은 문단이에요
        two = {**CARD, "paragraph": {"sentences_median": 2}}                                                                 # 두 문장씩 나누면 둘 사이가 갈리는 자리예요
        self.lines([written("주말 오전에 다녀왔어요."), *self.BLOCKS[1:], written("월요일은 쉬어요.", kind="guide") + written(card) + last], memo=memo, card=two)
        self.assertEqual(sum("엽서를 한 장 골랐어요. 2,500원은 동생이 냈어요." in t for t in self.said), 1, self.said)

    def test_two_short_neighbours_become_one_line(self):
        at = {k: next(i for i, s in enumerate(self.ROWS) if s.startswith(k)) for k in ("첫번째는", "두번째", "유약은", "구운", "앞치마")}
        blocks = [written(*self.ROWS[:4]), written(*self.ROWS[4:7]), written(*self.ROWS[7:10]), written(*self.ROWS[10:])]
        lines = self.lines(blocks, join={at["첫번째는"]: "는데", at["구운"]: "고"})
        self.assertIn("첫번째는 옆으로 무너져서 다시 뭉쳤는데 두번째부터는 덜 흔들렸어요.", lines)
        self.assertFalse(any("받았고" in t for t in lines), lines)                                     # "-고"가 두 번 나와요
        lines = self.lines(blocks, join={at["첫번째는"] - 1: "고", at["첫번째는"]: "는데"})                # 셋은 잇지 않아요
        self.assertTrue(all(sum(own._share(s, t) >= 0.85 for s in self.ROWS[4:7]) <= 2 for t in lines), lines)
        self.assertEqual(sum("동생은 파랑 골라서" in t and "유약은" in t for t in self.lines(blocks, join={at["유약은"]: "고"})), 0)      # 60자를 넘어요

    def boxes(self, gap):
        first, second = "앞치마를 파란색으로 골랐어요.", "창밖에 감나무가 서 있었어요."
        lines = self.lines([written("주말 오전에 다녀왔어요."), written(first, second)], memo=f"주말 오전에 다녀왔어요\n{first}{gap}{second}", join={1: "는데"})
        return [t in lines for t in ("앞치마를 파란색으로 골랐는데 창밖에 감나무가 서 있었어요.", first, second)]

    def test_answers_from_two_boxes_are_not_joined(self):
        """AI가 이을 곳으로 골라도 칸이 다른 두 답은 잇지 않아요 (2027-01-01 카티 결정)."""
        self.assertEqual(self.boxes("\n"), [False, True, True])

    def test_answers_from_one_box_are_still_joined(self):
        self.assertEqual(self.boxes(" "), [True, False, False])

    def test_when_and_who_still_become_one_line(self):
        """다녀온 때와 같이 간 사람은 칸이 달라도 한 문장이에요."""
        memo = "일요일 오후에 다녀왔어요\n언니와 같이 갔어요\n앞치마를 파란색으로 골랐어요."
        lines = self.lines([written("일요일 오후에 다녀왔어요.", "언니와 같이 갔어요."), written("앞치마를 파란색으로 골랐어요.")], memo=memo)
        self.assertIn("일요일 오후에 언니와 같이 다녀왔어요.", lines)

    def test_words_that_repeat_or_turn_the_story_are_not_joined(self):
        for a, b in (("창가가 다 차서 15분쯤 기다렸어요.", "기다리는 동안 책을 읽었어요."), ("귤을 샀어요.", "저녁엔 불을 피웠어요."), ("덜 미끄러졌어요.", "다만 자꾸 내려왔어요."),
                     ("남은 양이 보여요.", "거울 문에 걸렸어요."), ("급하게 받았어요.", "넉넉히 눌렀거든요."), ("두 번 꺾였는데 찾았어요.", "문이 컸어요.")):
            self.assertIsNone(own._linked(a, b, "고"), (a, b))

    def test_what_was_seen_may_end_that_way(self):
        for text, want in (("빛이 천장까지 비쳤어요.", "빛이 천장까지 비치더라고요."), ("엄마가 웃으셨어요!", "엄마가 웃으시더라고요!"), ("문이 열려 있었어요.", "문이 열려 있더라고요."),
                           ("가위로 잘라 먹었어요.", None), ("한참 쳐다봤어요.", None), ("공을 던졌어요.", None), ("남은 양이 보여요.", None), ("요.", None)):
            self.assertEqual(own._saw(text), want, text)
        seen = [i for i, s in enumerate(self.ROWS) if "흔들렸" in s or "불편" in s or "무너져서" in s]
        self.assertLessEqual(sum("더라고요" in t for t in self.lines(seen=seen)), own.SEEN_MAX)
        self.assertFalse(any("더라고요" in t for t in self.lines(card=CARD, seen=seen)))                    # 말투 카드에 없는 끝이에요

    def test_the_same_fact_is_told_once(self):
        """가이드의 사실끼리 겹치면 더 많이 말한 문장만 남겨요. 꼭 넣을 문구는 남아요."""
        whole = "수업은 오전 10시부터 저녁 7시까지이고 월요일은 쉬어요."
        need = "달그락 공방은 물레 자리가 여섯 개라서 넉넉하게 앉아요."
        facts = [written("수업은 오전 10시부터예요.", whole, "물레 자리가 여섯 개예요.", kind="guide"), written("월요일은 쉬어요.", "화요일은 쉬어요.", need, "물레 자리는 여섯 개라서 넉넉하게 앉아요.", kind="guide")]
        lines = self.lines(self.BLOCKS + facts, doc={**DOC, "conditions": DOC["conditions"] + [cond("p", "required_phrase", phrase=need)]})
        for gone in ("수업은 오전 10시부터예요.", "월요일은 쉬어요."):
            self.assertNotIn(gone, lines)
        for left in (whole, need, "화요일은 쉬어요."):
            self.assertIn(left, lines)

    def test_the_keyword_moves_to_the_fact_that_stays(self):
        """겹치는 사실은 키워드가 들었어도 하나만 남기고, 키워드는 남은 문장에 옮겨요 (2026-12-24 카티 결정)."""
        doc = {**DOC, "conditions": [cond("k", "keyword_count", keywords=["흙빛동 공방"], min=9)]}
        for one, two, want in (("흙빛동 공방 수업은 오전 10시부터예요.", "수업은 오전 10시부터이고 월요일은 쉬어요.", "흙빛동 공방 수업은 오전 10시부터이고 월요일은 쉬어요."),
                               ("흙빛동 공방은 동반 1인까지 무료로 드려요.", "공방은 동반 1인까지 무료이고 앞치마도 빌려줘요.", "흙빛동 공방은 동반 1인까지 무료이고 앞치마도 빌려줘요.")):
            lines = self.lines(self.BLOCKS + [written(one, two, kind="guide")], doc=doc)
            self.assertIn(want, lines)
            self.assertNotIn(one, lines)
            self.assertNotIn(two, lines)
        lines = self.lines(self.BLOCKS[:3] + [written("흙빛동 공방은 32,000원이에요.", "접시는 32,000원이에요.", kind="guide")], doc=doc)      # 값만 같고 다른 것이에요
        self.assertEqual(sum("32,000원" in t for t in lines), 2, lines)

    def test_a_fact_and_an_answer_about_one_thing_become_one_line(self):
        fact, blocks = "주차는 언덕 아래에 할 수 있어요.", self.BLOCKS + [written("주차는 언덕 아래에 할 수 있어요.", kind="guide")]
        n = next(i for i, s in enumerate(self.ROWS) if s.startswith("주차할데"))
        good = "언덕 아래에 할 수 있는 주차할 데 없어서 두 바퀴 돌았어요."
        self.assertNotIn(good, self.lines(blocks, met=[(n, fact, good)]))                   # 합치면 키워드가 모자라져요
        doc = {**DOC, "conditions": []}
        lines = self.lines(blocks, met=[(n, fact, good)], doc=doc)
        self.assertIn(good, lines)
        self.assertEqual((sum("언덕 아래" in t for t in lines), sum("바퀴 돌았" in t for t in lines)), (1, 1), lines)
        for bad in ("언덕 아래에 할 수 있는 주차할 데 없어서 힘들게 두 바퀴 돌았어요.",      # 어디에도 없는 말
                    "언덕에 할 수 있는 주차할 데 없어서 두 바퀴 돌았어요.",                    # 사실이 빠져요
                    "언덕 아래에 할 수 있는 주차할 데 없었어요."):
            lines = self.lines(blocks, met=[(n, fact, bad)], doc=doc)
            self.assertNotIn(bad, lines)
            self.assertIn(fact, lines)
            self.assertEqual(sum("두바퀴 돌았" in t for t in lines), 1, lines)

    def test_a_fact_with_a_price_a_time_or_a_number_is_never_put_into_an_answer(self):
        """"1세트 2,500원인 교환용 패킹을 씻어서"는 틀린 말이에요 (2026-12-24 카티 결정)."""
        n = next(i for i, s in enumerate(self.ROWS) if s.startswith("주차할데"))
        for fact, text in (("주차는 언덕 아래에 두 대까지 할 수 있어요.", "언덕 아래에 두 대까지 할 수 있는 주차할 데 없어서 두 바퀴 돌았어요."),
                           ("주차는 1시간 1,000원이에요.", "1시간 1,000원인 주차할 데 없어서 두 바퀴 돌았어요."), ("주차는 오전에 할 수 있어요.", "오전에 할 수 있는 주차할 데 없어서 두 바퀴 돌았어요."),
                           ("주차는 무료예요.", "무료인 주차할 데 없어서 두 바퀴 돌았어요.")):
            lines = self.lines(self.BLOCKS + [written(fact, kind="guide")], met=[(n, fact, text)], doc={**DOC, "conditions": []})
            self.assertNotIn(text, lines)
            self.assertIn(fact, lines)

    def test_the_same_answers_give_the_same_draft_every_time(self):
        """서버를 켤 때마다 파이썬의 묶음 차례가 달라져도 견주는 낱말이 같아요 (2026-12-24 카티 결정)."""
        code = ("import sys; sys.stdout.reconfigure(encoding='utf-8'); from packages.draft import own; "
                "print([sorted(own._content(s, [])) for s in ('방마다 툇마루가 있는 언덕 아래 공방이에요', '물레를 돌리면 흙이 올라와요', '접시는 가마에 넣어요', '동반 한 명까지 들어와요')])")
        got = {subprocess.run([sys.executable, "-c", code], cwd=ROOT, env={**os.environ, "PYTHONHASHSEED": str(k)}, capture_output=True, text=True, encoding="utf-8", check=True).stdout for k in range(1, 7)}
        self.assertEqual(len(got), 1, got)

    def test_the_draft_ends_with_the_recommendation_alone(self):
        """추천하는 문장만 끝으로 옮기고, 추천 대상과 낱말이 겹치는 경험은 겪은 자리에 그대로 둬요 (2026-12-29 카티 결정). 그 뒤에는 태그와 블로거의 마무리 인사만 남아요."""
        tags = [{"kind": "text", "text": "다음에 또 올게요.", "parts": [{"text": "다음에 또 올게요.", "from": ["style"], "example": False}]}, {"kind": "text", "text": "#흙빛동공방", "fixed": True}]
        facts = [written("월요일은 쉬어요.", "주차는 못 해요.", kind="guide")]
        lines = self.lines(self.BLOCKS + facts, extra=tags, memo=MEMO.replace("손으로 만드는 걸 좋아하는", "접시를 구워서 쓰고 싶은"))
        self.assertEqual(self.said[-3:], ["접시를 구워서 쓰고 싶은 사람에게 흙빛동 공방을 추천해요.", "다음에 또 올게요.", "#흙빛동공방"])
        told = next(i for i, t in enumerate(lines) if "택배로 받았" in t)
        self.assertIn("초록색이 진해서", lines[told + 1])                                         # 이어 적은 문장 옆이에요
        self.assertEqual(sum("택배로 받았" in t for t in lines), 1)
        self.lines(self.BLOCKS + facts, extra=tags[1:])
        self.assertEqual(self.said[-2:], ["손으로 만드는 걸 좋아하는 사람에게 흙빛동 공방을 추천해요.", "#흙빛동공방"])

    def test_the_first_paragraph_tells_when_and_then_the_moment(self):
        blocks = [written("흙빛동 언덕 끝에 있는 단층 공방이에요.", kind="guide"), written("흙이 손끝에서 쑥 올라왔어요.", "주말 오전에 다녀왔어요.")] + self.BLOCKS[2:]
        self.lines(blocks)
        self.assertTrue(self.said[0].startswith("주말 오전에 동생과 같이 다녀왔어요. 물레 돌리는데"), self.said[0])

    def test_a_long_recommendation_is_still_the_last_line(self):
        rows = own.rows_of("흙을 만지는 건 좋아하는데 무엇부터 배워야 할지 모르는 사람에게 추천해요\n흙을 오래 만졌더니 손이 조금 거칠어졌고 그래서 크림을 발랐어요", False)
        self.assertEqual([r["pick"] for r in rows], [True, False])

    def test_a_missing_name_goes_to_facts_without_a_subject(self):
        doc = {**DOC, "conditions": [cond("k", "keyword_count", keywords=["흙빛동 공방"], min=2)]}
        lines = self.lines([written("주말 오전에 다녀왔어요."), written("화요일부터 토요일까지 열어요.", "물은 셀프예요.", kind="guide")], doc=doc)
        self.assertIn("흙빛동 공방은 화요일부터 토요일까지 열어요.", lines)
        self.assertIn("물은 셀프예요.", lines)

    def test_a_scrap_of_an_answer_is_not_left_as_a_heading(self):
        blocks = [written("주말 오전에 다녀왔어요."), written("다시 뭉침"), written("선생님이 흙을 세 덩이 나눠 주셨어요.")]
        self.lines(blocks)
        self.assertNotIn("다시 뭉침", self.said)

    def test_a_search_word_is_not_used_as_a_name(self):
        """"도자기 공방 추천"은 물건 이름이 아니라 찾는 말이에요. 추천하는 문장에만 넣어요."""
        doc = {**DOC, "conditions": [cond("k", "keyword_count", keywords=["도자기 공방 추천"], min=4)]}
        lines = self.lines(self.BLOCKS + [written("손으로 만드는 걸 좋아하는 사람에게 추천해요."), written("화요일부터 토요일까지 열어요.", kind="guide")], doc=doc)
        self.assertEqual([t for t in lines if "도자기 공방 추천" in t], ["손으로 만드는 걸 좋아하는 사람에게 도자기 공방 추천해요."])

    def test_answers_told_backwards_go_back_in_order(self):
        blocks = [written("주말 오전에 다녀왔어요."), written("두번째부터는 덜 흔들렸어요."), written("흙빛동 언덕 끝에 있는 단층 공방이에요.", kind="guide"), written("선생님이 흙 세덩이 나눠주심!", "첫번째는 옆으로 무너져서 다시 뭉침ㅠㅠ")]
        text = " ".join(self.lines(blocks))
        self.assertLess(text.index("나눠"), text.index("무너져서"))
        self.assertLess(text.index("무너져서"), text.index("덜 흔들렸"))

    def test_cons_the_guide_forbids_are_not_told(self):
        said = [r["said"] for r in own.rows_of(MEMO, True)]
        self.assertFalse(any("불편" in s for s in said))
        self.assertTrue(any("두바퀴" in s for s in said))


class Make(unittest.TestCase):
    """초안 만들기의 처음부터 끝까지."""

    def make(self, memo, hand):
        self.sent = []

        def fake(request):
            if "<answers>" not in request["messages"][0]["content"]:
                return {"title": "흙빛동 공방 후기", "blocks": [block(*b) for b in InPlace.BLOCKS]}, {"input_tokens": 10}
            self.sent.append(request)
            return hand(request)
        with mock.patch.object(draft, "call_llm", fake):
            made = draft.make(DOC, None, memo=memo, product="달그락 공방", guide_text=GUIDE)
        return " ".join(p["text"] for b in made["blocks"] for p in b.get("parts") or [])

    def test_the_draft_is_the_same_when_the_small_model_fails(self):
        def broken(_):
            raise RuntimeError("끊김")
        good = self.make(MEMO, lambda r: ({"rows": [], "same": [], "pairs": [], "seen": []}, {"input_tokens": 3}))
        self.assertTrue(any("<facts>" in r["messages"][0]["content"] for r in self.sent))
        self.assertEqual({m: u["input_tokens"] for m, u in draft.last_call.hand.items()},
                         {m: 3 * sum(r["model"] == m for r in self.sent) for m in (own.HAND_MODEL, own.MEET_MODEL)})      # 모델마다 값이 달라서 따로 세요
        self.assertEqual(self.make(MEMO, broken), good)
        self.assertEqual(draft.last_call.hand, {})
        self.assertEqual(self.make(MEMO, lambda r: ("글", None)), good)
        self.assertNotRegex(good, "ㅋ|ㅠ|올라옴|신기")

    def test_only_refused_lines_are_asked_again(self):
        """작은 모델이 말을 더한 문장만 초안 모델에 한 번 더 물어요. 더한 말은 초안에 남지 않아요."""
        def helper(r):
            asked = [ln.split(": ", 1) for ln in r["messages"][0]["content"].splitlines()[1:-1]] if r["system"].startswith("너는 블로거가 급히") else []
            if r["model"] == own.MEET_MODEL and asked:
                again.append([t for _, t in asked])
            return {"rows": [{"n": int(n), "say": ("엄청 " if "택배" in t else "") + own.tell(t)} for n, t in asked], "same": [], "pairs": [], "seen": []}, {"input_tokens": 1}
        again = []
        made = self.make(MEMO, helper)
        self.assertEqual(again, [["구운 접시는 3주 뒤에 택배로 받음"]])
        self.assertNotIn("엄청", made)

    def test_an_error_while_retelling_gives_the_draft_before_it(self):
        """다듬다가, 또는 다듬을 준비를 하다가 오류가 나도 초안은 나와요 (2026-12-24 카티 결정)."""
        quiet = lambda r: ({"rows": [], "same": [], "pairs": [], "seen": []}, {"input_tokens": 3})
        with mock.patch.object(own, "finish", lambda *a: None):
            before = self.make(MEMO, quiet)                                      # 다듬기 전의 초안
        self.assertNotEqual(self.make(MEMO, quiet), before)
        self.assertIsNone(draft.last_call.failed)

        def broken(*a, **k):
            raise KeyError("물레 돌리는데")
        for name in ("retell", "close", "marks"):                                # 처음, 중간, 끝: 고치다 만 글이 섞이지 않아요
            with mock.patch.object(own, name, broken):
                self.assertEqual(self.make(MEMO, quiet), before, name)
            self.assertEqual(draft.last_call.failed, ("finish", "KeyError"))
            self.assertTrue(draft.last_call.hand)                                     # 이미 부른 값은 그대로 세요
        for name in ("rows_of", "Hand", "ThreadPoolExecutor"):
            with mock.patch.object(own, name, broken):
                self.assertEqual(self.make(MEMO, quiet), before, name)
            self.assertEqual((draft.last_call.failed, draft.last_call.hand), (("hand", "KeyError"), {}))

    def test_a_short_answer_is_left_alone(self):
        self.make("동생과 같이 갔어요", lambda r: ({}, None))
        self.assertEqual(self.sent, [])


if __name__ == "__main__":
    unittest.main()
