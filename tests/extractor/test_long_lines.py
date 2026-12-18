"""공백이나 같은 글자가 아주 길게 이어진 줄도 금방 읽고, 인용은 원문 그대로예요 (2026-12-18). 가이드는 모두 지어냈고 AI를 부르지 않아요."""
import inspect
import re
import time
import unittest

from packages.checker import phrases
from packages.extractor import extract as ex
from packages.extractor import facts

LONG = 10_000
SLOWEST = 0.5           # 정규식 하나가 긴 줄 하나를 보는 시간 (초, 우리 기준). 고칠 때는 0.1초로 쟀고, 느린 기기에서도 흔들리지 않게 넉넉히 둬요
# 줄마다 낱말 사이에 긴 공백을 넣어요. 모양이 다른 요구 줄을 하나씩 골랐어요
LINES = ("상자 겉면 및 안쪽 을 꼭 사진으로 첨부 해 주세요 .", "이미지 로 꼭 필수 로 첨부 부탁 드려요", "사진 12 장 이상 : 겉면, 쓰는 모습 각 2 컷 이상", "사진 10 장 ~ 15 장",
         "이라는 점 을 꼭 강조 해 주세요 .", "의 점 을 꼭 추가 해 주시면 좋아요", "을 글 에 꼭 적어 주세요", "색감 소개 부탁 드려요 ( 짧게 ) !", "강조 사항 : ( 필수 )",
         "챗 GPT 도구 로 자동 작성", "생성형 AI 글 사용 은 가능", "저희 는 이 역시", "예시 : \" 공방 후기 \"", "' 물레 ' 와 ' 가마 ' 이라는 키워드를 본문에 꼭 넣어 주세요",
         "# 키워드 중 1개를 선택하여 제목 및 # 태그 에 넣어 주세요", "3 개 이상 을 선택하여 총 5 회 이상", "- 키워드는 제목 1 회 , 본문 3 회 이상", "공백 을 제외 1,500 자 이상",
         "움짤 또는 움직이는 사진 2 개 의 gif", "2 개 이상 의 해시 태그", "공정위 문구 ( 배너 )", "가이드 : https://example.invalid/a", "# 태그 영역 에", "촬영 은 금지", "[ 공방 ] 물레 후기",
         "3 년 차 이상 만 신청", "사용 할 때", "페이백 은 따로 : 해당 사항 없음", "새봄시 물레로 12", "1 번 출구", "12 만 원", "상품 이름")


def patterns() -> dict:
    """모듈 맨 위의 정규식마다 {이름: 코드가 쓰는 방법 그대로 찾는 함수}. 줄 전체나 줄 앞에만 쓰는 것은 search로 보지 않아요."""
    out = {}
    for module in (ex, facts, phrases):
        source = inspect.getsource(module)
        for name, value in vars(module).items():
            found = [rx for v in (value if isinstance(value, tuple) else (value,)) for rx in (v if isinstance(v, tuple) else (v,)) if isinstance(rx, re.Pattern)]
            used = set(re.findall(rf"\b{name}\.(search|sub|split|finditer|findall|fullmatch|match)\(", source))
            how = "fullmatch" if used == {"fullmatch"} else "match" if used and used <= {"match", "fullmatch"} else "search"
            out.update({f"{module.__name__}.{name}[{i}]": getattr(rx, how) for i, rx in enumerate(found)})
    return out


PATTERNS = patterns()


def long_lines(n: int):
    """줄의 빈 자리마다 공백이나 탭을, 숫자와 문장 부호 자리마다 같은 글자를 n개 넣은 줄들. 끝에 다른 글자를 붙인 것도요."""
    for line in LINES:
        for m in re.finditer(r"\s|\d|[.!,:]|$", line):
            for unit in (" ", "\t") if not m.group().strip() else (m.group(),):
                grown = line[:m.start()] + unit * n + line[m.end():]
                yield from (grown, line[:m.start()] + unit * n + "뷁")


def seconds(run) -> float:
    started = time.perf_counter()
    run()
    return time.perf_counter() - started


class LongLines(unittest.TestCase):
    def test_every_pattern_is_quick_on_long_runs(self):
        self.assertGreater(len(PATTERNS), 150)
        for n in (100, LONG):                     # 짧은 것부터 봐서, 아주 느린 정규식이 시험을 붙잡지 않게 해요
            texts = list(long_lines(n))
            slow = {name for name, look in PATTERNS.items() for text in texts
                    if seconds(lambda: look(text)) > SLOWEST and min(seconds(lambda: look(text)) for _ in range(3)) > SLOWEST}
            self.assertEqual(slow, set(), n)

    def test_reading_a_guide_with_long_runs_is_quick(self):
        raw = {"campaign_type": "체험", "conditions": []}
        for unit in (" ", "\t", "\u3000", "가", "1", "."):
            for at in range(0, len(LINES), 8):
                guide = "\n".join(line.replace(" ", " " + unit * 600, 4) for line in LINES[at:at + 8])
                self.assertLess(min(seconds(lambda: ex.build(guide, raw)) for _ in range(2)), 2, (unit, at))
                self.assertLess(seconds(lambda: (ex.build_request(guide), facts.guide_facts(guide))), 2, (unit, at))
        for text in long_lines(4000):             # 사진 줄은 정규식을 여럿 이어서 봐요 (파이썬은 4,300자리가 넘는 수를 읽지 않아요)
            self.assertLess(min(seconds(lambda: (ex.photo_ask(text), ex.shots(text), ex.shot_list(text))) for _ in range(2)), 1, text[:20])

    def test_long_runs_read_the_same_and_quotes_stay_as_pasted(self):
        plain = "도자기 공방\n\n물레를 돌리는 모습 꼭 촬영 해 주세요\n사진 12장 이상 첨부\n글자 수 1,500자 이상"
        wide = plain.replace("모습 꼭", "모습" + " " * 3000 + "꼭").replace("12장 이상", "12장" + "\u3000" * 500 + "이상")
        conds = [{"type": "judgment", "label": "물레", "quote": "물레를 돌리는 모습 꼭 촬영 해 주세요", "question": "물음", "about": "photo"}]
        want, got = (ex.build(g, {"campaign_type": "체험", "conditions": [dict(c) for c in conds]})[0]["conditions"] for g in (plain, wide))
        self.assertGreater(len(want), 1)
        self.assertEqual([{**c, "guide_quote": None} for c in want], [{**c, "guide_quote": None} for c in got])
        for a, b in zip(want, got):
            q = b["guide_quote"]
            self.assertEqual(wide[q["start"]:q["end"]], q["text"])
            self.assertEqual(" ".join(q["text"].split()), a["guide_quote"]["text"])
        self.assertIn(" " * 3000, "".join(c["guide_quote"]["text"] for c in got))

    def test_a_long_run_becomes_one_and_a_tab_stays_a_tab(self):
        self.assertEqual(ex.one_space("가    나  \t 다\n\n   라"), ("가 나\t다\n\n   라", [0, 1, 5, 6, 10, 11, 12, 13, 14, 15, 16]))


if __name__ == "__main__":
    unittest.main()
