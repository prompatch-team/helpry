"""끝맺음을 섞어 쓰는 말투 카드와, 앞말을 받는 답·같이 간 사람 지키기 (2026-12-30 카티 결정). 글과 카드는 모두 지어냈어요. AI API를 부르지 않아요."""

import copy
import json
import re
import time
import unittest
from unittest import mock

from packages.draft import draft, own, short, voice
from tests.draft.test_short_said import PLAIN, flat, made

MIXED = {"tails": [{"form": "요", "share": 0.6}, {"form": "다", "share": 0.3}], "endings": [{"form": "어요", "share": 0.5}, {"form": "니다", "share": 0.3}],
         "paragraph": {"sentences_median": 2}, "marks": {"emoji_body_per_100": 20, "favorite_emoji": ["✔", "🌿"]}}
part = lambda text, by="memo": {"text": text, "from": [by], "example": by == "example"}
doc = lambda *paragraphs: {"title": "종이배 문구점에 다녀왔어요", "blocks": [{"kind": "text", "text": " ".join(p["text"] for p in ps), "parts": list(ps)} for ps in paragraphs]}
texts = lambda d: [p["text"] for b in d["blocks"] for p in b["parts"]]


class MixedCard(unittest.TestCase):
    def test_endings_come_near_the_card_and_are_spread_out(self):
        d = doc(*[[part(f"연필 {n}자루를 골랐어요."), part(f"[예시] 서랍 {n}칸을 열어 봤어요.", "example")] for n in range(10)])
        before = copy.deepcopy(d)
        voice.endings(d, MIXED, [])
        polite = [n for n, t in enumerate(texts(d)) if t.endswith("니다.")]
        self.assertEqual(len(polite), 6)
        self.assertTrue(all(b - a >= 2 for a, b in zip(polite, polite[1:])))
        for a, b in zip(before["blocks"], d["blocks"]):
            for p, q in zip(a["parts"], b["parts"]):
                self.assertEqual((p["from"], p["example"], re.findall(r"\d+", p["text"])), (q["from"], q["example"], re.findall(r"\d+", q["text"])))

    def test_questions_greetings_heads_and_fixed_lines_stay(self):
        keep = [part("어떤 연필이 좋을까요?"), part("드디어 샀어요!"), part("안녕하세요, 모래예요.", "style"), part("고른 까닭이에요", "head"), part("예약은 전화로 받아요.", "guide")]
        d = doc(*[[copy.deepcopy(p)] for p in keep], [part("연필을 골랐어요.")])
        d["blocks"].append({"kind": "text", "text": "제품을 제공받아 썼어요.", "fixed": True, "parts": [part("제품을 제공받아 썼어요.", "guide")]})
        voice.follow(d, {**MIXED, "tails": [{"form": "요", "share": 0.35}, {"form": "다", "share": 0.6}], "endings": [{"form": "니다", "share": 0.6}], "marks": {}}, ["예약은 전화로 받아요"])
        self.assertEqual(texts(d), [*(p["text"] for p in keep), "연필을 골랐습니다.", "제품을 제공받아 썼어요."])
        self.assertEqual(d["title"], "종이배 문구점에 다녀왔어요")

    def test_no_card_and_a_one_way_card_keep_the_endings(self):
        for card in (None, {"tails": [{"form": "요", "share": 1}]}, {"tails": [{"form": "다", "share": 1}], "endings": [{"form": "했다", "share": 1}]}):
            d = doc([part("연필을 골랐어요.")], [part("종이가 두꺼워요.", "guide")])
            was = texts(d)
            voice.follow(d, card, [])
            self.assertEqual(texts(d), was)

    def test_a_fact_keeps_its_mark_when_only_the_ending_changes(self):
        reply = {"title": "종이배 문구점 후기", "blocks": [{"kind": "text", "parts": [{"text": t, "from": ["guide"]} for t in ps]} for ps in (["연필은 3,000원이에요.", "공책은 5,000원이에요."], ["지우개는 1,000원이에요.", "가위는 7,000원이에요."])]}
        with mock.patch.object(draft, "call_llm", lambda request: (json.loads(json.dumps(reply)), {"input_tokens": 1, "output_tokens": 1})):
            out = draft.make(PLAIN, MIXED, product="종이배 문구점", guide_text="- 연필 3,000원\n- 공책 5,000원\n- 지우개 1,000원\n- 가위 7,000원")
        facts = [p for b in out["blocks"] for p in b.get("parts") or [] if "00원" in p["text"]]
        self.assertTrue(any("입니다" in p["text"] for p in facts))
        self.assertFalse(any(p["example"] for p in facts))

    def test_an_emoji_goes_only_after_a_happy_line(self):
        d = doc([part("종이 냄새가 좋았어요."), part("연필은 3,000원이에요.", "guide")], [part("가위는 별로 안 좋았어요."), part("서랍을 열어 봤어요.")], [part("색이 예뻐서 골랐어요.")])
        voice.emoji(d, MIXED, [])
        self.assertEqual([t for t in texts(d) if "🌿" in t], ["종이 냄새가 좋았어요. 🌿"])
        self.assertNotIn("✔", " ".join(texts(d)))

    def test_a_long_run_of_the_same_letter_is_quick(self):
        for text in ("요" * 20000, "가은 " * 8000, "친구랑 " * 4000, "." * 20000, "좋" * 20000):
            d, start = doc([part(text), part("갔어요.")]), time.perf_counter()
            voice.follow(d, MIXED, [])
            short.leans([{"said": "갔음", "line": 0, "pick": False}, {"said": text, "line": 0, "pick": False}], 1)
            short.right_people(d, [{"said": "친구랑 갔음", "line": 0, "pick": False}])
            self.assertLess(time.perf_counter() - start, 2, text[:5])


