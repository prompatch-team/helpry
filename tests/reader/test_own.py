"""고를 이유가 이 가게만의 말인지 (2026-12-12). 실행: python -m unittest tests.reader.test_own

AI API를 부르지 않아요. 가이드는 지어낸 것이에요.
"""
import unittest
from pathlib import Path

from tests.reader.test_reader import Fake, answer, run

PLAIN = """물빛정원 브런치 체험단 (지어낸 가이드)
[제공 내역]
- 브런치 메뉴 2개와 음료 2잔
[작성 안내]
- 제목 키워드: 시장 백반 맛집
- 매장 분위기와 음식 사진을 잘 보이게 찍어 주세요.
"""


def reasons(*pairs):
    return answer(readers=[{**r, "quote": ""} for r in answer()["readers"]], reasons=[{"text": t, "quote": q} for t, q in pairs])


class Thin(unittest.TestCase):
    def thin(self, text, quote, guide=PLAIN):
        return run(Fake(reasons((text, quote))), guide=guide)["reasons_thin"]

    def test_copied_provided_items_and_orders_are_thin(self):
        for text, quote in (("메뉴 2개와 음료 2잔 구성", "브런치 메뉴 2개와 음료 2잔"), ("매장 분위기가 보이는 사진", "매장 분위기와 음식 사진을 잘 보이게 찍어 주세요."),
                            ("호수가 보이는 창가", ""), ("시장 백반 맛집", "제목 키워드: 시장 백반 맛집")):          # 근거 없는 짐작도 이 가게의 사실이 아니에요
            self.assertTrue(self.thin(text, quote), text)

    def test_other_shapes_of_orders_and_provided_lines(self):
        guide = "구름빵집 안내\n가. 체험 내용\n   식빵 만들기 1회\n<글 조건>\n- 반죽 표면이 보이게 찍을 것\n- 굽는 순서 꼭 설명하기\n- 현장에서 돈 낼 일 없음\n"
        for text, quote in (("식빵 만들기 1회", "식빵 만들기 1회"), ("반죽 표면이 보이는 컷", "반죽 표면이 보이게 찍을 것"), ("굽는 순서 설명", "굽는 순서 꼭 설명하기"),
                            ("현장 추가금 없음", "현장에서 돈 낼 일 없음")):
            self.assertTrue(self.thin(text, quote, guide), text)

    def test_shop_lines_that_only_look_like_orders(self):
        for line, text in (("주문 즉시 화덕에 구워요", "주문 즉시 굽는 화덕"), ("두툼한 돈가스", "두툼한 돈가스"), ("한옥 마루의 고즈넉한 분위기", "한옥 마루"), ("숯불에 굽는 고기", "숯불구이")):
            self.assertFalse(self.thin(text, line, "솔담집 안내\n[소개]\n- " + line + "\n"), line)

    def test_trial_conditions_are_not_features(self):
        """방문 시간, 대여 기간, 사용 장소, 리뷰 올리는 방법, 글에 적을 내용은 특징이 아니에요 (2026-12-12 카티 결정). 특징으로 잘못 봤던 지어낸 가이드 다섯이에요."""
        unseen = Path(__file__).resolve().parents[2] / "samples" / "unseen"
        for name, text, quote in (("u16", "평일 낮에 가기 좋은 방문 시간", "방문은 평일 10시~17시에 가능"),
                                  ("u08", "2주 동안 직접 써 본 후기", "토리별 유모차 1대를 2주 동안 빌려 드려요."),
                                  ("u08", "2주 동안 타 보는 유모차", "토리별 유모차 1대를 2주 동안 빌려 드려요."),
                                  ("u08", "접는 과정이 보이는 사진", "접는 과정이 꼭 보이게요."),
                                  ("u14", "침실·책상 사용 장소", "침실·책상 등 사용 장소를 구체적으로"),
                                  ("u23", "배달 받은 당일 사진 리뷰", "배달 받은 당일, 배달 앱에 사진 리뷰 작성"),
                                  ("u32", "강사 설명과 수업 순서", "수업 진행 순서, 강사 설명, 완성품 사진"),
                                  ("u32", "완성품을 택배로 받는 체험", "완성 작품 1점은 가마에 구워 3주 뒤 택배 발송")):
            self.assertTrue(self.thin(text, quote, (unseen / f"{name}.md").read_text(encoding="utf-8")), text)

    def test_shop_lines_that_only_look_like_conditions(self):
        for line, text in (("한 번 충전으로 2주 동안 사용", "충전 한 번에 2주"), ("24시간 이용 가능한 무인 스튜디오", "24시간 무인 스튜디오"), ("평일만 방문 가능, 화덕에 굽는 빵", "화덕에 굽는 빵"),
                           ("아침 6시 반 수업이 있어요", "아침 6시 반 수업"), ("2주 동안 숙성한 반죽", "2주 숙성 반죽")):
            self.assertFalse(self.thin(text, line, "솔담집 안내\n- 후기 내용\n  : 사진 10장\n- " + line + "\n"), line)      # 글에 적을 내용은 다음 줄머리에서 끝나요

    def test_a_fact_of_the_shop_is_not_thin(self):
        self.assertFalse(run(Fake(answer()))["reasons_thin"])                                              # 매일 새로 무친 반찬
        self.assertFalse(self.thin("직접 뽑은 생면", "매일 뽑는 생면을 강조해 주세요", PLAIN + "- 매일 뽑는 생면을 강조해 주세요\n"))      # 시키는 줄이어도 특징을 알려 줘요
        self.assertFalse(run(Fake(reasons(("메뉴 2개와 음료 2잔 구성", "브런치 메뉴 2개와 음료 2잔"), ("계곡 앞 욕조", "방마다 계곡을 보는 욕조가 있어요"))),
                             guide=PLAIN + "[숙소 소개]\n- 방마다 계곡을 보는 욕조가 있어요\n")["reasons_thin"])


if __name__ == "__main__":
    unittest.main()
