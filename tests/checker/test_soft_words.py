"""권하는 태그, 막은 말의 활용형, 주소 견주기 테스트 (2026-12-22 카티 결정). 글과 가이드는 모두 지어냈어요.
실행: python -m unittest tests.checker.test_soft_words"""
import unittest

from packages.checker import engine
from tests.checker.test_engine import cond, req


def one(c: dict, request: dict) -> dict:
    (r,) = [r for r in engine.check({"version": "0.4", "conditions": [c]}, request)["results"] if r["condition_id"] == c["id"]]
    return r


class SoftWords(unittest.TestCase):
    def tag(self, line: str) -> dict:
        return {**cond("hashtag", {"tags": ["#물레공방"], "pick": "each"}), "guide_quote": {"text": line, "start": 0, "end": len(line)}}

    def test_a_tag_that_is_only_nice_to_have_is_advice(self):
        nice = one(self.tag("해시태그로도 달면 좋겠어요"), req("물레를 돌렸어요."))
        self.assertEqual((nice["status"], nice["group"]), ("hold", "advice"))
        for line in ("해시태그로 달아 주세요", "해시태그로 꼭 달면 좋겠어요"):
            must = one(self.tag(line), req("물레를 돌렸어요."))
            self.assertEqual((must["status"], must["group"]), ("missing", "fix"), line)
        self.assertEqual(one(self.tag("해시태그로도 달면 좋겠어요"), req("물레를 돌렸어요. #물레공방", hashtags=["#물레공방"]))["status"], "kept")

    def test_banned_words_in_other_forms(self):
        ban = cond("banned_terms", {"terms": ["회복", "진정"], "scope": "body"})
        for text, status in (("피부가 회복됐어요.", "missing"), ("금방 회복했습니다.", "missing"), ("진정한 맛집이에요.", "hold"), ("흙을 만졌어요.", "kept")):
            self.assertEqual(one(ban, req(text))["status"], status, text)

    def test_a_banned_word_the_guide_uses_itself(self):
        """가이드의 다른 줄을 그대로 옮긴 곳만 직접 확인할 것이고, 다른 곳에 쓰면 그대로 고칠 것이에요."""
        line = "- 단정하는 말은 쓰지 말아 주세요: 반드시"
        guide = f"안내\n{line}\n- 반드시 앞치마를 입고 시작한다는 점을 적어 주세요\n"
        ban = {**cond("banned_terms", {"terms": ["반드시"], "scope": "body"}), "guide_quote": {"text": line, "start": 3, "end": 3 + len(line)}}
        self.assertEqual(one(ban, req("반드시 앞치마를 입고 시작해요.", guide_text=guide))["status"], "hold")
        self.assertEqual(one(ban, req("반드시 예뻐져요.", guide_text=guide))["status"], "missing")
        self.assertEqual(one(ban, req("반드시 앞치마를 입고 시작해요."))["status"], "missing")

    def test_a_brand_name_that_is_part_of_the_product_name(self):
        """브랜드명 자리를 제품 이름으로 채워 점검할 때, 브랜드만 적은 글은 고칠 것이 아니에요. 이름이 아예 없으면 고칠 것이에요."""
        brand = {**cond("required_phrase", {"phrase": "달그락 물레 세트", "scope": "body"}), "label": "브랜드명 언급"}
        for text, status in (("달그락에서 받은 상자를 열었어요.", "hold"), ("달그락 물레 세트를 돌렸어요.", "kept"), ("흙을 만졌어요.", "missing")):
            self.assertEqual(one(brand, req(text))["status"], status, text)

    def test_the_same_address(self):
        same = engine.norm_url
        self.assertEqual({same(u) for u in ("https://example.com/Clay/", "http://EXAMPLE.com/Clay", "example.com/Clay")}, {"example.com/Clay"})
        self.assertEqual(same("http://xn--299a45b.com/"), same("https://" + "xn--299a45b".encode().decode("idna") + ".com"))
        self.assertNotEqual(same("https://example.com/clay"), same("https://example.com/Clay"))


if __name__ == "__main__":
    unittest.main()
