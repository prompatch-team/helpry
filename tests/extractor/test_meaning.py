"""가이드의 말뜻대로 조건 만들기: 이름이 다른 링크, 화질만 말한 사진 줄, 끝의 마침표, 글로 적어 달라는 부탁 (2026-12-22).
실행: python -m unittest tests.extractor.test_meaning. 가이드는 모두 지어냈고 AI를 부르지 않아요."""
import time
import unittest

from packages.checker import engine
from packages.extractor import extract as ex


def build(guide, *conditions):
    return ex.build(guide, {"campaign_type": "체험", "conditions": list(conditions)})[0]["conditions"]


def link(quote, url=None):
    return {"type": "link", "label": quote, "quote": quote, "min": 1, **({"url": url} if url else {})}


class TwoLinks(unittest.TestCase):
    def labels(self, *lines):
        return [c["label"] for c in build("넣을 것\n" + "".join(f"- {x}\n" for x in lines), *map(link, lines)) if c["type"] == "link"]

    def test_links_with_other_names_stay_apart(self):
        for a, b in (("도자기 컵 구매 링크", "공방 유튜브 링크"), ("공방 홈페이지 주소", "카카오톡 채널 링크"), ("스토어 링크", "공방 instagram 주소")):
            self.assertEqual(self.labels(a, b), [a, b])

    def test_same_or_unnamed_links_are_one(self):
        self.assertEqual(self.labels("컵 구매 링크", "스마트스토어 링크"), ["컵 구매 링크"])
        self.assertEqual(self.labels("링크 삽입", "링크 넣기"), ["링크 삽입"])
        for lines in (("링크 삽입", "컵 구매 링크"), ("컵 구매 링크", "링크 삽입")):      # 이름 없는 줄은 이름 있는 링크를 다시 말한 것일 수 있어요
            self.assertEqual(self.labels(*lines), ["컵 구매 링크"])

    def test_a_named_link_is_not_folded_into_another_address(self):
        guide = "- 컵 구매 링크: https://shop.example.com/cup\n- 공방 유튜브 링크\n- 링크 삽입\n"
        found = build(guide, link("컵 구매 링크: https://shop.example.com/cup", "https://shop.example.com/cup"), link("공방 유튜브 링크"), link("링크 삽입"))
        links = [c for c in found if c["type"] == "link"]
        self.assertEqual([c["params"]["url"] for c in links], ["https://shop.example.com/cup", None])
        self.assertEqual([q["text"] for q in links[0]["extra_quotes"]], ["링크 삽입"])


class PhotoQuality(unittest.TestCase):
    def one(self, quote, least=1):
        return build(quote + "\n", {"type": "photo_count", "label": "사진", "quote": quote, "min": least})[0]

    def test_quality_without_a_number_is_seen_in_the_photo(self):
        for quote in ("사진은 화질이 좋은 것으로 올려 주세요", "선명한 사진으로 부탁드려요", "흔들리지 않은 사진만 써 주세요", "밝은 이미지 위주로 올려 주세요"):
            c = self.one(quote)
            self.assertEqual((c["type"], c["params"].get("about"), c["countable"]), ("judgment", "photo", False), quote)

    def test_a_number_or_no_quality_is_still_a_count(self):
        for quote, least in (("선명한 사진 12장 이상", 12), ("화질 좋은 사진 세 장 이상", 3), ("사진을 꼭 넣어 주세요", 1), ("선명한 사진으로", 12)):      # 마지막은 AI가 장수를 빼고 인용한 것
            c = self.one(quote, least)
            self.assertEqual((c["type"], c["params"]["min"]), ("photo_count", least), quote)


class EndMark(unittest.TestCase):
    def test_only_the_end_mark_may_differ(self):
        guide = "안내\n- 물레 소리가 조용한 점도 언급해 주세요\n"
        for quote in ("- 물레 소리가 조용한 점도 언급해 주세요.", "물레 소리가 조용한 점도 언급해 주세요!", "1. 물레 소리가 조용한 점도 언급해 주세요."):
            start, end = ex.find_quote(guide, quote)
            self.assertTrue(guide[start:end].endswith("언급해 주세요"), quote)
        for quote in ("- 물레 소리가 시원한 점도 언급해 주세요.", ".", " ... "):
            self.assertIsNone(ex.find_quote(guide, quote), quote)


class WritePlea(unittest.TestCase):
    def one(self, line, phrase):
        return build(line + "\n", {"type": "required_phrase", "label": "문구", "quote": line, "phrase": phrase})[0]["type"]

    def test_asking_to_write_something_is_not_a_phrase(self):
        for phrase in ("준비물과 걸린 시간을 적어 주세요!", "여는 시간과 쉬는 날을 기재해 주세요", "컵 크기를 써주세요", "굽는 차례를 작성 부탁드려요",
                       "유약 색을 고른 뒤 ‘보관함’ 그림을 클릭해 주세요!", "알림 단추를 눌러 주세요", "꾸러미 단추 클릭 부탁드려요"):
            self.assertEqual(self.one("둘째 사진 하단: " + phrase, phrase), "judgment", phrase)

    def test_words_for_the_reader_stay_a_phrase(self):
        for line, phrase in (("본문에 '궁금한 점은 댓글로 적어 주세요' 넣기", "궁금한 점은 댓글로 적어 주세요"), ("아래 문구 넣기: 방명록에 이름을 적어 주세요", "방명록에 이름을 적어 주세요"),
                             ("본문에 \"알림 단추를 눌러 주세요\" 넣기", "알림 단추를 눌러 주세요"),
                             ("마지막 문구: 주문 단추를 클릭해 주세요", "주문 단추를 클릭해 주세요"), ("하단: 이웃 추가를 남겨 주세요", "이웃 추가를 남겨 주세요"),
                             ("글 끝에 아래 문구를 넣어 주세요\n알림 단추를 눌러 주세요", "알림 단추를 눌러 주세요"),
                             ("마무리: 손끝에 남는 하루", "손끝에 남는 하루")):
            self.assertEqual(self.one(line, phrase), "required_phrase", line)

    def test_long_blanks_are_quick(self):
        began = time.perf_counter()
        ex.WRITE_PLEA.search("작성" + " " * 10_000 + "해" + " " * 10_000 + "요")
        ex.photo_quality("큰" + " " * 10_000 + "사진")
        engine.tags_go_last({"guide_quote": {"text": "하단" + " " * 10_000 + "태그"}})
        self.assertLess(time.perf_counter() - began, 0.5)