class ForWhom(unittest.TestCase):
    """단추로 고른 추천할 사람 문장의 끝말 셋 (2027-01-01 카티 결정)."""
    CHIP = "혼자 쉬고 싶은 사람에게 추천해요"

    def ended(self, memo, text=None, card=None, fixed=(), fits=lambda: True):
        d = doc([part(text or memo.splitlines()[-1] + ".")])
        voice.follow(d, card, list(fixed), fits, memo, "달그락")
        return texts(d)[0], d

    def test_the_buttons_on_the_screen_are_the_same(self):
        from pathlib import Path
        js = (Path(voice.__file__).parents[2] / "apps/web-legacy/draft.js").read_text(encoding="utf-8")
        self.assertEqual({x for row in re.findall(r"fans: \[([^\]]+)\]", js) for x in re.findall(r"'([^']+)'", row)}, set(voice.FANS))

    def test_three_endings_and_the_same_answer_keeps_its_own(self):
        memos = [f"컵을 {n}개 만들었어요\n{self.CHIP}" for n in range(1, 30)]
        got = [self.ended(m)[0] for m in memos]
        self.assertEqual(got, [self.ended(m)[0] for m in memos])
        self.assertEqual(set(got), {f"혼자 쉬고 싶은 사람에게 {end}" for end in ("추천해요.", "추천하고 싶어요.", "권하고 싶어요.")})
        told = lambda d, m: [n for n in draft.answer_notes(d, {"campaign_type": "체험", "conditions": []}, m, "달그락") if self.CHIP in n["note"]]
        for m, t in zip(memos, got):                     # 다른 끝말도 넣은 답으로 봐요. 문장이 정말 없으면 알려요
            self.assertEqual(told(self.ended(m)[1], m), [], t)
            self.assertEqual(len(told(doc([part(m.splitlines()[0] + ".")]), m)), 1)

    def test_two_chosen_people_end_differently(self):
        memo = f"{self.CHIP}\n사진 찍기 좋아하는 사람에게 추천해요"
        d = doc([part(ln + ".") for ln in memo.splitlines()])
        voice.follow(d, None, [], memo=memo, product="달그락")
        self.assertEqual(len({t.split("에게 ")[1] for t in texts(d)}), 2)

    def test_the_card_ending_stays(self):
        for now, ends in (("추천한다.", {"추천한다.", "추천하고 싶다.", "권하고 싶다."}), ("추천합니다.", {"추천합니다.", "추천하고 싶습니다.", "권하고 싶습니다."}), ("추천함", {"추천함", "추천하고 싶음", "권하고 싶음"}), ("돌담길 공방을 추천해요. 🌿", {f"돌담길 공방을 {e}해요. 🌿" for e in ("추천",)} | {f"돌담길 공방을 {e}하고 싶어요. 🌿" for e in ("추천", "권")})):
            got = {self.ended(f"컵을 {n}개 만들었어요\n{self.CHIP}", f"혼자 쉬고 싶은 사람에게 {now}")[0].split("에게 ")[1] for n in range(1, 30)}
            self.assertEqual(got, ends)
        said = [f"컵을 {n}개 만들었어요" for n in range(1, 30)]
        mixed = {"tails": [{"form": "다", "share": 0.6}, {"form": "요", "share": 0.4}], "endings": [{"form": "니다", "share": 0.6}], "marks": {}}
        got = {self.ended(f"{s}\n{self.CHIP}", card=mixed)[0].split("에게 ")[1] for s in said}      # 끝맺음을 비율대로 바꾸는 다듬기까지 지난 뒤에도
        self.assertEqual(got, {"추천합니다.", "추천하고 싶습니다.", "권하고 싶습니다."})

    def test_what_the_blogger_wrote_and_fixed_words_stay(self):
        for n in range(1, 30):
            for line in ("비 오는 날 좋아하는 사람에게 추천해요", "혼자 쉬고 싶은 사람에게 추천해요 진짜로요"):      # 단추에 없는 사람, 더 적은 줄
                self.assertEqual(self.ended(f"컵을 {n}개 만들었어요\n{line}")[0], line + ".")
            self.assertEqual(self.ended(f"컵을 {n}개 만들었어요\n저는 {self.CHIP}", self.CHIP + ".")[0], self.CHIP + ".")      # 문장 속에 직접 적었어요
            memo = f"컵을 {n}개 만들었어요\n{self.CHIP}"
            self.assertEqual(self.ended(memo, fixed=["사람에게 추천"])[0][:len("혼자 쉬고 싶은 사람에게 추천")], "혼자 쉬고 싶은 사람에게 추천")
            self.assertEqual(self.ended(memo, fits=lambda: False)[0], self.CHIP + ".")


