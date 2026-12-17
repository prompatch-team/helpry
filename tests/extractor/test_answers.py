"""조건 뽑기 결과와 정답지 견주기 (2026-12-17). 실행: python -m unittest tests.extractor.test_answers

AI를 부르지 않아요. 가이드와 정답은 모두 지어낸 것이에요."""
import unittest

from packages.extractor import answers as A

GUIDE = """솜구름 뜨개 키트 체험단
[만드는 과정]
• 도안 카드를 보고 따라 하는 순서 소개
• 상자 겉면과 안쪽 구성품 촬영
• 실 색을 바꿔 무늬를 만드는 과정 소개
[다 만든 뒤]
• 완성한 컵받침을 식탁에 쓰는 모습 소개
사진 12장 이상
• 유료 강좌는 적지 않아도 괜찮아요.
• 보풀이 적은 면 혼방 실
신청은 금요일까지예요
글 맨 아래에 지도를 넣어 주세요"""
KEY = {"must": [
    {"id": "m1", "kind": "묶음", "lines": [3, 5], "heads": [2]},
    {"id": "m2", "kind": "사진", "lines": [4], "thing": "겉면|상자"},
    {"id": "m3", "kind": "사진", "lines": [4], "thing": "구성품"},
    {"id": "m4", "kind": "글", "lines": [7]},
    {"id": "m5", "kind": "사진수", "lines": [8], "min": 12},
    {"id": "m6", "kind": "지도", "lines": [12], "position": "bottom"}],
    "no": [{"line": 9, "why": "선택"}], "amb": [{"line": 10, "why": "장점"}], "out": [{"line": 11, "why": "기간"}]}


def cond(kind, *lines, label="이름", **params):
    """lines: 인용할 줄 번호들 (첫 줄이 guide_quote)."""
    quotes = []
    for n in lines:
        text = GUIDE.split("\n")[n - 1]
        start = GUIDE.index(text)
        quotes.append({"text": text, "start": start, "end": start + len(text)})
    return {"id": "c", "type": kind, "label": label, "countable": kind not in ("judgment", "outside_draft") and not params.get("subject"),
            "params": params, "guide_quote": quotes[0], **({"extra_quotes": quotes[1:]} if quotes[1:] else {})}


def group(*lines):
    return cond("judgment", lines[0], question="글에 적었는가: " + " / ".join(GUIDE.split("\n")[n - 1].lstrip("• ") for n in lines))


RIGHT = [group(3, 5), cond("photo_count", 4, subject="상자 겉면", min=1), cond("judgment", 4, about="photo", question="안쪽 구성품 사진이 있는가"),
         cond("judgment", 7, question="식탁에 쓰는 모습을 소개했는가"), cond("photo_count", 8, min=12), cond("map", 12, position="bottom")]


def errors(conds, ban=None):
    return [(e["error"], e["item"]) for e in A.compare(GUIDE, {"conditions": conds, "ai_ban": ban or {"quotes": []}}, KEY)]


class Compare(unittest.TestCase):
    def without(self, i, *more):
        return errors([c for n, c in enumerate(RIGHT) if n != i] + list(more))

    def test_right(self):
        self.assertEqual(errors(RIGHT), [])

    def test_missing(self):
        self.assertEqual(self.without(3), [("빠짐", "m4")])
        self.assertEqual(self.without(0), [("빠짐", "m1")])
        self.assertEqual(self.without(4), [("빠짐", "m5")])

    def test_group_lines(self):
        self.assertEqual(self.without(0, group(3)), [("묶음 빠짐", "m1")])
        self.assertEqual(self.without(0, group(3, 5, 4)), [("묶음 섞임", "m1")])
        self.assertEqual(self.without(0, group(3, 5, 7)), [("묶음 섞임", "m1")])
        self.assertEqual(self.without(0, group(3), group(5)), [("나뉨", "m1")])      # 한 칸을 둘로 나눈 것은 따로 세요

    def test_two_photos_in_one(self):
        both = cond("photo_count", 4, subject="상자 겉면과 안쪽 구성품", min=1)
        self.assertEqual(errors([RIGHT[0], both, *RIGHT[3:]]), [("합쳐짐", "m3")])
        as_text = cond("judgment", 4, question="상자 겉면과 안쪽 구성품을 보여 줬는가")
        self.assertEqual(sorted(errors([RIGHT[0], as_text, *RIGHT[3:]])), [("종류", "m2"), ("합쳐짐", "m3")])

    def test_wrong_kind_value_place(self):
        self.assertEqual(self.without(3, cond("required_phrase", 7, phrase="식탁")), [("종류", "m4")])
        self.assertEqual(self.without(4, cond("photo_count", 8, min=2)), [("값", "m5")])
        self.assertEqual(self.without(5, cond("map", 12, label="지도 (글 맨 아래)", position=None)), [("자리", "m6")])

    def test_lines_that_are_not_conditions(self):
        self.assertEqual(errors([*RIGHT, cond("banned_terms", 9, terms=["유료 강좌"])]), [("안 될 것", None)])
        self.assertEqual(errors([*RIGHT, cond("judgment", 10, question="면 혼방 실")]), [])            # 애매한 줄
        self.assertEqual(errors([*RIGHT, cond("judgment", 11, question="신청")]), [("종류", None)])    # 글 밖의 일
        self.assertEqual(errors([*RIGHT, cond("judgment", 1, question="체험단")]), [("더 나옴", None)])
        for line in (1, 9, 11):
            self.assertEqual(errors([*RIGHT, cond("outside_draft", line, what="밖")]), [])             # "원고 밖"은 세지 않아요

    def test_unverified_notice_is_not_the_condition(self):
        self.assertEqual(self.without(3, cond("judgment", 7, question="다시 읽고 확인해 주세요", unverified=True)), [("종류", "m4")])

    def test_key_inside_markdown(self):
        self.assertEqual(A.load_key('# 정답\n```json\n{"must": []}\n```\n'), {"must": []})


if __name__ == "__main__":
    unittest.main()