class EmptyName(unittest.TestCase):
    """내용 없는 이름("글 순서")은 가이드 줄로 바꿔요. 조건 목록과 점검 결과가 이 이름을 보여 줘요."""

    def name(self, label, line, kind="judgment", **more):
        return build("안내\n" + line + "\n", {"type": kind, "label": label, "quote": line, **more})[0]["label"]

    def test_the_guide_line_is_the_name(self):
        for label, line, name in (("글 순서", "- 글 순서: 입구 → 물레 → 가마", "글 순서: 입구 → 물레 → 가마"), ("글 순서 지키기", "- 글 순서: 입구 → 물레 → 가마", "글 순서: 입구 → 물레 → 가마"), ("제목 형식", "- 제목 형식: [동네] 달그락 공방 + 자유 문구", "제목 형식: [동네] 달그락 공방 + 자유 문구")):
            self.assertEqual(self.name(label, line, question="있는가"), name)
        self.assertEqual(self.name("대표 사진 지정", "- 대표 사진은 완성한 컵으로 해 주세요.", question="있는가", about="photo"), "대표 사진은 완성한 컵으로 해 주세요")
        self.assertIn("손끝에 남는 하루", self.name("필수 문장", '- 본문에 "손끝에 남는 하루" 문장을 꼭 넣어 주세요.', "required_phrase", phrase="손끝에 남는 하루"))

    def test_an_order_read_as_a_mission_is_still_an_order(self):
        head = "가이드의 이 내용을 글에 적었는가: "
        line = "- 글 순서: 입구 → 물레 → 가마"
        cond = build("안내\n" + line + "\n", {"type": "judgment", "label": "글 순서", "quote": line, "question": head + line})[0]
        self.assertEqual((cond["label"], cond["params"]["question"]), ("글 순서: 입구 → 물레 → 가마", "글이 이 순서를 따르는가: 입구 → 물레 → 가마"))
        line = "- 컵 빚는 과정을 순서대로 담아 주세요."      # 글 순서가 아니라 겪은 내용이에요
        cond = build("안내\n" + line + "\n", {"type": "judgment", "label": "컵 빚는 과정", "quote": line, "question": head + line})[0]
        self.assertTrue(cond["params"]["question"].startswith(head))

    def test_a_name_with_content_stays(self):
        for label in ("입구부터 가마까지 순서대로", "물레 사진", "유약 언급"):
            self.assertEqual(self.name(label, "- 글 순서: 입구 → 물레 → 가마", question="있는가"), label)

    def test_a_long_line_is_cut_and_an_empty_line_changes_nothing(self):
        self.assertLessEqual(len(self.name("글 순서", "- 글 순서: " + " → ".join(f"{i}번 작업대" for i in range(30)), question="있는가")), ex.NAME_CUT)
        self.assertFalse(ex.empty_name("글 순서: 입구"))

    def test_long_blanks_are_quick(self):
        began = time.perf_counter()
        ex.empty_name("글 순서" + " " * 10_000 + "가")
        self.assertLess(time.perf_counter() - began, 0.5)


class OneBanner(unittest.TestCase):
    """AI가 낸 배너 조건과 코드가 만든 배너 항목은 하나로 (2026-12-22)."""

    def banners(self, guide, *conds):
        return [c for c in build(guide, *conds) if "배너" in c["guide_quote"]["text"]]

    def test_the_same_ask_is_one_condition(self):
        line = "- 글 맨 위에 체험단 배너를 넣어 주세요."
        ai = {"type": "judgment", "label": "체험단 배너 맨 위", "quote": line, "question": "배너를 넣었는가"}
        self.assertEqual([c["params"].get("banner") for c in self.banners(f"달그락 공방\n{line}\n", ai)], ["top"])
        other = {"type": "outside_draft", "label": "배너 첨부", "quote": "배너 첨부 필수", "what": "배너 첨부"}
        (one,) = self.banners(f"달그락 공방\n배너 첨부 필수\n{line}\n", other)
        self.assertEqual(len([one["guide_quote"], *one.get("extra_quotes", [])]), 2)      # 두 줄 다 근거로 남아요

    def test_another_ask_about_the_banner_stays(self):
        line, size = "- 글 맨 위에 체험단 배너를 넣어 주세요.", "- 배너 크기를 줄여서 넣지 마세요."
        ai = {"type": "judgment", "label": "배너 크기 그대로 넣기", "quote": size, "question": "배너 크기를 줄이지 않았는가"}
        self.assertEqual(len(self.banners(f"달그락 공방\n{line}\n{size}\n", ai)), 2)


if __name__ == "__main__":
    unittest.main()
