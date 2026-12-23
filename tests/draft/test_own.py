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

    def __init__(self, says=(), met=(), join=(), seen=(), ends=()):
        self.how, self.last = (dict(join), set(seen)), list(ends)
        self.got = {n: {"n": n, "say": t, "join": ""} for n, t in dict(says).items()}
        self.facts, self.pairs = [x[1] for x in met], [(x[0], i, x[2]) for i, x in enumerate(met)]

    def met(self):
        return self.pairs

    def joined(self):
        return self.how

    def endings(self):
        return self.last

    def says(self):
        return self.got


class InPlace(unittest.TestCase):
    """초안의 경험 문장을 적은 답으로 바꿔요. 가이드의 사실 문장은 그대로예요."""
    BLOCKS = [written("물레를 돌리는데 흙이 손끝에서 쑥 올라와서 신기했어요.", "주말 오전에 다녀왔어요."), written("흙빛동 언덕 끝에 있는 단층 공방이에요.", kind="guide"),
              written("흙빛동 공방은 주차할데 없어서 두바퀴 돌았어요.", "선생님이 흙 세덩이 나눠주심!"),
              written("유약은 초록이랑 파랑중에 고민하다가 초록으로 고름", "주차할데 없어서 두바퀴 돌았어요") + written("체험 값은 32,000원이에요.", kind="guide")]
    ROWS = [r["said"] for r in own.rows_of(MEMO, False)]

    def lines(self, blocks=None, says=(), card=None, met=(), doc=DOC, join=(), seen=(), ends=(), extra=(), memo=MEMO):
        made = {"title": "", "blocks": [{"kind": "text", "text": "", "parts": [{**p, "example": False} for p in b]} for b in blocks or self.BLOCKS] + list(extra)}
        own.finish(made, own.rows_of(memo, False), Hand(says, met, join, seen, ends), card, ["흙빛동 공방", "달그락 공방"], doc, "달그락 공방")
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

    def test_the_draft_ends_with_one_experience_and_the_recommendation(self):
        """끝 문단은 추천 대상과 같은 낱말이 있는 경험 하나와 추천이고 (2026-12-24 카티 결정), 그 뒤에는 태그와 블로거의 마무리 인사만 남아요."""
        at = lambda k: next(i for i, s in enumerate(self.ROWS) if s.startswith(k))
        tags = [{"kind": "text", "text": "다음에 또 올게요.", "parts": [{"text": "다음에 또 올게요.", "from": ["style"], "example": False}]}, {"kind": "text", "text": "#흙빛동공방", "fixed": True}]
        facts = [written("월요일은 쉬어요.", "주차는 못 해요.", kind="guide")]
        rec, ends = "접시를 구워서 쓰고 싶은 사람에게 흙빛동 공방을 추천해요.", [at("물레"), at("앞치마"), at("나도"), at("생각보다"), at("구운")]      # 첫 문단 경험, 아쉬운 일, 앞 문장에 기대는 말은 옮기지 않아요
        lines = self.lines(self.BLOCKS + facts, ends=ends, extra=tags, memo=MEMO.replace("손으로 만드는 걸 좋아하는", "접시를 구워서 쓰고 싶은"))
        self.assertEqual(self.said[-3:], ["구운 접시는 3주 뒤에 택배로 받았어요. " + rec, "다음에 또 올게요.", "#흙빛동공방"])
        self.assertEqual(sum("택배로 받았" in t for t in lines), 1)
        rec = "손으로 만드는 걸 좋아하는 사람에게 흙빛동 공방을 추천해요."
        lines = self.lines(self.BLOCKS + facts, ends=ends, extra=tags[1:])                    # 같은 낱말이 없으면 추천하는 문장만
        self.assertEqual(self.said[-2:], [rec, "#흙빛동공방"])
        self.assertEqual(sum("택배로 받았" in t for t in lines), 1)
        self.lines(self.BLOCKS + facts, extra=tags[1:])
        self.assertEqual(self.said[-2:], [rec, "#흙빛동공방"])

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
        good = self.make(MEMO, lambda r: ({"rows": [], "same": [], "pairs": [], "seen": [], "ends": []}, {"input_tokens": 3}))
        self.assertTrue(any("<facts>" in r["messages"][0]["content"] for r in self.sent))
        self.assertEqual({m: u["input_tokens"] for m, u in draft.last_hand.items()},
                         {m: 3 * sum(r["model"] == m for r in self.sent) for m in (own.HAND_MODEL, own.MEET_MODEL)})      # 모델마다 값이 달라서 따로 세요
        self.assertEqual(self.make(MEMO, broken), good)
        self.assertEqual(draft.last_hand, {})
        self.assertEqual(self.make(MEMO, lambda r: ("글", None)), good)
        self.assertNotRegex(good, "ㅋ|ㅠ|올라옴|신기")

    def test_only_refused_lines_are_asked_again(self):
        """작은 모델이 말을 더한 문장만 초안 모델에 한 번 더 물어요. 더한 말은 초안에 남지 않아요."""
        def helper(r):
            asked = [ln.split(": ", 1) for ln in r["messages"][0]["content"].splitlines()[1:-1]] if r["system"].startswith("너는 블로거가 급히") else []
            if r["model"] == own.MEET_MODEL and asked:
                again.append([t for _, t in asked])
            return {"rows": [{"n": int(n), "say": ("엄청 " if "택배" in t else "") + own.tell(t)} for n, t in asked], "same": [], "pairs": [], "seen": [], "ends": []}, {"input_tokens": 1}
        again = []
        made = self.make(MEMO, helper)
        self.assertEqual(again, [["구운 접시는 3주 뒤에 택배로 받음"]])
        self.assertNotIn("엄청", made)

    def test_an_error_while_retelling_gives_the_draft_before_it(self):
        """다듬다가, 또는 다듬을 준비를 하다가 오류가 나도 초안은 나와요 (2026-12-24 카티 결정)."""
        quiet = lambda r: ({"rows": [], "same": [], "pairs": [], "seen": [], "ends": []}, {"input_tokens": 3})
        with mock.patch.object(own, "finish", lambda *a: None):
            before = self.make(MEMO, quiet)                                      # 다듬기 전의 초안
        self.assertNotEqual(self.make(MEMO, quiet), before)
        self.assertIsNone(draft.last_failed)

        def broken(*a, **k):
            raise KeyError("물레 돌리는데")
        for name in ("retell", "close", "marks"):                                # 처음, 중간, 끝: 고치다 만 글이 섞이지 않아요
            with mock.patch.object(own, name, broken):
                self.assertEqual(self.make(MEMO, quiet), before, name)
            self.assertEqual(draft.last_failed, ("finish", "KeyError"))
            self.assertTrue(draft.last_hand)                                     # 이미 부른 값은 그대로 세요
        for name in ("rows_of", "Hand", "ThreadPoolExecutor"):
            with mock.patch.object(own, name, broken):
                self.assertEqual(self.make(MEMO, quiet), before, name)
            self.assertEqual((draft.last_failed, draft.last_hand), (("hand", "KeyError"), {}))

    def test_a_short_answer_is_left_alone(self):
        self.make("동생과 같이 갔어요", lambda r: ({}, None))
        self.assertEqual(self.sent, [])


if __name__ == "__main__":
    unittest.main()
