"""찍을 것을 정한 줄, 자격 줄, 제목을 본문에 넣는 줄 (2026-12-17). 가이드는 모두 지어냈고 AI를 부르지 않아요."""
import unittest

from packages.extractor import extract as ex


def said(kind, quote, label="이름", **params):
    return {"type": kind, "label": label, "quote": quote, **params}


def build(guide, *conds):
    return ex.build(guide, {"campaign_type": "체험", "conditions": list(conds)})[0]["conditions"]


photo = lambda c: c["params"].get("about") == "photo" or bool(c["params"].get("subject"))
labels = lambda conds: [c["label"] for c in conds if photo(c)]


class PhotoLines(unittest.TestCase):
    def test_shots_listed_after_the_total_are_split_with_their_counts(self):
        line = "3. 사진 12장 이상 : 상자 겉면, 물감을 섞는 모습(얼굴 없이) 2컷 이상, 앞면/뒷면/바닥(글자 보이게) 각 1컷 이상"
        for conds in ([said("photo_count", line, min=12)], [said("photo_count", line, min=12), said("photo_count", line, min=1, subject="상자 겉면")], []):
            out = build(f"물감 세트\n\n{line}\n", *conds)
            self.assertEqual(labels(out), ["상자 겉면 사진", "물감을 섞는 모습 사진 2장 이상", "앞면 사진", "뒷면 사진", "바닥 사진"])
            self.assertEqual([c["params"]["min"] for c in out if c["params"].get("subject")], [2])
            self.assertTrue(all(not c["countable"] for c in out if photo(c)))
        self.assertEqual(ex.shot_list("사진 12장 이상 : 예쁘게 찍어 주세요"), [])
        self.assertEqual(ex.shot_list("사진 5장 이상 첨부"), [])

    def test_the_ai_photo_mark_is_kept_without_the_word_photo(self):
        about = lambda line: [c["params"].get("about") for c in build(f"도자기 공방\n\n{line}\n", said("judgment", line, question="물음", about="photo"))]
        self.assertEqual(about("손과 얼굴이 모두 나와야 합니다. (가림 처리 불가)"), ["photo"])
        self.assertEqual(about("물레와 가마의 독특한 매력 강조"), [None])              # 글에 적을 내용이에요
        self.assertEqual(about("체험 후기 작성 필수"), [None])

    def test_a_scene_line_is_not_moved_outside_the_post(self):
        line = "1. 물레를 직접 돌리는 모습과 완성한 그릇 장면이 꼭 포함되어야 하는 체험입니다."
        out = build(f"도자기 공방\n\n{line}\n", said("judgment", line, question="물음", about="photo"))
        self.assertEqual([(c["type"], c["label"]) for c in out], [("judgment", "물레를 직접 돌리는 모습 사진"), ("judgment", "완성한 그릇 장면 사진")])
        ask = "찍은 사진은 공방 전시에 걸려요. 전시에 동의하신 분께 열려 있어요"
        self.assertEqual([c["type"] for c in build(f"도자기 공방\n\n{ask}\n", said("judgment", ask, question="물음", about="photo"))], ["outside_draft"])

    def test_named_angles_are_split_and_a_vague_ask_is_not_a_scene(self):
        line = "- 가마, 작업대, 전시 선반 등 다양한 각도 포함"
        self.assertEqual(labels(build(f"도자기 공방\n\n{line}\n", said("judgment", line, question="물음", about="photo"))), ["가마 사진", "작업대 사진", "전시 선반 사진"])
        c = {"params": {"about": "photo"}}
        self.assertTrue(ex.set_scene(c, line))
        self.assertFalse(ex.set_scene(c, "사진을 정성껏 찍어 주세요."))

    def test_a_photo_line_the_ai_called_a_phrase_or_left_out_is_still_a_photo(self):
        line = "2. 공방 앞 사진을 꼭 넣어 주세요. (옆모습 가능)"
        out = build(f"도자기 공방\n\n{line}\n", said("required_phrase", line, phrase=None))
        self.assertEqual([(c["type"], photo(c), bool(c["params"].get("unverified"))) for c in out], [("judgment", True, False)])
        self.assertEqual(labels(build("도자기 공방\n\n- 반죽 과정 사진 및 완성 사진 첨부\n")), ["반죽 과정 사진", "완성 사진"])

    def test_personal_details_to_hide_are_seen_in_the_photo(self):
        line = "예약 화면을 넣을 때 전화번호는 가려 주세요."
        for conds in ([], [said("banned_terms", line, terms=["전화번호"])]):
            self.assertEqual(len(labels(build(f"도자기 공방\n\n{line}\n", *conds))), 1)


class OtherLines(unittest.TestCase):
    def test_who_may_apply_is_not_grouped_with_the_missions(self):
        guide = "수채화 교실\n\n1. 그림 경력 2년 이상 권장\n2. 물감을 섞는 순서를 설명해 주세요.\n3. 붓 세 가지의 차이를 소개해 주세요.\n4. 혼자서도 따라 하기 쉬운 점도 강조해 주세요.\n"
        out = build(guide, said("judgment", "그림 경력 2년 이상 권장", question="물음"))
        group = next(c for c in out if c["type"] == "judgment")
        self.assertNotIn("권장", group["params"]["question"])
        self.assertEqual(group["params"]["question"].count(" / "), 2)
        self.assertEqual([c["type"] for c in out if "권장" in c["guide_quote"]["text"]], ["outside_draft"])

    def test_a_title_put_in_the_body_is_not_a_body_keyword(self):
        head = "키워드: 은하수공방, 별빛도자기\n"
        title = said("title_keyword", "키워드: 은하수공방, 별빛도자기", keywords=["은하수공방", "별빛도자기"], pick="any")
        kinds = lambda line: {c["type"] for c in build(head + line + "\n", title)}
        self.assertNotIn("keyword_count", kinds("- 키워드 두 개로 만든 제목을 본문과 #태그에도 넣어 주세요."))
        self.assertIn("keyword_count", kinds("- 키워드를 본문과 #태그에도 넣어 주세요."))


if __name__ == "__main__":
    unittest.main()
