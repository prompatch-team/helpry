"""붙여 넣은 글 정리(tidy)와 AI가 빠뜨린 요구 줄(항목으로 만들기, 안전망) 테스트 (2026-12-17). 가이드는 모두 지어냈어요. AI를 부르지 않아요.
실행: python -m unittest tests.extractor.test_left_lines"""
import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

from packages.checker import engine
from packages.extractor import extract as ex, judge
from tests.extractor.test_extract import said

CONTRACTS = Path(__file__).resolve().parents[2] / "packages/contracts"
SCHEMA = json.loads((CONTRACTS / "conditions.schema.json").read_text(encoding="utf-8"))
LINES = ["달빛 찻집 안내", "본문은 1,200자 이상 써 주세요", "사진은 12장 이상 올려 주세요", "창가 자리가 넓다는 점을 소개해 주세요", "차를 우리는 모습을 촬영해 주세요",
         "필수 해시태그 #달빛찻집 #우롱차 를 모두 넣어 주세요", "직접 마신 느낌을 적어 주세요", "주차 자리를 안내해 주세요", "지도를 넣어 주세요"]


def build(guide: str, *conds, kind="체험") -> dict:
    doc, _ = ex.build(guide, {"campaign_type": kind, "conditions": list(conds)})
    assert [e.message for e in Draft202012Validator(SCHEMA).iter_errors(doc)] == []
    for c in doc["conditions"]:
        for q in (c["guide_quote"], *c.get("extra_quotes", [])):
            assert guide[q["start"]:q["end"]] == q["text"], (c["type"], q)        # 인용은 언제나 붙여 넣은 글 그대로의 자리예요
    return doc


def left(doc: dict) -> list[str]:
    return [c["guide_quote"]["text"] for c in doc["conditions"] if c["params"].get("unverified")]


def made(doc: dict) -> list[tuple]:
    return [(c["type"], c["guide_quote"]["text"]) for c in doc["conditions"] if c.get("source") == "rule" and not c["params"].get("unverified")]


class Tidy(unittest.TestCase):
    def same_places(self, guide: str) -> str:
        """편 글의 글자마다 원문의 자리가 맞는지 보고, 편 글을 돌려줘요. 바꾼 글자는 탭이나 빈칸이던 자리뿐이에요."""
        text, at = ex.tidy(guide)
        self.assertEqual(len(text), len(at))
        self.assertEqual(at, sorted(set(at)))
        for ch, i in zip(text, at):
            self.assertTrue(ch == guide[i] or ch in "\n :" and (guide[i].isspace()), (ch, guide[i]))
        self.assertEqual("".join(guide.split()), "".join(ch for ch, i in zip(text, at) if not ch.isspace() and ch == guide[i]))     # 글자를 잃지 않아요
        return text

    def test_a_plain_guide_is_left_as_it_is(self):
        for guide in ("\n".join(LINES), "\n\n".join(LINES[:4]), "한 줄", "", "\n\n", "  들여 쓴 줄\n끝 "):
            self.assertEqual(self.same_places(guide), guide)

    def test_a_blank_line_between_every_line_is_taken_out(self):
        self.assertEqual(self.same_places("\n\n".join(LINES)), "\n".join(LINES))
        self.assertEqual(self.same_places("첫 줄" + "\n" * 30 + "끝 줄"), "첫 줄" + "\n" * 7 + "끝 줄")       # 길게 이어진 빈 줄

    def test_tabs(self):
        for guide, want in (("\t\t사진은 12장 이상\t", "사진은 12장 이상"), ("사진\t지도\t링크", "사진\n지도\n링크"), ("•\t지도를 넣어 주세요", "• 지도를 넣어 주세요"),
                            ("1.\t지도를 넣어 주세요", "1. 지도를 넣어 주세요"), ("분위기\t창가 자리가 넓다는 점을 소개해 주세요", "분위기:창가 자리가 넓다는 점을 소개해 주세요"),
                            ("본문 키워드\t달빛 찻집, 우롱차 맛집, 조용한 찻집", "본문 키워드\n달빛 찻집, 우롱차 맛집, 조용한 찻집"), ("본문에\t지도를 넣어 주세요", "본문에 지도를 넣어 주세요")):
            self.assertEqual(self.same_places(guide), want)

    def test_the_ai_gets_the_tidy_text_and_quotes_point_to_the_pasted_text(self):
        plain = "\n".join(LINES)
        for guide in ("\n\n".join(LINES), "\n".join("\t" + x + "\t" for x in LINES), "\n\n".join("\t" + x for x in LINES), "🍵\t" + "\t".join(LINES)):
            self.assertIn(LINES[3], json.dumps(ex.build_request(guide), ensure_ascii=False))
            self.assertNotIn("\\t", json.dumps(ex.build_request(guide)["messages"], ensure_ascii=False))
            conds = [said("photo_count", LINES[2], "사진", min=12), said("judgment", LINES[4], "우리는 모습", question="우리는 모습이 있는가", about="photo")]
            want, got = build(plain, *conds), build(guide, *conds)                       # 자리 확인은 build가 해요
            if not guide.startswith("🍵"):
                self.assertEqual([(c["type"], c["guide_quote"]["text"]) for c in got["conditions"]], [(c["type"], c["guide_quote"]["text"]) for c in want["conditions"]])

    def test_ai_ban_quotes_come_back_too(self):
        guide = "\n\n".join([*LINES, "생성형 AI로 쓴 글은 받지 않아요. AI 사용 금지"])
        (q,) = build(guide)["ai_ban"]["quotes"]
        self.assertEqual(guide[q["start"]:q["end"]], q["text"])