class TripShapes(unittest.TestCase):
    """때와 사람을 말하는 문장의 꼴 (2027-01-01 카티 결정). 답과 글은 모두 지어냈어요."""

    def shaped(self, memo, text, fixed=(), fits=lambda: True):
        d = doc([part("문을 열자 종이 냄새가 났어요."), part(text)])
        voice.trip(d, memo, "달그락", list(fixed), fits)
        self.assertEqual(texts(d)[0], "문을 열자 종이 냄새가 났어요.")
        return texts(d)[1], d

    def all_of(self, lines, text, **kw):
        memos = [f"컵을 {n}개 만들었어요\n{lines}" for n in range(1, 60)]
        got = [self.shaped(m, text, **kw)[0] for m in memos]
        self.assertEqual(got, [self.shaped(m, text, **kw)[0] for m in memos])      # 같은 답이면 늘 같은 꼴
        return set(got)

    def test_every_shape_says_the_same(self):
        went = "주말 오전에 다녀왔어요\n친구와 같이 갔어요"
        for lines, text, want in (
                (went, "주말 오전에 친구와 같이 다녀왔어요.", {"주말 오전에 친구와 같이 다녀왔어요.", "친구와 같이 주말 오전에 다녀왔어요.", "주말 오전, 친구와 같이 다녀왔어요."}),
                (went, "주말 오전에 친구와 다녀왔음", {"주말 오전에 친구와 다녀왔음", "친구와 주말 오전에 다녀왔음", "주말 오전, 친구와 다녀왔음"}),
                ("다녀온 때: 어제\n혼자 갔어요", "어제에 혼자 다녀왔습니다.", {"어제에 혼자 다녀왔습니다."}),
                ("지난주 평일에 다녀왔어요\n혼자 갔어요", "지난주 평일에 혼자 다녀왔어요.", {"지난주 평일에 혼자 다녀왔어요.", "지난주 평일, 혼자 다녀왔어요."}),      # "혼자 지난주 평일에"는 쓰지 않아요
                ("연휴에 묵었어요\n가족과 같이 갔어요", "연휴에 가족과 같이 묵었다.", {"연휴에 가족과 같이 묵었다.", "가족과 같이 연휴에 묵었다."}),
                ("쓰기 시작한 때: 3월", "3월부터 썼어요 😊", {"3월부터 썼어요 😊", "쓰기 시작한 건 3월이에요 😊"}),
                ("사흘 전부터 써 봤어요", "사흘 전부터 써 봤습니다.", {"사흘 전부터 써 봤습니다.", "써 보기 시작한 건 사흘 전입니다."}),
                ("한 달 안에 쓰기 시작했어요", "한 달 안에 쓰기 시작했어요.", {"한 달 안에 쓰기 시작했어요.", "쓰기 시작한 지 한 달이 안 됐어요."}),
                ("오늘 처음 들었어요", "오늘 처음 들었어요.", {"오늘 처음 들었어요.", "들은 건 오늘이 처음이에요."}),
                ("한 달 넘게 써 봤어요", "한 달 넘게 써 봤음", {"한 달 넘게 써 봤음", "써 본 지 한 달이 넘었음"})):
            self.assertEqual(self.all_of(lines, text), want)
            said = [s for s in lines.replace("다녀온 때: 어제", "어제에 다녀왔어요").replace("쓰기 시작한 때: 3월", "3월부터 썼어요").splitlines()]
            for n in range(1, 30):                       # 꼴이 달라도 넣은 답이에요
                memo = f"컵을 {n}개 만들었어요\n{lines}"
                _, d = self.shaped(memo, text)
                notes = [x["note"] for x in draft.answer_notes(d, {"campaign_type": "체험", "conditions": []}, memo, "달그락")]
                self.assertFalse([x for x in notes for s in said if s in x], (texts(d), notes))

    def test_other_sentences_stay(self):
        went = "주말 오전에 다녀왔어요\n친구와 같이 갔어요"
        for lines, text in ((went, "비 오는 날 친구와 같이 다녀왔어요."), (went, "주말 오전에 돌담길 공방을 친구와 같이 다녀왔어요."),      # 답과 글자가 다르거나 이름을 끼워 둔 문장
                            ("주말 오전에 다녀왔어요", "주말 오전에 다녀왔어요."), ("사흘 전부터 써 봤는데 손잡이가 편했어요", "사흘 전부터 써 봤는데 손잡이가 편했어요.")):
            self.assertEqual(self.all_of(lines, text), {text})
        self.assertEqual(self.all_of(went, "주말 오전에 친구와 같이 다녀왔어요.", fits=lambda: False), {"주말 오전에 친구와 같이 다녀왔어요."})
        self.assertTrue(all("오전에 친구와" in t for t in self.all_of(went, "주말 오전에 친구와 같이 다녀왔어요.", fixed=["오전에 친구와"])))


