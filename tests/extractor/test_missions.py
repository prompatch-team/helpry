"""글쓰기 미션 줄과 지어낸 제목 키워드 (2026-12-17). 실행: python -m unittest tests.extractor.test_missions

AI를 부르지 않아요. 가이드는 모두 지어낸 것이에요."""
import os
import unittest
from unittest import mock

from packages.extractor import extract as ex
from packages.extractor import judge, photos

ASK = """솜구름 뜨개 키트 체험단

[제품 특징]
- 보풀이 적은 면 혼방 실
- 물세탁해도 모양이 그대로 유지

[강조사항]
• 코바늘을 처음 잡는 사람이 도안 카드를 보고 따라 하는 순서를 소개해 주세요
• 컵받침 하나를 완성할 때까지의 과정을 작성해 주세요
• 실 색을 고른 까닭을 소개해 주세요
• 전에 쓰던 뜨개 재료와 다른 점을 작성해 주세요
• 완성한 컵받침을 식탁에 놓은 모습을 촬영해 주세요
"""
# 소제목이 상품 문구 같고 줄이 "소개"로 끝나는 꼴. 둘째 칸은 글머리가 없고, 소제목이 "소개"로 끝나요
NOUN = """### 강조사항

도안만 보고 컵받침을 완성하는 뜨개 키트

• 그림을 외우지 않고 도안 카드 순서대로 뜨는 방법 소개
• 실 색을 바꿔 나만의 무늬를 만드는 과정 소개
• 상자 겉면과 안쪽 구성품 촬영
• 완성한 컵받침을 집에서 쓰는 모습 소개
키트 구성과 뜨는 과정 소개


실과 코바늘과 도안 카드 구성 소개
도안 카드에 표시하며 손에 익히는 연습
컵받침을 끝까지 떠 본 경험 작성

제품 특징
- 보풀이 적은 면 혼방 실
- 물세탁해도 모양이 그대로 유지
"""
EXAMPLE = """달그락 도자기 컵 체험단

[작성 안내]
- 컵에 음료를 담아 마셔 본 느낌을 적어 주세요
- 사진 8장 이상

[홈카페] 달그락 도자기 컵 추천! 손잡이가 편한 머그컵 선물로 고른 후기
"""


def said(kind, quote, **more):
    return {"type": kind, "label": quote[:20], "quote": quote, **more}


def build(guide, *conditions):
    doc, dropped = ex.build(guide, {"campaign_type": "체험", "conditions": list(conditions)})
    return doc["conditions"], [d["code"] for d in dropped]


def lines(guide, *words):
    return [next(x for x in guide.splitlines() if w in x) for w in words]


