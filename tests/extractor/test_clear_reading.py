"""가이드 줄을 읽는 규칙을 다듬은 것의 테스트 (2026-12-22 카티 결정). 가이드는 모두 지어냈어요. AI를 부르지 않아요.
실행: python -m unittest tests.extractor.test_clear_reading"""
import unittest

from packages.extractor import extract as ex
from tests.extractor.test_extract import said
from tests.extractor.test_left_lines import build


def of(doc: dict, kind: str) -> list[dict]:
    return [c for c in doc["conditions"] if c["type"] == kind]


class ClearReading(unittest.TestCase):
    def test_a_keyword_line_without_a_list(self):
        """어떤 키워드인지 가이드에 없으면: 제목은 직접 확인할 것, 본문은 블로거가 적은 키워드를 세요."""
        doc = build("물레 공방 안내\n- 제목이랑 본문에다 키워드를 4번 이상 넣기\n")
        self.assertEqual([c["label"] for c in of(doc, "judgment")], [ex.LISTLESS_TITLE])
        (body,) = of(doc, "keyword_count")
        self.assertEqual(({k: body["params"][k] for k in ("keywords", "min", "scope", "free")}), {"keywords": [], "min": 4, "scope": "body", "free": True})

    def test_a_guide_that_has_its_keywords_is_not_listless(self):
        for guide in ("안내\n키워드\n물레 공방 흙놀이\n- 제목이랑 본문에다 키워드를 3번 이상 넣기\n", '안내\n- 제목이랑 본문에다 키워드 "물레 공방"을 3번 이상 넣기\n',
                      "안내\n- 글 안에 키워드를 3번 이상 넣기\n"):
            with self.subTest(guide=guide):
                self.assertFalse(any(c["params"].get("free") or c["label"] == ex.LISTLESS_TITLE for c in build(guide)["conditions"]))

    def test_the_word_keyword_is_not_a_keyword(self):
        line = "- 제목이랑 본문에다 가게명이랑 키워드를 4번 이상 넣기"
        doc, _ = ex.build(f"달그락 공방 안내\n{line}\n", {"campaign_type": "체험", "product_name": "달그락 공방",
                                                             "conditions": [said("title_keyword", line, "제목", keywords=["키워드", "달그락 공방"])]})
        self.assertEqual([c["params"]["keywords"] for c in of(doc, "title_keyword")], [["달그락 공방"]])

    def test_one_link_when_only_the_last_slash_differs(self):
        guide = "안내\n- 공방 링크 넣기 https://example.com/clay\n- 이 주소를 꼭 넣기 https://example.com/clay/\n- 예약 링크도 넣기 https://example.com/book\n"
        doc = build(guide, said("link", "- 공방 링크 넣기 https://example.com/clay", "공방 링크", url="https://example.com/clay", min=1),
                    said("link", "- 이 주소를 꼭 넣기 https://example.com/clay/", "정한 링크", url="https://example.com/clay/", min=1),
                    said("link", "- 예약 링크도 넣기 https://example.com/book", "예약 링크", url="https://example.com/book", min=1))
        self.assertEqual([(c["params"]["url"], len(c.get("extra_quotes", []))) for c in of(doc, "link")], [("https://example.com/clay", 1), ("https://example.com/book", 0)])

    def test_ng_words_come_from_the_quotes_before_the_arrow(self):
        doc = build("안내\n- 센 말 NG: 「무조건 예뻐요」「평생 ~해요」 → 「예뻤어요」\n")
        (c,) = of(doc, "banned_terms")
        self.assertEqual(c["params"]["terms"], ["무조건 예뻐요", "평생"])

    def test_a_name_to_mention(self):
        self.assertEqual([c["params"]["phrase"] for c in of(build("안내\n- 본문에 브랜드명 언급\n"), "required_phrase")], ["브랜드명"])
        for line in ("상호명을 언급할 경우 '달그락 공방'으로 써 주세요", "제품명 언급 시 띄어쓰기를 지켜 주세요", "다른 브랜드명은 언급하지 말아 주세요"):
            with self.subTest(line=line):
                self.assertEqual(of(build(f"안내\n- {line}\n"), "required_phrase"), [])

    def test_counts_written_without_spaces(self):
        doc = build("안내\n사진 9장동영상 2개태그 4개\n")
        self.assertTrue(any("태그 4개" in c["label"] for c in doc["conditions"]), [c["label"] for c in doc["conditions"]])

    def test_a_disclosure_said_another_way(self):
        self.assertEqual(len(of(build("안내\n- 첫 줄에 협찬받아 쓴 글임을 표시하기\n"), "disclosure")), 1)

    def test_a_name_without_content_becomes_the_guide_line(self):
        line = "- 흙을 직접 고르는 과정을 소개해 주세요"
        doc = build(f"안내\n{line}\n", said("judgment", line, "필수 소개 포인트", question="흙을 고르는 과정을 소개했는가"))
        self.assertEqual([c["label"] for c in of(doc, "judgment")], ["흙을 직접 고르는 과정을 소개해 주세요"])


if __name__ == "__main__":
    unittest.main()