class TypedWhom(unittest.TestCase):
    """직접 적은 추천할 사람 (2027-01-01 카티 결정: "이런 사람에게 추천해요: ○○"가 초안에 그대로 들어갔어요)."""
    SAME = (("산책 좋아하는 사람", "산책 좋아하는 사람에게 추천해요"), ("귤 모으는 분들", "귤 모으는 분들에게 추천해요"), ("종이접기하는분", "종이접기하는분에게 추천해요"), ("언니, 동생", "언니, 동생에게 추천해요"), ("워킹맘 ㅎㅎ", "워킹맘에게 추천해요"),
            ("느긋한 커플.", "느긋한 커플에게 추천해요"), ("혼밥하는 사람에게", "혼밥하는 사람에게 추천해요"), ("귤 좋아하시는 분께", "귤 좋아하시는 분께 추천해요"), ("비 오는 날", "비 오는 날 추천해요"), ("낮잠 자고 싶을 때", "낮잠 자고 싶을 때 추천해요"),
            ("조용한 곳 찾는다면", "조용한 곳 찾는다면 추천해요"), ("귤 좋아하는", "귤 좋아하는 사람에게 추천해요"), ("연필 쓰는 사람에게 추천해요", "연필 쓰는 사람에게 추천해요"), ("귤 좋아하면 강추!", "귤 좋아하면 강추해요"))
    LEFT = ("데이트", "가족 모임", "비건", "라면", "3인분", "좋은 기분", "비 오는", "귤을 좋아해요", "혼자 오는 사람. 그리고 커플", "...")      # 뜻을 짐작해야 하는 말은 그대로 둬요

    def test_only_the_end_is_joined_and_the_words_stay(self):
        for said, want in self.SAME:
            got = own.for_whom(f"종이배를 접었어요\n{own.FANS_LEAD}{said}\n혼자 갔어요")
            self.assertEqual(got.split("\n"), ["종이배를 접었어요", want, "혼자 갔어요"])
            self.assertEqual(own.for_whom(got), got)
        for said in self.LEFT:
            self.assertEqual(own.for_whom(own.FANS_LEAD + said), own.FANS_LEAD + said)
        for memo in (None, "", "이런 사람에게 추천해요", "저는 이런 사람에게 추천해요: 커플"):      # 화면의 이름표로 시작하는 줄만
            self.assertEqual(own.for_whom(memo), memo)

    def test_the_label_is_the_one_on_the_screen(self):
        from pathlib import Path
        js = (Path(voice.__file__).parents[2] / "apps/web-legacy/draft.js").read_text(encoding="utf-8")
        self.assertIn(f"line.startsWith('{own.FANS_LEAD}')", js)

    def test_it_lands_once_without_the_label_or_a_wrong_notice(self):
        short_memo = ["문 앞에 풍경이 달려 있었어요", "귤 화채를 두 그릇 먹었어요"]
        long_memo = short_memo + [f"{w} 접시에 {f} 무늬가 그려져 있었어요" for w, f in (("첫째", "토끼"), ("둘째", "거북이"), ("셋째", "올빼미"), ("넷째", "고래"), ("다섯째", "여우"), ("여섯째", "사슴"), ("일곱째", "참새"), ("여덟째", "다람쥐"), ("아홉째", "해바라기"), ("열째", "단풍잎"))]
        for said, want in (*self.SAME, ("골목 구석구석 걸어 다니면서 사진 남기는 친구", "골목 구석구석 걸어 다니면서 사진 남기는 친구에게 추천해요")):
            for before in (short_memo, long_memo):
                memo = own.for_whom("\n".join([*before, own.FANS_LEAD + said]))
                for wrote in ([], [want + "."]):      # AI가 빠뜨렸을 때와 쓴 때
                    reply = {"title": "모래시계 식당 후기", "blocks": [{"kind": "text", "parts": [{"text": s.rstrip("!.") + ".", "from": ["memo"]}]} for s in [*before, *wrote]]}
                    with mock.patch.object(draft, "call_llm", lambda request: (json.loads(json.dumps(reply)), {"input_tokens": 1, "output_tokens": 1})):
                        out = draft.make(PLAIN, None, memo=memo, product="모래시계 식당", guide_text="모래시계 식당 체험단")
                    got, key = [t for t in texts({"blocks": [b for b in out["blocks"] if b.get("parts")]})], re.split(r"\s?(?:추천|강추)", want)[0]
                    self.assertEqual(sum(key in t for t in got), 1, (said, len(before), wrote, got))
                    self.assertNotIn("추천해요:", " ".join(got))
                    self.assertEqual([n["note"] for n in draft.answer_notes(out, PLAIN, memo, "모래시계 식당") if key in n["note"]], [], (said, got))