class Missions(unittest.TestCase):
    def test_a_missed_block_comes_back_whatever_its_heading_says(self):
        for head in ("강조사항", "미션", "강조 포인트"):
            guide = ASK.replace("강조사항", head)
            got, _ = build(guide)
            self.assertEqual([(c["type"], c["params"].get("about")) for c in got], [("judgment", None), ("judgment", "photo")], head)
            self.assertEqual(got[1]["guide_quote"]["text"], lines(guide, "식탁에")[0])            # 미션 사이의 사진 줄은 따로 남아요
            self.assertEqual(got[0]["guide_quote"]["text"], lines(guide, "처음 잡는")[0])        # 인용은 첫 미션 줄
            for w in ("처음 잡는", "완성할 때까지", "고른 까닭", "다른 점"):
                self.assertIn(w, got[0]["params"]["question"])
            self.assertNotIn("촬영", got[0]["params"]["question"])                                # 사진 줄은 묶지 않아요
            self.assertNotIn("보풀", got[0]["params"]["question"])

    def test_one_judgment_per_block_and_photo_lines_stay_apart(self):
        rows = lines(ASK, "처음 잡는", "완성할 때까지", "고른 까닭", "다른 점")
        shot = lines(ASK, "식탁에")[0]
        got, codes = build(ASK, *(said("judgment", q, question=q) for q in rows), said("photo_count", shot, min=1, subject="식탁에 놓은 컵받침"))
        self.assertEqual([c["type"] for c in got], ["judgment", "photo_count"])
        self.assertEqual(codes, [ex.SAME_BLOCK_MISSION] * 3)
        self.assertTrue(got[0]["label"].endswith("등 4가지"))

    def test_each_small_heading_is_its_own_block(self):
        got, _ = build(NOUN, said("judgment", "도안만 보고 컵받침을 완성하는 뜨개 키트", question="키트를 소개하는가"),
                       said("judgment", "도안 카드에 표시하며 손에 익히는 연습", question="연습을 적었는가"))
        shot = [c["label"] for c in got if c["params"].get("about") == "photo"]
        self.assertEqual(shot, ["상자 겉면 사진", "안쪽 구성품 사진"])                           # 찍을 것마다 하나
        got = [c for c in got if c["params"].get("about") != "photo"]
        self.assertEqual([c["guide_quote"]["text"] for c in got], lines(NOUN, "외우지 않고", "실과 코바늘"))      # 소제목을 인용한 항목도 그 칸에 묶여요
        self.assertIn("손에 익히는 연습", got[1]["params"]["question"])                          # AI가 낸 줄은 묶은 뒤에도 남아요
        self.assertNotIn("보풀", got[1]["params"]["question"])

    def test_feature_lines_are_not_conditions(self):
        for guide in (ASK, NOUN):
            got, codes = build(guide, *(said("judgment", q, question=q) for q in lines(guide, "보풀이", "물세탁")))
            self.assertFalse([c for c in got if "보풀" in c["guide_quote"]["text"] or "물세탁" in c["guide_quote"]["text"]])
            self.assertEqual(codes, [ex.FEATURE_LINE] * 2)
        self.assertEqual(build("[제품 특징]\n- 보풀이 적은 면 혼방 실\n- 물세탁해도 모양이 그대로 유지")[0], [])

    def test_lines_that_are_other_conditions_are_left_alone(self):
        ban = "요즘 챗봇으로 쓴 후기가 많아요. 이런 글은 받지 않으니 직접 써 주세요."
        guide = f"- 좌석 종류와 조명을 자세하게 알려 주세요\n- 휴게 공간이 어땠는지 알려 주세요\n- {ban}\n- 본문에 키워드 3회를 넣어 작성해 주세요\n"
        got, _ = build(guide, said("judgment", ban, question="AI로 쓴 글이 아닌가"))
        self.assertIn(ban, [c["guide_quote"]["text"] for c in got])
        self.assertEqual([c["label"].endswith("등 2가지") for c in got].count(True), 1)
        self.assertEqual(build("- 매장 소개\n- 메뉴 소개\n- 주차 소개")[0], [])                    # 칸 이름 같은 짧은 줄
        self.assertEqual([c["label"] for c in build("- 물레로 컵을 빚는 과정을 소개해 주세요")[0]], ["물레로 컵을 빚는 과정을 소개해 주세요"])      # 한 줄은 묶지 않고, AI가 빠뜨렸으면 그 줄만 항목으로 (2026-12-17)


class MadeTitleKeywords(unittest.TestCase):
    title = EXAMPLE.strip().splitlines()[-1]

    def made(self, guide):
        return build(guide, said("title_keyword", self.title, keywords=["도자기 컵", "머그컵 선물"], pick="each"))

    def test_keywords_picked_from_a_title_example_are_dropped_quietly(self):
        for guide in (EXAMPLE, EXAMPLE.replace("[홈카페]", "제목 예시: [홈카페]"), EXAMPLE.replace("[홈카페]", "예시 제목 [홈카페]")):
            got, codes = self.made(guide)
            self.assertFalse([c for c in got if c["type"] == "title_keyword" or c["params"].get("unverified")])
            self.assertEqual(codes, [ex.NO_TITLE_ASK])

    def test_a_guide_that_asks_for_them_keeps_them(self):
        for ask in ("제목에 도자기 컵을 넣어 주세요", "메인 키워드: 도자기 컵, 머그컵 선물", "검색어는 도자기 컵이에요"):
            got, codes = self.made(EXAMPLE + ask)
            self.assertIn("title_keyword", [c["type"] for c in got], ask)
            self.assertNotIn(ex.NO_TITLE_ASK, codes)


class ThinkingOff(unittest.TestCase):
    """생각을 끄는 값은 모델마다 달라요. claude-sonnet-5-5는 disabled를 받지 않아요 (400)."""

    def test_value_follows_the_model(self):
        for model, want, photo in (("", "between_tools", "disabled"), ("claude-haiku-5-5", "disabled", "disabled"), ("claude-sonnet-5-5", "between_tools", "between_tools")):
            with mock.patch.dict(os.environ, {ex.MODEL_ENV: model}):
                self.assertEqual(ex.build_request(ASK)["thinking"], {"type": want})
                self.assertEqual(photos.build_request("지침", {}, [])["thinking"], {"type": photo})
                self.assertEqual(ex.build_request(ASK)["model"], model or "claude-sonnet-5-5")
                self.assertEqual(photos.build_request("지침", {}, [])["model"], model or "claude-haiku-5-5")      # 사진 확인과 글 확인의 기본은 작은 모델 그대로
                self.assertEqual(judge.model_name(judge.CHECK_MODEL), model or "claude-haiku-5-5")

    def test_judge_gets_every_mission_line(self):
        got, _ = build(ASK)
        self.assertIn("다른 점을 작성해 주세요", judge.question(got[0]))


if __name__ == "__main__":
    unittest.main()