class MissedLines(unittest.TestCase):
    """AI가 빠뜨린 줄 가운데 무엇을 하라는지 분명한 것은 코드가 항목으로 만들어요."""

    def test_lines_that_say_what_to_do(self):
        for line, kind in (("창가 자리가 넓다는 점을 소개해 주세요", "judgment"), ("차를 우리는 모습을 촬영해 주세요", "judgment"), ("해시태그 #달빛찻집 #우롱차 필수", "hashtag"),
                           ("가게 계정을 태그해 주세요", "judgment"), ("사진 콜라주는 금지예요", "judgment"), ("키워드는 글 초반에 반복해서 넣어 주세요", "judgment")):
            with self.subTest(line=line):
                doc = build(f"안내\n- {line}\n")
                self.assertEqual((made(doc), left(doc)), ([(kind, f"- {line}")], []))

    def test_a_line_the_ai_already_took_is_not_made_again(self):
        line = "창가 자리가 넓다는 점을 소개해 주세요"
        doc = build(f"안내\n- {line}\n", said("judgment", line, "창가 자리", question="창가 자리를 소개했는가"))
        self.assertEqual([c["label"] for c in doc["conditions"]], ["창가 자리"])

    def test_lines_that_are_not_for_the_post(self):
        for line in ("방문 전에 예약 일정을 안내해 주세요", "영수증을 꼭 제출해 주세요", "꼼꼼하게 작성 부탁드려요", "외관 사진은 선택이에요. 안 넣어도 돼요", "아쉬운 점도 숨기지 말고 솔직하게 써 주세요"):
            with self.subTest(line=line):
                self.assertEqual(build(f"안내\n- {line}\n")["conditions"], [])

    def test_without_an_ai_answer_only_the_fixed_fields_are_read(self):
        """AI 없이 고정 칸만 먼저 보여 줄 때는 빠뜨린 줄을 따지지 않아요. AI가 빈 목록으로 답했으면 따져요."""
        guide = "안내\n- 본문은 1,200자 이상 써 주세요\n- 창가 자리가 넓다는 점을 소개해 주세요\n- 지도를 글 맨 아래에 넣어 주세요\n"
        self.assertEqual([c["type"] for c in build(guide, kind=None)["conditions"]], ["length"])
        got = build(guide, kind="모름")
        self.assertEqual((made(got)[1:], left(got)), ([("judgment", "- 창가 자리가 넓다는 점을 소개해 주세요")], ["- 지도를 글 맨 아래에 넣어 주세요"]))