class KeptAnswers(unittest.TestCase):
    def test_an_answer_that_leans_on_the_one_before_stays_next_to_it(self):
        told = ("다녀온 때: 지난주", "귤 화채는 차가웠음. 얼음이 컸음", "유자를 썰어서 차를 끓였음. 보리차보다 연했음")
        got = flat(made(told, [("유자를 썰어서 차를 끓였어요.", "memo"), ("의자가 나무로 되어 있어요.", "example")], [("귤 화채는 차가웠어요.", "memo"), ("얼음이 컸어요.", "memo"), ("끓이고 나니 보리차보다 연했어요.", "memo")]))
        at = next(n for n, t in enumerate(got) if "끓였" in t)
        self.assertIn("보리차보다 연했", got[at + 1])
        self.assertEqual(sum("보리차" in t for t in got), 1)

    def test_what_the_first_line_already_told_is_not_told_again(self):
        got = flat(made(("지난주에 언니랑 저녁으로 먹었음", "귤 화채를 시켰음"), [("지난주에 언니랑 저녁으로 모래시계 식당에 갔어요.", "memo")], [("귤 화채를 시켰어요.", "memo")]))
        self.assertEqual(sum("언니랑" in t for t in got), 1, got)

    def test_the_companion_is_the_one_in_the_answer(self):
        rows = own.rows_of("이모랑 물레를 돌렸음\n조카랑 오기 좋은 공방 같음", False)
        for text, want in (("비 오는 날 조카와 공방에 들렀어요.", "비 오는 날 이모와 공방에 들렀어요."), ("비 오는 날 조카랑 물레를 돌렸어요.", "비 오는 날 이모랑 물레를 돌렸어요."),
                           ("조카와 오기 좋은 공방 같아요.", "조카와 오기 좋은 공방 같아요."), ("조카랑 오기 좋은 공방 같았어요.", "조카랑 오기 좋은 공방 같았어요."), ("이모와 공방에 들렀어요.", "이모와 공방에 들렀어요.")):
            d = doc([part(text)])
            short.right_people(d, rows)
            self.assertEqual(texts(d), [want])
        two = own.rows_of("이모랑 삼촌이랑 물레를 돌렸음", False)      # 적은 사람이 둘이면 누구로 바꿀지 몰라서 그대로예요
        d = doc([part("친구와 공방에 들렀어요.")])
        short.right_people(d, two)
        self.assertEqual(texts(d), ["친구와 공방에 들렀어요."])


