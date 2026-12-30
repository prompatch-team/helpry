"""가이드에 적힌 가게 정보 줄 찾기(packages/extractor/facts.py) 테스트. 실행: python -m unittest tests.extractor.test_facts

AI API를 부르지 않아요. 가이드와 가게 이름은 지어낸 것이에요 (samples/reader/06-visit-facts.md).
"""
import unittest
from pathlib import Path

from packages.extractor import facts

ROOT = Path(__file__).resolve().parents[2]
SKEWER = (ROOT / "samples" / "reader" / "06-visit-facts.md").read_text(encoding="utf-8")


class GuideFacts(unittest.TestCase):
    def test_store_facts_by_kind_without_campaign_admin_lines(self):
        """방문 가능 시간은 영업시간과 따로예요. 모집 기간, 이용권 기한, 본인 부담, 연장·문의, 페널티 줄은 예약 낱말이 있어도 빼요."""
        self.assertEqual([(f["kind"], f["text"]) for f in facts.guide_facts(SKEWER)], [
            ("visit_hours", "체험할 수 있는 시간: 매일 12:00~21:00"),
            ("hours", "운영 시간: 화~일 12:00~23:30 (월요일 쉼)"),
            ("reservation", "예약은 받지 않아요. 금요일 저녁에는 줄을 설 수 있어요."),
            ("address", "은하시 별무리구 달빛로12길 8 (2층)"),
            ("price", "콜키지는 병마다 20,000원"),
        ])

    def test_head_lines_and_writing_asks_are_not_facts(self):
        for line in ("주차 및 예약", "체험할 수 있는 시간", "예약 시 주의할 점:", "본문에 위치와 운영 시간을 소개해 주세요.", "예약은 이 링크로 https://example.invalid/b"):
            self.assertEqual(facts.guide_facts(line), [], line)
        self.assertEqual(facts.guide_facts(None), [])

    def test_how_to_write_lines_are_not_facts(self):
        """글자 수, 사진·영상 수, 키워드 횟수, 태그, 링크, 마감·제출은 글을 어떻게 쓰라는 말이에요. 가게나 제품을 설명하는 숫자는 사실이에요 (2026-12-24 카티 결정)."""
        for line in ("글자 수 900자 이상, 사진 15장 이상", "1,200자 이상", "사진은 최소 12장 이상 필요해요.", "15초 이상 영상 1개", "키워드: 언덕 공방(본문 3회)", "해시태그 #언덕공방", "링크를 본문 하단에 넣어 주세요.",
                     "리뷰 마감은 7월 10일이에요.", "마감일: 7월 10일", "제출 방법: 댓글", "글 맨 위에 문구를 넣어 주세요.", "예약 링크를 본문에 넣어 주세요."):
            self.assertTrue(facts.about_writing(line), line)
            self.assertEqual(facts.guide_facts(line) + facts.intro_lines(f"[공방 안내]\n{line}"), [], line)
        for line in ("사진 15장을 인화해 줘요.", "3회까지 다시 채워 줘요.", "사진은 10장 이상 인화할 수 있어요.", "마감은 저녁 8시예요.", "예약 마감일은 3월 5일이에요.", "이름은 10자까지 새겨 줘요.", "사진 100장 이상 들어가는 앨범이에요.",
                     "해시태그를 달면 음료를 드려요.", "영상은 하루 2회 상영해요.", "10회권은 180,000원이에요.", "테이블은 4자리예요.", "프로필 링크에서 예약해요."):
            self.assertFalse(facts.about_writing(line), line)

    def test_a_plain_writing_head_ends_the_shop_part(self):
        """괄호 없이 적은 "작성 조건"부터는 가게 소개가 아니에요 (2026-12-24)."""
        self.assertEqual(facts.intro_lines("공방 안내\n- 물레 자리는 여섯 개예요.\n작성 조건\n- 존댓말로 편하게 적기\n- 글자 수 900자 이상"), ["물레 자리는 여섯 개예요."])

    def test_hours_without_the_word_and_parking_lines_are_facts(self):
        """"영업시간"이라는 말 없이 적은 여는 시간과 주차 줄 (2026-12-22). 지어낸 줄이에요."""
        for line, kind in (("밤 8시부터 새벽 1시까지 문을 열어요.", "hours"), ("수요일 휴무", "hours"), ("연중무휴예요.", "hours"), ("위치: 은행나무길 첫 골목", "address"), ("수업 시간: 한 번에 90분, 정원 6명", "class"), ("준비물 없음, 앞치마 제공", "class"),
                           ("주차장은 13대 규모예요.", "parking")):
            self.assertEqual([f["kind"] for f in facts.guide_facts(line)], [kind], line)
        for line in ("3시부터 5시까지 물레를 배워요.", "주차 정보를 소개해 주세요."):
            self.assertEqual(facts.guide_facts(line), [], line)

    def test_plain_headings_start_a_fact_section(self):
        """"이용 안내", "집 이야기" 같은 제목 아래의 사실도 읽고, 제목은 사실로 보지 않아요 (2026-12-30)."""
        guide = "느티 민박 숙박 체험단\n이용 안내\n입실 15:00, 퇴실 11:00\n집 이야기\n60년 된 집을 고쳐서 써요\n체험 순서\n1. 아궁이에 불 붙이기\n글 작성 조건\n본문 1,000자 이상\n사진 9장 이상"
        self.assertEqual(facts.intro_lines(guide), ["입실 15:00, 퇴실 11:00", "60년 된 집을 고쳐서 써요", "1. 아궁이에 불 붙이기"])