class LeftLines(unittest.TestCase):
    """안전망: 어떤 조건에도 안 잡힌 요구 줄은 "직접 확인할 가이드 항목"으로 띄워요."""

    def test_an_ask_nobody_took_is_shown(self):
        for line in ("지도를 글 맨 아래에 넣어 주세요", "'특효' 단어는 쓰지 말아 주세요", "사진은 12장 이상 올려 주세요", "추천 메뉴 이름을 본문에 꼭 넣어 주세요", "체험한 날짜를 본문에 꼭 기재",
                     "지도 첨부", "② 사진 하단: 찻집 이름과 문의 방법을 기입해 주세요"):
            with self.subTest(line=line):
                self.assertEqual(left(build(f"안내\n- {line}\n")), [f"- {line}"])

    def test_optional_outside_and_selling_point_lines_are_not_shown(self):
        for guide in ("안내\n- 동영상은 선택이에요. 안 넣어도 돼요\n", "안내\n- 방문 전에 꼭 예약해 주세요\n", "안내\n- 마감일까지 주소를 꼭 등록해 주세요\n", "안내\n- 사진은 넉넉히 넣어 주세요\n",
                      "특징\n- 창가 자리 필수 코스로 소개\n- 우롱차 향이 진한 글감\n", "사진 촬영 안내\n"):
            with self.subTest(guide=guide):
                self.assertEqual(left(build(guide)), [])

    def test_a_kind_already_read_is_not_repeated(self):
        doc = build("안내\n지도를 넣어 주세요\n- 지도는 글 맨 아래에 꼭 넣어 주세요\n", said("map", "지도를 넣어 주세요", "지도"))
        self.assertEqual(([c["type"] for c in doc["conditions"]], left(doc)), (["map"], []))

    def test_a_title_keyword_line_is_shown_when_only_the_body_one_was_read(self):
        body, title = "키워드 우롱차를 본문에 3번 넣어 주세요", "- 키워드 중 하나를 제목 맨 앞에 꼭 넣어 주세요"
        self.assertEqual(left(build(f"안내\n{body}\n{title}\n", said("keyword_count", body, "우롱차", keywords=["우롱차"], min=3))), [title])

    def test_no_more_than_the_cap(self):
        guide = "안내\n" + "\n".join(f"- '금지말{i}' 단어는 글에 쓰지 말아 주세요" for i in range(30))
        self.assertEqual(len(left(build(guide))), ex.LEFT_MOST)

    def test_it_is_always_a_hold_and_never_asked_to_ai(self):
        doc = build("안내\n- '특효' 단어는 쓰지 말아 주세요\n")
        (c,) = doc["conditions"]
        self.assertEqual((c["type"], c["label"], c["countable"], c["source"], c["params"]),
                         ("judgment", "'특효' 단어는 쓰지 말아 주세요", False, "rule", {"question": ex.NOTICE_QUESTION, "unverified": True}))
        self.assertEqual(judge.qualitative(doc), [])
        request = json.loads((CONTRACTS / "check-request.example.json").read_text(encoding="utf-8"))
        self.assertEqual(engine.check(doc, request)["summary"], {"kept": 0, "missing": 0, "hold": 1})


class NamedLines(unittest.TestCase):
    """이름과 값이 또렷한 줄은 AI가 빠뜨려도 코드가 조건으로 채워요 (2026-12-22 카티 결정)."""
    GUIDE = ("달그락 공방 방문 체험단\n[작성 안내]\n- 제목 키워드: 흙빛동 공방\n- 본문 키워드: 모과 화병을 글에 4번 이상 써 주세요.\n- 글자 수: 900자 이상\n"
             "- 사진: 12장 이상\n- 해시태그: #달그락공방 #흙빛동공방\n")

    def said(self, *conds, guide=None):
        return [(c["type"], c["params"].get("keywords") or c["params"].get("tags") or c["params"].get("min")) for c in build(guide or self.GUIDE, *conds)["conditions"]]

    def test_every_missed_line_is_filled_once(self):
        full = [("title_keyword", ["흙빛동 공방"]), ("keyword_count", ["모과 화병"]), ("length", 900), ("photo_count", 12), ("hashtag", ["#달그락공방", "#흙빛동공방"])]
        self.assertEqual(self.said(), full)
        ai = {"type": "photo_count", "label": "사진", "min": 12, "quote": "- 사진: 12장 이상"}
        self.assertEqual(self.said(ai), full)                                    # AI가 준 줄은 또 만들지 않아요
        self.assertEqual(build(self.GUIDE)["conditions"][1]["params"]["min"], 4)

    def test_clear_values_only(self):
        for line, want in (("[제목 키워드] 물레 체험 / 도자기 공방 중 1개", (["물레 체험", "도자기 공방"], "any")), ("제목 키워드: 가을 나들이, 마을 공방", (["가을 나들이", "마을 공방"], "each")),
                           ("본문 키워드: 물레 체험(3회 이상)", (["물레 체험"], "any")), ("해시태그: 물레체험, 흙놀이", (["#물레체험", "#흙놀이"], "each"))):
            one = ex.named_line(line)
            self.assertEqual((one.get("keywords") or one.get("tags"), one["pick"]), want, line)
        self.assertEqual([ex.named_line(t)["min"] for t in ("글자 수: 1,000자↑", "최소 글자수: 1,500자 (공백 제외)", "사진 수: 15개↑", "사진: 12장 이상 (동영상 포함)")], [1000, 1500, 15, 12])
        for line in ("제목 키워드: 아래 키워드 참고", "제목 키워드: 물레 체험을 앞쪽에 배치해 주세요", "본문 키워드: 자율", "본문 키워드: 물레 체험 5회, 흙놀이 3회", "선택 키워드: 물레 체험", "글자 수: 800~1,200자",
                     "글자 수: 1,000자 내외", "사진: 접시 5장, 외관 3장", "사진: 3장 이하", "해시태그: #물레체험 외 자유롭게 5개", "제목 키워드 : ○○동 공방", "사진은 10장 이상"):
            self.assertIsNone(ex.named_line(line), line)

    def test_other_posts_are_left_alone(self):
        self.assertEqual(self.said(guide="달그락 공방\n[클립 등록 안내]\n1. 분량: 20초 이상\n2. 해시태그: #달그락공방 #흙놀이\n"), [])


if __name__ == "__main__":
    unittest.main()