class MostChars(unittest.TestCase):
    def make(self, most, card, count_spaces=True, more=0, pad=""):
        says = [f"{w} 서랍을 열어 봤어요" for w in ("파란", "노란", "빨간", "하얀", "까만", "초록", "보라", "분홍", "회색", "은색")] + ["종이 냄새가 좋았어요", "색이 예뻐서 골랐어요"] + [f"{n}번 칸에는 {pad if n == 1 else ''}종이학 {n * 7}마리를 접어 넣었어요" for n in range(1, more + 1)]
        reply = {"title": "종이배 문구점 후기", "blocks": [{"kind": "text", "parts": [{"text": s + ".", "from": ["guide"]} for s in says[i:i + 2]]} for i in range(0, len(says), 2)]}
        rule = {"conditions": [{"id": "c1", "type": "length", "label": "글자 수", "countable": True, "params": {"max": most, "count_spaces": count_spaces}}]} if most else {"conditions": []}
        with mock.patch.object(draft, "call_llm", lambda request: (json.loads(json.dumps(reply)), {"input_tokens": 1, "output_tokens": 1})):
            out = draft.make({"version": "0.4", "campaign_type": "방문형", **rule}, card, product="종이배 문구점", memo=None, guide_text="\n".join(says))
        return out, getattr(draft.body_chars(out, rule), "chars_with_spaces" if count_spaces else "chars")

    def test_endings_and_emoji_never_pass_the_most(self):
        for spaced in (True, False):
            plain, size = self.make(None, None, spaced)
            free, bigger = self.make(None, MIXED, spaced)
            self.assertGreater(bigger, size)                              # 섞는 카드는 글을 늘려요
            self.assertIn("니다", " ".join(texts(free)))
            for room in (0, 1, 3):
                out, now = self.make(size + room, MIXED, spaced)
                self.assertLessEqual(now, size + room)
                self.assertEqual(len(texts(out)), len(texts(plain)))      # 끝맺음 때문에 문장을 빼지는 않아요

    def test_a_post_of_exactly_1000_stays_within_1000(self):
        more = next(n for n in range(10, 80, 2) if self.make(None, None, more=n + 2)[1] > 1000)
        pad = "가" * (1000 - self.make(None, None, more=more)[1])
        self.assertEqual(self.make(None, None, more=more, pad=pad)[1], 1000)
        self.assertGreater(self.make(None, MIXED, more=more, pad=pad)[1], 1000)
        self.assertLessEqual(self.make(1000, MIXED, more=more, pad=pad)[1], 1000)

