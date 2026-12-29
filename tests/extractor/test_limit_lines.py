"""가이드에서 조건을 만들 때의 최소·최대 (2026-12-29). 가이드와 AI 답은 모두 지어낸 것이고 AI를 부르지 않아요."""
import unittest

from packages.extractor import extract as ex

KW = "솔길동 카페"


def ai(kind, quote, **more):
    return {"type": kind, "label": more.pop("label", "지어낸 이름"), "quote": quote, **more}


def built(lines, *rows):
    doc, _ = ex.build("\n".join(["[지어낸 캠페인 안내]", f"제목 키워드: {KW}", *lines]), {"campaign_type": "체험", "conditions": list(rows)})
    return [c for c in doc["conditions"] if c["type"] != "title_keyword"]


def nums(conds):
    return sorted((c["type"], c["params"].get("min"), c["params"].get("max")) for c in conds if c["countable"] and c["type"] in ("length", "photo_count", "video_count", "keyword_count", "hashtag"))


class FromTheLine(unittest.TestCase):
    def test_the_top_the_ai_lost_comes_back(self):
        for line, row, want in (
                (f"- 본문 키워드 '{KW}' 3~5회 넣기", ai("keyword_count", f"- 본문 키워드 '{KW}' 3~5회 넣기", keywords=[KW], min=3, pick="any", scope="body"), ("keyword_count", 3, 5)),
                ("- 사진 15장 이상 (최대 50장)", ai("photo_count", "사진 15장 이상", min=15), ("photo_count", 15, 50)),      # 줄의 앞부분만 인용해도
                ("- 글자수 1000~1500자", ai("length", "글자수 1000~1500자", min=1000), ("length", 1000, 1500)),
                ("- 동영상 1~2개 첨부", ai("video_count", "동영상 1~2개 첨부", min=1), ("video_count", 1, 2)),
                ("- 해시태그 5~10개", ai("hashtag", "해시태그 5~10개", tags=[], pick="each", min=5), ("hashtag", 5, 10))):
            self.assertEqual(nums(built([line], row)), [want], line)

    def test_a_top_said_as_a_judgment_becomes_one_count(self):
        line = "- 사진은 20장 이하로 넣어 주세요"
        got = built([line], ai("judgment", line, question="사진이 20장 이하인가"))
        self.assertEqual((nums(got), len(got), got[0]["label"]), ([("photo_count", None, 20)], 1, "사진 20장 이하"))

    def test_the_other_request_on_the_line_stays(self):
        line = "- 사진 20장 이하, 메뉴판 꼭 포함"
        got = built([line], ai("judgment", line, question="사진이 20장 이하이고 메뉴판이 있는가"))
        self.assertEqual((nums(got), sorted(c["type"] for c in got)), ([("photo_count", None, 20)], ["judgment", "photo_count"]))

    def test_the_same_limit_twice_is_one_condition(self):
        rows = ["- 사진은 20장 이하로 넣어 주세요", "- 사진 최대 20장"]
        got = built(rows, *(ai("judgment", r, question=r) for r in rows))
        self.assertEqual((nums(got), len(got[0]["extra_quotes"])), ([("photo_count", None, 20)], 1))

    def test_left_out_lines_come_back_only_when_they_are_rules(self):
        self.assertEqual(nums(built(["- 동영상은 3개 미만으로 넣어 주세요"])), [("video_count", None, 2)])
        for line in ("- (선택) 동영상 3개 이하", "- 사진은 20장 이하를 권장해요", "- 예시: 사진 20장 이하", "- 인스타 해시태그 5개 이하", "- 음식 사진 5장 이하", "- 제목은 30자 이내", "- 영업시간 10시~21시"):
            self.assertEqual([x for x in nums(built([line])) if x[2]], [], line)

    def test_at_least_is_untouched(self):
        for line, row, label in (("- 사진 15장 이상", ai("photo_count", "사진 15장 이상", min=15, label="사진 장수"), "사진 장수"),
                                 ("- 15초 이상 동영상 1개", ai("video_count", "15초 이상 동영상 1개", min=1, label="동영상"), "동영상")):
            (c,) = built([line], row)
            self.assertEqual((c["label"], "max" in c["params"]), (label, False))

    def test_a_bottom_said_on_the_same_line_stays(self):
        for line, row, want in (("- 동영상 필수 1개, 최대 3개", ai("video_count", "동영상 필수 1개, 최대 3개", min=1), ("video_count", 1, 3)),
                                ("글은 1,000자를 꼭 넘겨 주시고 2,000자는 넘지 않게 해 주세요", ai("length", "글은 1,000자를 꼭 넘겨 주시고 2,000자는 넘지 않게 해 주세요", min=1000), ("length", 1000, 2000)),
                                (f"- 키워드 '{KW}' 1개를 골라 본문에 5번 이하", ai("keyword_count", f"키워드 '{KW}' 1개를 골라 본문에 5번 이하", keywords=[KW], min=1, pick="any", scope="body"), ("keyword_count", None, 5))):
            self.assertEqual(nums(built([line], row)), [want], line)

    def test_lines_under_a_reject_heading_are_the_other_way_round(self):
        got = built(["[반려 기준]", "- 사진 8장 미만", "- 해시태그 15개 초과", "", "[작성 기준]", "- 동영상은 최대 2개"],
                    ai("photo_count", "사진 8장 미만", min=8), ai("judgment", "해시태그 15개 초과", question="해시태그가 15개를 넘지 않는가"))
        self.assertEqual(nums(got), [("photo_count", 8, None), ("video_count", None, 2)])
        self.assertEqual(sum(c["type"] == "judgment" for c in got), 1)
        for end in (["", "이렇게 써 주세요"], ["이렇게 써 주세요"]):        # 제목 모양이 아닌 줄이 나와도 구역이 끝나요
            got = built(["이런 글은 수정 요청을 드려요", "- 사진 8장 미만", *end, "- 동영상은 최대 2개"], ai("photo_count", "사진 8장 미만", min=8))
            self.assertEqual(nums(got), [("photo_count", 8, None), ("video_count", None, 2)], end)

    def test_a_question_only_about_a_counted_number_is_not_kept_twice(self):
        line = f"- 본문: {KW} (2회 이상 4회 이하)"
        got = built([line], ai("keyword_count", line, keywords=[KW], min=2, pick="any", scope="body"), ai("judgment", line, question=f"본문에 '{KW}'가 4회를 넘지 않는가"))
        self.assertEqual((nums(got), len(got)), ([("keyword_count", 2, 4)], 1))

    def test_choose_two_of_three(self):
        line = "- 키워드 3개 중 2개 이상을 제목에 넣어 주세요: 가나다, 라마바, 사아자"
        doc, _ = ex.build("[지어낸 안내]\n" + line, {"campaign_type": "체험", "conditions": [ai("title_keyword", line, keywords=["가나다", "라마바", "사아자"], pick="any")]})
        self.assertEqual([(c["params"]["pick"], c["label"]) for c in doc["conditions"] if c["type"] == "title_keyword"], [(2, "제목에 키워드 2개 이상")])

    def test_the_tracked_address_is_the_one_to_paste(self):
        lines = ["- 구매 링크를 넣어 주세요: https://example.com/shop/7", "https://example.com/shop/7?utm_source=blog"]
        got = built(lines, *(ai("link", ln, min=1, url=ln.split(": ")[-1]) for ln in lines))
        self.assertEqual([c["params"]["url"] for c in got if c["type"] == "link"], ["https://example.com/shop/7?utm_source=blog"])
        lines = [f"- {n} 링크: https://example.com/shop/7?utm_source={v}" for n, v in (("첫째", "a"), ("둘째", "b"))]      # 값이 서로 다르면 따로 넣을 링크예요
        got = built(lines, *(ai("link", ln, min=1, url=ln.split(": ")[-1]) for ln in lines))
        self.assertEqual(len([c for c in got if c["type"] == "link"]), 2)


if __name__ == "__main__":
    unittest.main()