class Turns(unittest.TestCase):
    """"~했어요"가 세 문장 넘게 이어진 곳에서 본 것과 느낀 것만 "~더라고요"로 (2027-01-01 카티 결정)."""

    def test_only_what_was_seen_or_felt_turns(self):
        for before, after in (("국물이 진했어요.", "국물이 진하더라고요."), ("만두는 매웠어요.", "만두는 맵더라고요."), ("창가에 화분이 있었어요.", "창가에 화분이 있더라고요."), ("벽에 그림이 걸려 있었어요!", "벽에 그림이 걸려 있더라고요!"),
                              ("점원분이 물을 가져다 주셨어요.", "점원분이 물을 가져다 주시더라고요."), ("생각보다 어렵지 않았어요.", "생각보다 어렵지 않더라고요."), ("10분쯤 걸렸어요.", "10분쯤 걸리더라고요."), ("숨 쉬기 안 답답했어요.", "숨 쉬기 안 답답하더라고요."),
                              ("입구에서 고소한 냄새가 났어요.", "입구에서 고소한 냄새가 나더라고요."), ("간이 잘 맞았어요.", "간이 잘 맞더라고요."), ("배가 불렀어요.", "배가 부르더라고요."), ("[예시] 접기 쉬웠어요.", "[예시] 접기 쉽더라고요.")):
            self.assertEqual(voice.saw(before), after)
        for mine in ("칼국수를 주문했어요.", "창가에 앉았어요.", "차를 마셨어요.", "문을 열었어요.", "김치는 먹지 않았어요.", "친구를 불렀어요.", "감기에 걸렸어요.", "비를 딱 맞았어요.", "빵을 크게 썰었어요.", "리본을 달았어요.",
                     "창가에 앉아 있었어요.", "2층에 올라가 있었어요.", "안에 들어가 있었어요.", "밤에 잠깐 나가 있었어요.", "친구랑 같이 있었어요.", "저도 거기 있었어요.", "카페에도 있었어요.", "약속이 있었어요.", "수업이 있었어요.", "집에도 화분이 있었어요.",
                     "아이가 많이 컸어요.", "피부가 촉촉해졌어요.", "할머니가 돌아가셨어요.", "친구에게 추천하기 좋았어요.", "국물이 진해요.", "국물이 진했다.", "국물이 진했음.", "국물이 진했습니다."):
            self.assertIsNone(voice.saw(mine), mine)

    def test_at_most_one_in_six_and_never_side_by_side(self):
        d = doc(*[[part(f"종이 {n}번은 부드러웠어요."), part(f"[예시] 상자 {n}번은 가벼웠어요.", "example")] for n in range(15)])
        voice.turns(d, None, [])
        at = [n for n, t in enumerate(texts(d)) if "더라고요" in t]
        self.assertEqual(len(at), 5)
        self.assertTrue(all(b - a >= 6 for a, b in zip(at, at[1:])))
        self.assertEqual([re.findall(r"\d+", t) for t in texts(d)], [[str(n // 2)] for n in range(30)])

    def test_short_runs_facts_wording_and_recommending_stay(self):
        for d in (doc([part("종이가 부드러웠어요."), part("색이 진했어요."), part("상자가 가벼웠어요."), part("지우개는 말랑해요.")]),
                  doc([part(t, "guide") for t in ("종이가 부드러웠어요.", "색이 진했어요.", "상자가 가벼웠어요.", "뚜껑이 단단했어요.")]),
                  doc([part(t) for t in ("종이를 샀어요.", "연필을 골랐어요.", "친구에게 추천하기 좋았어요.", "줄이 길었어요.", "차를 마셨어요.")])):
            was = texts(d)
            voice.turns(d, None, ["줄이 길었어요."])
            self.assertEqual(texts(d), was)
        d = doc([part(t) for t in ("종이를 샀어요.", "뚜껑이 단단했어요.", "연필을 골랐어요.", "색이 진했어요.", "차를 마셨어요.")])
        voice.turns(d, None, [], told=lambda text: "뚜껑" in text)
        self.assertEqual([t for t in texts(d) if "더라고요" in t], ["색이 진하더라고요."])

    def test_the_card_decides(self):
        lines = [part(t) for n in range(5) for t in (f"종이 {n}번은 부드러웠어요.", f"상자 {n}번을 열었어요.")]
        for share, most in ((0, 0), (0.1, 1), (0.3, 2)):
            d = doc(copy.deepcopy(lines))
            voice.turns(d, {"endings": [{"form": "어요", "share": 1 - share}] + [{"form": "고요", "share": share}] * bool(share)}, [])
            self.assertEqual(sum("더라고요" in t for t in texts(d)), most)

    def test_other_ways_of_ending_stay(self):
        for end in ("다", "음"):
            d = doc([part(f"연필 {n}자루를 골랐{end}.") for n in range(6)], [part(t) for t in ("종이를 샀어요.", "색이 진했어요.", "줄이 길었어요.", "뚜껑이 단단했어요.")])
            was = texts(d)
            voice.turns(d, None, [])
            self.assertEqual(texts(d), was)

    def test_a_long_answer_ends_quickly(self):
        for text in ("가" * 20000 + "이 있었어요.", "화분이 " * 5000 + "있었어요.", "소리가 " * 5000 + "들렸어요.", "진했어요 " * 5000):
            at = time.perf_counter()
            voice.saw(text)
            self.assertLess(time.perf_counter() - at, 1)


if __name__ == "__main__":
    unittest.main()
