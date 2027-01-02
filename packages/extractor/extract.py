"""가이드 원문 → 조건 목록 (contracts conditions 0.4).

LLM은 조건을 뽑기만 해요. 아래는 전부 코드가 해요.
- 인용 문구(quote)가 가이드 원문에 실제로 있는지 확인하고, 없으면 그 조건을 버려요.
- 위치(start, end)는 코드가 원문에서 다시 찾아 계산해요 (코드 포인트).
- 키워드·금지어·필수 문구 같은 글자가 원문에 있는지 확인하고, 없으면 그 조건을 버려요.
- 기준 숫자가 인용 문구에 안 보이면 조건은 남기고 needs_review 표시를 달아요.
- 셀 수 있는 조건인지(countable), 가이드 형식(platform)도 코드가 정해요.

이 파일은 가이드 글을 화면이나 로그에 찍지 않아요. 파일에 남기는 것은 cache_dir를 줬을 때뿐이에요
(개발용 packages/extractor/cache/, 저장소에 올라가지 않음). 서버에서는 cache_dir 없이 불러요.
"""
from __future__ import annotations

import bisect
import functools
import hashlib
import json
import os
import re
import threading
from pathlib import Path

from packages.checker import limits, phrases

from . import client, industry
from .prompt import OUTPUT_SCHEMA, TYPES, system_prompt

VERSION = "0.6"
ROOT = Path(__file__).resolve().parents[2]
CACHE_DIR = Path(__file__).resolve().parent / "cache"
PRIVATE_CACHE_DIR = CACHE_DIR / "private"     # 실제 가이드(private 샘플)의 AI 결과는 여기에 따로 둬요
DEFAULT_MODEL = "claude-sonnet-5-5"     # 조건 뽑기의 기본 (2026-12-17 카티 결정). .env의 PROMPATCH_MODEL로 바꿔요
CHECK_MODEL = "claude-haiku-5-5"        # 셀 수 없는 조건 판단(judge.py)과 사진 확인(photos.py)의 기본. 같은 PROMPATCH_MODEL로 바꿔요
MODEL_ENV = "PROMPATCH_MODEL"

REVIEWPLACE_HEADS = ("제목키워드", "본문키워드", "캠페인 안내", "리뷰어 미션")
NOT_COUNTABLE = ("outside_draft", "judgment")




class _Last(threading.local):
    """마지막 AI 호출의 토큰 수 (숫자만). 스레드마다 따로라서, 부른 스레드에서 읽으면 동시에 온 다른 요청의 값과 섞이지 않아요."""
    usage: dict | None = None


last_call = _Last()


class ExtractError(Exception):
    """API를 부르지 못했거나 응답을 쓸 수 없을 때. 메시지에 가이드 글을 넣지 않아요. code는 ai.client의 이유 코드예요."""

    def __init__(self, message: str, code: str | None = None):
        super().__init__(message)
        self.code = code


# 조건을 버린 이유 코드. 기록(서버 로그, 측정 결과)에는 이 코드와 조건 종류, 개수만 남겨요. 가이드 글은 남기지 않아요.
QUOTE_NOT_FOUND = "QUOTE_NOT_FOUND"            # 인용 문구가 가이드 원문에 없음
VALUE_NOT_IN_GUIDE = "VALUE_NOT_IN_GUIDE"      # 키워드·금지어·문구·태그·주소가 가이드 원문에 없음
SCHEMA_INVALID = "SCHEMA_INVALID"              # 조건 모양이 아니거나, 모르는 종류거나, 꼭 있어야 하는 값이 비었음
LIMIT_EXCEEDED = "LIMIT_EXCEEDED"              # 개수·길이·숫자가 상한을 넘음
MISSION_KEYWORD_LINE = "MISSION_KEYWORD_LINE"  # 리뷰어 미션의 "키워드" 줄 (위의 키워드 조건과 같은 조건)
DUP_EXACT_PHRASE = "DUP_EXACT_PHRASE"          # 표기 조건과 같은 문장에서 나온, 조건이 붙은 필수 문구
DUPLICATE = "DUPLICATE"                        # 똑같은 조건이 두 번 나옴
FIXED_FIELD = "FIXED_FIELD"                    # 코드가 이미 읽은 칸(〔코드가 읽은 칸〕)을 인용함
SAME_LINE_COUNTABLE = "SAME_LINE_COUNTABLE"    # 셀 수 있는 조건이 이미 나온 가이드 줄에서 AI가 덧붙인 셀 수 없는 조건
SHORT_QUOTE = "SHORT_QUOTE"                    # R7: 인용이 띄어쓰기 빼고 8글자 이하이고 요청 말이 없는 셀 수 없는 조건 (칸 이름만 잡음)
SAME_PARAMS = "SAME_PARAMS"                    # R9: 종류와 기준이 똑같은 셀 수 있는 조건의 두 번째부터
SAME_QUOTE_JUDGMENT = "SAME_QUOTE_JUDGMENT"    # R3: 같은 가이드 문장에서 이름과 물음까지 같은 셀 수 없는 조건의 두 번째부터
NO_TITLE_ASK = "NO_TITLE_ASK"                  # 가이드에 키워드 칸도 제목에 넣으라는 말도 없는데 AI가 낸 제목 키워드 (글 제목 예시에서 골라낸 것)
FEATURE_LINE = "FEATURE_LINE"                  # 제품 특징·장점 칸의 장점만 적힌 줄
OPTIONAL_LINE = "OPTIONAL_LINE"                # 하지 않아도 된다는 줄, 기준 없는 당부, 안내 주소 줄
SAME_BLOCK_MISSION = "SAME_BLOCK_MISSION"      # 한 칸의 글쓰기 미션 줄들은 조건 하나로 묶어요 (둘째부터)
DROP_CODES = (QUOTE_NOT_FOUND, VALUE_NOT_IN_GUIDE, SCHEMA_INVALID, LIMIT_EXCEEDED, MISSION_KEYWORD_LINE,
              DUP_EXACT_PHRASE, DUPLICATE, FIXED_FIELD, SAME_LINE_COUNTABLE, SHORT_QUOTE, SAME_PARAMS, SAME_QUOTE_JUDGMENT,
              NO_TITLE_ASK, SAME_BLOCK_MISSION, FEATURE_LINE, OPTIONAL_LINE)
# 셀 수 있는 조건과 같은 가이드 줄에서 나온 AI의 셀 수 없는 조건(judgment)은 버려요 (2026-11-28, 저장된 응답 48개로 잼: docs/metrics.md)
DROP_SAME_LINE_JUDGMENT = True


class Drop(Exception):
    """이 조건은 버려요. 이유 코드와, 사람이 읽을 이유를 담아요."""

    def __init__(self, code: str, reason: str):
        super().__init__(reason)
        self.code = code


# ── 설정 ─────────────────────────────────────────────────────────────────

def load_env(path: Path = ROOT / ".env") -> None:
    """.env의 KEY=VALUE를 환경 변수로 읽어요. 이미 있는 값은 건드리지 않고, 아무것도 출력하지 않아요."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        key, sep, value = line.strip().partition("=")
        if sep and key and not key.startswith("#"):
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def model_name(default: str = DEFAULT_MODEL) -> str:
    return os.environ.get(MODEL_ENV, "").strip() or default


def prompt_version() -> str:
    """지금 모델이 쓰는 지시문과 응답 형식의 지문. 고치면 값이 바뀌어서 저장해 둔 결과를 쓰지 않아요."""
    return hashlib.sha256((system_prompt(model_name()) + json.dumps(OUTPUT_SCHEMA, ensure_ascii=False, sort_keys=True)).encode("utf-8")).hexdigest()[:12]


# ── LLM 부르기 ───────────────────────────────────────────────────────────

def as_data(guide: str) -> str:
    """가이드 속의 <guide>, </guide>가 우리 태그를 닫고 나오지 못하게 한 칸 띄워요 (프롬프트 주입 막기).

    AI에게 보내는 사본에만 해요. 인용 확인과 위치 계산은 원래 가이드로 해요.
    """
    return re.sub(r"<(/?)\s*(guide)", r"<\1 \2", guide, flags=re.IGNORECASE)


# ── 붙여 넣은 글 정리 (2026-12-17) ──
# 화면이나 표에서 복사한 글은 줄마다 빈 줄이 끼고, 줄 앞에 탭이 붙고, 표의 칸이 탭으로 이어져요. 코드 규칙과 AI는 줄 모양을 보니까 먼저 펴요.
# 글자를 빼거나 탭을 줄바꿈·띄어쓰기·쌍점 하나로 바꾸기만 해요. 그래서 글자마다 원문의 자리를 알고, 인용은 끝에 원문 자리로 되돌려요 (to_source).
# 길게 이어진 공백을 한 칸으로 줄이는 것 말고는, 이런 흔적이 없는 글은 글자 하나 바꾸지 않아요.
# 이 파일의 정규식은 긴 공백에서도 금방 끝나야 해요: 공백 칸 둘이 겹치지 않게 "\s*+(?:말\s*+)?"로 쓰고, 앞이 열린 "\d+"에는 (?<!\d)를 붙여요 (tests/extractor/test_long_lines.py)
SPACED_PASTE = 20                # 붙어 있는 줄이 스무 곳에 하나도 안 되면 줄마다 빈 줄이 낀 글로 봐요 (우리 기준)
SPACED_LEAST = 8                 # 줄이 이보다 적은 글은 원래 띄어 쓴 글일 수 있어서 그대로 둬요 (우리 기준)
BLANKS_MOST = 6                  # 이어진 빈 줄은 이만큼까지만 남겨요 (우리 기준)
LONG_GAP = re.compile(r"[^\S\n]{4,}+")      # 이보다 짧은 공백은 사람이 친 것일 수 있어서 그대로 둬요 (우리 기준)
CELL_GAP = re.compile(r"(?<![^\S\n])[^\S\n]*\t\s*+")
CELL_MARK = re.compile(r"(?:[^\w\s\"'“”‘’(\[【<]+|\d{1,2}[.)]?)")                 # "•"나 "1."만 든 칸은 뒤 칸과 한 줄이에요
CELL_VALUE = 15                  # 두 칸짜리 줄의 뒤 칸이 이보다 길면 "이름: 값" 한 줄로 봐요 (우리 기준)
CELL_HEAD = re.compile(r"키워드(?:\s*복사)?\s*$")                                   # 아래 줄에 값이 오는 칸 이름이에요
CELL_OPEN = re.compile(r"(?:[가-힣](?:에|에서|를|은|는)|하고|하며|,)$")                 # 말이 끝나지 않은 칸: 문장 가운데에 낀 탭이라 띄어쓰기로 봐요


def one_space(guide: str) -> tuple[str, list[int]]:
    """길게 이어진 공백을 한 칸으로 줄인 글과, 글자마다 원문 자리. 탭이 낀 공백은 탭으로 둬요 (표의 칸이에요).
    공백이 아주 길게 이어진 줄에서 아래 규칙들이 느려지지 않게 맨 먼저 해요."""
    out, at, pos = [], [], 0
    for m in LONG_GAP.finditer(guide):
        out += [guide[pos:m.start()], "\t" if "\t" in m.group() else m.group()[0]]
        at += range(pos, m.start() + 1)
        pos = m.end()
    return "".join(out) + guide[pos:], [*at, *range(pos, len(guide))]


def tidy(guide: str) -> tuple[str, list[int]]:
    """(편 글, 편 글의 글자마다 원문 자리)."""
    guide, source = one_space(guide)
    rows, row, pos = [], [], 0              # 줄마다 [(글자, 원문 자리)]. 마지막 글자는 그 줄의 줄바꿈이에요
    for raw in guide.split("\n"):
        at, end = 0, len(raw)
        if "\t" in raw:
            at = first = len(raw) - len(raw.lstrip())
            end = len(raw.rstrip())
        for gap in CELL_GAP.finditer(raw, at, end) if "\t" in raw else ():
            cell = raw[at:gap.start()]
            row += [(ch, pos + at + i) for i, ch in enumerate(cell)]
            rest = raw[gap.end():end]
            if CELL_MARK.fullmatch(cell) or CELL_OPEN.search(cell):
                row.append((" ", pos + gap.start()))
            elif (at == first and "\t" not in rest and len(rest) > CELL_VALUE and len(cell) <= HEAD_MAX and not CELL_HEAD.search(cell)
                  and not CELL_MARK.match(rest) and not rest.startswith("http")):
                row.append((":", pos + gap.start()))
            else:
                rows.append([*row, ("\n", pos + gap.start())])
                row = []
            at = gap.end()
        rows.append([*row, *((raw[i], pos + i) for i in range(at, end)), ("\n", pos + len(raw))])
        row, pos = [], pos + len(raw) + 1
    full = [i for i, r in enumerate(rows) if any(not ch.isspace() for ch, _ in r)]
    gaps = [b - a - 1 for a, b in zip(full, full[1:])]
    spaced = len(full) >= SPACED_LEAST and gaps.count(0) * SPACED_PASTE <= len(gaps)
    for a, gap in zip(reversed(full[:-1]), reversed(gaps)):
        keep = (gap - 1) // 2 if spaced and gap else min(gap, BLANKS_MOST)      # 줄마다 줄바꿈이 두 번씩 들어간 글: 빈 줄 n개가 2n+1개로 늘었어요
        del rows[a + 1 + keep:a + 1 + gap]
    out = [x for r in rows for x in r][:-1]          # 마지막 줄 뒤에는 줄바꿈이 없어요
    return "".join(ch for ch, _ in out), [source[i] if i < len(source) else i for _, i in out]


def to_source(guide: str, at: list[int], doc: dict) -> None:
    """편 글로 만든 조건 목록의 인용을 원문의 자리와 글자로 바꿔요."""
    def back(q: dict) -> dict:
        if q["end"] <= q["start"]:
            return q                                  # 볼 줄이 없는 안내
        s, e = at[q["start"]], at[q["end"] - 1] + 1
        return {**q, "text": guide[s:e], "start": s, "end": e}
    for c in doc["conditions"]:
        c["guide_quote"] = back(c["guide_quote"])
        if "extra_quotes" in c:
            c["extra_quotes"] = [back(q) for q in c["extra_quotes"]]
    doc["ai_ban"]["quotes"] = [back(q) for q in doc["ai_ban"]["quotes"]]


# 코드가 이미 읽은 고정 칸은 AI에 보내는 사본에서 이 표시로 바꿔요. AI가 같은 조건을 또 뽑지 않아서 출력이 짧아지고(빨라지고),
# 원고 밖 칸(추가 안내사항, 리뷰 시 주의사항)을 조건으로 잘못 뽑는 일도 줄어요 (2026-11-27 실제 AI 시험 뒤)
FIXED_MARK = "〔코드가 읽은 칸〕"
EFFORT = "medium"                  # 생각은 끈 채로 쓰는 effort. 실제 가이드로 잰 값: low와 같은 정확도, 가장 긴 것 8.8초 (docs/metrics.md)
FIXED_NOTE = f"\n\n{FIXED_MARK}으로 바꾼 곳은 코드가 이미 읽었어요. 그 자리의 조건은 뽑지 말고, quote로도 쓰지 마세요."


def masked(guide: str, form: str | None = None) -> str:
    """AI에 보내는 사본: 코드가 읽은 칸을 FIXED_MARK 한 줄로 바꿔요. 인용 확인과 위치 계산은 원래 가이드로 해요.
    가이드라인 칸 형식의 "리뷰 시 주의사항"과 NOTICE는 업체 양식의 고정 문장이라 통째로 가려요 (2026-11-27). NOTICE의 스폰서 배너
    문장(4번)은 코드가 따로 읽어 조건으로 만들어요(fixed_sentences). 미션 칩 형식의 "추가 안내사항"도 같은 방식이에요."""
    ranges = []
    for cond, (bs, be) in read_fixed(guide, form):
        if be <= bs:
            continue                                  # 가이드 안의 모순 표시처럼 칸이 없는 것
        ranges.append((bs, be))
    out, pos = [], 0
    for bs, be in sorted(ranges):
        if bs < pos:
            bs = pos
        if be <= bs:
            continue
        out += [guide[pos:bs], FIXED_MARK]
        pos = be
    return "".join(out) + guide[pos:]


def build_request(guide: str, form: str | None = None) -> dict:
    """Messages API에 보낼 값. 가이드는 <guide> 태그 안에 자료로만 넣어요. 지시문은 모델에 맞춰 골라요 (prompt.system_prompt).

    속도: 생각(thinking)을 끄고 effort를 낮춰요. 출력은 정해진 JSON 형식(구조화 출력)이라 설명을 쓰지 않아요.
    claude-haiku-5-5는 temperature 같은 값을 기본값 말고는 받지 않아요(400). 그래서 흔들림은 형식 고정, 생각 끄기,
    코드가 읽은 칸 가리기로 줄여요.
    """
    text = masked(tidy(guide)[0], form)
    note = FIXED_NOTE if FIXED_MARK in text else ""
    name = model_name()
    return {
        "model": name,
        "max_tokens": 8000 if "haiku" in name else 20_000,      # 큰 모델은 묶은 줄을 모두 옮겨 적어서 답이 길어요
        "system": client.cached_system(system_prompt(name)),      # 지침은 캐시해요 (가이드는 캐시 뒤 messages에)
        "messages": [{"role": "user", "content": f"<guide>\n{as_data(text)}\n</guide>{note}"}],
        "thinking": client.thinking_off(name),
        "output_config": {"effort": EFFORT, "format": {"type": "json_schema", "schema": OUTPUT_SCHEMA}},
    }


def call_llm(guide: str, form: str | None = None) -> dict:
    """AI API를 한 번 불러 LLM이 뽑은 조건(가공 전)을 받아요. 부르는 일은 ai.client가 해요 (시간 제한, 재시도, 캐싱)."""
    try:
        data, usage = client.call(build_request(guide, form))
    except client.AIError as e:
        raise ExtractError(str(e), e.code) from e
    last_call.usage = usage
    return data


# ── 코드로 확인하고 형식 맞추기 ──────────────────────────────────────────

# 따옴표는 종류가 달라도 같은 글자로 봐요 (“ ” ‘ ’ ' " 등)
QUOTE_MARKS = str.maketrans({c: '"' for c in "“”„‟＂«»‘’‚‛＇'`´"})


@functools.lru_cache(maxsize=8)
def _flat(text: str) -> tuple[str, tuple[int, ...]]:
    """띄어쓰기·줄바꿈을 빼고 따옴표 종류를 하나로 맞춘 글자와, 그 글자들의 원래 위치.
    한 가이드의 인용을 여러 번 찾을 때 가이드 전체를 매번 다시 만들지 않게 결과를 기억해 둬요 (값은 바꾸지 않는 tuple)."""
    keep = [(i, ch) for i, ch in enumerate(text) if not ch.isspace()]
    return "".join(ch for _, ch in keep).translate(QUOTE_MARKS), tuple(i for i, _ in keep)


END_MARKS = ".!~… "


def find_quote(guide: str, quote: str) -> tuple[int, int] | None:
    """인용 문구의 원문 위치.

    띄어쓰기·줄바꿈, 따옴표 종류, 줄 맨 앞의 번호나 "# ", 끝의 마침표만 다르면 같은 인용으로 보고 원문 쪽 글자를 찾아 줘요.
    돌려주는 위치는 언제나 원문의 글자예요 (guide[start:end]가 가이드에 그대로 있어요).
    """
    quote = quote.strip()
    if not quote:
        return None
    start = guide.find(quote)
    if start != -1:
        end = start + len(quote)
    else:
        flat, where = _flat(guide)
        bare = re.sub(r"^(\d+[.)]|#)\s*", "", quote)
        for candidate in (quote, bare, quote.rstrip(END_MARKS), bare.rstrip(END_MARKS)):      # AI가 옮기며 끝에 마침표를 붙이기도 해요 (2026-12-22)
            needle = _flat(candidate)[0]
            at = flat.find(needle) if needle else -1
            if at != -1:
                start, end = where[at], where[at + len(needle) - 1] + 1
                break
        else:
            return None
    # 리뷰어 미션 칸 형식의 안내 줄("# 키워드 중 1개를 ...")은 줄 맨 앞의 "# "까지 인용에 넣어요
    if guide[max(start - 2, 0):start] == "# " and (start == 2 or guide[start - 3] == "\n"):
        start -= 2
    # 줄 맨 앞의 번호("4. ", "2) ")는 인용에서 빼요
    number = re.match(r"\d+[.)]\s+", guide[start:end])
    if number and (start == 0 or guide[start - 1] == "\n") and number.end() < end - start:
        start += number.end()
    return start, end


# AI가 낸 값의 상한. AI 응답은 믿을 수 없는 입력이에요 (가이드 속 문장이 AI를 조종했을 수 있어요).
MAX_CONDITIONS = 60       # 조건 개수
MAX_LIST = 30             # 키워드·태그·금지어 개수
MAX_VALUE = 100           # 키워드·문구·표기 하나의 글자 수
MAX_QUOTE = 400           # 인용 문구 글자 수
MAX_LABEL = 80            # 라벨 글자 수
MAX_NOTE = 120            # 풀어 쓴 설명(물음, 사진 내용 등) 글자 수
MAX_ASK = 1000            # 한 칸의 미션 줄을 묶은 물음의 글자 수. 넘으면 자르지 않고 다음 조건에 이어 담아요 (서버의 MAX_ASK_CHARS와 같이 고쳐요)
MAX_MIN = 1_000_000       # 기준 숫자
MAX_DROPPED = 100


def _text(rc: dict, key: str) -> str:
    v = rc.get(key)
    return v.strip() if isinstance(v, str) else ""


def _short(rc: dict, key: str, limit: int = MAX_NOTE) -> str:
    """AI가 풀어 쓴 글: 한 줄로 만들고 길이를 잘라요."""
    return " ".join(_text(rc, key).split())[:limit]


def _ask(rc: dict) -> str:
    """물음. 한 칸의 미션 줄을 묶은 물음은 코드가 묶을 때와 같은 길이(MAX_ASK)까지 둬요. MAX_NOTE에서 자르면 AI가 잘 옮긴 줄이 사라져요."""
    return _short(rc, "question", MAX_ASK if _text(rc, "question").startswith(ASK_HEAD) else MAX_NOTE)


def _list(rc: dict, key: str) -> list[str]:
    v = rc.get(key)
    out = [x.strip() for x in v if isinstance(x, str) and x.strip()] if isinstance(v, list) else []
    if len(out) > MAX_LIST or any(len(x) > MAX_VALUE for x in out):
        raise Drop(LIMIT_EXCEEDED, "값이 너무 많거나 길어요")
    return out


def _min(rc: dict, default: int | None = 1) -> int:
    v = rc.get("min")
    if isinstance(v, int) and not isinstance(v, bool) and v > MAX_MIN:
        raise Drop(LIMIT_EXCEEDED, "기준 숫자가 너무 커요")
    if isinstance(v, int) and not isinstance(v, bool) and v > 0:
        return v
    if default is None:
        raise Drop(SCHEMA_INVALID, "기준 숫자가 없어요")
    return default


def _choice(rc: dict, key: str, allowed: tuple, default):
    return rc.get(key) if rc.get(key) in allowed else default


def _need(values, what: str):
    if not values:
        raise Drop(SCHEMA_INVALID, f"{what}가 비어 있어요")
    return values


SCOPES = ("title", "body", "title_and_body")

PARAMS = {
    "title_keyword": lambda rc: {
        "keywords": _need(_list(rc, "keywords"), "키워드"),
        "pick": _choice(rc, "pick", ("any", "each", "both"), "any"),     # both: 두 해석을 같이 (title_rule)
    },
    "keyword_count": lambda rc: {
        # free: 블로거가 직접 고르는 자율 키워드 (가이드라인 칸 형식). 키워드는 비어 있고 조건표에서 적어요
        "keywords": _list(rc, "keywords") if rc.get("free") is True else _need(_list(rc, "keywords"), "키워드"),
        "min": _min(rc),
        # sum: "1개 이상 골라 총 5회"처럼 고른 키워드의 합계 (미션 칩 형식의 고정 문장, 10단계)
        "pick": _choice(rc, "pick", ("any", "each", "sum", "both"), "any"),
        # title_body_tags: 가이드라인 칸 형식의 고정 칸에서 코드만 정해요(AI 응답 형식에는 없어요). 제목 + 본문 + 아래 태그 칸
        "scope": _choice(rc, "scope", SCOPES + ("title_body_tags",), "body"),
        **({"free": True} if rc.get("free") is True else {}),
    },
    "length": lambda rc: {
        "min": _min(rc, default=None),
        "count_spaces": {"yes": True, "no": False}.get(rc.get("count_spaces")),
    },
    "photo_count": lambda rc: {
        "min": _min(rc),
        **({"subject": _short(rc, "subject")} if _short(rc, "subject") else {}),
        # 10단계: 사진 상한("15~20장")과 동영상을 포함해 세는 장수(가이드라인 칸 형식 "동영상을 포함하여 사진은 최소 15장")
        **({"max": rc["max"]} if isinstance(rc.get("max"), int) and not isinstance(rc.get("max"), bool)
           and _min(rc) <= rc["max"] <= MAX_MIN else {}),
        **({"include_video": True} if rc.get("include_video") is True else {}),
    },
    "video_count": lambda rc: {"min": _min(rc)},
    "link": lambda rc: {"min": _min(rc), "url": _text(rc, "url") or None},
    # strict false: 위치가 다르면 빠짐 대신 판단 보류("확인해 주세요"). 가이드라인 칸 형식의 고정 칸에서 코드만 정해요
    "map": lambda rc: {"position": _choice(rc, "position", ("bottom",), None),
                       **({"strict": False} if rc.get("strict") is False else {})},
    "hashtag": lambda rc: {
        # 해시태그에는 띄어쓰기가 없어요: 키워드 "솔바람 찻집" → "#솔바람찻집"
        # 태그 없이 개수만 정한 가이드("해시태그 5개 이상")도 있어요. 개수(min)는 make_condition이 가이드 문장에서 읽어요 (#83)
        "tags": ["#" + re.sub(r"\s+", "", t.lstrip("#")) for t in _list(rc, "tags")],
        "pick": _choice(rc, "pick", ("any", "each"), "each"),
    },
    "exact_phrase": lambda rc: {
        "allowed": _text(rc, "allowed") or None,
        "forbidden": _list(rc, "forbidden"),
        "scope": _choice(rc, "scope", SCOPES, "title_and_body"),
    },
    "banned_terms": lambda rc: {
        "terms": _list(rc, "terms"),
        "category": _short(rc, "category") or None,
        "scope": _choice(rc, "scope", SCOPES, "title_and_body"),
    },
    "required_phrase": lambda rc: {
        "phrase": _need(_text(rc, "phrase"), "필수 문구"),
        "scope": _choice(rc, "scope", SCOPES, "body"),
        **({"after": _short(rc, "after")} if _short(rc, "after") else {}),
    },
    "disclosure": lambda rc: {
        "phrase": _text(rc, "phrase") or None,
        "position": _choice(rc, "position", ("top",), None),
    },
    "outside_draft": lambda rc: {"what": _short(rc, "what") or _short(rc, "label") or "원고 밖 조건"},
    # banner: 코드가 읽은 체험단 배너 문장에만 붙어요 (AI 답의 banner는 _build가 떼요)
    "judgment": lambda rc: {"question": _need(_ask(rc) or _short(rc, "label"), "물음"),
                            **({"banner": "top"} if rc.get("banner") == "top" else {})},
}
assert set(PARAMS) == set(TYPES)


KO_NUMBERS = {2: "두", 3: "세", 4: "네", 5: "다섯", 6: "여섯", 7: "일곱", 8: "여덟", 9: "아홉", 10: "열"}


def _literals(params: dict) -> list[str]:
    """가이드에 글자 그대로 있어야 하는 값들."""
    out = list(params.get("keywords") or []) + list(params.get("terms") or []) + list(params.get("forbidden") or [])
    out += [params[k] for k in ("phrase", "allowed", "url") if params.get(k)]
    return out


# 사진을 봐야 아는 조건(judgment의 about: "photo")은 가이드 문장에 사진을 가리키는 말이 있을 때만 받아요 (2026-12-01).
# 없으면 표시를 떼요. 그러면 지금처럼 글로 판단하는 조건이에요
PHOTO_WORD = re.compile(r"사진|컷|샷|이미지|촬영|찍")

# 장수 없이 화질만 말한 줄("선명한 사진으로 올려 주세요")은 사진 수가 아니라 사진을 봐야 아는 조건이에요 (2026-12-22).
# 사진 수로 두면 사진이 한 장만 있어도 문제없다고 해요. ponytail: 화질을 말하는 낱말로만 봐요 (우리 기준)
PHOTO_QUALITY = re.compile(r"화질|해상도|선명|또렷|뚜렷|흔들(?:리지|림)|초점|밝(?:은|게)|큰\s*(?:사이즈|크기)")
PHOTO_NUMBER = re.compile(r"\d|(?<![가-힣])(?:한|두|세|네|다섯|여섯|일곱|여덟|아홉|열)\s*(?:장|컷|개)")


def photo_quality(quote: str) -> bool:
    return bool(PHOTO_QUALITY.search(quote)) and not PHOTO_NUMBER.search(quote) and not re.search(r"움짤|gif|영상", quote, re.I)


# 사진 수 조건의 가이드 문장이 무엇이 찍힌 사진인지 말하는데 AI가 subject를 비운 경우 (2026-12-01).
# 그대로 두면 글 전체의 사진 수로 세서, 그런 사진이 없어도 "잘 지킨 것"이 돼요. 가이드 문장의 낱말을 subject로 옮기고 셀 수 없는 조건으로 둬요.
# ponytail: 낱말 목록과 "낱말 + 사진" 모양으로만 봐요. 전체 장수 조건이 따로 있는 가이드에서만 해요
# ("제품 사진 10장 이상" 하나뿐이면 전체 장수로 읽는 것이 맞을 수 있어서요). 실제 가이드로 재 본 뒤 넓혀요
PHOTO_SUBJECT = re.compile(
    r"(외관|외부|내부|실내|인테리어|입구|간판|메뉴판|메뉴|음식|요리|제품|상품|패키지|포장|박스|구성품|착용|전후|영수증|주차장|매장|가게|건물|테이블|좌석)"
    r"(?:[이가]\s*(?:잘\s*)?(?:보이|나오|드러나)\S*)?\s*(?:사진|컷|샷|이미지)")


def photo_subject(quote: str) -> str | None:
    """가이드 문장이 말한 사진 대상 낱말. "음식 사진 포함 15장"처럼 전체 장수에 넣어 말한 문장은 대상으로 보지 않아요."""
    found = None if "포함" in quote else PHOTO_SUBJECT.search(quote)
    return found.group(1) if found else None


def apply_photo_subject(kept: list[dict]) -> None:
    plain = [c for c in kept if c["type"] == "photo_count" and c["countable"]
             and not c["params"].get("subject") and not c["params"].get("gif")]
    named = [(c, photo_subject(c["guide_quote"]["text"])) for c in plain if c.get("source") != "rule"]
    named = [(c, subject) for c, subject in named if subject]
    if len(named) == len(plain):
        return                       # 전체 장수 조건이 따로 없으면 그대로 둬요
    for c, subject in named:
        c["params"]["subject"], c["countable"] = subject, False


# 움짤(GIF) 개수 조건: "움짤 2개 이상", "GIF 1장" 처럼 숫자가 움짤에 붙은 문장. "움짤 포함 15장"은 사진 수 조건이에요 (2026-11-29)
# ponytail: 낱말과 숫자 거리로만 봐요. 다른 말투가 나오면 여기에 더해요
GIF_COUNT = re.compile(r"(움짤|gif|움직이는\s*(사진|이미지))[^\d\n]{0,6}\d++\s*+(개|장)|(?<!\d)\d++\s*+(개|장)\s*+(의\s*+)?(움짤|gif)", re.I)
# "동영상 또는 움짤 1개 이상": 둘 중 하나면 돼요. 동영상 수 + 움짤 수로 봐요 (#124). "동영상, 움짤 각 1개"처럼 쉼표로 이은 말은 둘 다라서 넣지 않아요
GIF_OR_VIDEO = re.compile(r"(?:동)?영상\s*(?:또는|혹은|이나|/|or)\s*(?:움짤|gif|움직이는\s*(?:사진|이미지))"
                          r"|(?:움짤|gif)(?:\s*\([^)\n]{0,10}\))?\s*(?:또는|혹은|이나|/|or)\s*(?:동)?영상", re.I)
# 해시태그 개수: "해시태그 5개 이상", "태그는 최소 5개", "5개 이상의 해시태그" (#83). 이하·최대·범위는 읽지 않아요
# ponytail: 이 세 모양만 봐요. "다섯 개"나 "5~10개"는 지금처럼 판단 보류예요
TAG_COUNT = (re.compile(r"태그[^\d\n.,#]{0,10}?(?:최소\s*)?(?P<n>\d+)\s*개\s*이상"),
             re.compile(r"태그[^\d\n.,#]{0,10}?최소\s*(?P<n>\d+)\s*개"),
             re.compile(r"(?<!\d)(?P<n>\d++)\s*+개\s*+이상의?\s*+(?:해시\s*+)?태그"),
             # "사진 9장 이상동영상 2개태그 4개": 미션 칩이 한 줄에 붙은 것 (2026-12-22). 바로 앞이 사진·영상 수일 때만이에요
             re.compile(r"(?:사진|영상|움짤)\s*+\d++\s*+[장개](?:\s*+이상)?+[\s·/,|]*+(?:해시\s*+)?태그\s*+(?P<n>\d++)\s*+개"))


def tag_count(text: str) -> int | None:
    """가이드 문장이 정한 해시태그 개수. 권장 숫자("5개 이상 권장")는 꼭 지킬 숫자가 아니라서 읽지 않아요."""
    m = next((m for p in TAG_COUNT for m in p.finditer(text) if not _soft(text, m)), None)
    return _number(m) if m and 1 <= _number(m) <= MAX_MIN else None


def make_condition(guide: str, rc: dict) -> dict:
    kind = rc.get("type")
    if kind not in PARAMS:
        raise Drop(SCHEMA_INVALID, "모르는 조건 종류예요")
    found = find_quote(guide, _text(rc, "quote"))
    if found is None:
        raise Drop(QUOTE_NOT_FOUND, "인용 문구가 가이드 원문에 없어요")
    start, end = found
    quote = guide[start:end]
    if quote.strip().lstrip("-•·*").strip() == "키워드":
        raise Drop(MISSION_KEYWORD_LINE, '리뷰어 미션의 "키워드" 줄은 위의 키워드 조건과 같은 조건이에요')
    if kind == "required_phrase" and mission_name(_text(rc, "phrase")):
        # "- 지도 첨부" 같은 미션 이름은 글에 넣을 문구가 아니에요. 고정 칸이나 다른 조건이 읽어요 (2026-12-10 품질 점검 #11)
        raise Drop(MISSION_KEYWORD_LINE, "미션 이름 줄은 글에 넣을 문구가 아니에요")
    if kind == "required_phrase" and re.fullmatch(r"#[^\s#]+(\s+#[^\s#]+)*", _text(rc, "phrase")):
        # "#태그"만 든 필수 문구("#가 #나")는 해시태그 조건이에요
        kind, rc = "hashtag", {**rc, "tags": _text(rc, "phrase").split(), "pick": "each"}
    params = PARAMS[kind](rc)
    if kind == "photo_count" and params["min"] == 1 and not params.get("max") and not params.get("subject") and photo_quality(quote):
        kind, params = "judgment", {"question": f"가이드가 말한 사진인가: {' '.join(_bare(quote).split())}"[:MAX_NOTE], "about": "photo"}
    # 줄에 "사진"이라는 낱말이 없어도 AI가 사진이라고 하면 받아요 ("얼굴 공개 필수"). 글에 적으라는 줄과 후기 쓰는 일만 아니에요 (2026-12-17)
    if kind == "judgment" and rc.get("about") == "photo" and (PHOTO_WORD.search(quote) or not re.search(r"후기|리뷰\s*(?:작성|필수|등록)", quote) and (not MISSION_END.search(quote) or re.search(r"(?:포함|추가)(?:\s*+해\s*+주세요)?+[\s.!~]*+$", quote))):
        params["about"] = "photo"
    # "동영상 또는 움짤 1개 이상 포함해 주세요"의 포함은 넣으라는 말이에요. 숫자 앞의 포함("움짤 포함 10장")만 사진 수로 봐요
    either = GIF_OR_VIDEO.search(quote) and not re.search(r"포함[^\d\n]{0,10}\d", quote) and not (kind == "photo_count" and (params.get("min") or 1) > 1 and re.search(r"사진[^\n]{0,12}\d+\s*장", quote))
    if kind in ("photo_count", "video_count") and (either or GIF_COUNT.search(quote) and "포함" not in quote):
        # GIF는 사진 1장으로 세지만, 움짤 개수 조건은 따로예요. 점검 요청의 움짤 수(gif_count)로 봐요
        kind, params = "photo_count", {"min": params.get("min", 1), "gif": True, **({"include_video": True} if either else {})}
    if kind == "hashtag":
        said = limits.read(quote).get("hashtag")             # "5~10개", "최대 10개": 최대는 apply_limits가 옮겨요 (2026-12-29)
        if tag_count(quote) or said and said.hi:
            params["min"] = tag_count(quote) or said.lo or 1
        elif not params["tags"]:
            raise Drop(SCHEMA_INVALID, "태그가 비어 있어요")
    for key, default in (("keywords", "any"), ("tags", "each")):
        if len(params.get(key) or []) == 1 and "pick" in params:
            params["pick"] = default          # 하나뿐이면 any와 each가 같은 뜻이라 기본값으로 맞춰요

    if kind == "exact_phrase" and not (params["allowed"] or params["forbidden"]):
        raise Drop(SCHEMA_INVALID, "표기가 비어 있어요")
    if kind == "banned_terms" and not (params["terms"] or params["category"]):
        raise Drop(SCHEMA_INVALID, "금지어가 비어 있어요")
    if end - start > MAX_QUOTE:
        raise Drop(LIMIT_EXCEEDED, "인용 문구가 너무 길어요")
    for value in _literals(params):
        if len(value) > MAX_VALUE * 2:
            raise Drop(LIMIT_EXCEEDED, "값이 너무 길어요")
        if value not in guide:
            raise Drop(VALUE_NOT_IN_GUIDE, f'"{value[:MAX_VALUE]}"가 가이드 원문에 없어요')
    squeezed = re.sub(r"\s+", "", guide)
    for tag in params.get("tags") or []:           # 태그는 띄어쓰기를 빼고 맞춰 봐요 ("솔바람 찻집" ↔ "#솔바람찻집")
        if tag.lstrip("#") not in squeezed:
            raise Drop(VALUE_NOT_IN_GUIDE, f'"{tag}"가 가이드 원문에 없어요')
    # 기준 숫자가 인용 문구에 안 보이면 버리지 않고 확인 표시를 달아요 (점검은 지킴·빠짐으로 정하지 않고 가이드를 보라고 해요).
    # "세 번"처럼 우리말로 적은 수는 보이는 것으로 봐요 (2026-12-13)
    digits = re.sub(r"(?<=\d),(?=\d)", "", quote)
    spoken = KO_NUMBERS.get(params.get("min"))
    if params.get("min", 1) > 1 and not re.search(rf"(?<!\d){params['min']}(?!\d)", digits) \
            and not (spoken and re.search(rf"(?<![가-힣]){spoken}\s*(?:번|차례|장|개|가지|곳|군데|문단|줄)", quote)):
        params["needs_review"] = True

    countable = kind not in NOT_COUNTABLE
    if kind == "photo_count" and params.get("subject"):
        countable = False            # 사진 내용은 셀 수 없어요
    if kind == "banned_terms" and not params["terms"]:
        countable = False            # 단어 없이 종류만 있으면 셀 수 없어요
    return {
        "id": "",
        "type": kind,
        "label": _short(rc, "label", MAX_LABEL) or kind,
        "countable": countable,
        "params": params,
        "guide_quote": {"text": quote, "start": start, "end": end},
    }


# "기자단"은 원칙 점검 p6을 켜기 때문에, 근거 낱말이 가이드에 있을 때만 받아요. 근거가 없으면 "체험"으로 둬요.
# "체험"은 LLM이 고른 대로 받아요. LLM이 모른다고 한 경우만 null이에요.
PRESS_WORDS = ("기자단", "체험한 것처럼")


def check_campaign_type(guide: str, claimed) -> str | None:
    if claimed == "기자단":
        return "기자단" if any(w in guide for w in PRESS_WORDS) else "체험"
    return "체험" if claimed == "체험" else None


# ── 생성형 AI 금지 (2026-12-03 카티 결정, 2026-12-04 고침): 판단은 여기 한 곳에서만 해요 ──────────────────
# 둘 가운데 하나라도 금지면 금지예요. 애매하면 금지 쪽이에요 (놓치면 블로거가 불이익을 받아요):
#   ① 가이드 원문의 문장이 아래 세 모양일 때
#   ② AI가 뽑은 항목의 이름·물음이 AI 금지를 말할 때 (안전망. 코드가 만든 항목의 이름은 보지 않아요)
# 엔진(be)과 화면(fe)은 조건 목록의 ai_ban 칸만 읽어요. 서버는 가이드 글을 같이 받으면 이 함수로 다시 판단해요 (apps/api/server.py의 judged_ban).
# AI 말: "생성형 AI", 또는 AI(인공지능·GPT) 바로 뒤에 쓰는 일을 가리키는 말(사용·작성·쓴 글 …)이 올 때.
#   뒤: 같은 문장에서 AI 말 뒤 60자 안에 막는 말(금지·불가·쓰지·안 돼요·인정되지 않 …)이나 불이익을 주는 말(청구·반환·제한·적발 …)이 있을 때
#   앞: 같은 문장에서 막는 말 바로 뒤(12자 안)에 AI 말이 올 때 ("금지: AI로 쓴 원고")
#   목록: 막는 말이 든 짧은 제목 줄("금지 사항") 바로 밑의 항목에 AI 말이 있을 때
# 금지가 아닌 것: 막는 말이 없는 줄("AI 검색에 실리게 써 달라"), AI로 만든 그림만 막는 줄, "AI 스피커" 같은 제품 이름, 막는 말이 다른 문장에 있을 때,
#               AI 말 바로 뒤에 허락하는 말(가능·허용·써도 돼요)이 붙을 때. "가능 여부"는 허락하는 말이 아니에요.
# ponytail: 낱말과 60자·12자는 우리 기준이에요. 같은 문장 60자 안에 AI와 상관없는 "금지"가 있어도 금지로 봐요. 12/10 뒤에 좁혀요
# 2026-12-04: 지어낸 묶음(samples/unseen)에서 놓친 말을 더했어요 ("챗봇", "써 준", "대필", "자동 작성" / "반려", "재작성", "받지 않", "위반" 등).
_AI = r"(?<![A-Za-z])(?:AI|(?:chat\s*)?GPT)(?![A-Za-z])|인공\s*지능|챗\s*GPT|지피티|챗봇"
_AI_USE = (r"사용|이용|활용|작성|생성|제작|쓴|쓰|써|만든|만들|시킨|시켜|대필|대신|자동|툴|도구|프로그램|글|원고|포스팅|리뷰|후기|콘텐츠|컨텐츠"
           r"|이미지|사진|그림")
_BAN = (r"금지|불가|사용하지|쓰지|이용하지|말아|마세요|삼가|청구|반환|제한|페널티|패널티|불이익|안\s*(?:됩|돼|되)|인정(?:되|하|받)?지\s*않|적발"
        r"|반려(?!동물|견|묘|식물)|재작성|다시\s*써|받지\s*않|안\s*받|접수(?:하지|되지)\s*않|걸러|위반|수정\s*요청|사양|(?<![A-Za-z])X(?![A-Za-z])")
# AI라는 말 없이 글 쓰는 도구를 말하는 꼴 (2026-12-04 밤 카티 결정): "대필", "자동 작성", "글 생성 프로그램", "글쓰기 도구" 같은 말이에요.
# ponytail: 흔한 도구 이름 꼴만이에요 (우리 기준). "대필"은 사람이 대신 써 주는 것도 막는 말이라 같이 금지로 봐요
_TOOL = (r"대필|자동\s*(?:작성|생성|글쓰기)|(?:글|문장|원고|후기|리뷰|텍스트|콘텐츠|컨텐츠)\s*(?:자동\s*)?(?:생성|작성|쓰기)\s*(?:프로그램|도구|툴|서비스|앱|사이트)"
         r"|(?:글쓰기|작문)\s*(?:프로그램|도구|툴|서비스|앱|사이트)")
_IN_SENTENCE = r"(?:(?![.!?。]\s).)"
AI_HEAD = re.compile(rf"생성형\s*(?:{_AI})|(?:{_AI})(?:\s?등)?[가-힣]{{0,2}}[\s(]{{0,2}}(?={_AI_USE})|{_TOOL}", re.I)      # "챗GPT 등으로 쓴"도요
# "쓰면 이런 불이익이 있다"는 꼴 (2027-01-01 카티 결정: "생성형 AI 활용 시 원고료 미지급", "… 프로그램 사용 시 취소").
# 취소·미지급은 예약이나 배송 안내에도 나와서, AI 말 뒤에 조건("시", "경우", "면")이 있고 그 뒤에 올 때만 봐요. 다른 곳이 같이 쓰는 _BAN에는 넣지 않아요
_PENALTY = (r"(?:(?<=[\s용성])시(?![가-힣])|경우|으면|하면|되면|때)[^.!?\n]{0,20}?(?:미지급|지급(?:되지|하지)?\s*(?:안|않|불)|(?<!예약 )(?<!예약)(?<!주문 )(?<!주문)(?<!결제 )(?<!결제)취소(?!\s*(?:가|는|를|도|할|하려|수수료|방법|문의))|탈락|자격\s*박탈)")
BAN_AFTER = re.compile(rf"(?P<between>{_IN_SENTENCE}{{0,60}}?)(?:{_BAN}|{_PENALTY})")
BAN_BEFORE = re.compile(rf"(?:{_BAN}){_IN_SENTENCE}{{0,12}}$")
# "지양", "자제"는 말투나 표현에도 흔히 써요 ("어려운 말은 자제해 주세요"). AI 말과 이 말 사이에 글을 쓴다는 말만 있을 때 봐요 (2027-01-02 카티 결정)
AI_AVOID = re.compile(rf"[가-힣]{{0,2}}\s*+(?P<between>(?:(?:{_AI_USE}|하[는여]|한|[된되]|것|행위|최대한|가급적|되도록|절대|모두)[가-힣]{{0,4}}\s++){{0,6}}+)(?:지양|자제)(?![력심])")
# 허락하는 말은 AI 말 바로 뒤에 붙을 때만 봐요. "수정 요청이 가능하며 불이익이…"처럼 뒤쪽에 나오는 "가능"은 금지 문장이에요
AI_ALLOWED = re.compile(r"\s*+(?:(?:글|원고|포스팅|리뷰|후기|툴|도구|프로그램)[을를의]?\s*+)?(?:사용|이용|활용|작성)?[은는이가도을를]?\s*+"
                        r"(?:가능(?!\s*(?:여부|한지|유무))|허용|괜찮|[해써]도\s*(?:돼|되|좋))")
AI_IMAGE = re.compile(r"이미지|사진|그림|일러스트")
AI_TEXT = re.compile(r"글|원고|작성|텍스트|문장|포스팅")
AI_WORD = re.compile(rf"생성형|{_AI}", re.I)
BAN_WORD = re.compile(_BAN)
SENTENCE_END = re.compile(r"[.!?。]\s+")
# 막는 말이 다음 문장에 있는 꼴 (2026-12-04 밤): "AI가 대신 써 준 후기 얘기도 할게요. 그런 글은 다시 써 달라고 해요", 다음 줄의 "저희는 받지 않아요".
# 다음 문장(다음 줄까지, 문장 둘)에서 서술어로 막는 말이 있고, 그 문장이 앞을 가리키거나("그런", "해당 글") 주어 없이 바로 막을 때만이에요.
# "AI로 사진을 정리해요. 무단 도용은 금지예요"처럼 다른 것을 막는 문장은 아니에요
NEXT_BAN = re.compile(r"받지\s*않|안\s*받|다시\s*(?:써|작성)|재작성|반려(?!동물|견|묘|식물)|접수(?:하지|되지)\s*않|인정(?:되|하)지\s*않"
                      r"|금지(?:합니다|입니다|예요|이에요|돼요|됩니다|해요)|불가(?:합니다|입니다|예요|해요)|(?:사용|이용|활용)하지\s*(?:마|말|않)|쓰지\s*(?:마|말)")
NEXT_POINT = re.compile(r"그런|이런|그렇게|이렇게|그와\s*같|(?:해당|그|이)\s*(?:글|원고|후기|리뷰|프로그램|도구|툴|서비스)")
NEXT_BARE = re.compile(r"\s*+(?:(?:저희(?:는|도|가)?|이건|그건|이것은|그것은|이\s*+역시|절대|모두|전부)\s*+)?")
NEXT_SENTENCES = 2
# 막는 말이 든 제목 줄과 그 밑의 목록
BAN_HEADING = re.compile(r"금지|불가|안\s*되는|하지\s*말|삼가")
BAN_HEADING_PLAIN = re.compile(r"사항|항목|목록|다음|아래|[:：]\s*$")     # 글머리표 없는 목록의 제목 줄은 이런 말이 있을 때만
LIST_MARK = re.compile(r"[-*•·▶►▷◼■□※★☆✔✅☑✓○●◦❌✗✘]|\d+[.)]|[①-⑳]")
BAN_HEADING_MAX = 30             # 제목 줄로 보는 길이
BAN_LIST_MAX = 10                # 제목 줄 밑에서 목록으로 보는 줄 수 (글머리표 없는 목록은 5줄, 한 줄 40자까지)
MAX_BAN_QUOTES = 3


def _mark(text: str) -> str:
    m = LIST_MARK.match(text)
    return "" if not m else "1" if m[0][0].isdigit() else m[0]


def _listed_under_ban(lines: list) -> set[int]:
    """막는 말이 든 제목 줄("금지 사항") 바로 밑의 목록 줄 번호들. 제목 줄과 글머리표가 같은 줄은 목록이 아니라 옆 항목이에요."""
    listed = set()
    for i, (_, _, text) in enumerate(lines[:-1]):
        if len(text) > BAN_HEADING_MAX or not BAN_HEADING.search(text) or AI_HEAD.search(text):
            continue
        mark = _mark(lines[i + 1][2])
        if mark == _mark(text) and (mark or not BAN_HEADING_PLAIN.search(text)):
            continue
        for j in range(i + 1, min(i + 1 + (BAN_LIST_MAX if mark else 5), len(lines))):
            if _mark(lines[j][2]) != mark or (not mark and len(lines[j][2]) > 40):
                break
            listed.add(j)
    return listed


def _next_ban(text: str, head_end: int, next_line: str) -> bool:
    """AI 말이 든 문장 뒤의 문장 둘(다음 줄까지)에 그 말을 막는 문장이 있는지."""
    end = SENTENCE_END.search(text, head_end)
    rest = (text[end.end():] if end else "") + "\n" + next_line
    for sentence in [s for s in re.split(r"(?<=[.!?。])\s+|\n", rest) if s.strip()][:NEXT_SENTENCES]:
        m = NEXT_BAN.search(sentence)
        if m and (NEXT_POINT.search(sentence[:m.start()]) or NEXT_BARE.fullmatch(sentence[:m.start()])):
            return True
    return False


def _ban_span(text: str, listed: bool, next_line: str = "") -> tuple[int, int] | None:
    """한 줄에서 금지로 걸린 곳 (시작, 끝). AI 말마다 따로 봐요: 앞의 AI 말이 허락이어도 뒤의 AI 말이 금지일 수 있어요."""
    for head in AI_HEAD.finditer(text):
        rest = text[head.end():]
        after = BAN_AFTER.match(rest) or AI_AVOID.match(rest)
        tail = after["between"] if after else rest[:25]
        if AI_ALLOWED.match(tail) or (AI_IMAGE.search(tail) and not AI_TEXT.search(tail)):
            continue
        if after:
            return head.start(), head.end() + after.end()
        start = max((m.end() for m in SENTENCE_END.finditer(text, 0, head.start())), default=0)
        before = BAN_BEFORE.search(text[start:head.start()])
        if before:
            return start + before.start(), head.end()
        if listed or _next_ban(text, head.end(), next_line):
            return head.start(), head.end()
    return None


# AI가 뽑은 항목 이름의 부정 꼴 (2026-12-04 밤 카티 결정): "AI로 작성한 글이 아닐 것", "챗봇으로 쓰지 않음", "AI 생성 문장 없이 사람이 작성".
# AI 말 바로 뒤에 글을 쓴다는 말이 붙고(도구·조사만 사이에), 이름 어딘가에 부정하는 말이 있을 때예요.
# "AI 스피커 후기를 과장 없이 작성"처럼 AI가 상품 이름의 일부인 이름은 아니에요.
NAMED_WRITE = re.compile(rf"(?:{_AI})\s*+(?:(?:도구|툴|서비스|프로그램)\s*+)?(?:(?:으로|로|가|이|를|을|에게|한테)\s*+)?(?:(?:자동|대신)\s*+)?"
                         r"(?:작성|생성|쓴|쓰|써|만든|만들|대필|문장|글|원고)", re.I)
NAMED_NOT = re.compile(r"않|아닐|아닌|아님|아니|없이|없음|없을|말\s*것|말기")


def named_ban(cond: dict) -> bool:
    """AI가 뽑은 항목의 이름·물음이 AI 금지를 말하는지 (안전망). 코드가 만든 항목(source: rule)은 보지 않아요: 틀의 칸 이름일 뿐이에요.
    막는 말("금지", "불가")이 있거나, AI로 쓰지 말라는 부정 꼴이면 금지예요. 그림만 막는 항목은 아니에요.
    초안·추천 제목의 AI 요청에서 이런 항목을 빼는 데도 써요 (packages/draft/draft.py의 brief)."""
    if not isinstance(cond, dict) or cond.get("source") == "rule":
        return False
    params = cond.get("params") if isinstance(cond.get("params"), dict) else {}
    return any(isinstance(t, str) and AI_WORD.search(t) and not (AI_IMAGE.search(t) and not AI_TEXT.search(t))
               and (BAN_WORD.search(t) or any(AI_AVOID.match(t, m.end()) for m in AI_WORD.finditer(t)) or (NAMED_WRITE.search(t) and NAMED_NOT.search(t)))
               for t in (cond.get("label"), params.get("question"), params.get("what")))


def ai_ban(guide: str, conds: list[dict] | tuple = ()) -> dict:
    """가이드가 생성형 AI로 글 쓰는 것을 막는지와, 그렇게 본 가이드 문장들 (조건 목록의 ai_ban 칸).
    가이드 문장과, (받았으면) AI가 뽑은 항목 가운데 하나라도 금지면 금지예요."""
    quotes = []
    lines = _guide_lines(guide if isinstance(guide, str) else "")
    listed = _listed_under_ban(lines)
    for i, (start, _, text) in enumerate(lines):
        hit = _ban_span(text, i in listed, lines[i + 1][2] if i + 1 < len(lines) else "")
        if hit is None:
            continue
        # 문장 하나만 실어요: 걸린 곳 앞의 문장 끝부터 뒤의 문장 끝까지. 길면 걸린 곳부터 잘라요
        s = max((m.end() for m in SENTENCE_END.finditer(text, 0, hit[0])), default=0)
        nxt = SENTENCE_END.search(text, hit[1])
        e = nxt.start() + 1 if nxt else len(text)
        if e - s > MAX_QUOTE:
            s, e = hit[0], min(e, hit[0] + MAX_QUOTE)
        quotes.append({"text": text[s:e], "start": start + s, "end": start + e})
        if len(quotes) >= MAX_BAN_QUOTES:
            break
    named = [c for c in conds if named_ban(c)]
    for c in named:                  # 까닭으로 보여 줄 문장: 그 항목이 가리킨 가이드 문장 (이미 실은 문장과 겹치면 넘어가요)
        q = c.get("guide_quote") if isinstance(c.get("guide_quote"), dict) else {}
        s, e = q.get("start"), q.get("end")
        if (len(quotes) < MAX_BAN_QUOTES and isinstance(q.get("text"), str) and isinstance(s, int) and isinstance(e, int) and 0 <= s < e
                and not any(s < x["end"] and x["start"] < e for x in quotes)):
            quotes.append({"text": q["text"], "start": s, "end": e})
    return {"banned": bool(quotes or named), "quotes": quotes}


# "쓴다면 이렇게"라는 뜻의 조건이 붙은 문장인지: "언급할 경우", "언급 시", "쓸 때", "작성하실 때" ...
CONDITIONAL = re.compile(r"(할|하실|하는|쓸|쓰실|적을|넣을)\s*경우|(언급|표기|작성|사용|기재)\s*시(?=에|엔|는|,|\s|$)|(쓸|쓰실|적을|적으실|넣을|[가-힣]할|[가-힣]하실)\s*+때")


VAGUE_ASK = re.compile(r"정성|성의|성실|다양|예쁘|예쁜|이쁘|자세|많이|넉넉|풍부|충분|퀄리티|고화질|선명|꼼꼼")


def drop_same_line_judgments(guide: str, kept: list[dict], dropped: list[dict]) -> None:
    """셀 수 있는 조건이 이미 나온 가이드 줄에서 AI가 덧붙인 셀 수 없는 조건(judgment)을 버려요.
    예: "사진 15장 이상" 줄에서 사진 수 조건과 함께 "사진을 성의 있게"를 또 뽑은 것. 코드가 읽은 조건(source: rule)과
    확인하지 못한 조건 안내(unverified)는 건드리지 않아요. 버린 것은 버린 목록에 남아 화면 안내로 보여요.
    2026-12-17: 이름이 기준 없는 당부("정성껏", "다양하게")일 때만 버려요. 전에는 모두 버려서, 한 줄에 요구가 여럿인 가이드의 진짜 조건을 잃었어요."""
    lines = [(s, e) for s, e, _ in _guide_lines(guide)]

    def on(c: dict) -> set[int]:
        qs = [c["guide_quote"], *c.get("extra_quotes", [])]
        return {i for i, (s, e) in enumerate(lines) for q in qs if q["start"] < e and s < q["end"]}

    countable = set().union(*[on(c) for c in kept if c["countable"]] or [set()])
    for c in [c for c in kept if c["type"] == "judgment" and c.get("source") != "rule"
              and not c["params"].get("unverified") and (VAGUE_ASK.search(c["label"]) or "연락처" in c["label"]) and on(c) & countable]:      # 연락처는 add_contact가 하나로 만들어요
        kept.remove(c)
        if len(dropped) < MAX_DROPPED:                    # 버린 목록의 상한은 build()와 같아요
            dropped.append({"code": SAME_LINE_COUNTABLE, "reason": "같은 가이드 줄에서 셀 수 있는 조건이 이미 나왔어요",
                            "type": c["type"], "label": c["label"], "quote": c["guide_quote"]["text"]})


def tidy_overlaps(kept: list[dict], dropped: list[dict]) -> None:
    """같은 것을 두 번 말하는 조건을 정리해요."""
    def overlap(a: dict, b: dict) -> bool:
        return a["guide_quote"]["start"] < b["guide_quote"]["end"] and b["guide_quote"]["start"] < a["guide_quote"]["end"]

    # 필수 문구(required_phrase)를 버리는 건 두 가지가 다 맞을 때뿐이에요.
    # (a) 표기 조건(exact_phrase)과 같은 가이드 문장에서 나왔고
    # (b) 그 문장이 "언급할 경우", "언급 시", "쓸 때"처럼 조건이 붙은 문장일 때.
    # "언급할 경우 반드시 ~로"는 쓸 때의 표기 조건이지, 꼭 넣으라는 조건이 아니에요.
    # "반드시 X를 넣고 Y라고는 쓰지 마세요"처럼 조건 없이 둘 다 요구하면 둘 다 남겨요.
    exact = [c for c in kept if c["type"] == "exact_phrase"]
    for c in [c for c in kept if c["type"] == "required_phrase" and any(overlap(c, e) for e in exact)
              and CONDITIONAL.search(c["guide_quote"]["text"])]:
        kept.remove(c)
        dropped.append({"code": DUP_EXACT_PHRASE,
                        "reason": "\"~할 경우\"처럼 조건이 붙은 표기 문장에서 나온 필수 문구예요 (표기 조건으로만 봐요)",
                        "type": c["type"], "label": c["label"], "quote": c["guide_quote"]["text"]})

    # 주소가 있는 링크 조건과 주소 없는 링크 조건("링크 삽입")이 같이 나오면 하나로 합쳐요.
    # 주소가 있는 쪽을 남기고, 다른 쪽의 가이드 원문은 extra_quotes에 둬요.
    links = [c for c in kept if c["type"] == "link"]
    with_url = [c for c in links if c["params"].get("url")]
    if with_url:
        for c in [c for c in links if not c["params"].get("url")]:
            same = next((u for u in with_url if not phrases.other_link(c, u)), None)
            if same:                        # 이름이 다른 링크("구매 링크"와 유튜브 주소)는 따로 둬요 (2026-12-22)
                kept.remove(c)
                same.setdefault("extra_quotes", []).append(c["guide_quote"])
        for u in with_url:
            if "extra_quotes" in u:
                u["extra_quotes"].sort(key=lambda q: q["start"])

    # R9 (2026-11-30 카티): 종류와 기준(params)이 똑같은 셀 수 있는 조건은 처음 것만 남겨요.
    # 이름이 다른 링크는 따로 둬요 (2026-12-22). 이름 없는 "링크 삽입"은 이름 있는 것 가운데 하나일 수 있어서 맨 나중에 견줘요
    seen: list[dict] = []
    for c in sorted((c for c in kept if c["countable"]), key=lambda c: c["type"] == "link" and not phrases.link_names(c)):
        same_url = next((s for s in seen if c["type"] == s["type"] == "link" and c["params"].get("url") and s["params"].get("url")
                         and phrases.norm_url(c["params"]["url"]) == phrases.norm_url(s["params"]["url"])
                         and ((a := phrases.tracked(c["params"]["url"])) <= (b := phrases.tracked(s["params"]["url"])) or b <= a)), None)      # 추적용 값이 서로 다르면 따로 넣을 링크예요
        if same_url:                        # 끝의 "/"나 http, 추적용 값만 다른 같은 주소 (2026-12-22)
            same_url["params"]["url"] = max(same_url["params"]["url"], c["params"]["url"], key=lambda u: len(phrases.tracked(u)))      # 글에 넣을 것은 업체가 추적용 값을 붙여 준 주소예요
            same_url["extra_quotes"] = sorted([*same_url.get("extra_quotes", []), c["guide_quote"], *c.get("extra_quotes", [])], key=lambda q: q["start"])
            _drop(kept, dropped, c, SAME_PARAMS, "같은 주소의 링크 조건이 이미 있어요")
        elif any(c["type"] == s["type"] and c["params"] == s["params"] and not (c["type"] == "link" and phrases.other_link(c, s)) for s in seen):
            _drop(kept, dropped, c, SAME_PARAMS, "종류와 기준이 똑같은 조건이 이미 있어요")
        else:
            seen.append(c)


def _drop(kept: list[dict], dropped: list[dict], c: dict, code: str, reason: str) -> None:
    kept.remove(c)
    if len(dropped) < MAX_DROPPED:                    # 버린 목록의 상한은 build()와 같아요
        dropped.append({"code": code, "reason": reason, "type": c["type"], "label": c["label"], "quote": c["guide_quote"]["text"]})


def ai_judgment(c: dict) -> bool:
    """AI가 낸 셀 수 없는 조건. 코드가 읽은 조건(source: rule)과 "직접 봐 주세요" 안내(unverified)는 아니에요."""
    return c["type"] == "judgment" and c.get("source") != "rule" and not c["params"].get("unverified")


# 원칙 (2026-11-30 카티): 애매하면 버리지 말고 남겨서 "직접 볼 것"에 나오게 해요. 버리는 건 확실한 것뿐이에요.
SHORT_QUOTE_MAX = 8               # R7: 띄어쓰기 빼고 이 글자 수 이하인 인용은 칸 이름만 잡았을 수 있어요 (카티 기준)
# R7: 짧아도 이런 요청 말이 있으면 진짜 조건이라 남겨요 ("타사 언급 금지", "얼굴 노출 금지")
REQUEST_WORDS = re.compile(r"금지|필수|넣|포함|언급|노출|주세요|마세요|기재|작성|적어|써|쓰지|해야|말아|않|사용|삽입|첨부|촬영|찍")
# R4: 벌칙 안내 낱말 (카티 기준). "반려"는 반려동물·반려견·반려묘·반려식물이 아닐 때만
PENALTY = re.compile(r"환수|미지급|불이익|패널티|재작성|반려(?!동물|견|묘|식물)|제재")


def is_penalty(c: dict) -> bool:
    """R4: 벌칙 문장("미기재 시 환수")을 잡은 셀 수 없는 조건. 버리지 않고 남기되, 원고 점검 때 AI에 묻지 않아요
    (packages/extractor/judge.py의 qualitative). 벌칙은 조건이 아니라 결과이고, 안의 진짜 조건은 따로 뽑혀 코드가 세요.
    AI가 판단하면 코드 결과와 엇갈릴 수 있어서 늘 "직접 볼 것"(판단 보류)에 둬요."""
    return c.get("type") == "judgment" and bool(PENALTY.search((c.get("guide_quote") or {}).get("text") or ""))


def _content(text) -> str:
    """R3에서 내용이 같은지 볼 글자: 띄어쓰기와 문장부호를 뺀 것."""
    return re.sub(r"[\W_]+", "", str(text or ""))


def drop_noise_judgments(kept: list[dict], dropped: list[dict]) -> None:
    """AI가 낸 셀 수 없는 조건 가운데 확실히 원고 조건이 아닌 것만 버려요 (2026-11-30 카티, R7·R3).
    코드가 읽은 조건과 안내 조건은 건드리지 않아요. 버린 것은 버린 목록에 이유 코드와 함께 남아요."""
    for c in [c for c in kept if ai_judgment(c)]:
        text = c["guide_quote"]["text"]
        if len(_flat(text)[0]) <= SHORT_QUOTE_MAX and not REQUEST_WORDS.search(text):
            _drop(kept, dropped, c, SHORT_QUOTE, f"인용이 띄어쓰기 빼고 {SHORT_QUOTE_MAX}글자 이하이고 요청 말이 없어요 (칸 이름만 잡았어요)")
    seen: set[tuple] = set()
    for c in [c for c in kept if ai_judgment(c)]:
        # R3: 같은 문장이어도 내용(이름·물음)이 다르면 둘 다 남겨요. 띄어쓰기·문장부호만 다를 때만 하나로 해요
        # (글자까지 똑같은 조건은 build 앞부분의 DUPLICATE가 이미 버려요)
        key = (c["guide_quote"]["start"], c["guide_quote"]["end"], _content(c["label"]), _content(c["params"].get("question")))
        if key in seen:
            _drop(kept, dropped, c, SAME_QUOTE_JUDGMENT, "같은 가이드 문장에서 이름과 물음까지 같은 조건이 이미 있어요")
        seen.add(key)


GN_GUIDELINE = "가이드라인"
GN_NEXT_HEADS = ("방문 및 예약", "리뷰 시 주의사항", "NOTICE")     # 가이드라인 칸 형식에서 가이드라인 칸 다음에 오는 칸 제목


def gangnam_guideline_span(guide: str) -> tuple[int, int] | None:
    """가이드라인 칸 형식의 "가이드라인" 칸 범위: 제목 줄 다음 줄부터 다음 칸 제목 전까지. 칸이 없으면 None."""
    lines = _guide_lines(guide)
    keys = [" ".join(t.split()) for _, _, t in lines]
    if GN_GUIDELINE not in keys:
        return None
    i = keys.index(GN_GUIDELINE)
    end = next((j for j in range(i + 1, len(lines)) if keys[j] in GN_NEXT_HEADS), len(lines))
    return (lines[i + 1][0], lines[end - 1][1]) if end > i + 1 else None


def set_scene(c: dict, line: str) -> bool:
    """찍을 것을 정한 줄의 사진 조건인지 (2026-12-17): 사진에서 볼 수 있으니 "원고 밖"으로 옮기지 않아요. "정성껏 찍어 주세요" 같은 당부와 촬영 동의 안내는 아니에요."""
    return c["params"].get("about") == "photo" and bool(shots(line) or re.search(r"(?:모습|장면)[^\n]{0,15}(?:필수|포함|넣어|담아)", line))


def gangnam_guideline_outside(guide: str, kept: list[dict], shape: str | None) -> None:
    """R8b (2026-11-30 카티): 가이드라인 칸 형식의 "가이드라인" 칸 안의 셀 수 없는 조건은 버리지 않고 원고 밖 조건으로 바꿔요.
    무엇을 찍을지 정한 사진 조건만 그대로 둬요 (2026-12-17). 블로거 화면에는 "글 밖에서 확인할 것"으로 그대로 보여요. "직접 봐 주세요" 안내도 바꿔요 (그 칸의 키워드 줄은 코드가
    키워드 칸에서 이미 읽어요). 그래서 add_notices 뒤에 불러요. 코드가 읽은 조건(source: rule)은 그대로 둬요."""
    span = gangnam_guideline_span(guide) if shape == "gangnam" else None
    if not span:
        return
    lines = _guide_lines(guide)
    for c in kept:
        q = c["guide_quote"]
        if c["type"] == "judgment" and c.get("source") != "rule" and span[0] <= q["start"] < span[1] and not set_scene(c, _line_of(lines, q["start"])):
            c["type"] = "outside_draft"
            c["params"] = {"what": c["label"]}


# ── 리뷰어 미션 칸 형식의 고정 칸을 코드로 읽기 (AI 결과의 안전망) ────────────────
# 리뷰어 미션 칸 형식 가이드의 이 칸들은 모양이 정해져 있어요. AI가 빠뜨리거나 값을 다르게 내도 코드가 읽은 것을 써요.
# 이 모양이 아닌 가이드에서는 아무것도 하지 않아요.

RP_TITLE = re.compile(r"#\s*키워드\s*중\s*1개를\s*선택하여\s*제목(?P<tag>\s*+및\s*+(?:#\s*+)?태그)?에\s*넣어\s*주세요\.?")
RP_BODY = re.compile(r"#\s*키워드\s*중\s*1개를\s*선택하여\s*본문에\s*(?P<n>\d+)\s*(번|회)\s*이상\s*넣어\s*주세요\.?")
RP_PERIOD = re.compile(r"리뷰\s*등록\s*기간\s*\S.*")
RP_DISCLOSURE = re.compile(r"공정위\s*대가성\s*문구")
RP_TOP = re.compile(r"상단|첫\s*부분|맨\s*위")


def _number(m: re.Match) -> int:
    return int(m["n"].replace(",", ""))


RP_MISSIONS = (      # 리뷰어 미션의 한 줄 전체가 이 모양일 때만 읽어요
    (re.compile(r"링크\s*삽입"), lambda m: {"type": "link", "label": "링크 넣기", "min": 1}),
    (re.compile(r"(?<!\d)(?P<n>\d[\d,]*+)\s*+자\s*+이상"),
     lambda m: {"type": "length", "label": f"{_number(m):,}자 이상", "min": _number(m), "count_spaces": "unspecified"}),
    (re.compile(r"(?<!\d)(?P<n>\d++)\s*+장\s*+이상"),
     lambda m: {"type": "photo_count", "label": f"사진 {_number(m)}장 이상", "min": _number(m)}),
    (re.compile(r"동영상\s*첨부"), lambda m: {"type": "video_count", "label": "동영상 첨부", "min": 1}),
    (re.compile(r"지도\s*(?:삽입|첨부)"), lambda m: {"type": "map", "label": "지도 넣기"}),        # 2026-12-11 품질 7회차: AI가 지도를 링크로 읽기도 했어요
)
RP_MISSION_LINES = 12            # 리뷰어 미션 칸에서 읽는 줄 수
# 고정 칸에서 코드가 읽는 기준값. include_video·max도 넣어요 (실제 AI 시험에서 가이드라인 칸 형식의 "동영상 포함"이 AI 조건에 안 옮겨져서 찾음)
FIXED_VALUES = ("keywords", "tags", "min", "pick", "scope", "include_video", "max", "banner")


def _guide_lines(guide: str) -> list[tuple[int, int, str]]:
    """빈 줄을 뺀 줄마다 (시작, 끝, 글자). 앞뒤 공백은 빼고, 위치는 원문 기준이에요."""
    out, pos = [], 0
    for raw in guide.splitlines(keepends=True):
        text = raw.strip()
        if text:
            start = pos + len(raw) - len(raw.lstrip())
            out.append((start, start + len(text), text))
        pos += len(raw)
    return out


def read_fixed(guide: str, form: str | None = None) -> list[tuple[dict, tuple[int, int]]]:
    """고정 칸(FORM_READERS의 형식들)에서 코드가 직접 만든 조건과, 그 조건이 차지하는 칸의 범위.
    form을 주면(화면의 "바꾸기") 그 형식으로 읽어요."""
    form = None if form == GENERAL else form if form in FORM_READERS else detect_form(guide)
    lines = _guide_lines(guide)
    found = FORM_READERS[form](guide, lines) if form else []
    found += fixed_sentences(lines)
    found += contradictions(guide, lines, form, found)
    out, made = [], set()
    for rc, (qs, qe, text), block in found:
        if (rc["type"], rc["label"]) in made:
            continue                  # 같은 칸이 또 나와도 하나만 만들어요 (처음 것)
        made.add((rc["type"], rc["label"]))
        try:
            cond = make_condition(guide, {**rc, "quote": text})
        except Drop:
            continue                  # 칸의 값이 상한을 넘는 등 모양이 예상과 다르면 코드가 만들지 않아요
        cond["guide_quote"] = {"text": guide[qs:qe], "start": qs, "end": qe}
        cond["source"] = "rule"
        out.append((cond, block))
    return out


def _reviewplace(guide: str, lines: list) -> list:
    found = []        # (AI 응답과 같은 모양의 조건, 인용할 줄, 칸의 범위)
    for i, (start, end, text) in enumerate(lines):
        # 키워드 칸: 칸 이름, 쉼표로 나뉜 키워드 줄, "# 키워드 중 1개를 ..." 안내 줄이 차례로 있어요
        words = [w.strip() for w in lines[i + 1][2].split(",") if w.strip()] if i + 2 < len(lines) else []
        note = lines[i + 2] if i + 2 < len(lines) else None
        if text == "제목키워드" and words and (m := RP_TITLE.fullmatch(note[2])):
            block = (start, note[1])
            found.append(({"type": "title_keyword", "label": "제목에 키워드 1개 이상", "keywords": words, "pick": "any"}, note, block))
            if m["tag"]:
                found.append(({"type": "hashtag", "label": "#태그에 키워드 1개 이상", "tags": ["#" + w for w in words],
                               "pick": "any"}, note, block))
        elif text == "본문키워드" and words and (m := RP_BODY.fullmatch(note[2])):
            found.append(({"type": "keyword_count", "label": f"본문 키워드 1개를 {_number(m)}번 이상", "keywords": words,
                           "min": _number(m), "pick": "any", "scope": "body"}, note, (start, note[1])))
        elif text == "리뷰어 미션":
            for line in lines[i + 1:i + 1 + RP_MISSION_LINES]:
                if line[2] in REVIEWPLACE_HEADS or RP_PERIOD.fullmatch(line[2]):
                    break
                for pattern, make in RP_MISSIONS:
                    if m := pattern.fullmatch(line[2]):
                        found.append((make(m), line, line[:2]))
                        break
        elif RP_PERIOD.fullmatch(text):
            found.append(({"type": "outside_draft", "label": "리뷰 등록 기간", "what": "기간"}, lines[i], (start, end)))
        elif RP_DISCLOSURE.search(text):
            found.append(({"type": "disclosure", "label": "협찬 문구 (글 맨 위)" if RP_TOP.search(text) else "협찬 문구",
                           "position": "top" if RP_TOP.search(text) else ""}, lines[i], (start, end)))
    made, out = set(), []
    for item in found:                # 이 형식은 조건 종류마다 하나만 (처음 것). 많아야 9개예요
        if item[0]["type"] not in made:
            made.add(item[0]["type"])
            out.append(item)
    return out


# ── 미션 칩 형식·가이드라인 칸 형식 고정 틀 (10단계, 실제 가이드 17개에서 찾은 모양) ─────────
# 미션 칩 형식: 캠페인 미션 요약 칩(키워드/링크 삽입/1000자 이상/15장 이상/동영상 첨부), 제목 키워드, 본문 키워드, 링크 칸,
#       추가 안내사항(10개 모두 글자까지 같은 6줄 → 원고 밖 조건 하나로 접어요).
# 가이드라인 칸 형식: 키워드 줄(띄어쓰기로 나열) + "제목 1회, 본문 3회", 가이드라인 1~6, 리뷰 시 주의사항, NOTICE(→ 원고 밖 하나).
# 미션 본문 같은 자유 문장은 AI가 봐요.

REVU_TITLE_HEAD = re.compile(r"제목\s*키워드(\s*키워드\s*복사)?")
REVU_BODY_HEAD = re.compile(r"본문\s*키워드(\s*키워드\s*복사)?")
REVU_BODY_RULE = re.compile(r".*?(?<!\d)(\d++)\s*+개\s*+이상을?\s*+선택하여\s*+총\s*+(?P<n>\d++)\s*+회\s*+이상.*")
REVU_EXTRA_LINES = 6
REVU_CHIP_LINES = 8
EACH_UP_TO = 3                  # 가이드가 아무 말 없을 때 제목 키워드가 이 개수 이하면 모두 (2026-11-27 카티 결정)
# 제목 키워드 기준을 가이드 문장으로 정해요 (2026-11-27 카티 결정)
#   "선택", "택1", "~ 중", "1개 이상" 같은 말 → 하나 이상(any) / [필수] 표시 → 필수 키워드 전부(each)
#   아무 말 없이 3개 이하 → 전부(each) / 아무 말 없이 4개 이상 → 두 해석을 같이 보여 줘요(both, "가이드 기준 확인 필요")
CHOOSE = re.compile(r"선택|택\s*\d|골라|고를|고른|(?:^|(?<=[\s,)\]]))중(?=$|\s|\d|에서|하나|한\s*개)|가운데(?:서|에서)?\s*(?:하나|한\s*(?:개|가지)|\d)|(?:1|한)\s*개\s*(?:이상|만)|하나\s*(?:이상|만)")
REQUIRED = "[필수]"


def title_rule(text: str, keywords: list[str]) -> tuple[list[str], str]:
    """제목 키워드 칸(키워드 줄과 안내 줄) 글 → (판정할 키워드, pick). [필수]를 먼저 봐요 ("[필수] 가 [선택] 나")."""
    if REQUIRED in text:
        part = text.split(REQUIRED, 1)[1].split("[", 1)[0].split("\n", 1)[0]
        required = [k for k in keywords if k in part]
        if required:
            return required, "each"
    if CHOOSE.search(text):
        return keywords, "any"
    if len(keywords) <= EACH_UP_TO:
        return keywords, "each"
    return keywords, "both"


TITLE_LABELS = {"any": "제목에 키워드 1개 이상", "each": "제목에 키워드 모두", "both": "제목에 키워드"}


# 본문 키워드 기준 (2026-11-27, 일반 가이드): "합계·총 N회" → sum / "각각·모두·키워드마다" → each / 고르는 말 → any /
# 아무 말 없이 키워드가 둘 이상이면 두 해석(키워드마다, 하나만)을 같이 보여 주고 "가이드 기준 확인 필요"(both)
SUM_WORDS = re.compile(r"합계|합쳐|총\s*\d")
EACH_WORDS = re.compile(r"각각|각\s*키워드|키워드마다|모두|전부")


def body_rule(text: str, keywords: list[str]) -> str:
    if len(keywords) < 2:
        return "any"
    if SUM_WORDS.search(text):
        return "sum"
    if CHOOSE.search(text):          # "하나를 골라 세 번"은 고르는 말이 먼저예요 (2026-12-10)
        return "any"
    if EACH_WORDS.search(text):
        return "each"
    return "both"


def quote_text(guide: str, cond: dict) -> str:
    """조건의 인용 줄, 바로 위 줄, 바로 아래 안내 줄("-", "※", "*", "#"로 시작)의 글."""
    lines = _guide_lines(guide)
    spans = [cond["guide_quote"], *cond.get("extra_quotes", [])]
    picked = [i for i, (s, e, _) in enumerate(lines) if any(s < q["end"] and q["start"] < e for q in spans)]
    for i in list(picked):
        picked += [j for j in range(i + 1, min(i + 3, len(lines))) if lines[j][2][:1] in "-※*#"]
        picked += [i - 1] if i > 0 else []
    return "\n".join(lines[i][2] for i in sorted(set(picked)))


def apply_body_rule(guide: str, cond: dict) -> None:
    """AI가 뽑은 본문 키워드 조건(고정 칸 밖): 가이드 문장으로 기준을 정해요."""
    # 인용 줄의 말을 먼저 봐요. 거기에 기준이 없을 때만 위아래 줄을 봐요 (아래 태그 줄의 "전부"를 끌어오지 않게. 2026-12-10)
    keywords, spans = cond["params"]["keywords"], [cond["guide_quote"], *cond.get("extra_quotes", [])]
    own = "\n".join(text for s, e, text in _guide_lines(guide) if any(s < q["end"] and q["start"] < e for q in spans))
    pick = body_rule(own, keywords)
    if pick == "both":
        pick = body_rule(quote_text(guide, cond), keywords)
    cond["params"]["pick"] = pick


def apply_title_rule(guide: str, cond: dict) -> None:
    """AI가 뽑은 제목 키워드 조건: 인용 줄, 바로 위 줄, 바로 아래 안내 줄("-", "※", "*", "#"로 시작)을 보고 기준을 정해요."""
    lines = _guide_lines(guide)
    spans = [cond["guide_quote"], *cond.get("extra_quotes", [])]
    picked = [i for i, (s, e, _) in enumerate(lines) if any(s < q["end"] and q["start"] < e for q in spans)]
    for i in list(picked):
        picked += [j for j in range(i + 1, min(i + 3, len(lines))) if lines[j][2][:1] in "-※*#"]
        picked += [i - 1] if i > 0 else []          # "아래 키워드 중 1개를 제목에" 같은 말이 위에 오기도 해요
    text = "\n".join(lines[i][2] for i in sorted(set(picked)))
    keywords, pick = title_rule(text, cond["params"]["keywords"])
    if (keywords, pick) != (cond["params"]["keywords"], cond["params"].get("pick")):
        cond["params"].update({"keywords": keywords, "pick": pick if len(keywords) > 1 else "any"})
        cond["label"] = TITLE_LABELS[cond["params"]["pick"]] if len(keywords) > 1 else cond["label"]
GN_KEYWORD_RULE = re.compile(r"-?\s*+키워드는\s*+제목\s*+(?P<t>\d++)\s*+회\s*+(?:,\s*+)?본문\s*+(?P<n>\d++)\s*+회\s*+이상.*")
GN_LINES = (      # 가이드라인 줄 안에 이 모양이 있으면 읽어요 (앞쪽이 먼저)
    (re.compile(r"동영상을?\s*포함하여\s*사진은?\s*최소\s*(?P<n>\d+)\s*장"),
     lambda m: {"type": "photo_count", "label": f"사진 {_number(m)}장 이상 (동영상 포함)", "min": _number(m), "include_video": True}),
    (re.compile(r"(?<!\d)(?P<n>\d++)\s*+장\s*+이상"), lambda m: {"type": "photo_count", "label": f"사진 {_number(m)}장 이상", "min": _number(m)}),
    # 가이드라인 칸 형식은 지도 "하단" 위치가 달라도 검수를 통과한 글이 있어서 빠짐 대신 확인해 주세요로 (2026-11-28 카티 확정)
    (re.compile(r"하단에\s*지도"), lambda m: {"type": "map", "label": "지도 넣기 (글 맨 아래)", "position": "bottom", "strict": False}),
    (re.compile(r"(?<!\d)(?P<n>\d[\d,]*+)\s*+자\s*+이상"),
     lambda m: {"type": "length", "label": f"{_number(m):,}자 이상", "min": _number(m), "count_spaces": "unspecified"}),
)


# 가이드 형식 알아보기 (2026-11-27): 플랫폼마다 가이드에 늘 들어가는 칸 이름과 플랫폼 이름으로 점수를 매겨요.
# 실제 가이드 문장은 넣지 않고 칸 이름만 써요. 가장 높은 점수가 2 이상이고 하나뿐이면 그 형식, 아니면 일반 가이드(None)예요.
FORM_MARKS = {
    "reviewplace": ("제목키워드", "본문키워드", "캠페인 안내", "리뷰어 미션", "리뷰플레이스"),
    "revu": ("캠페인 미션", "추가 안내사항", "키워드 복사", "레뷰"),
    "gangnam": ("가이드라인", "리뷰 시 주의사항", "NOTICE", "강남맛집"),
    # 강조사항 칸 형식 (2026-11-27 처음 봄): 이름, 공정위 배너 주소, "강조사항" 칸. 2026-12-10: "키워드 정보"·"체험단 미션" 칸으로도 알아봐요
    "reviewnote": ("리뷰노트", "reviewnote.cloud", "강조사항", "키워드 정보", "체험단 미션"),
}
GENERAL = "general"                # 화면의 "바꾸기"에서 "일반 가이드"를 고르면 고정 칸을 읽지 않아요


def form_scores(guide: str) -> dict[str, int]:
    flat = " ".join(guide.split())
    return {form: sum(mark in flat for mark in marks) for form, marks in FORM_MARKS.items()}


def detect_form(guide: str) -> str | None:
    """고정 틀 종류: FORM_MARKS의 키 하나, 모르면 None(일반 가이드). (조건 목록의 platform 값은 리뷰어 미션 칸 형식만 써요)"""
    scores = form_scores(guide)
    best = max(scores.values())
    top = [form for form, n in scores.items() if n == best]
    return top[0] if best >= 2 and len(top) == 1 else None


def _words(line: str, sep: str) -> list[str]:
    return list(dict.fromkeys(w.strip() for w in line.split(sep) if w.strip()))      # 목록 안 중복은 하나로


def _revu(guide: str, lines: list) -> list:
    found = []
    keys = [" ".join(text.split()) for _, _, text in lines]
    for i, (start, end, text) in enumerate(lines):
        key = keys[i]
        nxt = lines[i + 1] if i + 1 < len(lines) else None
        if key == "캠페인 미션":
            for line in lines[i + 1:i + 1 + REVU_CHIP_LINES]:
                hit = next(((make, m) for pattern, make in RP_MISSIONS if (m := pattern.fullmatch(line[2]))), None)
                if hit:
                    found.append((hit[0](hit[1]), line, line[:2]))
                elif line[2] != "키워드":
                    break                                  # 칩이 끝나고 미션 본문이 시작돼요
        elif REVU_TITLE_HEAD.fullmatch(key) and nxt and ("[" not in nxt[2] or nxt[2].startswith(REQUIRED)):
            # "[필수] 가, 나" 줄 다음에 "[추가] …" 줄이 오기도 해요. [필수] 줄의 키워드만 모두 넣어야 해요
            words = _words(nxt[2].removeprefix(REQUIRED), ",")
            if any("키워드" in part for w in words for part in w.split("+")[1:]):      # "솔바람 찻집 + 개별 키워드": 뒤쪽은 따로 받는 키워드의 자리예요
                words = [part.strip() for w in words for part in w.split("+") if part.strip() and "키워드" not in part]
            end_line = nxt                                 # 칸 범위는 아래 "[추가]"·"- 안내" 줄까지 (AI가 안내 줄을 인용해도 같은 칸으로 봐요)
            for line in lines[i + 2:i + 6]:
                if not line[2].startswith(("-", "[")):
                    break
                end_line = line
            block_text = "\n".join(t for s, _, t in lines[i + 1:] if s <= end_line[0])
            words, pick = title_rule(block_text, words) if not nxt[2].startswith(REQUIRED) else (words, "each")
            if len(words) == 1:
                pick = "any"
            found.append(({"type": "title_keyword", "label": TITLE_LABELS[pick].replace("키워드", "필수 키워드", 1)
                           if nxt[2].startswith(REQUIRED) else TITLE_LABELS[pick],
                           "keywords": words, "pick": pick}, nxt, (start, end_line[1])))
        elif REVU_BODY_HEAD.fullmatch(key) and nxt and i + 2 < len(lines) and (m := REVU_BODY_RULE.fullmatch(lines[i + 2][2])):
            words = _words(nxt[2], ",")
            found.append(({"type": "keyword_count", "label": f"본문 키워드를 골라 합계 {_number(m)}번 이상", "keywords": words,
                           "min": _number(m), "pick": "sum", "scope": "body"}, lines[i + 2], (start, lines[i + 2][1])))
        elif key == "링크" and nxt and URL_LINE.fullmatch(nxt[2]):
            found.append(({"type": "link", "label": "정해진 링크 넣기", "min": 1, "url": nxt[2]}, nxt, (start, nxt[1])))
        elif key.startswith("추가 안내사항"):
            # 첫 안내가 칸 이름과 같은 줄에 붙어 오기도 해요 ("추가 안내사항<탭>- …")
            same_line = key != "추가 안내사항"
            last = lines[min(i + REVU_EXTRA_LINES - (1 if same_line else 0), len(lines) - 1)]
            found.append(({"type": "outside_draft", "label": "추가 안내 사항",      # 생성형 AI 금지는 이름에 넣지 않아요: 칸에 그 문장이 없는 가이드도 있어요 (ai_ban이 문장으로 판단)
                           "what": "추가 안내사항"}, lines[i], (start, last[1])))
            # 접은 칸은 AI에 가려서 보내요. 그 안의 "…단독 촬영 필수" 줄은 사진 조건이라 코드가 읽어요 (2026-12-17)
            found += [(shot_item(ln[2]), ln, ln[:2]) for ln in lines[i + 1:] if ln[0] <= last[0] and photo_ask(ln[2])]
    return found


URL_LINE = re.compile(r"https?://\S+")
FORM_READERS: dict = {}            # 형식 → 읽는 함수 (아래 함수들을 정의한 뒤 채워요)


def _gangnam(guide: str, lines: list) -> list:
    found = []
    keys = [" ".join(text.split()) for _, _, text in lines]
    for i, (start, end, text) in enumerate(lines):
        key = keys[i]
        if key == "키워드" and i + 2 < len(lines) and (m := GN_KEYWORD_RULE.fullmatch(lines[i + 2][2])):
            words = lines[i + 1][2].split()
            if "," in lines[i + 1][2]:
                words = _words(lines[i + 1][2], ",")      # 쉼표가 있으면 쉼표에서만 끊어요. 키워드 안 띄어쓰기는 그대로예요 (#84)
            # ponytail: 쉼표 없이 키워드 안에도 띄어쓰기가 있으면("○○ 근처 맛집") 어디서 끊는지 알 수 없어요. 낱말이 겹치거나 한 글자면 AI에 맡겨요.
            # 겹치지 않으면 낱말 하나짜리 키워드를 띄어 나열한 지금 형식과 가를 수 없어서 낱말로 읽어요
            elif len(set(words)) < len(words) or any(len(w) < 2 for w in words):
                continue
            words = list(dict.fromkeys(words))
            if not words:
                continue
            rule_line, block = lines[i + 2], (start, lines[i + 2][1])
            # 가이드라인 칸 형식의 키워드 규칙 (2026-11-27 블로거 확인): 지정 키워드 중 1~2개 + 자율 키워드 1개를 골라, 고른 키워드마다 3회 이상.
            # 제목은 지정 키워드 1개 이상, 횟수는 지정 키워드 중 3회 이상인 것이 1개 이상이면 지킴. 자율 키워드는 블로거가 적어요.
            # 세는 범위 (2026-11-28 카티 확정, 실제 글 검수 통과): 제목 + 본문(해시태그 포함) + 아래 태그 칸, 정확히 같은 낱말만
            found.append(({"type": "title_keyword", "label": "제목에 지정 키워드 1개 이상", "keywords": words, "pick": "any"},
                          lines[i + 1], block))
            found.append(({"type": "keyword_count", "label": f"제목·본문·태그 칸에 지정 키워드 1개 이상을 {m['n']}번 이상",
                           "keywords": words, "min": int(m["n"]), "pick": "any", "scope": "title_body_tags"}, rule_line, block))
            found.append(({"type": "keyword_count", "label": f"제목·본문·태그 칸에 직접 고른 키워드 {m['n']}번 이상",
                           "keywords": [], "min": int(m["n"]), "pick": "each", "scope": "title_body_tags", "free": True},
                          rule_line, block))
        elif key == "가이드라인":
            started = False
            for line in lines[i + 1:i + 10]:
                if not re.match(r"\d+\.", line[2]):
                    if started:
                        break
                    continue                               # 번호 줄 앞의 안내("★…")는 건너뛰어요
                started = True
                for pattern, make in GN_LINES:
                    if (m := pattern.search(line[2])):
                        found.append((make(m), line, line[:2]))
                        break
        elif key == "리뷰 시 주의사항":
            notice = next((ln for ln in lines[i:] if ln[2] == "NOTICE"), None)
            last = lines[-1] if notice else lines[min(i + 8, len(lines) - 1)]
            found.append(({"type": "outside_draft", "label": "리뷰 시 주의 사항",
                           "what": "리뷰 시 주의사항"}, lines[i], (start, last[1])))
    return found


# ── 강조사항 칸 형식 고정 틀 (2026-12-10 품질 점검 #9·#10. 칸 모양은 코디네이터가 가려서 알려 준 것) ──
# 칸 이름이 한 줄에 혼자 오고 아래에 값이 와요. "키워드 정보"는 한 줄에 키워드 하나(띄어쓰기 없음, 횟수 말은 없음),
# "체험단 미션 (블로그)"는 "- 15장 이상", "- 1,000자", "- 지도 첨부", "- 동영상 or GIF", "- 공정위 표기" 같은 짧은 줄이에요.
# 그 밖의 자유 글(★…★ 줄, 번호 소제목)은 AI가 봐요
RN_HEADS = ("체험단 일정", "제공서비스/물품", "방문 주소", "방문 및 예약 안내", "기자단 안내", "키워드 정보", "체험단 미션 (블로그)", "체험단 미션",
            "공정위 문구(배너)", "플레이스 URL", "복사")        # "복사"는 키워드 목록 끝의 단추 글자예요 (2026-12-17)
# 키워드 한 줄: 쉼표로 나눈 낱말들. 키워드 안 띄어쓰기는 그대로예요 (2026-12-11 품질 7회차: 띄어 쓴 키워드에서 멈춰서 AI만 믿었어요)
RN_KEYWORD = re.compile(r"[^\s,:][^,:]{0,28}[^\s,:.]")
RN_SENTENCE = re.compile(r"(?:요|다|니다)\s*[.!]?$|https?://")
RN_KEYWORD_LINES = 10
RN_OTHER_LINES = 5
RN_MISSIONS = (      # 미션 줄 하나 전체가 이 모양일 때만 읽어요 ("- 키워드"는 위 키워드 칸을 쓰라는 말이라 따로 만들지 않아요)
    (re.compile(r"(?<!\d)(?P<n>\d[\d,]*+)\s*+자(?:\s*+이상)?"),
     lambda m: {"type": "length", "label": f"{_number(m):,}자 이상", "min": _number(m), "count_spaces": "unspecified"}),
    (re.compile(r"(?:사진\s*+)?(?<!\d)(?P<n>\d++)\s*+장\s*+이상"), lambda m: {"type": "photo_count", "label": f"사진 {_number(m)}장 이상", "min": _number(m)}),
    (re.compile(r"지도\s*(?:첨부|삽입)?"), lambda m: {"type": "map", "label": "지도 넣기"}),
    (re.compile(r"동영상\s*(?:or|또는|/)\s*gif", re.I), lambda m: {"type": "video_count", "label": "동영상이나 움짤 1개 이상", "min": 1}),
    (re.compile(r"동영상\s*(?:첨부)?"), lambda m: {"type": "video_count", "label": "동영상 첨부", "min": 1}),
    (re.compile(r"공정위\s*(?:문구\s*)?(?:표기|문구)"), lambda m: {"type": "disclosure", "label": "협찬 문구", "position": ""}),
    (re.compile(r"링크\s*(?:첨부|삽입)?"), lambda m: {"type": "link", "label": "링크 넣기", "min": 1}),
)


def _key(text: str) -> str:
    return " ".join(text.split())


def _reviewnote(guide: str, lines: list) -> list:
    found = []
    for i, (start, end, text) in enumerate(lines):
        key = _key(text)
        if key == "키워드 정보":
            rows = []
            for line in lines[i + 1:i + 1 + RN_KEYWORD_LINES]:
                items = [w.strip() for w in line[2].split(",")]
                if _key(line[2]) in RN_HEADS or mission_name(line[2]) or not all(RN_KEYWORD.fullmatch(w) and not RN_SENTENCE.search(w) and w.count(" ") <= 3 for w in items):
                    break
                rows.append(line)
            if rows:
                words = list(dict.fromkeys(" ".join(w.split()) for r in rows for w in r[2].split(",")))
                found.append(({"type": "keyword_count", "label": "본문에 키워드 1개 이상", "keywords": words,
                               "min": 1, "pick": "any", "scope": "body"}, rows[0], (start, rows[-1][1])))
        elif key.replace(" ", "") in ("체험단미션(블로그)", "체험단미션"):
            # 미션 줄은 "- 15장 이상"이거나 글머리 없이 "15장 이상"만 와요. 글머리 없는 꼴은 미션 이름이 아닌 줄에서 끝나요 (방문 리뷰의 "1장 이상"은 블로그 조건이 아니에요)
            for line in lines[i + 1:i + 1 + RP_MISSION_LINES]:
                item = line[2].lstrip("-").strip()
                if line[2] == item and OTHER_REVIEW.fullmatch(item):
                    # 같은 칸에 이어지는 다른 리뷰의 미션("방문 리뷰" 아래의 장수·글자 수)은 블로그 글 밖이에요
                    last = line
                    for nxt in lines[lines.index(line) + 1:][:RN_OTHER_LINES]:
                        if len(nxt[2]) > 10 or nxt[2].startswith("-"):
                            break
                        last = nxt
                    found.append(({"type": "outside_draft", "label": item, "what": item}, line, (line[0], last[1])))
                    break
                if line[2] == item and item != "블로그" and not mission_name(item):
                    break
                hit = next(((make, m) for pattern, make in RN_MISSIONS if (m := pattern.fullmatch(item))), None)
                if hit:
                    found.append((hit[0](hit[1]), line, line[:2]))
    return found


FORM_READERS.update({"reviewplace": _reviewplace, "revu": _revu, "gangnam": _gangnam, "reviewnote": _reviewnote})

# ── 업체 양식에 늘 들어가는 고정 문장 (2026-11-27): 코드가 읽어 조건으로 만들고, AI에는 가려서 보내요 ──
# 가이드라인 칸 형식 NOTICE의 "스폰서 배너를 본문 최상단에" 문장. 배너는 이미지라 글자로 셀 수 없어서 판단 보류(직접 확인) 조건이에요.
# 바로 아래의 괄호 줄(블로그 밖 SNS에 쓸 때의 안내)과 "ex." 예시 줄도 같은 칸으로 가려요 (블로그 원고 조건이 아니에요).
# 리뷰어 미션 칸 형식의 "공정위 대가성 문구 … 상단" 줄은 이미 _reviewplace가 읽어요. 실제 가이드 문장은 넣지 않고 낱말로만 찾아요.
BANNER_TOP = re.compile(r"스폰서\s*배너.{0,30}(최상단|맨\s*위|상단)")
BANNER_LABEL = "체험단 배너 넣기"


def fixed_sentences(lines: list) -> list:
    for i, (start, end, text) in enumerate(lines):
        if not BANNER_TOP.search(text):
            continue
        last = lines[i]
        for nxt in lines[i + 1:i + 3]:
            if not nxt[2].startswith(("(", "（", "ex.", "예)", "예시")):
                break
            last = nxt
        # banner: "top" = 엔진이 원칙 점검과 같은 배너 판정으로 보는 항목이에요 (2026-12-01. AI에는 묻지 않아요)
        return [({"type": "judgment", "label": BANNER_LABEL, "question": "본문 맨 위에 체험단 배너를 넣었는가", "banner": "top"},
                 lines[i], (start, last[1]))]
    return []


# ── 사고 나서 돌려받는 캠페인 (2026-12-03 카티 결정 22) ──────────────────────────
# 코드가 가이드 원문의 줄에서 낱말로 찾아요 (packages/checker/phrases.py의 payback. AI에 묻지 않아요).
# 연결 형식에 칸을 더하지 않아요: 그 줄을 인용한 "원고 밖" 항목 하나를 내고, 점검(packages/checker/engine.py의 payback_quotes)이 항목의 인용에서
# 같은 낱말로 알아봐요. AI가 낸 항목이 이미 그 줄을 인용하고 있으면 더 만들지 않아요.
PAYBACK_LABEL = "구매 후 환급 조건"


def add_payback(guide: str, kept: list[dict]) -> None:
    if any(phrases.payback(q["text"]) for c in kept for q in (c["guide_quote"], *c.get("extra_quotes", []))):
        return
    lines = [ln for ln in _guide_lines(guide) if phrases.payback(ln[2]) and len(ln[2]) <= MAX_QUOTE]
    if not lines:
        return
    start, end, text = max(lines, key=lambda ln: len(ln[2]))      # 까닭으로 보여 줄 줄: 칸 이름보다 풀어 쓴 문장
    kept.append({"id": "", "type": "outside_draft", "label": PAYBACK_LABEL, "countable": False, "params": {"what": PAYBACK_LABEL},
                 "guide_quote": {"text": guide[start:end], "start": start, "end": end}, "source": "rule"})


# ── 부정적인 내용을 쓰지 말라는 줄 (2026-12-10 품질 점검 #7) ──
# AI가 이 줄을 조건으로 내지 않으면 초안이 아쉬운 점을 그대로 넣고(bans_cons가 꺼져요) 점검도 말이 없어요.
# 그래서 코드가 그 줄을 셀 수 없는 항목 하나로 남겨요. 이미 그 말을 인용한 항목이 있으면 더하지 않아요
NO_CONS_LABEL = "부정적인 내용 쓰지 않기"


# 지도 (2026-12-11 품질 7회차): 같은 가이드도 AI가 읽을 때마다 달랐어요. 가이드에 없는 "하단"을 붙이거나, 지도를 주소 없는 링크로 읽거나,
# 지도 항목을 두 개 냈어요. 코드가 하나로 맞춰요: 주소 없는 링크가 "지도"만 말하면 지도, 지도는 하나(다른 줄은 extra_quotes),
# 자리는 인용한 가이드 줄에 아래 말이 있을 때만 "bottom". ponytail: 인용 줄 밖에서 자리를 말한 가이드는 못 봐요
MAP_BOTTOM = re.compile(r"하단|맨\s*아래|맨\s*끝|글\s*끝|아래쪽|마지막")


MAP_WORD = re.compile(r"지도|플레이스|장소\s*(?:첨부|삽입|태그)|위치\s*(?:첨부|삽입|태그|표시)|map", re.I)
MAP_ONLY_NOT = re.compile(r"연락처|전화|찾아오|가는\s*길|영업|주차|리뷰에|제목")


def tidy_maps(kept: list[dict]) -> None:
    for c in kept:
        q = c["guide_quote"]["text"]
        if c["type"] == "map" and c.get("source") != "rule" and not MAP_WORD.search(q) and re.search(r"소개|설명|안내|적어|언급", q):
            # "공방 위치랑 전화번호 알려 주기"는 지도를 붙이라는 말이 아니라 글로 적으라는 말이에요
            c.update(type="judgment", countable=False, params={"question": f"글에 이 내용을 적었는가: {_bare(q)}"[:MAX_NOTE]})
        elif (c["type"] in ("required_phrase", "judgment") and c.get("source") != "rule" and "지도" in q and re.search(r"기재|첨부|삽입|넣어|필수", q)
              and not MAP_ONLY_NOT.search(q) and "지도" in c["label"] and not CONTACT_NOT.search(q)):
            c.update(type="map", countable=True, params={"position": None})
    for c in kept:
        if c["type"] == "link" and not c["params"].get("url") and "지도" in c["guide_quote"]["text"] and "링크" not in c["guide_quote"]["text"]:
            c["type"], c["params"] = "map", {"position": None}
    maps = sorted((c for c in kept if c["type"] == "map"), key=lambda c: c["guide_quote"]["start"])
    if not maps:
        return
    keep = maps[0]
    for c in maps[1:]:
        if c["params"].get("strict") is False:
            keep["params"]["strict"] = False
        kept.remove(c)
        for q in [c["guide_quote"], *c.get("extra_quotes", [])]:
            if not any(q["start"] < o["end"] and o["start"] < q["end"] for o in [keep["guide_quote"], *keep.get("extra_quotes", [])]):
                keep.setdefault("extra_quotes", []).append(q)
    said = " ".join(q["text"] for q in [keep["guide_quote"], *keep.get("extra_quotes", [])])
    keep["params"]["position"] = "bottom" if MAP_BOTTOM.search(said) else None


# 배너는 하나 (2026-12-22): AI가 배너 줄을 배너 항목이 아닌 조건으로 내면, 코드가 만든 배너 항목과 겹쳐 조건 목록에 두 번 나왔어요.
# 배너를 넣으라는 말만 한 조건만 합쳐요. 크기·수정·막는 말처럼 다른 것도 시킨 줄은 따로 둬요
BANNER_PUT = re.compile(r"배너[^\n]{0,12}(?:첨부|삽입|넣|등록|필수|붙여|맨\s*위|상단|부착|추가)")
BANNER_ELSE = re.compile(r"크기|사이즈|수정|변경|자르|잘리|편집|않|마세요|말아|금지|불가|문구|멘트|링크|클릭|색")


def tidy_banners(kept: list[dict]) -> None:
    keep = next((c for c in kept if c["params"].get("banner")), None)
    for c in [c for c in kept if keep and c["type"] in ("judgment", "outside_draft") and c.get("source") != "rule" and not c["params"].get("banner")]:
        q = c["guide_quote"]
        if BANNER_PUT.search(c["label"]) and "배너" in q["text"] and not BANNER_ELSE.search(c["label"] + q["text"]) and "extra_quotes" not in c:
            kept.remove(c)
            if not (q["start"] < keep["guide_quote"]["end"] and keep["guide_quote"]["start"] < q["end"]):
                keep.setdefault("extra_quotes", []).append(q)


def content_ban(guide: str, start: int, end: int) -> dict:
    """막은 낱말 없이 내용을 막은 가이드 줄: 글 내용 항목이에요 (판단 보류. 2026-12-11).
    이름은 점검(packages/checker/engine.py의 rule_hold)이 설명을 고를 때 봐요."""
    no_cons = phrases.NO_CONS.search(guide[start:end])
    said = " ".join(guide[start:end].split()).lstrip("-•·* ")       # 글 AI는 이름과 물음만 받아요. 무엇을 막았는지 물음에 실어요
    said = said if len(said) <= BAN_QUOTE_MAX else said[:BAN_QUOTE_MAX] + "…"
    return {"id": "", "type": "judgment", "label": NO_CONS_LABEL if no_cons else BAN_CONTENT_LABEL, "countable": False,
            "params": {"question": "단점이나 아쉬운 점을 쓰지 않았는가" if no_cons else f'가이드의 "{said}" 줄에서 막은 내용을 쓰지 않았는가'},
            "guide_quote": {"text": guide[start:end], "start": start, "end": end}, "source": "rule"}


# 연락처를 소개해 달라는 가이드 줄 (2026-12-11 카티 결정: 같은 줄의 지도 항목 때문에 AI가 낸 연락처 항목이 버려지거나, AI가 아예 놓쳤어요).
# 셀 수 없는 글 내용 항목(판단 보류)으로 코드가 만들어요. 초안은 가이드에 번호가 없으면 빈칸으로 남겨요
# ponytail: "연락처" 낱말과 소개하라는 말로만 봐요. "전화번호를 적어 주세요"처럼 다른 낱말이면 못 봐요
CONTACT_LABEL = "연락처 소개"
CONTACT_ASK = re.compile(r"연락처[^\n]{0,20}?(?:소개|기재|적어|넣어|남겨|표기|포함|첨부|언급|안내해)")
CONTACT_NOT = re.compile(r"넣지|쓰지|적지|말아|마세요|금지|빼\s*주|제외|않")


VIDEO_TOO = re.compile(r"동영상[을를]?\s*포함(?:하여|해서|해\s|하고)")      # "(동영상 포함)"은 장수에 같이 센다는 말이라 여기 들지 않아요


def add_video(guide: str, kept: list[dict]) -> None:
    shot = next((c for c in kept if c["type"] == "photo_count" and VIDEO_TOO.search(c["guide_quote"]["text"])), None)
    if shot and not any(c["type"] == "video_count" for c in kept):
        q = shot["guide_quote"]
        kept.append(_rule(guide, (q["start"], q["end"], q["text"]), {"type": "video_count", "label": "동영상 1개 이상", "min": 1}))


def add_contact(guide: str, kept: list[dict]) -> None:
    if any("연락처" in s for c in kept for s in (c["label"], (c.get("params") or {}).get("question")) if isinstance(s, str)):
        return
    lines = _guide_lines(guide)
    spans = other_review_spans(lines)
    line = next((ln for ln in lines if (m := CONTACT_ASK.search(ln[2])) and not CONTACT_NOT.search(ln[2][m.start():])
                 and len(ln[2]) <= MAX_QUOTE and not _not_blog(lines, spans, ln[0])), None)
    if line:
        kept.append({"id": "", "type": "judgment", "label": CONTACT_LABEL, "countable": False, "params": {"question": "본문에 가게 연락처를 소개했는가"},
                     "guide_quote": {"text": guide[line[0]:line[1]], "start": line[0], "end": line[1]}, "source": "rule"})


def add_no_cons(guide: str, kept: list[dict]) -> None:
    line = next((ln for ln in _guide_lines(guide) if phrases.NO_CONS.search(ln[2]) and len(ln[2]) <= MAX_QUOTE), None)
    if any(phrases.NO_CONS.search(c["guide_quote"]["text"]) for c in kept):
        return
    named = next((c for c in kept if phrases.NO_CONS.search(c["label"])), None)
    if named and line and named.get("source") != "rule":
        named["guide_quote"] = {"text": guide[line[0]:line[1]], "start": line[0], "end": line[1]}      # AI가 옆줄을 인용한 것 (2026-12-17)
    elif line and not named:
        kept.append(content_ban(guide, line[0], line[1]))


# ── 지시 줄·협찬 설명·제목의 이름 (2026-12-10 품질 점검 #11·#13·#22) ──
# ponytail: 낱말 목록으로만 봐요 (우리 기준). 목록 밖 꼴은 전처럼 AI 답 그대로예요
VISIT_DO = re.compile(r"주문|시켜|예약|체크\s*인|체크\s*아웃|입실|퇴실|방문\s*(?:전|시|때)|전화")
POST_ASK = re.compile(r"본문|글에|글\s*안|포스팅|리뷰에|후기에|원고|작성|적어|써\s*주|언급|넣어|담아|소개|문구")
VISIT_LABEL = "방문 때 할 일"
# 문구가 서술어 없이 끝나고 바로 뒤에 "임을", "이라는"이 오면 가이드가 내용을 설명한 말이에요 ("…받은 상품임을 알려 주세요")
DESCRIBED = re.compile(r"\s*+(?:['\"‘’“”」』]\s*+)?(?:임을|이라는|라는|이란|이라고|라고|인\s*것을)")
PREDICATE_END = re.compile(r"(?:다|요|죠|음|함|니다)[.!~]?\s*$")
TITLE_NAME_WORDS = r"상품명|제품명|매장명|업체명|가게명|브랜드명|상호명?|업장명|가게\s*이름|매장\s*이름|상품\s*이름|제품\s*이름|[가-힣]{2,4}\s+이름"
TITLE_NAME = re.compile(rf"제목[^\n]{{0,15}}?(?P<a>{TITLE_NAME_WORDS})|(?P<b>{TITLE_NAME_WORDS})[^\n]{{0,15}}?제목")
TITLE_NAME_ASK = re.compile(r"필수|꼭|반드시|넣|포함|기재|적어|들어가|빠지지")
TITLE_NAME_NOT = re.compile(r"넣지|쓰지|적지|말아|마세요|금지|빼\s*주|제외|경우|다면|시에는")      # "언급할 경우"는 넣으라는 말이 아니에요


def mission_name(phrase: str) -> bool:
    """미션 칸의 짧은 줄 이름("지도 첨부", "공정위 표기", "15장 이상")인지."""
    item = phrase.strip().lstrip("-•·*").strip()
    return item == "키워드" or any(p.fullmatch(item) for p, _ in RN_MISSIONS + RP_MISSIONS)


def visit_lines_outside(guide: str, kept: list[dict]) -> None:
    """방문 때 할 일·예약 때 할 말·체크인 시간 줄에서 AI가 낸 꼭 넣을 문구는 글 밖 조건이에요 (#11). 글에 넣으라는 말이 있으면 그대로예요."""
    lines = _guide_lines(guide)
    for c in kept:
        if c["type"] != "required_phrase" or c["params"].get("scope") == "title" or c.get("source") == "rule":
            continue
        line = _line_of(lines, c["guide_quote"]["start"]) or c["guide_quote"]["text"]
        if VISIT_DO.search(line) and not POST_ASK.search(line):
            c.update(type="outside_draft", countable=False, params={"what": VISIT_LABEL})


def described_disclosure(guide: str, kept: list[dict]) -> None:
    """협찬 문구가 서술어 없는 조각이고 가이드가 "…임을 알려 주세요"로 설명한 말이면 글자 그대로 찾지 않아요 (#13)."""
    lines = _guide_lines(guide)
    for c in kept:
        phrase = c["params"].get("phrase") if c["type"] == "disclosure" else None
        if not phrase or PREDICATE_END.search(phrase):
            continue
        line = _line_of(lines, c["guide_quote"]["start"]) or c["guide_quote"]["text"]
        at = line.find(phrase)
        if at >= 0 and DESCRIBED.match(line[at + len(phrase):]):
            c["params"]["phrase"] = None


SLOT_WORD = re.compile(rf"[\[(【<]?(?:{TITLE_NAME_WORDS})[\])】>]?(?:\((?:{TITLE_NAME_WORDS})\))?")


NAME_TOKENS = 3                  # "매장명(…)"의 괄호 안이 이보다 많은 낱말이면 이름이 아니라 업종·동네를 늘어놓은 것일 수 있어요 (우리 기준)


def add_title_name(guide: str, kept: list[dict], dropped: list[dict], name: str | None = None) -> list[tuple[int, int]]:
    """제목에 상품명·가게 이름을 꼭 넣으라는 줄을 제목 항목 하나로 (#22). 이름 자리라서 점검은 블로거가 확인한 이름이 제목에 있는지 보고
    (초안 점검: packages/draft/draft.py의 named), 이름을 모르면 직접 확인이에요 (engine의 SLOT_NOTE).
    2026-12-11 카티 결정: 같은 줄을 AI가 판단·이름 자리 문구·"매장명"과 "제품명"을 따로 넣는 키워드로 읽을 때마다 달라서, 그 줄에서 AI가 낸
    이름 자리 항목은 버리고 코드가 읽은 항목 하나만 둬요. 코드가 맡은 줄의 범위를 돌려줘요 (그 줄의 "직접 봐 주세요" 안내를 만들지 않게)."""
    found = []
    for start, end, text in _guide_lines(guide):
        m = TITLE_NAME.search(text)
        if m and TITLE_NAME_ASK.search(text) and not TITLE_NAME_NOT.search(text) and len(text) <= MAX_QUOTE:
            word = re.sub(r"(?<!\s)\s*+이름$", "명", m["a"] or m["b"]).replace(" ", "")
            found.append((start, end, word + "명" if word == "상호" else word))
    slots = lambda ws: bool(ws) and all(isinstance(w, str) and SLOT_WORD.fullmatch(w.strip()) for w in ws)
    named_slot = lambda c: (c["type"] == "title_keyword" and slots(c["params"].get("keywords"))
                            or c["type"] in ("required_phrase", "exact_phrase") and slots([c["params"].get("phrase") or c["params"].get("allowed")]))
    covered = []
    for start, end, word in found:
        on = lambda c: any(q["start"] < end and start < q["end"] for q in (c["guide_quote"], *c.get("extra_quotes", [])))
        for c in [c for c in kept if c.get("source") != "rule" and on(c) and (named_slot(c) or c["type"] == "judgment"
                  and "제목" in f'{c["label"]} {c["params"].get("question") or ""}')]:
            _drop(kept, dropped, c, DUPLICATE, "제목의 이름 자리 줄은 코드가 읽어요")
        # 이름을 글자로 옮긴 것은 그 이름으로 봐요. 괄호 안에 여러 낱말을 늘어놓은 것은 그 글자를 다 넣으라는 말인지 알 수 없어서 이름 자리만 둬요 (2026-12-22)
        line = next(t for s, _, t in _guide_lines(guide) if s == start)
        inner = re.search(rf"(?:{TITLE_NAME_WORDS})\s*\(([^()\n]+)\)", line)
        given = " ".join(inner[1].split()) if inner else ""
        real = None
        for c in [c for c in kept if c.get("source") != "rule" and on(c) and (c["type"] == "title_keyword" or c["type"] == "required_phrase" and c["params"].get("scope") == "title")]:
            own = c["params"].get("keywords") or [c["params"].get("phrase") or ""]
            if given and len(given.split()) > NAME_TOKENS and all(w in given for w in own):
                _drop(kept, dropped, c, DUPLICATE, "제목의 이름 자리 줄은 코드가 읽어요")
            elif len(own) == 1 and own[0] in (name, given) and c["type"] == "title_keyword":
                real = c
        counted = [c for c in kept if name and c["type"] == "keyword_count" and on(c) and c["params"].get("keywords") == [name]]
        for c in counted:
            c["label"] = f"본문에 {word} {c['params']['min']}번 이상"
        if counted and not real:                      # AI가 같은 줄의 본문 쪽에서만 이름을 옮겼어요
            real = _rule(guide, (start, end, line), {"type": "title_keyword", "label": f"제목에 {word}", "keywords": [name], "pick": "any"})
            kept.append(real)
        if real:
            real["label"] = f"제목에 {word}"
            covered.append((start, end))
            continue
        if any(word in " ".join(c["params"].get("keywords") or [c["params"].get("phrase") or ""]) for c in kept
               if c["type"] in ("title_keyword", "required_phrase", "exact_phrase") and not named_slot(c)):
            continue                                  # 이름 자리와 키워드를 한 항목에 같이 넣은 것은 그대로 둬요
        quote = {"text": guide[start:end], "start": start, "end": end}
        same = next((c for c in kept if c["type"] == "title_keyword" and named_slot(c)), None)
        if same:
            if not on(same):
                same.setdefault("extra_quotes", []).append(quote)
        else:
            kept.append({"id": "", "type": "title_keyword", "label": f"제목에 {word}", "countable": True,
                         "params": {"keywords": [word], "pick": "any"}, "guide_quote": quote, "source": "rule"})
        covered.append((start, end))
    return covered


# 2026-12-11 카티 결정: "…혜택 강조", "…임을 어필", "…를 소개"는 그 글자를 넣으라는 말이 아니라 그 내용을 드러내라는 말이에요.
# AI가 이런 줄에서 꼭 넣을 문구를 내면 판단 항목으로 바꿔요. 문구를 그대로 넣으라는 말이 있는 줄은 그대로예요
CONVEY = re.compile(r"^\s*+(?:['\"‘’“”]\s*+)?(?:(?:이?라는|다는|는|인|한)\s*+)?(?:(?:점|것|부분|내용)\s*+)?(?:(?:을|를|이|가|은|는|도|임을|함을)\s*+)?"
                    r"(?:(?:꼭|잘|많이|적극)\s*+)?(?:강조|어필|소개|부각)")
CONVEY_END = re.compile(r"(?:강조|어필|소개|부각|(?:점|것|내용)(?:을|를)?\s*+(?:(?:꼭|필수|필수로|자연스럽게)\s*+)?(?:추가|언급))\s*+(?:(?:해\s*+주세요|해\s*+주시면[^\n]*+|부탁\s*+드[^\n]*+|해\s*+주시길[^\n]*+|하기|해요|합니다)\s*+)?[.!~]*+\s*+$")
CONVEY_WORDS = re.compile(r"문구|그대로|넣어|기재|포함|적어|표기|써\s*주")


# 2026-12-11 카티 결정: "영업시간과 주차 안내를 본문에 적어 주세요"처럼 적을 내용을 말하는 줄은 그 글자를 넣으라는 말이 아니에요.
# 따옴표로 묶지 않은 말 뒤에 조사가 오고 "본문·글에 적어/기재/작성/써/넣어/언급/안내"로 끝나는 줄의 꼭 넣을 문구는 적을 내용(판단 항목)이에요.
# "문구·그대로·표기·글자"가 든 줄과 협찬 표시 말이 든 문구(공정위)는 그대로 문구예요. 애매하면 문구로 남겨요
WRITE_ABOUT = re.compile(r"^\s*+(?:을|를|과|와|및|,|은|는|도|이나|나)\s*+[^'\"‘’“”「」『』\n]{0,40}?(?:본문|글|내용|포스팅|리뷰|후기)\s*+(?:(?:에|안에|속에|에도)\s*+)?"
                         r"(?:(?:꼭|반드시|함께|같이)\s*+)?(?:적어|기재|작성|써|넣어|언급|안내해)")
WRITE_VERBATIM = re.compile(r"문구|그대로|표기|글자|똑같이")
QUOTES = "'\"‘’“”「」『』"


# ── 글쓰기 미션 줄 (2026-12-17) ──
# 칸 제목이 "강조사항"이거나 소제목이 상품 문구 같아도, 줄이 "…소개", "…작성해 주세요"처럼 할 일로 끝나면 미션이에요. 장점만 적힌 줄은 아니에요.
# AI가 이런 칸을 통째로 빠뜨리거나 줄마다 따로 낼 때가 있어서, 이어진 미션 줄 둘부터 코드가 칸마다 judgment 하나로 맞춰요 (인용은 첫 미션 줄).
# ponytail: 줄 끝의 말로만 봐요 (우리 기준). 다른 말로 끝나는 미션은 전처럼 AI 답 그대로예요
MISSION_END = re.compile(r"(?:(?:소개|작성|설명|서술|언급|묘사|비교|공유|강조|어필|부각|추가|안내|추천|표현|포함)\s*+(?:(?:(?:해|하여)\s*+(?:주세요|주십시오|주시면[^\n]*+|주시길[^\n]*+)|부탁\s*+드[^\n]*+|하기|할\s*+것|합니다)\s*+)?"
                         r"|(?:적어|써|알려)\s*+(?:주세요|주십시오)\s*+)(?:\([^)\n]*\)\s*+)?[.!~]*+$")
# 다른 조건, 글 밖의 일, AI로 쓴 글을 막는 말이 든 줄과 두 문장짜리 줄은 묶지 않아요
MISSION_NOT = re.compile(r"(?<![A-Za-z])NG(?![A-Za-z])|키워드|제목|태그|링크|지도|문구|연락처|신청|영수증|예약|등록|제출|업로드|협찬|체험단|금지|않도록|않게|이렇게|아래|다음|윗\s*줄|첫\s*(?:줄|문단|문장)|상단|하단|맨\s*위"
                         r"|AI|챗봇|챗GPT|인공\s*지능|생성형|직접\s*(?:써|작성)|[.!?]\s+\S|\d\s*[자회번장]")
ROW_MARK = re.compile(r"^[•·▪■●○◆\-–*✓✔☑]\s*")
MISSION_LEAST = 2


# 묶음에 싣는 줄 (2026-12-17 정답지): 같은 목록이면 요청 말이 없는 줄("한국어 설명서가 들어 있다는 점", "혼자 쓰기 좋은 크기")도 그 미션이에요.
# 다른 조건의 줄(MISSION_NOT), 막는 줄, 사진 줄, 괄호나 "※"로 시작하는 덧붙임 줄은 싣지 않아요
MEMBER_NOT = re.compile(r"(?<![A-Za-z])NG(?![A-Za-z])|키워드|제목|태그|링크|지도|연락처|신청|영수증|등록|제출|업로드|협찬|체험단|금지|불가\s*[.!]*$|않도록|않게|마세요|말아|삼가|지양|https?:"
                        r"|AI|챗봇|챗GPT|인공\s*지능|생성형|직접\s*(?:써|작성)|\d\s*(?:자|회|번|장|개)\s*(?:이상|이내|내외|정도)|수정\s*요청|권장\s*[.!]*$|^[(※\[]|^[^\s:：]{1,8}(?:\s[^\s:：]{1,6})?\s*[:：]|연출|정성|(?<![가-힣])성의|성실|꼼꼼")
# "아래 세 가지를 글에 언급" 같은 줄: 이 줄 아래의 목록은 줄마다 요청 말이 없어도 모두 미션이에요. 키워드·장면을 늘어놓는 줄은 아니에요
HEAD_ASK = re.compile(r"(?:아래|다음|(?<![가-힣] )하기|밑)[^\n]{0,15}(?:내용|사항|점|포인트|특징|장점)[^\n]{0,40}(?:강조|언급|포함|어필|소개|녹여|담아|작성|적어|써)")
HEAD_ASK_NOT = re.compile(r"키워드|사진|촬영|장면|제목|태그|금지|않|마세요")
# 목록 안에 낀 칸 제목 줄("글에서 강조 포인트", "후기 작성 내용"): 하라는 말과 칸 이름으로 끝나고 무엇을 쓸지는 없는 줄이에요. 미션으로 싣지 않아요
LIST_TITLE = re.compile(r"(?:강조|어필|소개|언급|작성|필수|홍보|미션)\s*+(?:포인트|사항|내용|항목|미션|가이드|안내)\s*+(?:[:：]\s*+)?(?:\([^)\n]*\))?$")
LIST_TITLE_MAX = 15               # 띄어쓰기 빼고 이보다 긴 줄은 무엇을 쓸지 적은 줄일 수 있어요 (우리 기준)
MEMBER_LEAST = 3                  # 미션 말로 끝나는 줄이 하나뿐인 목록은 이만큼은 있어야 묶어요 (우리 기준)


REQUEST_END = re.compile(r"(?:소개|작성|설명|언급|강조|안내|공유)\s*(?:해|하여)\s*주(?:세요|십시오)\s*[.!~]*$")


def _mark_kind(text: str) -> str:
    if re.match(r"#{1,4}\s|\[[^\]]*\]\s*$", text):
        return "제목"
    m = ROW_MARK.match(text) or re.match(r"\d{1,2}[.)]\s*", text)
    return "" if not m else "1" if m[0][0].isdigit() else m[0].strip()


def line_lists(guide: str, lines: list) -> list[tuple[tuple | None, list]]:
    """이어진 줄의 목록마다 (바로 위 소제목 줄, 줄들). 글머리표가 바뀌거나, 목록 안 줄 사이보다 큰 빈 줄에서 끊어요.
    글머리 없는 목록 바로 아래에 붙고 뒤로 크게 떨어진 짧은 줄은 다음 목록의 소제목이에요. 덧붙임 줄("(…)", "※ …")은 목록을 끊지 않아요."""
    gaps = [guide.count("\n", a[1], b[0]) for a, b in zip(lines, lines[1:])] + [0]
    kinds = [_mark_kind(ln[2]) for ln in lines]
    lists: list[list[int]] = []
    own: list[int] = []                          # 지금 목록에서 덧붙임 줄을 뺀 줄들
    for i, ln in enumerate(lines):
        rows = lists[-1] if lists else []
        before = gaps[i - 1] if i else 0
        first = kinds[own[0]] if own else None
        step = gaps[rows[0]] if len(rows) > 1 else before
        near = bool(rows) and before <= max(step, 1)
        if near and (len(rows) == 1 or not kinds[i]) and before > 1 and 0 < gaps[i] < before and lines[i + 1][2][0] not in "(※":
            near = False                         # 앞의 빈 줄이 뒤보다 커요: 여기서 새 목록이 시작돼요
        if near and ln[2][0] not in "(※" and not (kinds[i] == first or (first == "1" and kinds[i] == "-")):
            near = False
        if near and kinds[i] == "-" and first == "1" and len(own) == 1 and len(lines[own[0]][2]) <= HEAD_MAX:
            near = False
        if near and not kinds[i] and before < gaps[i] > 2 and _is_head(ln[2]):
            near = False
        if near:
            rows.append(i)
        else:
            lists.append([i])
            own = []
        if ln[2][0] not in "(※":
            own.append(i)
    out = []
    for prev, rows in zip([[], *lists], lists):
        loose = len(prev) == 1 or len(prev) > 1 and gaps[prev[-1] - 1] > max(gaps[rows[0]], 1)      # 빈 줄로 띄운 줄들: 마지막 줄이 이 목록의 소제목이에요
        if len(prev) > 1 and loose and REQUEST_END.search(lines[prev[-1]][2]) and len(rows) > 1 and not kinds[rows[0]]:
            rows.insert(0, prev.pop())                # 소제목과 목록 사이의 "…을 소개해 주세요"는 그 목록의 첫 미션이에요
        alone = loose and (_is_head(lines[prev[0]][2]) or HEAD_ASK.search(lines[prev[0]][2]) or len(lines[prev[0]][2]) <= HEAD_MAX)
        out.append((lines[prev[0]] if alone else None, [lines[i] for i in rows]))
    return out


def list_title(text: str) -> bool:
    bare = ROW_MARK.sub("", text)
    return len(_flat(bare)[0]) <= LIST_TITLE_MAX and bool(LIST_TITLE.search(bare))


def mission_blocks(guide: str, lines: list) -> list[tuple[tuple | None, list, list]]:
    """글쓰기 미션 목록마다 (소제목 줄, 묶을 줄들, 목록의 모든 줄). 소제목이 아래 내용을 적으라는 말이면 목록의 줄이 모두 미션이에요."""
    out, shown = [], {ln[0] for ln in shot_rows(guide, lines)}
    for head, rows in line_lists(guide, lines):
        if head and FEATURE_HEAD.fullmatch(head[2].strip("[]【】<>#*: ")):
            continue
        title = head[2] if head else ""
        told = bool(HEAD_ASK.search(title)) and not HEAD_ASK_NOT.search(title) or bool(HEAD_ASK.search(rows[0][2]) and not HEAD_ASK_NOT.search(rows[0][2]) and len(rows) > 1)
        bare = lambda ln: _flat(ROW_MARK.sub("", ln[2]))[0]
        fits = [ln for ln in rows if len(ln[2]) <= MAX_QUOTE and len(bare(ln)) > SHORT_QUOTE_MAX and not MEMBER_NOT.search(ln[2]) and not PENALTY.search(ln[2])
                and not OPTIONAL.search(ln[2]) and not OUTSIDE_LINE.search(ln[2]) and (MISSION_END.search(ln[2]) or not SENTENCE_TAIL.search(ln[2]))      # 요청이 아닌 설명 문장은 빼요
                and not photo_ask(ln[2]) and ln[0] not in shown and not HEAD_ASK.search(ln[2]) and not list_title(ln[2])]
        # 글머리가 없는 글은 다른 말이 끼면 거기서 끊어요 (가이드 문장들이 이어진 것일 수 있어요)
        if not _mark_kind(rows[0][2]) and not told:
            parts = [[]]
            for ln in rows:
                if ln in fits:
                    parts[-1].append(ln)
                elif not photo_ask(ln[2]) and ln[2][0] not in "(※":
                    parts.append([])
        else:
            parts = [fits]
        for fits in parts:
            asked = [ln for ln in fits if MISSION_END.search(ln[2]) and (told or not MISSION_NOT.search(_bare(ln[2])))]
            if len(fits) >= MISSION_LEAST and (told or len(asked) >= MISSION_LEAST or asked and len(fits) >= MEMBER_LEAST):
                out.append((head, fits, rows))
    return out


ASK_HEAD = phrases.ASK_HEAD


def ask_parts(rows: list) -> list[list]:
    """미션 줄들을 물음 하나(MAX_ASK)에 들어가는 만큼씩 나눠요. 줄은 자르거나 빼지 않아요 (줄 하나는 MAX_QUOTE까지라 늘 들어가요)."""
    parts, size = [], 0
    for row in rows:
        size += len(" / ") + len(row[2])
        if not parts or size > MAX_ASK:
            parts.append([])
            size = len(ASK_HEAD) + len(row[2])
        parts[-1].append(row)
    return parts


def group_missions(guide: str, kept: list[dict], dropped: list[dict], blocks: list[tuple[int, int]]) -> None:
    lines = _guide_lines(guide)
    spans = other_review_spans(lines)
    for head, rows, every in mission_blocks(guide, lines):
        on = lambda c, ln: ln[0] <= c["guide_quote"]["start"] < ln[1]
        told = bool(head and HEAD_ASK.search(head[2]))
        # 코드가 읽은 칸, 블로그 글이 아닌 부분, AI가 글 밖의 일이나 다른 종류(사진, 막는 말 …)로 낸 줄은 묶지 않아요
        rows = [ln for ln in rows if not any(bs < ln[1] and ln[0] < be for bs, be in blocks) and not _not_blog(lines, spans, ln[0])
                and not any(on(c, ln) and not told_in_text(c, ln[2], told) for c in kept)]
        if len(rows) < MISSION_LEAST:
            continue
        mine = [c for c in kept if any(on(c, ln) and told_in_text(c, ln[2], told) for ln in [*rows, *([head] if head else []), *(ln for ln in every if list_title(ln[2]))])]      # 칸 제목 줄에서 AI가 낸 조건도 이 묶음이에요
        for c in mine[1:]:
            _drop(kept, dropped, c, SAME_BLOCK_MISSION, "같은 칸의 글쓰기 미션 줄과 한 조건으로 묶었어요")
        for i, part in enumerate(ask_parts(rows)):
            start, end, text = part[0]
            first = MISSION_END.sub("", _bare(text)).rstrip() or _bare(text)
            one = {"type": "judgment", "label": first[:MAX_LABEL - 12] + (f" 등 {len(part)}가지" if len(part) > 1 else ""), "countable": False,
                   "params": {"question": ASK_HEAD + phrases.ASK_JOIN.join(ROW_MARK.sub("", t).replace(phrases.ASK_JOIN, "/") for _, _, t in part)},      # 줄 안의 " / "는 붙여요: 다시 나눌 때 한 줄이게
                   "guide_quote": {"text": guide[start:end], "start": start, "end": end}, "source": "rule"}
            if mine and i == 0:
                mine[0].pop("extra_quotes", None)
                mine[0].update(one)
            else:
                kept.append({"id": "", **one})


def told_in_text(c: dict, line: str, told: bool = False) -> bool:
    """글에 적을 내용을 말한 AI 조건인지: 셀 수 없는 글 조건, 또는 줄의 내용을 "꼭 넣을 문구"로 낸 것 (글자 그대로 넣으라는 줄은 아니에요)."""
    if c.get("source") == "rule" or named_ban(c):
        return False
    if ai_judgment(c):
        return told or c["params"].get("about") != "photo"
    return c["type"] == "required_phrase" and c["params"].get("scope") != "title" and not WRITE_VERBATIM.search(line) and not any(q in line for q in QUOTES)


# ── 사진 줄 (2026-12-17 정답지): 찍을 것마다 조건 하나 ──
# AI가 "겉면 및 안쪽 촬영"을 하나로 내거나, "촬영컷" 제목 아래의 줄을 글 조건으로 내요. 사진 줄인지, 몇 가지를 찍는지는 코드가 줄 모양으로 봐요.
# ponytail: 줄 끝의 말과 짧은 제목으로만 봐요 (우리 기준). "전/후", "거실·방"처럼 빗금이나 가운뎃점으로 이은 것은 한 장면으로 둬요
SCENE_END = re.compile(r"(?:모습|장면)(?:을|이|도)?\s*(?:(?:꼭|함께|같이|잘|자연스럽게)\s*)*(?:넣어|담아|담기|보여|보이게|나오게|필수|촬영|찍어)[^.\n]{0,14}[.!~]*$")
PHOTO_END = re.compile(r"(?:촬영|컷|샷|캡[처쳐]|사진|이미지)\s*+(?:(?:으로|을|를|로)\s*+)?(?:(?:꼭|필수)\s*+)?(?:\(?필수\)?\s*+|(?:로\s*+)?(?:(?:첨부|삽입|포함|넣어|보여|올려|사용|찍어|담아|촬영)\s*+)?(?:(?:해\s*+주세요|주세요|하기|필수(?:입니다|예요)?|부탁\s*+드[^\n]*+)\s*+)?)[.!~]*+$")
PHOTO_NOT = re.compile(r"체험\s*및|미션|STEP|금지|불가|않|마세요|말아|삼가|영수증|제출|등록|수정\s*요청|초상권|신청|동의|활용|전달|이메일|지도|키워드|작성|적어|소개|설명|\d\s*(?:장|컷)")
PHOTO_HEAD = re.compile(r"(?:컷|촬영|이미지|사진)\s*+(?:(?:가이드|안내|목록|미션|필수|구성|예시)\s*+)?[\])】>)]*+\s*+$|장면을?\s*+(?:담|넣|찍)")


def photo_ask(text: str) -> bool:
    """무엇을 찍을지 정한 줄인지 (장수만 말한 줄, 막는 줄, 글로 적으라는 줄은 아니에요)."""
    said = re.sub(r"^콘텐츠\s*+작성\s*+시|(?<!\s)\s*+\([^)]*\)\s*+$", "", _bare(text))
    return any((PHOTO_END.search(s) or SCENE_END.search(s)) and not PHOTO_NOT.search(s) and len(_flat(s)[0]) > 4 for s in SENTENCE_END.split(said))


def photo_head(text: str) -> bool:
    """찍을 것을 늘어놓는 칸의 제목 줄인지: "[필수 컷]", "3. 촬영 안내", "이렇게 찍어 주세요 (필수 사진)"."""
    bare = _lead(text)[1] if text else ""
    return len(_flat(bare)[0]) > 2 and (bare[0] in "[【<" or bool(PHOTO_HEAD_SAYS.search(bare))) and len(bare) <= HEAD_MAX and bool(PHOTO_HEAD.search(bare)) and not re.search(r"\d|문구|배너", bare) and not PHOTO_NOT.search(bare)


def _bare(text: str) -> str:
    return re.sub(r"^(?:[^\w\s\"'“”‘’(\[【<#]+\s*|\d{1,2}[.)]\s+)+", "", text).strip()


SHOT_ROWS = 10
PHOTO_HEAD_SAYS = re.compile(r"가이드|안내|목록|필수|중요|꼭|미션|아래|다음")


def shot_rows(guide: str, lines: list) -> list[tuple]:
    """사진 칸("[필수 컷]" 같은 제목)의 줄들: 다음 칸 제목이나 큰 빈 줄 앞까지. 막는 줄과 장수·덧붙임 줄은 빼요."""
    out = []
    for i, head in enumerate(lines):
        if not photo_head(head[2]):
            continue
        for j in range(i + 1, min(i + 1 + SHOT_ROWS, len(lines))):
            text, gap = lines[j][2], guide.count("\n", lines[j - 1][1], lines[j][0])
            if gap > 1 and (j > i + 1 or gap > 3) or text[0] in "[【<" or _mark_kind(text) == (_mark_kind(head[2]) or "머리") or len(text) > MAX_QUOTE:
                break
            if not PHOTO_NOT.search(text) and len(_flat(_bare(text))[0]) > 4 and (photo_ask(text) or not SENTENCE_TAIL.search(text)):
                out.append(lines[j])
    return out


def shot_item(text: str) -> dict:
    said = re.sub(r"\s+", " ", _bare(text)).strip()[:MAX_NOTE - 12]
    ask = f"가이드가 말한 사진이 있는가: {said}" if SENTENCE_TAIL.search(re.sub(r"(?<!\s)\s*+\([^)]*\)$", "", said)) else f"{re.sub(r'(?<! ) *+사진$', '', said)} 사진이 있는가"
    return {"type": "judgment", "label": said[:MAX_LABEL], "question": ask, "about": "photo"}


JOINS = (re.compile(r"(?<!\s)\s++및\s++|(?:(?<!\s)\s++)?,\s*+"), re.compile(r"(?:와|과)\s+(?!함께|같이|비교|어울)"))
SCENE_JOIN = re.compile(r"(?<=모습|장면|사진|\s컷)(?:(?:과|와)\s+(?!함께|같이)|\s*,\s*|\s+및\s+)")
SHOT_TAIL = re.compile(r"(?<!\s)\s*+(?:(?:을|를)\s*+)?(?:(?:간단히|꼭|모두)\s*+)?(?:(?:사진(?:으로|을|를)?|촬영|첨부|필수|보여|찍어|담아|넣어|해)\s*+)?(?:(?:첨부|삽입|포함|촬영|보여|올려|담아)\s*+)?(?:(?:해\s*+주세요|주세요|필수)\s*+)?(?:(?<![.!~])[.!~]++)?$")


shot_name = lambda part: re.sub(r"(?<!\s)\s*+사진$", "", part) + " 사진"


def shots(text: str) -> list[str]:
    """한 줄이 말한 찍을 것들. 나눌 수 없으면 빈 목록."""
    said = re.sub(r"\([^)]*\)", "", _bare(text))
    scenes = [p.strip() for p in SCENE_JOIN.split(re.sub(r"^[^,]*(?:아닌|아니라)\s*,\s*", "", said))]
    scenes[-1] = re.sub(r"(?<=모습|장면|사진|\s컷)(?:을|를|이|가|도|은|는)?(?:\s[^\n]*)?$", "", scenes[-1])
    if 2 <= len(scenes) <= 4 and all(re.search(r"(?:모습|장면|사진|\s컷)$", p) and len(p) <= 40 for p in scenes):
        return scenes
    said = re.sub(r"\s등\s+(?:다양한|여러)\s*(?:시점|각도|구도)[^\n]*$", "", said)      # "가, 나, 다 등 다양한 각도로": 늘어놓은 것이 찍을 것이에요
    said = re.split(r"(?<!\s)\s*+(?:(?:을|를)\s*+)?(?<!\d)\d++\s*+장", said)[0]
    if re.search(r"\s등\s", said):
        return []
    # 풀어 쓴 장면("실을 감고 매듭을 짓는 모습")과 한 글자 조각은 나누지 않아요
    for join in JOINS:
        parts = [p.strip() for p in join.split(SHOT_TAIL.sub("", said))]
        if 2 <= len(parts) <= 4 and not any(not 2 <= len(_flat(p)[0]) <= 40 or SENTENCE_TAIL.search(p) or re.search(r"[가-힣](?:을|를|이|가|은|는|에서|하며|면서)\s", p) and not parts[0].endswith(("사진", "컷")) for p in parts):
            return parts
    return []


# "사진 12장 이상 : 겉면, 쓰는 모습(손만 가능) 2컷 이상, 앞면/뒷면 각 1컷": 전체 장수 뒤에 찍을 것을 늘어놓은 줄
SHOT_LIST = re.compile(r"(?:사진|이미지)\s*+\d++\s*+장\s*+(?:이상\s*+)?[:：]\s*+(?P<items>\S.*)")
SHOT_TIMES = re.compile(r"(?<!\s)\s*+(?P<each>각\s*+)?(?<!\d)(?P<n>\d++)\s*+(?:컷|장)\s*+(?:(?:이상|씩)\s*+)?$")


def shot_list(text: str) -> list[tuple[str, int]]:
    """전체 장수 뒤에 늘어놓은 찍을 것과 장수. 빗금은 "각 1컷"이 붙은 묶음에서만 나눠요. 나눌 수 없으면 빈 목록."""
    m = SHOT_LIST.search(text)
    out = []
    for item in re.split(r"(?:(?<!\s)\s++)?,\s*+", re.sub(r"\([^)]*\)", "", m["items"])) if m else []:
        times = SHOT_TIMES.search(item)
        name = SHOT_TIMES.sub("", item)
        out += [(p.strip(), int(times["n"]) if times else 1) for p in (name.split("/") if times and times["each"] else [name])]
    return out if 2 <= len(out) <= 12 and all(2 <= len(p) <= 40 and 1 <= n <= 50 and not SENTENCE_TAIL.search(p) for p, n in out) else []


OWN_SHOT = re.compile(r"직접\s*(?:찍은|촬영한)[^.\n]{0,12}(?:사진|이미지)[^.\n]{0,10}(?:사용|올려|넣어)|모습\s*(?:꼭\s*)?필수")      # "직접 찍은 사진을 써 주세요", "…하는 모습 필수"
PHOTO_ASKED = re.compile(r"촬영|찍|캡[처쳐]|사진[이에을]")
COUNTED_SHOTS = re.compile(r"(?:을|를)\s*\d+\s*장[^\n]*(?:촬영|찍어|담아)")


def split_shots(guide: str, kept: list[dict]) -> None:
    """사진 줄의 AI 조건을 사진 조건으로 맞추고, 한 줄에 찍을 것이 여럿인데 조건이 하나면 나눠요. 사진 칸의 줄을 AI가 빠뜨렸으면 코드가 더해요."""
    lines = _guide_lines(guide)
    spans = other_review_spans(lines)
    listed = {ln[0] for ln in shot_rows(guide, lines)}
    missions = mission_blocks(guide, lines)
    told = {ln[0] for _, fits, _ in missions for ln in fits}          # 글에 적을 내용으로 묶는 줄은 "사진"이라는 낱말이 있어도 글 조건이에요
    asked = listed | {ln[0] for _, _, rows in missions for ln in rows if photo_ask(ln[2])}
    asked |= {ln[0] for ln in lines if photo_ask(ln[2]) and (OWN_SHOT.search(ln[2]) or ln[2].count("사진") > 1 and shots(ln[2]))}      # AI가 빠뜨렸을 때 코드가 더하는 줄
    for ln in lines:
        start, end, text = ln
        here = start in listed
        mine = [c for c in kept if start <= c["guide_quote"]["start"] < end and c.get("source") != "rule"]
        if shot_list(text) and not _not_blog(lines, spans, start):
            kept[:] = [c for c in kept if not (any(c is k for k in mine) and (ai_judgment(c) or c["params"].get("subject")))]      # AI가 몇 개만 낸 것 대신 모두
            for part, n in shot_list(text):
                one = {"type": "photo_count", "label": f"{part} 사진 {n}장 이상", "subject": part, "min": n} if n > 1 else {**shot_item(part), "label": f"{part} 사진"}
                kept.append(_rule(guide, ln, one))
            continue
        if (not (here or photo_ask(text) or PHOTO_WORD.search(text) or any(c["params"].get("about") == "photo" for c in mine) or any(PHOTO_ASKED.search(str(c["params"].get("question"))) for c in mine))
                or start in told or _not_blog(lines, spans, start)):
            continue
        if any(c["type"] == "outside_draft" for c in mine):
            if start not in asked or any(c["type"] != "outside_draft" for c in mine):
                continue
            kept[:] = [c for c in kept if not any(c is k for k in mine)]      # 미션 목록 안의 사진 줄은 글 밖의 일이 아니에요
            mine = []
        if here or photo_ask(text):
            for c in mine:
                if not here and not photo_ask(c["guide_quote"]["text"]):
                    continue
                if ai_judgment(c):
                    c["params"]["about"] = "photo"
                elif c["type"] == "photo_count" and not c["params"].get("subject") and not c["params"].get("gif") and not re.search(r"\d", text):
                    c["params"]["subject"], c["countable"] = _bare(text)[:MAX_NOTE], False      # 장수를 말하지 않은 줄이라 전체 장수 조건이 아니에요
                elif c["type"] == "required_phrase":
                    c.update(type="judgment", countable=False, params={k: v for k, v in shot_item(text).items() if k in ("question", "about")})
            if start in asked and not mine and not any(q["start"] < end and start < q["end"] for c in kept for q in (c["guide_quote"], *c.get("extra_quotes", []))):
                kept.append(_rule(guide, ln, shot_item(text)))
                kept[-1]["params"]["about"] = "photo"          # 줄에 "사진"이라는 말이 없어도 사진 칸의 줄이에요
                mine = [kept[-1]]
        for c in [c for c in mine if not SENTENCE_END.search(text)]:      # 물음이 사진을 말하는 글 조건 ("간판이 보이지 않게 촬영했는가")
            if ai_judgment(c) and PHOTO_ASKED.search(c["params"]["question"]) and not POST_ASK.search(text):
                c["params"]["about"] = "photo"
        # "겉면 및 안쪽을 12장 이상 촬영": 장수 조건만 있으면 무엇을 찍을지도 조건으로 남겨요
        if COUNTED_SHOTS.search(text) and mine and not any(c["params"].get("about") == "photo" or c["params"].get("subject") for c in mine):
            for part in shots(text):
                kept.append(_rule(guide, ln, {"type": "judgment", "label": shot_name(part)[:MAX_LABEL], "question": f"{shot_name(part)}이 있는가", "about": "photo"}))
            continue
        photo = [c for c in mine if c["params"].get("about") == "photo" or c["type"] == "photo_count" and c["params"].get("subject")]
        parts = shots(text) if len(photo) == 1 else []
        if parts and not (re.search(r"\d\s*장", text) and not photo[0]["params"].get("subject")):
            for i, part in enumerate(parts):
                one = photo[0] if i == 0 else {**photo[0], "params": dict(photo[0]["params"])}
                one["params"].update({"subject": part} if one["type"] == "photo_count" else {"question": f"{shot_name(part)}이 있는가"})
                one["label"] = shot_name(part)[:MAX_LABEL]
                if i:
                    kept.append(one)


# ── 줄 모양으로 보는 것 (2026-12-17 정답지) ──
# ponytail: 모두 낱말 꼴로만 봐요 (우리 기준). 목록 밖 꼴은 AI 답 그대로예요
OPTIONAL = re.compile(r"지\s*않(?:아|으셔)도\s*(?:됩|돼|되|괜찮|좋|무방)|안\s*[가-힣]{1,4}도\s*(?:됩|돼|되|괜찮)|선택\s*사항")     # 하지 않아도 되는 것은 조건이 아니에요
VAGUE_LINE = re.compile(r"(?:꼼꼼|성실|정성|성의)[^\n,]{0,20}(?:포스팅|리뷰|후기|작성|글)\S*\s*부탁[^\n]*$")                        # 기준이 없는 당부
# 이름이 "자연스러운 리뷰", "자연스럽게 작성"처럼 당부 말과 흔한 말뿐이면 기준이 없는 당부예요 (2026-12-19 카티 결정). "솔직한 후기"는 정답지가 조건으로 봐서 두지 않아요
PLEA = re.compile(r"자연스(?:러운|럽게|러움)|생생(?:한|하게)?")
PLEA_REST = re.compile(r"(?:직접|실제|본인|경험|체험|사용|방문|기반|바탕|중심|느낀|내용|리뷰|후기|포스팅|글|콘텐츠|작성|있는|위주|대로|점)(?:으로|하기|한|된|로|을|를|의|에|후)?|[\s.·,()]+")
# 신청·결제·동의·운영 안내: 글에서 볼 수 없는 일이라 "원고 밖"이에요
OUTSIDE_LINE = re.compile(r"(?:신청|지원)\s*(?:을\s*)?(?:부탁|바랍|해\s*주세요)|동의(?:하시는|하신|해\s*주신)\s*분|수정\s*요청이?\s*있을|(?:체험|캠페인|체험단)\s*입니다\s*[.!]*$"
                          r"|본인\s*부담|양해\s*(?:부탁|바랍)|책임지지\s*않|(?:결제|구매)[^\n]{0,20}(?:부탁|주셔야)|전달\s*(?:부탁|해\s*주)|이메일\s*[:：]|후기를\s*작성합니다|필수\s*확인\s*$|당일\s*예약|예약\s*(?:문의|부탁)|일정\s*조율|방문\s*후\s*체험|체험\s*진행|부담(?:입니다|이에요|예요)?\s*[.!]*$|포토\s*리뷰|영수증|마이\s*페이지"
                          r"|\d\s*+(?:년\s*+차|년|세|살|학년|개월)\s*+(?:(?:이상|이하|부터)\s*+)?(?:만\s*+)?(?:권장|추천|대상|신청)")      # 신청할 사람의 나이·경력
TITLE_LINE = re.compile(r"\[[^\]\n]{2,15}\]\s*+[^\n]*(?:후기|추천|리뷰)")                                                       # 글 제목 예시
GUIDE_LINK = re.compile(r"가이드\s*+(?:[:：]\s*+)?https?://")                                                                      # 안내 글로 가는 주소 줄
FACE_LINE = re.compile(r"(?:얼굴|초상권)[^\n]{0,40}(?:노출되지|나오지|보이지|찍히지)\s*(?:않|말)")
HIDE_LINE = re.compile(r"(?:정보|번호판?|이름|얼굴)[^.\n]{0,15}가려\s*주")
HIDE_LABEL = "개인정보가 보이지 않게"
FACE_LABEL = "다른 사람 얼굴이 나오지 않게"
BAN_LINE = re.compile(r"(?:표현|내용|문장|문구)[은을는이]?\s[^\n.]{0,20}?(?:(?:쓰지|옮기지|넣지|적지)\s*(?:말아|마세요|마시)|삼가|지양|피해\s*주|쓸\s*수\s*없)"
                      r"|(?:소개|표현|언급)하지\s*(?:말아|마세요)|(?:넣|쓰|적)으?(?:시)?면\s*(?:절대\s*)?안\s*(?:돼|되|됩)")


def _cited(kept: list[dict], ln: tuple) -> list[dict]:
    """이 줄을 인용한 조건들."""
    return [c for c in kept if any(q["start"] < ln[1] and ln[0] < q["end"] for q in (c["guide_quote"], *c.get("extra_quotes", [])))]


def plea(label: str) -> bool:
    """조건 이름에 당부 말이 있고 나머지는 흔한 말뿐인지 ("직접 경험한 자연스러운 리뷰"). "나무 향을 자연스럽게"처럼 쓸 것이 있으면 아니에요."""
    return bool(PLEA.search(label)) and not PLEA_REST.sub("", PLEA.sub(" ", label))


def drop_plain_lines(guide: str, kept: list[dict], dropped: list[dict]) -> None:
    """AI가 조건으로 낸 줄 가운데 조건이 아닌 것: 선택 줄, 기준 없는 당부, 안내 주소 줄. 선택 줄의 "쓰면 안 되는 말"도 여기서 버려요."""
    lines = _guide_lines(guide)
    for c in [c for c in kept if c.get("source") != "rule" and c["type"] not in ("outside_draft", "length", "photo_count", "video_count")]:
        said = c["guide_quote"]["text"]
        line = _line_of(lines, c["guide_quote"]["start"])
        if OPTIONAL.search(said) and not re.search(r"주세요|주십시오|필수", said):
            _drop(kept, dropped, c, OPTIONAL_LINE, "하지 않아도 된다고 한 줄이에요")
        elif c["type"] == "link" and re.search(r"링크[는은]?\s*선택", line):
            _drop(kept, dropped, c, OPTIONAL_LINE, "링크는 선택이라고 한 줄이에요")
        elif c["type"] == "link" and "배너" in line and not re.search(r"링크|주소|URL|https?", line, re.I):
            _drop(kept, dropped, c, DUPLICATE, "배너 줄은 배너 항목으로 봐요")
        elif ai_judgment(c) and (plea(c["label"]) or VAGUE_LINE.search(line) and not REFER_UP.search(line)):
            _drop(kept, dropped, c, OPTIONAL_LINE, "기준이 없는 당부예요")
        elif ai_judgment(c) and TITLE_LINE.match(line) and not REQUEST_WORDS.search(line):
            _drop(kept, dropped, c, OPTIONAL_LINE, "글 제목 예시예요")
        elif GUIDE_LINK.search(line) and c["type"] in ("judgment", "disclosure", "required_phrase"):
            _drop(kept, dropped, c, OPTIONAL_LINE, "안내 글로 가는 주소 줄이에요")


def move_outside_lines(guide: str, kept: list[dict]) -> None:
    """신청·결제·동의·운영 안내 줄에서 나온 셀 수 없는 조건은 "원고 밖"으로 옮겨요. 부정적인 내용을 막는 말이 같이 있으면 그대로 둬요."""
    lines = _guide_lines(guide)
    for c in kept:
        line = _line_of(lines, c["guide_quote"]["start"])
        if c["type"] == "judgment" and c.get("source") != "rule" and OUTSIDE_LINE.search(line) and not set_scene(c, line) and not phrases.NO_CONS.search(line) and not named_ban(c):
            c.update(type="outside_draft", countable=False, params={"what": c["label"]})


# "센 말 NG: 「최고」「평생 ~해요」 → 「좋았어요」": 화살표 앞의 따옴표 말이 막은 말이고, 뒤는 이렇게 쓰라는 말이에요 (2026-12-22)
NG_LINE = re.compile(r"(?<![A-Za-z])NG\s*[:：](?P<words>[^→\n]*)")
NG_WORD = re.compile(r"[「『“\"']([^「」『』“”\"'\n]{2,30})[」』”\"']")
NAME_SAID = re.compile(r"(?<![가-힣])(?P<name>브랜드명|상품명|제품명|업체명|매장명|상호명)\s*(?:을|를|도)?\s*(?:꼭\s*|반드시\s*|함께\s*)?(?:언급|포함|기재)(?!\s*(?:할|하는|하실|시)(?:\s|$)|시\s)")      # "언급할 경우 …로 써 주세요"는 표기 조건이에요


def add_ng_words(guide: str, kept: list[dict], dropped: list[dict]) -> None:
    """AI가 놓쳤거나 글 내용으로 낸 "NG: 「…」" 줄을 막은 말 조건으로."""
    for ln in _guide_lines(guide):
        m = NG_LINE.search(ln[2]) if len(ln[2]) <= MAX_QUOTE else None
        words = [w for q in NG_WORD.findall(m["words"]) for w in [q.split("~")[0].strip()] if len(w) > 1] if m else []
        here = _cited(kept, ln)
        if not words or any(c["type"] == "banned_terms" for c in here):
            continue
        for c in [c for c in here if ai_judgment(c) and c["params"].get("about") != "photo"]:
            _drop(kept, dropped, c, DUPLICATE, "막은 말을 적은 줄이에요")
        named = f'{KIND_NAMES["banned_terms"]}: {", ".join(words)}'
        kept.append(_rule(guide, ln, {"type": "banned_terms", "label": named if len(named) <= MAX_LABEL else KIND_NAMES["banned_terms"], "terms": words, "scope": "title_and_body"}))


def add_asked_lines(guide: str, kept: list[dict], blocks: list[tuple[int, int]]) -> None:
    """AI가 어느 조건으로도 내지 않은 줄 가운데 모양이 분명한 것: 다른 사람 얼굴, 막은 표현, "동영상 또는 움짤 첨부"."""
    lines = _guide_lines(guide)
    spans = other_review_spans(lines)
    for ln in lines:
        text = ln[2]
        if len(text) > MAX_QUOTE or any(bs < ln[1] and ln[0] < be for bs, be in blocks) or _not_blog(lines, spans, ln[0]):
            continue
        if HIDE_LINE.search(text) and not any(re.search(r"개인\s*정보|가리|가려|가렸", f'{c["label"]} {c["params"].get("question") or ""}') for c in kept):
            kept.append(_rule(guide, ln, {"type": "judgment", "label": HIDE_LABEL, "question": "사진과 캡처에 이름 같은 개인정보가 보이지 않는가", "about": "photo"}))
        elif (name := NAME_SAID.search(text)) and "제목" not in text and not re.search(TOLD_NOT, text) and not any(name["name"][:2] in c["label"] or c["type"] in ("required_phrase", "exact_phrase", "keyword_count") for c in _cited(kept, ln)):
            kept.append(_rule(guide, ln, {"type": "required_phrase", "label": f'{name["name"]} 언급', "phrase": name["name"], "scope": "body"}))
        elif FACE_LINE.search(text) and not _cited(kept, ln):
            kept.append(_rule(guide, ln, {"type": "judgment", "label": FACE_LABEL, "question": "사진에 다른 사람의 얼굴이 나오지 않는가", "about": "photo"}))
        elif BAN_LINE.search(text) and not re.search(r"협찬|광고|대가성|공정위", text) and not _cited(kept, ln) and not AI_WORD.search(text) and not PHOTO_WORD.search(text):
            kept.append(content_ban(guide, ln[0], ln[1]))
        elif (GIF_OR_VIDEO.search(text) and re.search(r"첨부|삽입|넣어|포함|필수", text) and not re.search(TOLD_NOT, text)
              and not any(c["type"] == "video_count" or c["params"].get("gif") for c in kept)):
            kept[:] = [c for c in kept if not (ai_judgment(c) and re.search(r"움짤|동영상", c["label"]) and ln[0] <= c["guide_quote"]["start"] < ln[1])]
            kept.append(_rule(guide, ln, {"type": "photo_count", "label": "동영상이나 움짤 1개 이상", "min": 1, "gif": True, "include_video": True}))


# ── AI가 빠뜨린 요구 줄 (2026-12-17) ──
# 같은 가이드도 AI가 한 줄을 통째로 빠뜨릴 때가 있어요. 어떤 조건에도 안 잡힌 줄 가운데 무엇을 하라는지 분명한 줄은 코드가 조건으로 만들고,
# 요구 말은 있는데 분명하지 않은 줄은 "직접 확인할 가이드 항목"으로 띄워요 (add_left_lines).
# ponytail: 낱말 꼴로만 봐요 (우리 기준). 목록 밖 꼴은 띄우지 못해요
TAKEN_NOT = (QUOTE_NOT_FOUND, VALUE_NOT_IN_GUIDE, SCHEMA_INVALID, LIMIT_EXCEEDED, SHORT_QUOTE)      # 이 까닭으로 버린 줄은 아직 아무도 맡지 않았어요
REQUEST = r"(?:주세요|주십시오|주시기\s*바랍|주시길|주시면|부탁|바랍니다)"
WRITE_LINE = re.compile(rf"(?:소개|작성|설명|서술|언급|묘사|비교|강조|어필|부각|안내|표현|요약|기재|공유|포함)\s*(?:(?:을|를)\s*)?(?:(?:해|하여)\s*)?(?:{REQUEST}|필수)"
                        rf"|(?:적어|써|녹여|담아)\s*{REQUEST}|(?:혜택|장점|특징|점)\s*(?:강조|어필|소개)\s*$")
# 다른 조건, 글 밖의 일, 막는 말, 기준 없는 당부가 든 줄
WRITE_LINE_NOT = re.compile(r"키워드|태그|링크|지도|문구|글자\s*수|\d\s*자\s*이상|사진|영상|촬영|이미지|기간|등록|제출|신청|참고|선정|당첨|체험단|방문|주문|영수증|구매|결제|확인|옵션|캡[처쳐]|문의|전달|연락|예약\s*(?:시|문의|부탁|필수|후)"
                            r"|않|말고|마세요|말아|금지|불가|AI|맞춤법|띄어쓰기|컷|장면|현장|바로\s*작성|협찬|광고|배너|공정위|원고료|제목|자연스러운\s*(?:리뷰|후기|글|포스팅)|긍정적인|성의|정성|성실|꼼꼼|주소|https?:", re.I)
REFER_UP = re.compile(rf"위\s*(?:내용|사항|항목|프로그램|체험)[^\n]*(?:촬영|사진|리뷰|포스팅|후기)[^\n]*(?:{REQUEST}|필수)")
PHOTO_LIMIT = re.compile(r"(?:배열|콜라주|보정|합성|모자이크|스티커\s*처리)[^\n]{0,12}(?:불가|금지|말아|마세요|삼가|지양)|노출\s*(?:안\s*되|되지\s*않)(?:게|도록)|(?:안\s*보이|보이지\s*않)(?:게|도록)"
                         r"|(?:사진|이미지|촬영|컷)[^\n]{0,30}(?:불가|금지|하지\s*말|마세요)")
PHOTO_LIMIT_NOT = re.compile(r"체험|예약|방문|신청|당일|현장|옵션|영수증|재촬영|리뷰어|활용\s*(?:될|되)|제출")
BETWEEN_SHOTS = re.compile(r"사진[^\n()]{0,12}사이[^\n()]{0,12}글[^\n()]{0,6}\d+\s*자[^\n()]{0,4}")
EARLY_KEYWORD = re.compile(r"키워드[^\n]{0,25}(?:초반|첫\s*(?:문단|부분|줄)|앞부분|서두)[^\n]{0,15}(?:반복|넣|언급|포함|배치)")
WRITE_WITH_KEYWORD = re.compile(rf"키워드[^\n]{{0,20}}본문[^\n]{{0,12}}(?:작성|포함|넣어|언급)\s*(?:해\s*)?{REQUEST}")
TAG_PEOPLE = re.compile(rf"(?<!해시)태그\s*해\s*{REQUEST}|(?:계정|사람)\s*태그[^\n]{{0,10}}(?:{REQUEST}|필수)")
TAGS_ASK = re.compile(r"(?:해시\s*태그|태그)[^\n#]{0,15}(?P<tags>(?:#[^\s#,()]+[\s,]*){2,})\)?[^\n]{0,10}(?:필수|넣어|포함|기재|추가)")


def ai_read(raw) -> bool:
    """AI가 답한 것인지 (답에는 늘 캠페인 종류와 조건 목록이 있어요. 조건이 하나도 없는 답도 답이에요).
    아니면 AI 없이 고정 칸만 먼저 보여 주는 때라서, 빠뜨린 줄을 따지지 않아요."""
    return isinstance(raw, dict) and isinstance(raw.get("campaign_type"), str) and isinstance(raw.get("conditions"), list)


def taken_lines(guide: str, kept: list[dict], dropped: list[dict], blocks: list[tuple[int, int]]):
    """이 자리(시작, 끝, 글자)를 이미 맡은 조건이 있는지 보는 함수: 인용했거나, 묶음의 물음에 실렸거나, 코드가 읽은 칸이거나, 조건이 아니라고 버린 줄."""
    spans = [(q["start"], q["end"]) for c in kept for q in (c["guide_quote"], *c.get("extra_quotes", [])) if q["end"] > q["start"]]
    spans += [span for d in dropped if d["code"] not in TAKEN_NOT and (span := find_quote(guide, d.get("quote") or ""))]
    spans += [b for b in blocks if b[1] > b[0]]
    told = {_flat(line)[0] for c in kept for line in phrases.missions(c)}
    return lambda s, e, text: any(a < e and s < b for a, b in spans) or _flat(ROW_MARK.sub("", text).replace(phrases.ASK_JOIN, "/"))[0] in told


CAMPAIGN_LINE = re.compile(r"\W{0,3}\[[^\]\n]*(?:블로그|체험단|기자단)[^\]\n]*\]")


def title_line(lines: list, i: int, taken) -> bool:
    """캠페인 이름 줄("[블로그] 가게 이름을 소개해 주세요")이나, 아래 줄들이 이미 조건이 된 칸의 제목 줄("2. 글에 꼭 담아 주세요")인지."""
    text = lines[i][2]
    return bool(CAMPAIGN_LINE.match(text)) or (len(text) <= HEAD_MAX and i + 1 < len(lines) and _mark_kind(lines[i + 1][2]) not in ("", _mark_kind(text)) and taken(*lines[i + 1]))


def add_missed_lines(guide: str, kept: list[dict], dropped: list[dict], blocks: list[tuple[int, int]]) -> None:
    """무엇을 하라는지 분명한데 AI가 빠뜨린 줄: 글에 적을 내용, 사진에서 막은 것, 사진 사이 글, 첫머리의 키워드, 계정 태그, 줄 안의 해시태그."""
    lines = _guide_lines(guide)
    spans = other_review_spans(lines)
    taken = taken_lines(guide, kept, dropped, blocks)
    for i, ln in enumerate(lines):
        text, after = ln[2], lines[i + 1] if i + 1 < len(lines) else None
        if len(text) > MAX_QUOTE or _not_blog(lines, spans, ln[0]):
            continue
        said = re.sub(r"\s+", " ", _bare(text))
        between = BETWEEN_SHOTS.search(text)
        if between and not any("사이" in f'{c["label"]} {c["params"].get("question") or ""}' for c in kept):
            kept.append(_rule(guide, ln, {"type": "judgment", "label": between.group()[:MAX_LABEL], "question": f"이대로 썼는가: {between.group()}"}))
            continue
        if taken(*ln) or title_line(lines, i, taken) or OPTIONAL.search(text) or PENALTY.search(text) or VAGUE_LINE.search(text) and not REFER_UP.search(text):
            continue
        one = None
        tags = TAGS_ASK.search(text)
        if tags and not TAG_SOME.search(text):
            one = {"type": "hashtag", "label": "해시태그 모두 넣기", "tags": re.findall(r"#[^\s#,()]+", tags["tags"]), "pick": "each"}
        elif TAG_PEOPLE.search(text):
            one = {"type": "judgment", "label": "계정 태그하기", "question": f"가이드가 말한 계정을 태그했는가: {said}"}
        elif EARLY_KEYWORD.search(text):
            one = {"type": "judgment", "label": "글 첫머리에 키워드", "question": f"이대로 썼는가: {said}"}
        elif WRITE_WITH_KEYWORD.search(text) and (not any(c["type"] == "keyword_count" for c in kept) or after and after[2].count(",") > 1 and not taken(*after)):
            one = {"type": "judgment", "label": "본문에 키워드로 글쓰기", "question": f"이대로 썼는가: {said}"}
        elif PHOTO_LIMIT.search(text) and not PHOTO_LIMIT_NOT.search(text):
            one = {"type": "judgment", "label": said[:MAX_LABEL], "question": f"사진이 가이드대로인가: {said}", "about": "photo"}
        elif photo_ask(text) and re.search(rf"{REQUEST}|필수", text) and len(_bare(text)) > SHORT_QUOTE_MAX:
            one = shot_item(text)
        elif REFER_UP.search(text):
            one = {"type": "judgment", "label": said[:MAX_LABEL], "question": f"글과 사진에 담았는가: {said}"}
        elif WRITE_LINE.search(text) and not WRITE_LINE_NOT.search(text) and not OUTSIDE_LINE.search(text) and not HEAD_ASK.search(text) and not list_title(text):
            one = {"type": "judgment", "label": said[:MAX_LABEL], "question": f"글에 이 내용을 적었는가: {said}"}
        if one:
            about = one.pop("about", None)
            kept.append(_rule(guide, ln, one))
            if about:
                kept[-1]["params"]["about"] = about


# ── 이름과 값이 또렷한 줄 (2026-12-22 카티 결정) ──
# "제목 키워드: 가, 나"처럼 이름과 값이 한 줄에 또렷한데 AI가 그 줄을 아예 안 줄 때가 있어요. 아무 조건도 맡지 않은 줄만 코드가 채워요.
# ponytail: 아래 다섯 이름과 한 줄 꼴만 읽어요. 값에 모르는 말이 섞이면 만들지 않고 전처럼 "직접 확인할 가이드 항목"으로 둬요
NAMED_LINE = re.compile(r"[\[【(<]?\s*+(?:(?P<title>제목\s*+키워드)|(?P<body>본문\s*+키워드)|(?P<length>(?:최소\s*+)?글자\s*+수)|(?P<photo>(?:최소\s*+)?사진(?:\s*+(?:장\s*+|개\s*+)?수)?)"
                        r"|(?P<tags>(?:필수\s*+)?해시\s*+태그))(?:\s*+\(\s*+필수\s*+\))?\s*+(?:[\]】)>]\s*+[:：]?|[:：])\s*+(?P<value>\S.*)")
# 값 뒤에 붙는 부탁의 낱말. 뒤에서부터 떼요 ("솔빛 찻집을 | 제목에 넣어 주세요")
NAMED_TAIL = re.compile(r"(?:제목|본문|글)(?:에|에는|에도)?|맨|앞에|앞부분에|각각|각|모두|전부|꼭|반드시|자연스럽게|최소|총|합계|합쳐서?|\d+(?:회|번|개)(?:를|만|씩|이상|이상씩)?|\d+|(?:회|번|개)(?:를|만|씩|이상)?|한|하나(?:를|만)?|이상씩?|이상을|씩"
                        r"|골라서?|선택(?:해|하여|해서)?|넣어|써|(?:포함|사용|언급|기재|작성)(?:해|하여)?|해|주세요|주십시오|바랍니다|부탁드려요|부탁드립니다|필수|가운데|중(?:에서?)?")
NOT_A_WORD = re.compile(r"자율|자유|없음|없이|참고|동일|별도|추후|아래|위의|확인|키워드|태그|예시|마세요|말아|금지|않|[○◯●]|_{2}|\.{3}|…|https?:|[?!:]|[가-힣](?:으로|에서)\s|(?:해|하여|하게|니다|세요|어요|아요|에요|예요|[가-힣]서)$")
OTHER_POST = re.compile(r"클립|릴스|쇼츠|숏폼|인스타|유튜브")
NOT_AT_LEAST = re.compile(r"이하|이내|미만|최대|넘지|넘기지|\d\s*+[~\-–]\s*+\d")


def _josa(text: str) -> bool:
    """끝 글자가 앞 글자의 받침에 맞는 조사(을·를·과·와)인지. "가을", "모과"의 끝 글자는 조사가 아니에요."""
    return len(text) > 1 and "가" <= text[-2] <= "힣" and text[-1] in ("을과" if (ord(text[-2]) - 0xAC00) % 28 else "를와")


def named_words(value: str) -> list[str]:
    """이름 뒤의 값에서 낱말들: 괄호와 끝의 부탁 말을 떼고 쉼표·빗금·#에서 나눠요. 하나라도 낱말로 보이지 않으면 빈 목록."""
    said = re.sub(r"\([^)]*\)", " ", value).split()
    whole = len(said)
    while said and NAMED_TAIL.fullmatch(said[-1].strip(".~!")):
        said.pop()
    text = " ".join(said)
    if len(said) < whole and _josa(text):
        text = text[:-1]
    words = [w.strip(" '\"‘’“”.") for w in re.split(r"[,/·、#]", text)]
    words = list(dict.fromkeys(w for w in words if w))
    return words if len(words) <= 20 and all(2 <= len(w) <= 30 and not NOT_A_WORD.search(w) and not any(map(_josa, w.split()[:-1])) for w in words) else []


def named_line(text: str) -> dict | None:
    """이름과 값이 또렷한 한 줄 → 조건의 값. 또렷하지 않으면 None."""
    m = NAMED_LINE.fullmatch(_bare(text))
    if not m or OPTIONAL.search(text) or NOT_AT_LEAST.search(m["value"]):
        return None
    kind, value = m.lastgroup if m.lastgroup != "value" else next(k for k in ("title", "body", "length", "photo", "tags") if m[k]), m["value"]
    if kind == "title":
        words = named_words(value)
        words, pick = title_rule(text, words)
        return {"type": "title_keyword", "label": TITLE_LABELS[pick] if len(words) > 1 else "제목 키워드", "keywords": words, "pick": pick} if words else None
    if kind == "body":
        words, times = named_words(value), list(TIMES.finditer(text))
        if not words or len(times) > 1 or any(_soft(text, t) for t in times):
            return None
        n = int(times[0]["n"]) if times else 1
        return {"type": "keyword_count", "label": f"본문 키워드 {n}번 이상", "keywords": words, "min": n, "pick": body_rule(text, words), "scope": "body"} if 1 <= n <= MAX_MIN else None
    if kind == "tags":
        words = [w for w in named_words(value) if " " not in w] if not TAG_SOME.search(text) else []
        return {"type": "hashtag", "label": "해시태그 모두 넣기", "tags": ["#" + w for w in words], "pick": "each"} if words and len(words) == len(named_words(value)) else None
    unit = LENGTH_NUMBER if kind == "length" else SHOT_NUMBER
    found = list(unit.finditer(text))
    if len(found) != 1 or _soft(text, found[0]):
        return None
    n = _number(found[0])
    if kind == "length":
        spaces = next((v for pattern, v in SPACES if pattern.search(text)), None)
        return {"type": "length", "label": f"{n:,}자 이상", "min": n, "count_spaces": spaces} if LENGTH_FILL_MIN <= n <= MAX_MIN else None
    video = bool(re.search(r"동영상[을를]?\s*포함", text))
    if not re.match(r"(?:최소\s*+)?\d", value) or photo_subject(text) or re.search(r"영상|움짤|gif", text, re.I) and not video or not 1 <= n <= MAX_MIN:
        return None
    return {"type": "photo_count", "label": f"사진 {n}장 이상", "min": n, **({"include_video": True} if video else {})}


def add_named_lines(guide: str, kept: list[dict], dropped: list[dict], blocks: list[tuple[int, int]]) -> None:
    """AI가 통째로 빠뜨린 "이름: 값" 줄을 조건으로 채워요. 같은 값을 이미 맡은 조건이 있으면 두지 않아요."""
    lines = _guide_lines(guide)
    spans = other_review_spans(lines)
    taken = taken_lines(guide, kept, dropped, blocks)
    other = False                                # "[클립 등록 안내]"처럼 블로그 글이 아닌 콘텐츠를 말하는 칸의 안인지
    for ln in lines:
        if ln[2][0] in "[【<■●▶◆" and not NAMED_LINE.match(_bare(ln[2])):
            other = bool(OTHER_POST.search(ln[2])) and not BLOG_WORD.search(ln[2])
        one = named_line(ln[2]) if len(ln[2]) <= MAX_QUOTE and not other and not taken(*ln) and not _not_blog(lines, spans, ln[0]) else None
        if not one:
            continue
        same = [c["params"] for c in kept if c["type"] == one["type"] and c["countable"]]
        key = next((k for k in ("keywords", "tags") if k in one), None)
        if set(one[key]) <= {w for p in same for w in p.get(key) or []} if key else any(not p.get("subject") and not p.get("gif") for p in same):
            continue
        kept.append(_rule(guide, ln, one))


# ── 안전망 (2026-12-17 카티 결정) ──
# 위의 규칙으로도 못 정한 요구 줄: 조건으로 만들지 않고 "직접 확인할 가이드 항목"으로만 띄워요 (점검에서는 늘 판단 보류, AI에도 묻지 않아요).
# 글·사진 이야기를 하면서 하라거나 하지 말라는 말이 든 줄만이에요. 선택 줄, 원고 밖의 줄, 장점 목록, 칸 제목, 기준 없는 당부는 빼요.
LEFT_ASK = re.compile(rf"{REQUEST}|요청\s*드|필수|금지|불가|말아|마세요|말\s*것|삼가|지양|않도록|안\s*(?:돼|되|됩)|해야|반드시|꼭"
                      r"|(?:촬영|작성|첨부|삽입|기재|언급|포함|소개|강조|표기|사용|노출|넣기|하기|할\s*것)\s*[.!~]*$")
LEFT_POST = re.compile(r"글|본문|제목|포스팅|원고|콘텐츠|컨텐츠|문구|표현|내용|언급|강조|어필|녹여|담아|요약|기재|사진|촬영|영상|움짤|이미지|[가-힣\s]컷|키워드|태그|링크|지도|모자이크|보정|배열|노출|리뷰|후기|소개|주소|단어|용어|표기|연출|모습|장면|점\s*+(?:(?:을|도)\s*+)?추가")
LEFT_WRITE = re.compile(rf"(?:내용|점|문장|글|본문|포스팅|특징|장점)\S{{0,2}}\s*(?:꼭\s*|반드시\s*|함께\s*|자연스럽게\s*)?(?:넣|적|써|담|녹|언급|강조|소개|설명|기재|추가|안내|어필)"
                        rf"|(?:소개|언급|강조|어필|설명)\s*(?:해\s*)?{REQUEST}"
                        rf"|(?:본문|하단|상단|이미지|사진)[^\n]*(?:기재|기입|작성|적어)\s*(?:해\s*)?{REQUEST}")                  # 글에 적으라는 말이 분명하면, 예약·구매 같은 낱말이 있어도 원고 밖의 줄이 아니에요
LEFT_OUT = re.compile(r"신청|지원|선정|당첨|선발|예약|방문\s*(?:전|시|일|날|후|기간|가능|인원|\d)|결제|구매|주문|쿠폰|체험단(?:분|입|원|은|이)|체험권|체험\s*(?:기간|가능|불가|후|시|일)|영수증|방문자|연락|문의|전화|취소|양해|동의|기간|기한|마감|제출|(?<!사진 )(?<!영상 )(?:등록|업로드)"
                      r"|이용\s*(?:시|후|불가|가능|안내|부탁|방법|권|약관)|포장\s*(?:불가|가능|주문)|양도|[패페]널티|영업\s*(?:시간|일)|수정\s*(?:요청|부탁|될|이|을)|삭제|비공개|유지\s*(?:해|부탁|필수|기간)|캡[처쳐]|클립|릴스|인스타|페이스북|SNS|활용\s*(?:될|되|가능)|2차|부담|환불|환급|지급|배송|교환|반품|포인트|알림|[가-힣\s]찜|위젯|섭취\s*(?:시|후|방법)|피부\s*(?:에\s*)?(?:이상|트러블|반응)|사용해\s*보|URL을\s*확인|미션이\s*지켜|홍보\s*(?:용|목적)|마케팅|협찬|대가성|공정위|광고\s*(?:문구|표)|\d\s*인(?![가-힣])", re.I)
LEFT_POINTS = re.compile(r"(?:본문|제목|글|태그)\S{0,3}\s*(?:\S+\s+){0,2}(?:넣|포함|기재|추가)")      # "본문에 자연스럽게 넣어 주세요": 무엇인지는 위의 키워드 칸이 말했어요
LEFT_VAGUE = re.compile(r"(?:참고|확인|준수|숙지|감사)[^\n]{0,12}$|(?:참고|확인)\s*(?:후|하여|하시|해서|될|되)|자세한\s*(?:내용|사항|안내)|정성|(?<!작)성의|성실|꼼꼼|넉넉|많이|풍부|충분|책임감|멋진|예쁜\s*(?:글|리뷰|포스팅)"
                        r"|솔직(?:하게|한|히)\s*(?:리뷰|후기|글|포스팅|작성|써|적어)|자연스러운\s*(?:리뷰|후기|글)|긍정적인|지켜\s*주|권장|추천\s*(?:드|합|해\s*드|입니다)|좋아요|좋습니다|좋을\s*것|더\s*좋|가능합니다|가능해요|주셔도|하셔도|예시|예\s*[:：)]|^\W*ex", re.I)
LEFT_HEAD = re.compile(r"(?:가이드(?:라인)?|안내|사항|미션|포인트|내용|정보|소개|작성|목록|항목|방법|서비스|이미지|요청|설명|컷|구성|후기|리뷰|과정|\(중요\)|\(필수\))\s*[\])】>★☆*:：!~]*$")
LEFT_TOPICS = (                  # 그 종류의 조건이 이미 있으면, 같은 것을 다시 말한 줄은 띄우지 않아요
    (re.compile(r"지도|플레이스"), ("map",)), (re.compile(r"링크|URL|주소", re.I), ("link",)), (re.compile(r"영상|움짤|GIF", re.I), ("video_count",)),
    (re.compile(r"태그"), ("hashtag",)), (re.compile(r"키워드"), ("title_keyword", "keyword_count")), (re.compile(r"키워드[^\n]*제목|제목[^\n]*키워드"), ("title_keyword",)), (re.compile(r"글자|텍스트|\d\s*자\s*이상"), ("length",)),
    (re.compile(r"\d\s*(?:장|컷)"), ("photo_count",)), (re.compile(r"배너"), ("disclosure",)))
LEFT_LEAST, LEFT_MOST = 8, 10    # 띄어쓰기 빼고 이보다 짧은 줄은 칸 이름이에요 ("지도 첨부"처럼 LEFT_TOPICS의 말이 든 줄은 짧아도 봐요). 한 가이드에 이만큼까지만 띄워요 (우리 기준)


def unclear_ask(text: str) -> bool:
    """이 줄의 글자만 보고: 글이나 사진에 무엇을 하라거나 하지 말라는 요구인지. 선택 줄, 원고 밖의 줄, 칸 이름, 기준 없는 당부는 아니에요."""
    long_enough = len(_flat(_bare(text))[0]) >= LEFT_LEAST or any(p.search(text) for p, _ in LEFT_TOPICS)
    return bool(len(text) <= MAX_QUOTE and long_enough and LEFT_ASK.search(text) and LEFT_POST.search(text)
                and (LEFT_WRITE.search(text) or not LEFT_OUT.search(text))
                and not any(p.search(text) for p in (LEFT_VAGUE, LEFT_HEAD, OPTIONAL, OUTSIDE_LINE, PENALTY, VAGUE_LINE)))


def add_left_lines(guide: str, kept: list[dict], dropped: list[dict], blocks: list[tuple[int, int]]) -> None:
    """어떤 조건에도 안 잡힌 요구 줄을 "직접 확인할 가이드 항목"으로 띄워요."""
    lines = _guide_lines(guide)
    spans = other_review_spans(lines)
    ban = [(q["start"], q["end"]) for q in ai_ban(guide, kept)["quotes"]]
    taken = taken_lines(guide, kept, dropped, [*blocks, *ban])
    has = {c["type"] for c in kept}
    has |= {"video_count"} if any(c["params"].get("gif") or c["params"].get("include_video") for c in kept) else set()
    has |= {"disclosure"} if any(c["params"].get("banner") for c in kept) else set()
    selling, left = False, 0                 # selling: 장점 목록 칸의 안인지
    for i, ln in enumerate(lines):
        text = ln[2]
        if not ROW_MARK.match(text):
            selling = bool(FEATURE_HEAD.fullmatch(text.strip("[]【】<>#*: ")))
        if left >= LEFT_MOST or len(kept) >= MAX_CONDITIONS:
            break
        if re.search(r"개인\s*정보", text) and any(re.search(r"개인\s*정보|가림|가리", c["label"]) for c in kept):
            continue
        if not unclear_ask(text) or taken(*ln) or _not_blog(lines, spans, ln[0]) or selling and not re.search(REQUEST, text):
            continue
        topics = [kinds for pattern, kinds in LEFT_TOPICS if pattern.search(text)]
        if topics and all(has & set(kinds) for kinds in topics):
            continue                         # 같은 종류의 조건이 이미 있어요
        if len(text) <= HEAD_MAX and LEFT_POINTS.match(_bare(text)) and has & {"title_keyword", "keyword_count", "hashtag"}:
            continue
        under = any(taken(*row) for row in lines[i + 1:i + 4])
        if title_line(lines, i, taken) or under and HEAD_ASK.search(text) and not re.search(r"위\s*(?:내용|사항)", text):
            continue                         # 아래 줄들을 이미 맡은 제목 줄·안내 줄
        left += 1
        kept.append(_rule(guide, ln, {"type": "judgment", "label": NOTICE_LABEL, "question": NOTICE_QUESTION}))
        kept[-1]["params"]["unverified"] = True


# ── 키워드 줄 ──
QUOTED = r"['\"‘’“”]([^'\"‘’“”\n]{2,30})['\"‘’“”]"
QUOTED_KEYWORDS = re.compile(rf"(?P<a>{QUOTED}(?:\s*+(?:(?:와|과|,|및)\s*+)?{QUOTED}){{0,9}})\s*+(?:이?라는\s*+)?(?:키워드)?(?:를|을)\s*+(?:(?:(?:본문|글)에|자연스럽게|꼭|모두|중심으로)\s*+)*(?:넣어|녹여|포함)")
KEYWORD_PLACE = re.compile(r"키워드|검색어|업체명|매장명|상호|상품명|제품명")
TIMES = re.compile(r"(?<!\d)(?P<n>\d++)\s*+(?:회|번)")
TITLE_INTO_BODY = re.compile(r"제목을\s*(?:본문|내용)")          # "키워드로 만든 제목을 본문에 넣어 주세요": 본문에 넣을 것은 키워드가 아니라 제목이에요


def keyword_list(kept: list[dict]) -> list[str]:
    """가이드의 키워드 목록: 코드가 읽은 칸의 것, 없으면 AI가 옮긴 제목·본문 키워드 가운데 가장 긴 것."""
    lists = [(c.get("source") == "rule", len(c["params"]["keywords"]), c["params"]["keywords"]) for c in kept
             if c["type"] in ("title_keyword", "keyword_count") and c["params"].get("keywords")
             and not any(KEYWORD_PLACE.search(k) for k in c["params"]["keywords"])]
    return max(lists, key=lambda x: x[:2])[2] if lists else []


ALL_KEYWORD_TAGS = re.compile(r"태그[^\n]{0,15}키워드[^\n]{0,6}(?:모두|전부)|키워드[^\n]{0,6}(?:모두|전부)[^\n]{0,12}태그")


# 값 자리에 "키워드"라는 말만 옮긴 것 ("키워드와 가게 이름을 제목에 …"). 글자 그대로 "키워드"를 넣으라는 뜻이 아니에요 (2026-12-22)
KEYWORD_SLOT = re.compile(r"(?:(?:제목|본문|메인|서브|핵심|필수|지정|개별|선정)\s*+)?키워드")
LISTLESS_TITLE = "제목에 키워드 넣기"


def drop_keyword_slots(kept: list[dict], dropped: list[dict]) -> None:
    for c in [c for c in kept if c["type"] in ("title_keyword", "keyword_count") and c.get("source") != "rule"]:
        words = [w for w in c["params"].get("keywords") or [] if not KEYWORD_SLOT.fullmatch(w.strip())]
        if words and len(words) < len(c["params"]["keywords"]):
            c["params"].update(keywords=words, **({"pick": "any"} if len(words) == 1 else {}))


def add_listless(guide: str, kept: list[dict], dropped: list[dict], ln: tuple) -> None:
    """키워드 목록 없이 제목·본문에 N번 쓰라고만 한 줄 (2026-12-22). 어떤 키워드인지는 블로거만 알아요 (선정 뒤에 받아요):
    제목은 직접 확인할 것으로, 본문은 블로거가 적은 키워드를 세는 조건으로 둬요."""
    text = ln[2]
    for c in [c for c in _cited(kept, ln) if c.get("source") != "rule" and c["type"] in ("title_keyword", "keyword_count")
              and all(KEYWORD_SLOT.fullmatch(w.strip()) for w in c["params"].get("keywords") or [])]:
        _drop(kept, dropped, c, DUPLICATE, "키워드 목록이 가이드에 없어요")
    # 제목과 본문을 같이 말한 줄에서만, 가이드가 키워드를 어디에도 적어 두지 않았을 때만 만들어요 (칸 이름 "키워드"나 "키워드: …"가 있으면 목록이 있어요)
    if "제목" not in text or re.search(r"[\"'“‘「『]", text) or any(KEYWORD_SLOT.fullmatch(_bare(t).split(":")[0].strip(" []")) for _, _, t in _guide_lines(guide)):
        return
    body = re.search(r"본문|내용", text)
    n = next((int(m["n"]) for m in TIMES.finditer(text, body.start()) if 1 <= int(m["n"]) <= 50 and not _soft(text, m)), None) if body else None
    if not n:
        return
    if not any(c["label"] == LISTLESS_TITLE or c["params"].get("free") and c["params"].get("scope") == "title_and_body" for c in kept):      # 제목까지 세는 조건이 이미 있으면 겹쳐요
        kept.append(_rule(guide, ln, {"type": "judgment", "label": LISTLESS_TITLE, "question": "제목에 안내받은 키워드를 넣었는가"}))
    if not any(c["params"].get("free") for c in kept):
        kept.append(_rule(guide, ln, {"type": "keyword_count", "label": f"본문 키워드 {n}번 이상", "min": n, "free": True, "scope": "body"}))


def fix_keywords(guide: str, kept: list[dict], dropped: list[dict], name: str | None = None) -> None:
    """키워드를 가리키기만 하는 줄("키워드와 매장 이름을 제목과 본문에 5번씩")과 따옴표로 묶은 키워드 줄 (2026-12-17).
    AI가 목록을 못 옮겨 버렸거나, 제목 쪽만 내고 본문 쪽을 빠뜨린 것을 가이드의 키워드 목록으로 채워요."""
    lines = _guide_lines(guide)
    spans = other_review_spans(lines)
    drop_keyword_slots(kept, dropped)
    words = keyword_list([c for c in kept if not (name and c["params"].get("keywords") == [name] and c.get("source") != "rule")])      # 가게 이름 하나는 키워드 목록이 아니에요
    for ln in lines:
        text = ln[2]
        if len(text) > MAX_QUOTE or _not_blog(lines, spans, ln[0]):
            continue
        here = _cited(kept, ln)
        for c in here if words and ALL_KEYWORD_TAGS.search(text) and not re.search(r"#(?!해시|태그)[^\s#]{2,}", text) else ():
            own = ["#" + re.sub(r"\s+", "", w.lstrip("#")) for w in words]
            if c["type"] == "hashtag" and c.get("source") != "rule" and set(c["params"]["tags"]) > set(own) and all(t in guide for t in set(c["params"]["tags"]) - set(own)):
                c["params"]["tags"] = own                        # 다른 줄의 "#태그"까지 섞어 옮긴 것: 이 줄은 키워드만 말해요
        m = QUOTED_KEYWORDS.search(text)
        if m and "제목" not in text and not phrases.DISCLOSURE_TERMS[0] in text and ("키워드" in text or m["a"].count("'") + m["a"].count("‘") >= 1):
            quoted = list(dict.fromkeys(w.strip() for w in re.findall(QUOTED, m["a"]) if w.strip() not in (",", "와", "과")))
            each = [c for c in here if c["type"] == "keyword_count" and c.get("source") != "rule" and len(c["params"]["keywords"]) == 1]
            if len(each) > 1 and len({c["params"]["min"] for c in each}) == 1 and {c["params"]["keywords"][0] for c in each} == set(quoted):
                each[0]["params"].update(keywords=quoted, pick="each")       # 낱말마다 따로 낸 것은 한 줄의 조건 하나예요
                for c in each[1:]:
                    _drop(kept, dropped, c, DUPLICATE, "같은 줄의 키워드라 하나로 합쳤어요")
            if quoted and not any(c["type"] == "keyword_count" for c in here):
                for c in [c for c in here if c["type"] == "title_keyword" and c.get("source") != "rule"]:
                    _drop(kept, dropped, c, DUPLICATE, "본문에 넣을 키워드 줄이에요")
                for c in [c for c in here if c["type"] == "required_phrase" or ai_judgment(c) and "키워드" in c["label"] and len(text) - len(m.group()) < 20]:
                    _drop(kept, dropped, c, DUPLICATE, "본문에 넣을 키워드 줄이에요")
                kept.append(_rule(guide, ln, {"type": "keyword_count", "label": "본문에 정해진 키워드 넣기", "keywords": quoted, "min": 1,
                                              "pick": "any" if CHOOSE.search(text) else "each", "scope": "body"}))
            continue
        if not words and "키워드" in text and re.search(r"넣|포함|기재|언급", text) and not re.search(r"금지|않|마세요|위반", text):
            add_listless(guide, kept, dropped, ln)
        if not words or "키워드" not in text or not re.search(r"넣|포함|입력|기재|삽입|추가|태그", text) or _soft(text, re.search("키워드", text)) or re.search(r"금지|않|마세요|위반", text):
            continue
        for c in [c for c in here if c.get("source") != "rule" and c["type"] in ("title_keyword", "keyword_count") and c["params"].get("keywords")]:
            if all(KEYWORD_PLACE.search(k) for k in c["params"]["keywords"]):
                c["params"]["keywords"] = words                      # "업체명"만 옮긴 것: 이름은 add_title_name이 따로 봐요
        body = None if TITLE_INTO_BODY.search(text) else re.search(r"본문|내용", text)
        n = next((int(m["n"]) for m in TIMES.finditer(text, body.start()) if 1 <= int(m["n"]) <= 50), None) if body else None
        counted = [c for c in kept if c["type"] == "keyword_count" and c["params"].get("scope") != "title"]
        if body and "포스팅 내용" not in text and not any(c in here for c in counted) and (n and not any(c["params"]["min"] == n for c in counted) or not counted):
            kept.append(_rule(guide, ln, {"type": "keyword_count", "label": f"본문 키워드 {n or 1}번 이상", "keywords": words, "min": n or 1, "scope": "body", "pick": body_rule(text, words)}))
            kept[-1]["params"].pop("needs_review", None)
            here = _cited(kept, ln)
        many = next((c for c in _cited(kept, ln) if c["type"] == "keyword_count" and c["params"]["min"] > 1 and c["params"]["keywords"] == words), None)
        once = next((c for c in kept if c.get("source") == "rule" and c["type"] == "keyword_count" and c["params"]["min"] == 1 and c["params"]["keywords"] == words), None)
        if many and once:                                        # 키워드 칸(횟수 말 없음)과 횟수를 말한 줄은 같은 조건이에요
            kept.remove(once)
            many.setdefault("extra_quotes", []).append(once["guide_quote"])
        if re.search(r"제목", text) and body and not any(c["type"] == "title_keyword" for c in kept):
            kept.append(_rule(guide, ln, {"type": "title_keyword", "label": "제목에 키워드", "keywords": words, "pick": title_rule(text, words)[1]}))
        if re.search(r"#?태그\s*+(?:(?:영역|입력란|칸)\s*+)?에|키워드를?\s*+태그", text) and not any(c["type"] == "hashtag" for c in kept):
            kept.append(_rule(guide, ln, {"type": "hashtag", "label": "태그에 키워드 넣기", "tags": [w.lstrip("#") for w in words], "pick": "any" if CHOOSE.search(text) else "each"}))


TITLE_QUOTED = re.compile(rf"제목에(?:는|도)?\s*{QUOTED}[^.\n]{{0,30}}?(?:넣어|포함|기재|적어)")


def add_title_quoted(guide: str, kept: list[dict]) -> None:
    """"제목에는 '무언가'를 넣어 주세요"를 AI가 빠뜨렸으면 제목 키워드로 (2026-12-17)."""
    for ln in _guide_lines(guide):
        m = TITLE_QUOTED.search(ln[2]) if len(ln[2]) <= MAX_QUOTE else None
        if m and not re.search(TOLD_NOT, ln[2][m.start():m.end() + 8]) and not any(c["type"] in ("title_keyword", "required_phrase", "exact_phrase", "judgment") and "제목" in c["label"] + ln[2] for c in _cited(kept, ln)):
            kept.append(_rule(guide, ln, {"type": "title_keyword", "label": "제목에 꼭 넣을 말", "keywords": [m.group(1)], "pick": "any"}))


def fix_kinds(guide: str, kept: list[dict], dropped: list[dict]) -> None:
    """종류가 어긋난 AI 조건 (2026-12-17): 적으라는 표기는 꼭 넣을 문구, 보기로 든 문구는 적을 내용, "#협찬"은 협찬 표시예요."""
    lines = _guide_lines(guide)
    for c in [c for c in kept if c.get("source") != "rule"]:
        p, line = c["params"], _line_of(lines, c["guide_quote"]["start"])
        if c["type"] == "exact_phrase" and p.get("allowed") and not p.get("forbidden") and not CONDITIONAL.search(line) and re.search(r"(?:옮겨\s*)?(?:적어|넣어)\s*주", line):
            c.update(type="required_phrase", params={"phrase": p["allowed"], "scope": p.get("scope", "body")})
        elif c["type"] == "required_phrase" and (at := line.find(p["phrase"])) >= 0 and EXAMPLE_AFTER.match(line[at + len(p["phrase"]):]) and not any(w in p["phrase"] for w in phrases.DISCLOSURE_TERMS):
            c.update(type="judgment", countable=False, params={"question": f"글에 이 내용을 적었는가: {_bare(line)}"[:MAX_QUOTE]})
        elif c["type"] == "required_phrase" and "링크" in p["phrase"] and re.search(r"링크[^\n]{0,12}(?:첨부|삽입|포함|넣어)", line):
            if any(k["type"] == "link" for k in kept):
                _drop(kept, dropped, c, DUPLICATE, "링크 조건이 이미 있어요")
            else:
                c.update(type="link", countable=True, params={"min": 1, "url": None})
        elif c["type"] == "hashtag" and p.get("tags") and all(tag.lstrip("#") in ("협찬", "광고", "제공") for tag in p["tags"]):
            said = next((k for k in kept if k["type"] == "disclosure"), None)
            if said and said["params"].get("phrase"):
                _drop(kept, dropped, c, DUPLICATE, "협찬 표시가 이미 있어요")
            elif said:
                said["params"]["phrase"] = p["tags"][0]
                _drop(kept, dropped, c, DUPLICATE, "협찬 표시에 합쳤어요")
            else:
                c.update(type="disclosure", params={"phrase": p["tags"][0], "position": "top" if TOP_PLACE.search(line) else None})
        elif c["type"] == "banned_terms" and (re.search(r"(?:촬영|사진|컷)\s*+(?:(?:은|는)\s*+)?(?:금지|불가)|촬영하지\s*(?:말|않)", line) or HIDE_LINE.search(c["guide_quote"]["text"])):
            c.update(type="judgment", countable=False, params={"question": f"이 사진이 없는가: {_bare(line)}"[:MAX_NOTE], "about": "photo"})
        elif c["type"] == "banned_terms" and _ban_span(line, False):
            _drop(kept, dropped, c, DUPLICATE, "생성형 AI를 막은 줄이에요 (ai_ban이 봐요)")


# 장점만 적힌 칸: 이 제목 아래의 요청 말 없는 글머리 줄을 AI가 조건으로 내면 버려요 (2026-12-17)
FEATURE_HEAD = re.compile(r"(?:(?:제품|상품|메뉴|매장|서비스)\s*)?(?:특징|장점|특장점|효능|성분)")


def drop_feature_lines(guide: str, kept: list[dict], dropped: list[dict]) -> None:
    under, spans = False, []
    for s, e, text in _guide_lines(guide):
        if not ROW_MARK.match(text):
            under = bool(FEATURE_HEAD.fullmatch(text.strip("[]【】<>#*: ")))
        elif under and not REQUEST_WORDS.search(text) and not MISSION_END.search(text):
            spans.append((s, e))
    for c in [c for c in kept if ai_judgment(c) and any(s <= c["guide_quote"]["start"] < e for s, e in spans)]:
        _drop(kept, dropped, c, FEATURE_LINE, "제품 장점만 적힌 줄이에요")


def rescue_phrases(guide: str, kept: list[dict], dropped: list[dict]) -> None:
    """AI가 줄의 내용을 "꼭 넣을 문구"나 "표기"로 냈는데 문구가 비었거나 원문과 달라 버린 것 (2026-12-17). 인용한 줄은 진짜라서,
    "다시 읽어 주세요" 안내 대신 그 줄의 내용을 적었는지 보는 글 조건으로 남겨요. 물음에는 가이드 줄만 실어요 (AI가 쓴 글자는 싣지 않아요)."""
    lines = _guide_lines(guide)
    spans = other_review_spans(lines)
    for d in [d for d in dropped if d["code"] in (VALUE_NOT_IN_GUIDE, SCHEMA_INVALID) and d.get("type") in ("required_phrase", "exact_phrase")]:
        found = find_quote(guide, d.get("quote") or "")
        ln = found and next((ln for ln in lines if ln[0] <= found[0] < ln[1]), None)
        if ln and photo_ask(ln[2]) and len(ln[2]) <= MAX_QUOTE and not _not_blog(lines, spans, ln[0]) and not _cited(kept, ln):
            dropped.remove(d)
            kept.append(_rule(guide, ln, shot_item(ln[2])))       # "가게 앞 사진을 꼭 넣어": 넣을 문구가 아니라 찍을 사진이에요
            kept[-1]["params"]["about"] = "photo"
            continue
        if (not ln or len(ln[2]) > MAX_QUOTE or not POST_ASK.search(ln[2]) and not CONVEY_END.search(ln[2]) and not MISSION_END.search(ln[2]) or _disclosure_ask(ln[2])
                or _not_blog(lines, spans, ln[0]) or RESCUE_NOT.search(ln[2]) or any(c["guide_quote"]["start"] < found[1] and found[0] < c["guide_quote"]["end"] for c in kept)):
            continue
        said = " ".join(guide[found[0]:found[1]].split())
        dropped.remove(d)
        kept.append({"id": "", "type": "judgment", "label": ROW_MARK.sub("", said)[:40], "countable": False,
                     "params": {"question": f"글에 이 내용을 적었는가: {ROW_MARK.sub('', said)}"[:MAX_QUOTE]},
                     "guide_quote": {"text": guide[found[0]:found[1]], "start": found[0], "end": found[1]}})


RESCUE_NOT = re.compile(r"제목|키워드|띄어쓰기|예약\s*(?:시|문의)|링크|금지|마세요|말아|신청|동의")


# 제목에 넣으라는 말 (2026-12-17): 키워드 칸이나 "제목에 … 넣어 주세요" 같은 말. 이런 말이 하나도 없는 가이드의 제목 키워드는
# AI가 글 제목 예시에서 골라낸 것이라 버려요. "제목 예시"라는 말은 넣으라는 말이 아니에요
TITLE_ASK = re.compile(r"키워드|검색어|(?:제목|타이틀)(?!\s*(?:예시|예\s*[:：)]))")
TITLE_SAMPLE = re.compile(r"(?:예시|참고|샘플)\s*(?:제목|타이틀)")


def drop_made_title_keywords(guide: str, kept: list[dict], dropped: list[dict]) -> None:
    if TITLE_ASK.search(TITLE_SAMPLE.sub("", guide)):
        return
    for c in [c for c in kept if c.get("source") != "rule" and (c["type"] == "title_keyword" or (c["type"] == "keyword_count" and c["params"].get("scope") == "title"))]:
        _drop(kept, dropped, c, NO_TITLE_ASK, "가이드에 키워드 칸도 제목에 넣으라는 말도 없어요")


# 문구 자체가 블로거에게 하는 부탁인지: "준비물과 걸린 시간을 적어 주세요" (2026-12-22). 그대로 넣을 글이 아니에요.
# 단추를 누르라는 말("알림 단추를 눌러 주세요")도 같아요 (2026-12-22 카티 결정). 줄이나 바로 윗줄이 문구라고 했으면 그대로 넣을 문구예요.
# ponytail: 쓰라는 동사와 누르라는 동사만 봐요 (우리 기준). "남겨 주세요" 같은 다른 말은 문구로 둬요
WRITE_PLEA = re.compile(r"(?:적어|써|눌러|(?:기재|기입|작성|서술|클릭|터치)\s*+해?+)\s*+(?:주세요|주십시오|주시면[^\n]{0,12}|주시길[^\n]{0,8}|부탁[^\n]{0,10})[.!~\s]*$")


def conveyed_lines(guide: str, kept: list[dict]) -> None:
    lines = _guide_lines(guide)
    for c in kept:
        phrase = c["params"].get("phrase") or "" if c["type"] == "required_phrase" else ""
        line = _line_of(lines, c["guide_quote"]["start"]) or c["guide_quote"]["text"] if phrase else ""
        at = line.find(phrase) if phrase else -1
        if (at >= 0 and c.get("source") != "rule" and c["params"].get("scope") != "title" and not WRITE_VERBATIM.search(line)
                and not any(t in phrase for t in (*phrases.DISCLOSURE_TERMS, *phrases.UNCLEAR_TERMS)) and (at == 0 or line[at - 1] not in QUOTES)
                and WRITE_ABOUT.match(line[at + len(phrase):])):
            c.update(type="judgment", countable=False, label=f"본문에 적을 내용: {phrase}"[:40],
                     params={"question": f"글에 이 내용을 적었는가: {phrase}"[:120]})
            continue
        if (at >= 0 and c.get("source") != "rule" and c["params"].get("scope") != "title" and WRITE_PLEA.search(phrase) and not WRITE_VERBATIM.search(line)
                and not WRITE_VERBATIM.search(next((t for _, end, t in reversed(lines) if end <= c["guide_quote"]["start"] and t.strip()), ""))
                and not any(t in phrase for t in (*phrases.DISCLOSURE_TERMS, *phrases.UNCLEAR_TERMS)) and (at == 0 or line[at - 1] not in QUOTES)):
            c.update(type="judgment", countable=False, params={"question": f"글에 이 내용을 적었는가: {phrase}"[:120]})
            continue
        if c["type"] != "required_phrase" or c.get("source") == "rule" or c["params"].get("scope") == "title":
            continue
        phrase = c["params"].get("phrase") or ""
        line = _line_of(lines, c["guide_quote"]["start"]) or c["guide_quote"]["text"]
        at = line.find(phrase) if phrase else -1
        tells = CONVEY.match(line[at + len(phrase):]) if at >= 0 else CONVEY_END.search(line)
        if tells and not CONVEY_WORDS.search(line):
            c.update(type="judgment", countable=False, params={"question": f"글에 이 내용이 드러나 있는가: {phrase or line}"[:120]})


# ── 가이드 안에서 말이 다른 곳 (10단계): 하나를 고르지 않고 "확인해 주세요"로 보여 줘요 ──
CONFLICT = phrases.CONFLICT
MISSION_LINK = re.compile(r"링크.{0,20}(필수|삽입|넣어|첨부|포함)")
DELIVERY = re.compile(r"배송형|택배|배송")
MAP_LINE = re.compile(r"지도\s*(위치\s*)?링크")


def contradictions(guide: str, lines: list, form: str | None, found: list) -> list:
    out = []
    chip_link = any(rc["type"] == "link" and not rc.get("url") for rc, _, _ in found)    # 요약 칩의 "링크 삽입"
    if form == "revu" and not chip_link:
        hit = next((ln for ln in lines if MISSION_LINK.search(ln[2]) or URL_LINE.fullmatch(ln[2])), None)
        if hit:
            out.append(({"type": "judgment", "label": f"{CONFLICT}: 링크",
                         "question": "가이드에 링크를 넣으라는 곳과 링크가 없는 곳이 같이 있어요. 가이드를 확인해 주세요"}, hit, (0, 0)))
    for rc, _, _ in found if form in ("revu", "gangnam") else []:
        if rc["type"] != "title_keyword":
            continue
        for k in rc["keywords"]:
            if " " in k or len(k) < 3:
                continue
            spaced = re.compile(r"\s*".join(map(re.escape, k)))
            other = next((ln for ln in lines for m in spaced.finditer(ln[2]) if " " in m.group()), None)
            if other:
                out.append(({"type": "judgment", "label": f"{CONFLICT}: 키워드 띄어쓰기",
                             "question": f"\"{k[:30]}\"의 띄어쓰기가 가이드 안에서 서로 달라요. 가이드를 확인해 주세요"},
                            other, (0, 0)))
                break
    if form == "gangnam" and DELIVERY.search(guide):
        hit = next((ln for ln in lines if MAP_LINE.search(ln[2])), None)
        if hit:
            out.append(({"type": "judgment", "label": f"{CONFLICT}: 지도",
                         "question": "배송 캠페인인데 지도를 넣으라는 말이 있어요. 가이드를 확인해 주세요"}, hit, (0, 0)))
    return out


# 사진 장수 범위 "15~20장", "15-20장" → 셀 수 있는 사진 조건에 상한(max)을 넣어요. 같은 줄에 "영상"이 있으면 동영상도 장수에 넣어요
PHOTO_RANGE = re.compile(r"(?<!\d)(?P<lo>\d++)\s*+(?:장\s*+)?[~∼〜\-]\s*+(?P<hi>\d++)\s*+장")


def apply_photo_range(guide: str, kept: list[dict]) -> None:
    for start, end, text in _guide_lines(guide):
        m = PHOTO_RANGE.search(text)
        said = limits.read(text).get("photo_count")
        if not m or int(m["hi"]) < int(m["lo"]) or not said or not said.sure or said.soft:      # "메뉴 사진 2~3장", "사진 1~2장 사이에 글"은 글 전체의 장수가 아니에요 (2026-12-29)
            continue
        lo, hi = int(m["lo"]), int(m["hi"])
        for c in kept:
            p = c["params"]
            if c["type"] == "photo_count" and c["countable"] and "max" not in p and not p.get("gif") and p.get("min", 0) <= lo:   # 움짤 조건은 사진 장수 범위가 아니에요
                p.update({"min": lo, "max": hi})
                if "영상" in text:
                    p["include_video"] = True
                c["label"] = f"사진 {lo}~{hi}장" + (" (동영상 포함)" if p.get("include_video") else "")
                if (start, end) != (c["guide_quote"]["start"], c["guide_quote"]["end"]):
                    c.setdefault("extra_quotes", []).append({"text": text, "start": start, "end": end})
                    c["extra_quotes"].sort(key=lambda q: q["start"])
        return                                   # 가이드의 첫 범위 하나만 써요


# ── 최소·최대 (2026-12-29 카티 결정) ──
# AI는 최소만 답해서 "3~5회"의 위쪽 숫자가 사라지고, "20장 이하"는 글로 볼 조건으로 왔어요. 인용한 가이드 줄을 코드가 다시 읽어요 (packages/checker/limits.py).

def _said(lines: list, c: dict) -> str:
    """조건이 인용한 가이드 줄 전체 (AI가 줄의 앞부분만 인용하기도 해요: "사진 15장 이상 (최대 50장)")."""
    spans = [c["guide_quote"], *c.get("extra_quotes", [])]
    return "\n".join(text for s, e, text in lines if any(s < q["end"] and q["start"] < e for q in spans))


def apply_limits(guide: str, kept: list[dict], dropped: list[dict]) -> None:
    """수 조건의 최소·최대를 가이드 줄로 바로잡고, 글로 볼 조건으로 온 줄이 수를 분명히 말하면 수 조건으로 바꿔요."""
    lines = _guide_lines(guide)
    rejected = reject_lines(lines)
    reject = lambda c: any(s < q["end"] and q["start"] < e for s, e in rejected for q in [c["guide_quote"], *c.get("extra_quotes", [])])
    for c in kept:
        limits.fix_count(c, _said(lines, c), reject(c))
        limits.fix_pick(c, _said(lines, c))
    known = keyword_list(kept)
    for c in [c for c in kept if c["type"] == "judgment" and c.get("source") != "rule" and not c["params"].get("banner") and not reject(c)]:
        line = _said(lines, c)
        if not line or "\n" in line or len(line) > MAX_QUOTE:
            continue
        here = lambda kind: [k for k in kept if k is not c and k["type"] == kind and k["countable"] and line in _said(lines, k).split("\n")]
        made = limits.from_judgment(line, known, body_rule)
        for new, _ in made:
            if not here(new["type"]):
                kept.append({"id": "", **new, "guide_quote": dict(c["guide_quote"])})
        asked = c["params"].get("question") or ""
        told = limits.read(asked)
        for k in kept:
            if k["countable"] and limits.kind_of(k) in limits.KINDS and line in _said(lines, k).split("\n"):
                told = {**limits.read(asked, k["type"]), **told}
        same = lambda kind, got: any(got.lo in (None, k["params"].get("min")) and got.hi in (None, k["params"].get("max")) for k in here(kind))
        bare = asked = asked.replace(line, " ").replace(c["guide_quote"]["text"], " ")
        for word in known:
            bare = bare.replace(word, " ")
        only = told and all(not limits.rest(bare, limits.read(bare, kind).get(kind, got)) and same(kind, got) for kind, got in told.items())      # 그 수만 묻는 글 조건이고, 그 수는 이미 세요
        plain = line
        for word in known:
            plain = plain.replace(word, " ")
        whole = limits.read(line, next(iter(told), None))
        left = [re.sub(r"^[자장개번회편]+$", "", limits.rest(plain, limits.read(plain, kind).get(kind, limits.Limit()))) for kind in told if kind in whole]      # 단위만 남은 것은 최소 쪽 숫자예요
        others = [k for k in kept if k is not c and _said(lines, k) == line]
        if made and all(not limits.rest(line, got) for _, got in made) or only and (left and not any(left) or len(others) > max(1, len(made))):
            _drop(kept, dropped, c, DUPLICATE, "같은 줄의 수 조건으로 바꿨어요")
    seen: dict[tuple, dict] = {}
    for c in [c for c in kept if "max" in c["params"] and c["countable"]]:      # 같은 최소·최대를 두 줄이 말하면 조건은 하나예요
        key = (c["type"], c["params"].get("min"), c["params"]["max"], bool(c["params"].get("gif")), tuple(sorted(c["params"].get("keywords") or [])), tuple(sorted(c["params"].get("tags") or [])))
        if key not in seen:
            seen[key] = c
            continue
        if c["guide_quote"] != seen[key]["guide_quote"]:
            seen[key].setdefault("extra_quotes", []).append(c["guide_quote"])
            seen[key]["extra_quotes"].sort(key=lambda q: q["start"])
        kept[:] = [k for k in kept if k is not c]
        dropped.append({"code": DUPLICATE, "reason": "같은 수 조건이 이미 있어요", "type": c["type"], "label": c["label"], "quote": c["guide_quote"]["text"]})


def reject_lines(lines: list) -> list[tuple[int, int]]:
    """"반려 기준" 같은 제목 아래의 줄들. 그 줄의 "사진 8장 미만"은 하지 말라는 말이라 방향이 거꾸로예요."""
    out, on, items, last = [], False, False, None
    for start, end, text in lines:
        item = bool(_lead(text)[0])
        if on and (items and not item or out and last and start - last > 2):      # 목록이 끝나거나 빈 줄이 나오면 그 구역도 끝이에요
            on = False
        last = end
        if text[0] in "[【<■●▶◆" or _is_head(text) and _lead(text)[0].strip() not in ITEM_MARKS or len(text) <= HEAD_MAX and limits.REJECT_HEAD.search(text) and not re.search(r"\d", _lead(text)[1]):
            on, items = bool(limits.REJECT_HEAD.search(text)) and not re.search(r"\d", _lead(text)[1]), False
        elif on:
            out.append((start, end))
            items = items or item
    return out


LIMIT_HEAD = re.compile(r"미션|조건|기준|가이드|필수")      # "15~20장"처럼 수만 적힌 줄은 이런 칸 안에서만 읽어요
LIMIT_NOT = re.compile(r"예시|[(\[]\s*선택|선택\s*(?:사항|미션|[)\]:：])|(?:^|[(\s])예\s*[:：)]|(?<![a-z])ex\s*[.:)]", re.I)


def add_limit_lines(guide: str, kept: list[dict], dropped: list[dict], blocks: list[tuple[int, int]]) -> None:
    """AI가 빠뜨린 줄 가운데 최대나 범위를 분명히 말한 줄("20장 이하", "동영상은 3개 미만"). 선택·권장·예시와 다른 SNS의 줄은 빼요."""
    lines = _guide_lines(guide)
    spans = other_review_spans(lines)
    taken = taken_lines(guide, kept, dropped, blocks)
    other, rejected = False, set(reject_lines(lines))
    for i, ln in enumerate(lines):
        text = ln[2]
        if (ln[0], ln[1]) in rejected:
            continue
        if text[0] in "[【<■●▶◆" or _is_head(text):
            other = bool(OTHER_POST.search(text)) and not BLOG_WORD.search(text)
        if other or len(text) > MAX_QUOTE or OTHER_POST.search(text) or OPTIONAL.search(text) or LIMIT_NOT.search(text) or taken(*ln) or _not_blog(lines, spans, ln[0]):
            continue
        for new, _ in limits.from_judgment(text, keyword_list(kept), body_rule):
            bare = not limits.NOUN.search(text) and not re.search(r"글|본문|원고|글자\s*(?:수|[:：])", re.sub(r"글자(?!\s*(?:수|[:：]))", "", text))
            if bare and not any(LIMIT_HEAD.search(up[2]) and len(up[2]) <= HEAD_MAX for up in lines[max(0, i - RP_MISSION_LINES):i]):
                continue
            kept.append({"id": "", **new, "source": "rule", "guide_quote": {"text": guide[ln[0]:ln[1]], "start": ln[0], "end": ln[1]}})


def apply_fixed(guide: str, kept: list[dict], dropped: list[dict], form: str | None = None) -> list[tuple[int, int]]:
    """코드가 읽은 고정 칸 조건을 AI 결과에 맞춰 넣어요. 고정 칸의 범위들을 돌려줘요.

    - AI 결과에 같은 조건(같은 종류, 같은 칸)이 없으면 코드가 만든 것을 넣어요 (source: "rule").
    - 있으면 AI 것을 쓰되, 기준값(키워드, 태그, 숫자, pick, scope)과 인용 줄은 코드가 읽은 것으로 맞춰요.
      이 칸은 모양이 정해져 있어서 needs_review는 달지 않아요.
    """
    blocks = []
    for rule, (bs, be) in read_fixed(guide, form):
        blocks.append((bs, be))
        inside = lambda q: q["start"] < be and bs < q["end"]
        same = [c for c in kept if c["type"] == rule["type"] and any(inside(q) for q in (c["guide_quote"], *c.get("extra_quotes", [])))]
        if not same or rule["params"].get("free"):      # 자율 키워드 조건은 AI 조건과 합치지 않아요
            kept.append(rule)
            continue
        mine = same[0]
        for again in same[1:]:           # 같은 칸에서 같은 종류가 두 번 나왔으면 하나만 남겨요
            kept.remove(again)
            dropped.append({"code": DUPLICATE, "reason": "같은 칸에서 같은 조건이 두 번 나왔어요", "type": again["type"],
                            "label": again["label"], "quote": again["guide_quote"]["text"]})
        mine["params"].update({k: v for k, v in rule["params"].items() if k in FIXED_VALUES})
        mine["params"].pop("needs_review", None)
        if inside(mine["guide_quote"]):
            mine["guide_quote"] = rule["guide_quote"]
    return blocks


# ── 블로그 글이 아닌 부분 가르기, 협찬 표시·글자 수 메우기 (2026-12-03 카티 결정) ─────────
# 원칙: AI가 놓친 것을 AI를 한 번 더 불러 메우지 않아요. 셀 수 있는 것은 코드가 가이드 원문에서 직접 찾아요.
# 순서: ① 블로그 글이 아닌 부분(방문 리뷰·영수증 리뷰 등)의 조건을 "원고 밖"으로 옮기고
#       ② "꼭 넣을 문구"로 나온 협찬 문구를 협찬 표시로 바로잡고
#       ③ 협찬 표시·글자 수 항목이 하나도 없을 때만 블로그 부분의 줄에서 찾아 만들어요 (source: "rule").
#          사진 수·키워드 횟수·링크는 조건이 여럿 든 줄에서만 메워요.
# 애매하면 블로그 조건으로 남겨요 (2026-12-04 카티 결정): 부분의 끝이 분명할 때만 "블로그 글이 아닌 부분"으로 봐요.
# 실제 가이드 문장은 넣지 않고 낱말로만 찾아요. 낱말과 숫자는 실제 가이드로 잰 우리 기준이에요.
OTHER_REVIEW = re.compile(r"(?:방문자?|영수증|플레이스|지도)\s*리뷰|구매평")     # ponytail: 새 이름이 나오면 낱말을 더해요 ("방문 후기"는 블로그 글에도 써서 뺐어요)
BLOG_WORD = re.compile(r"블로그|포스팅|원고|본문")
# 줄 맨 앞의 표시: 번호("1.", "2)", "①")와 글자·숫자·괄호·따옴표가 아닌 기호(-, ■, ※, 👉 …)
BULLET = re.compile(r"\d+[.)]|[①-⑳]|[^\w\s\[\](){}<>\"'“”‘’「」『』【】〈〉《》#@~]+")
ITEM_MARKS = ("-", "*", "•", "·")    # 목록 항목의 표시. 이 표시가 붙은 줄은 부분의 제목 줄로 보지 않아요
SENTENCE_TAIL = re.compile(r"[.!?]$|(?:니다|세요|어요|아요|해요|예요|에요)\)?$")
HEAD_MAX = 30                    # 제목 줄로 보는 길이
SECTION_MAX_LINES = 12           # 이 줄 수 안에 부분의 끝이 안 보이면 부분으로 보지 않아요 (애매하면 블로그 조건으로 남겨요)
# "체험단 배너"도 협찬 배너예요. "배너를 … 넣어"는 배너를 넣으라는 줄일 때만 봐요: 따옴표 안의 넣을 문장("배너에 적힌 …")은 건너뛰어요 (2026-12-20)
DISCLOSURE_ASK = re.compile(r"공정위\s*(?:문구|표기|배너)|대가성\s*(?:문구|표기)|(?:스폰서|협찬|체험단)\s*배너|배너.{0,30}(?:붙여|삽입|첨부|올려)|배너\s*필수"
                            r"|배너[를은는]?\s[^\"“”'‘’\n]{0,20}넣어"
                            r"|(?:협찬|광고)\s*(?:문구|표기|표시)")
# "협찬받은 글이라는 걸 밝히는 문장은 꼭 넣어 주세요", "광고임을 밝혀 주세요", "제공받았다는 내용을 적어 주세요" (2026-12-04 밤)
DISCLOSURE_SAY = (r"(?:협찬|광고|대가|제공\s*받|지원\s*받)[^.\n]{0,15}?(?=밝히|밝혀|명시|고지|알려|알리)"     # 하라는 말 앞에서 끝내요 ("밝히지 않아도"를 하지 말라는 줄로 보게)
                  r"|(?:협찬|광고|제공\s*받|지원\s*받)[^.\n]{0,15}?임을\s*(?=표기|표시|기재)"                          # "제공받은 체험임을 표시해 주세요" (2026-12-22)
                  r"|(?:협찬|광고|대가|제공\s*받|지원\s*받)[^.\n]{0,15}?(?:문장|문구|내용|사실)(?=[^.\n]{0,8}(?:넣|적|써|쓰|기재|포함|남겨))")
DISCLOSURE_ASK = re.compile(DISCLOSURE_ASK.pattern + "|" + DISCLOSURE_SAY)
PHRASE_ASK = re.compile(r"(?:공정위|대가성|협찬|광고)\s*(?:문구|표기|표시)(?!\s*+(?:[(\[]\s*+)?배너)|" + DISCLOSURE_SAY)       # 글자로 적으라는 말 (배너 얘기가 아닌 것)
# 대가를 받고 썼다는 문구 ("구매 금액을 돌려받는 조건으로 작성했어요", "제품을 받아 사용해 보고 쓴 글입니다"). 협찬·제공 낱말이 없어도 협찬 표시예요 (2026-12-04 밤)
# ponytail: "받아/받는/받고 … 작성/쓴" 꼴만 봐요 (우리 기준). 가이드가 넣으라고 한 문구일 때만 써요
REWARD_PHRASE = re.compile(r"받(?:아|고|은|는|았|으며|으면서)[^.!?\n]{0,20}?(?:작성|쓴|썼|씁|쓰는)")
EXAGGERATED = re.compile(r"(?:과장|과대|허위|거짓)[^\n]{0,6}광고")                        # "과장 광고 문구"는 협찬 표시 얘기가 아니에요
# 협찬 표시를 하지 말라는 줄 ("협찬 표기 없이", "광고 문구 금지", "표기하지 않으셔도"). 빠뜨리지 말라는 줄("누락 금지", "없으면 반려")은 하라는 줄이에요
TOLD_NOT = r"없이|없어도|금지|불가|불필요|피해|피하|지양|자제|삼가|필요\s*(?:없|하지\s*않)|생략(?:해도|\s*가능)|(?:안|않)\s*(?:해|써|넣어|적어|하셔|쓰셔)도|[가-힣]지\s*(?:않|말|마)"
TOLD_MUST = re.compile(r"누락|빠뜨리|빠트리|빠지|미기재|미표기|미표시|생략\s*(?:하지|금지|불가|시)|없으면|없을\s*(?:시|경우)|않으면|없이\s*[가-힣]+면|안\s*[가-힣]{1,2}면")
TOP_PLACE = re.compile(r"상단|맨\s*위|맨\s*앞|첫\s*(?:줄|부분|문단|머리)|서두")
EXAMPLE_BEFORE = re.compile(r"(?:ex|e\.g|예시|예)\s*+(?:[.:)]\s*+)?[\"“”'‘’(\[]*+\s*+$", re.I)
EXAMPLE_AFTER = re.compile(r"[\"“”'‘’)\]]*\s*(?:등|[과와]\s*같|같은|처럼)")
BANNER_ASK_LABEL = BANNER_LABEL
LENGTH_LINE = re.compile(r"(?<!\d)(?P<n>\d[\d,]*+)\s*+자\s*+이상")
SHOT_NUMBER = re.compile(r"(?<!\d)(?P<n>\d++)\s*+(?:장|개|컷)")
LENGTH_NUMBER = re.compile(r"(?<!\d)(?P<n>\d[\d,]*+)\s*+자")       # AI가 낸 글자 수 항목의 숫자를 그 줄에서 찾을 때 ("1,500자 권장"처럼 "이상"이 없어도 돼요)
SPACES = ((re.compile(r"(?:공백|띄어쓰기)\s*+(?:[을를은는]\s*+)?(?:제외|빼고|미포함)"), "no"), (re.compile(r"(?:공백|띄어쓰기)\s*+(?:[을를은는]\s*+)?포함"), "yes"))
LENGTH_FILL_MIN = 300            # 이보다 작은 "N자 이상"은 한 줄 평 같은 다른 글의 숫자일 수 있어서 만들지 않아요 (우리 기준)
SOFT = re.compile(r"권장|권고|추천|권해|가급적|되도록|가능하면|좋겠|강제[는가]?\s*아니|강제[는가]?\s*아닙|필수[는가]?\s*아니|필수[는가]?\s*아닙"
                  r"|쯤|정도|내외|안팎|가량|좋아요|좋습니다|좋을\s*것|정해진\s*(?:건|것은?|게)\s*없|정해\s*두지\s*않|자유|상관\s*없")      # 꼭 지킬 숫자가 아니라는 말
SOFT_NEAR = 20                   # 숫자 앞에서 보는 길이
SOFT_FAR = 40                    # 숫자 뒤에서 보는 길이 (다른 숫자, 문장 끝, 쉼표에서 멈춰요. 2026-12-04 밤에 20에서 넓혔어요)
FIRM = re.compile(r"필수(?![는가]?\s*아니|[는가]?\s*아닙)|반드시|꼭|최소|무조건|미달|미만|[가-힣]야\s*(?:하|합|해|돼|됩)")      # 숫자와 권장 말 사이에 있으면 꼭 지킬 숫자예요
CLAUSE_END = re.compile(r"[,，]\s")
NUMBER_UNIT = re.compile(r"(?<!\d)\d[\d,]*+\s*+(?:자|장|회|번|개)")
# AI가 빠뜨린 사진 수·키워드 횟수·링크 (2026-12-04): 한 줄에 조건이 여럿 든 가이드에서 AI가 하나만 뽑을 때가 있어요.
# ponytail: 조건 꼴이 둘 이상 든 줄에서만, "N장 이상"·"N회 이상"·"링크 … 첨부" 꼴만 봐요. 조건이 하나뿐인 줄에서 AI가 놓친 것은 메우지 않아요.
#           넓히려면 AI가 다른 종류(직접 볼 것)로 낸 줄과 겹치지 않게 하는 규칙이 먼저 있어야 해요
PHOTO_FILL = re.compile(r"(?:사진|이미지)[^\d\n]{0,12}(?P<n>\d+)\s*장\s*이상")
KEYWORD_FILL = re.compile(r"키워드[^\d\n]{0,20}(?P<n>\d+)\s*(?:회|번)\s*이상")
LINK_FILL = re.compile(r"링크[^\n.,]{0,15}(?:첨부|삽입|넣어|포함|걸어|달아|필수)")
LINK_NOT = re.compile(r"금지|불가|마세요|말아|않")
TAG_ONLY = re.compile(r"(?:#[^\s#]+\s*){2,}")
TAG_SOME = re.compile(r"예시|추천|참고|중|골라|고르|선택|\d\s*+개")      # 몇 개만 고르거나 보기로 든 태그 목록은 "모두"로 읽지 않아요 (AI에 맡겨요)
URL_IN = re.compile(r"https?://[^\s<>\"')]+")
ADDRESS_ASK = re.compile(r"(?:주소|링크)[^\n]{0,12}(?:기입|넣어|첨부|삽입|포함|소개|기재)")
NOT_LINK = re.compile(r"배너|공정위|가이드|참고|금지|불가")


def _lead(text: str) -> tuple[str, str]:
    """(맨 앞 표시, 표시를 뗀 글자). 번호("1.", "2)", "①")는 모두 "1"로 봐요. 표시가 없으면 ""예요."""
    m = BULLET.match(text)
    if not m:
        return "", text
    return ("1" if m.group()[0].isdigit() or "①" <= m.group() <= "⑳" else m.group()), text[m.end():].strip()


def _is_head(text: str) -> bool:
    """제목 줄: 짧고, 문장으로 끝나지 않고, 맨 앞 표시(글머리표·번호)를 떼면 숫자가 없는 줄."""
    bare = _lead(text)[1]
    return len(text) <= HEAD_MAX and bool(bare) and not re.search(r"\d", bare) and not SENTENCE_TAIL.search(bare)


def other_review_spans(lines: list) -> list[tuple[int, int]]:
    """블로그 글이 아닌 리뷰(방문 리뷰·영수증 리뷰 등)를 다루는 부분들: 그 이름이 든 제목 줄부터 다음 제목 줄 앞까지.
    제목 줄에는 번호나 ■ 같은 표시가 붙어도 돼요 (목록 표시 "-"가 붙은 줄과, 바로 아랫줄과 표시가 같은 줄은 목록의 한 항목이라 아니에요).
    다음 제목 줄은 ① 시작한 제목 줄과 표시가 같거나 ② 부분 안의 줄과 표시가 다르거나 ③ 블로그를 말하는 제목 줄이에요.
    SECTION_MAX_LINES 안에 다음 제목 줄도 가이드의 끝도 안 나오면 부분으로 보지 않아요: 애매하면 블로그 조건으로 남겨요 (2026-12-04)."""
    spans, i = [], 0
    while i < len(lines):
        text = lines[i][2]
        mark = _lead(text)[0]
        body = _lead(lines[i + 1][2])[0] if i + 1 < len(lines) else ""
        if not (_is_head(text) and OTHER_REVIEW.search(text) and "블로그" not in text and mark not in ITEM_MARKS and (not mark or mark != body)):
            i += 1
            continue
        # 제목 줄에 표시가 있으면, 같은 표시가 붙은 다음 줄은 제목 줄이 아니어도 옆 항목이에요 ("5) 방문자 리뷰" 다음의 "6) …")
        ends = lambda t: not mission_name(t) and bool(mark and _lead(t)[0] == mark) or not mission_name(t) and (
            _is_head(t) and (_lead(t)[0] == mark or _lead(t)[0] != body or bool(BLOG_WORD.search(t) and not OTHER_REVIEW.search(t))))
        j = i + 1
        while j < len(lines) and j - i <= SECTION_MAX_LINES and not ends(lines[j][2]):
            j += 1
        if j < len(lines) and j - i > SECTION_MAX_LINES:
            i += 1                       # 끝이 안 보여요. 부분으로 보지 않아요
            continue
        spans.append((lines[i][0], lines[j - 1][1]))
        i = j
    return spans


def _at(rows: list, pos: int) -> tuple | None:
    """앞에서부터 겹치지 않게 놓인 (시작, 끝, …) 가운데 pos가 든 것."""
    i = bisect.bisect_right(rows, pos, key=lambda row: row[0]) - 1
    return rows[i] if i >= 0 and pos < rows[i][1] else None


def _line_of(lines: list, pos: int) -> str:
    line = _at(lines, pos)
    return line[2] if line else ""


def _not_blog(lines: list, spans: list, pos: int) -> bool:
    """이 자리가 블로그 글이 아닌 리뷰의 조건인지: 그런 부분 안이거나, 줄이 그 리뷰만 가리킬 때 (블로그·본문 같은 말이 같이 있으면 아니에요)."""
    line = _line_of(lines, pos)
    return _at(spans, pos) is not None or bool(OTHER_REVIEW.search(line) and not BLOG_WORD.search(line))


def _rule(guide: str, line: tuple, rc: dict) -> dict:
    """코드가 가이드의 한 줄에서 만든 조건 (source: "rule")."""
    start, end, text = line
    cond = make_condition(guide, {**rc, "quote": text})
    cond["guide_quote"] = {"text": guide[start:end], "start": start, "end": end}
    cond["source"] = "rule"
    return cond


def move_other_reviews(guide: str, kept: list[dict]) -> None:
    """① 블로그 글이 아닌 부분의 조건은 블로그 원고로 점검하지 않아요. 지우지 않고 "원고 밖"으로 옮겨요.
    겹친 조건을 정리(tidy_overlaps)하기 전에 불러요: 기준이 같은 블로그 조건이 대신 버려지지 않게요."""
    lines = _guide_lines(guide)
    spans = other_review_spans(lines)
    for c in kept:
        q = c["guide_quote"]
        if c["type"] != "outside_draft" and c.get("source") != "rule" and q["end"] > q["start"] and _not_blog(lines, spans, q["start"]):
            c.update(type="outside_draft", countable=False, params={"what": c["label"]})


def _disclosure_ask(text: str) -> bool:
    """협찬 표시를 하라는 줄인지. 하지 말라는 줄과 과장 광고 얘기는 아니에요. 빠뜨리지 말라는 줄은 하라는 줄이에요."""
    text = EXAGGERATED.sub("", text)
    m = DISCLOSURE_ASK.search(text)
    if not m or GUIDE_LINK.search(text):         # "공정위 문구 가이드: https://…"는 안내 글로 가는 주소예요
        return False
    return not re.match(rf"[^.,\n]{{0,25}}?(?:{TOLD_NOT})", text[m.end():]) or bool(TOLD_MUST.search(text))


def _soft(text: str, m: re.Match) -> bool:
    """숫자(m) 옆에 꼭 지킬 숫자가 아니라는 말이 있는지. 앞은 SOFT_NEAR자, 뒤는 SOFT_FAR자까지 보되 다른 숫자와 문장 끝에서 멈춰요.
    뒤쪽 권장 말보다 먼저 꼭 지킬 말("필수", "꼭")이 나오면 꼭 지킬 숫자예요 ("1,000자 이상 필수, 더 길면 좋아요")."""
    lo, hi = max(0, m.start() - SOFT_NEAR), min(len(text), m.end() + SOFT_FAR)
    for o in NUMBER_UNIT.finditer(text):
        if o.end() <= m.start():
            lo = max(lo, o.end())
        elif o.start() >= m.end():
            hi = min(hi, o.start())
            break
    lo = max([lo] + [e.end() for e in SENTENCE_END.finditer(text, lo, m.start())])
    stops = [s for s in (SENTENCE_END.search(text, m.end(), hi), CLAUSE_END.search(text, m.end(), hi)) if s]      # 뒤쪽은 쉼표에서도 멈춰요 ("…써 주셔야 하고, 사진은 추천 화면…")
    hi = min(s.start() for s in stops) + 1 if stops else hi
    if SOFT.search(text[lo:m.start()]):
        return True
    after = SOFT.search(text, m.end(), hi)
    return bool(after) and not FIRM.search(text, m.end(), after.start())


def _soft_length(guide: str, line: tuple, n: int) -> dict:
    """"권장" 글자 수 항목: 꼭 지킬 숫자로 넣지 않고 판단 보류("직접 볼 것")로만 보여 줘요. AI에도 묻지 않아요 (2026-12-04 카티 결정)."""
    soft = _rule(guide, line, {"type": "judgment", "label": f"글자 수 {n:,}자 이상 (권장)", "question": f"권장 글자 수({n:,}자 이상)를 채웠는가"})
    soft["params"]["unverified"] = True
    return soft


UNCLEAR_PHRASE = re.compile(r"체험단|체험\s*후기|서포터[즈스]")
JOINED = re.compile(r"참여|선정|활동|당첨")
IN_POST = re.compile(r"^(?!.*(?:문의|신청|댓글|리뷰\s*란)).*(?:본문|포스팅|글\s*(?:맨|첫|위|아래|안|상단|하단|끝)|최?상단|최?하단|맨\s*(?:위|아래|앞|끝))")      # 글에 넣으라는 줄 (문의할 때 남기는 말은 아니에요)


def fill_gaps(guide: str, kept: list[dict], dropped: list[dict]) -> None:
    lines = _guide_lines(guide)
    spans = other_review_spans(lines)
    line_at = lambda pos: next((ln for ln in lines if ln[0] <= pos < ln[1]), None)
    # ① 배너 줄에서 AI가 낸 "꼭 넣을 문구"("체험단 배너 이미지")는 글자가 아니라 그림이에요. 글자로 찾으면 늘 "고칠 것"이 떠서,
    #   배너 항목(점검에서 지킴 아니면 직접 볼 것)으로 바꿔요 (2026-12-04 카티 결정). 배너를 넣으라는 줄일 때만이에요:
    #   "위 배너에 적힌 차례로 …" 같은 안내 문장을 넣으라는 문구는 글자로 찾는 게 맞아요
    for i, c in enumerate(kept):
        ln = line_at(c["guide_quote"]["start"])
        if (c["type"] == "required_phrase" and c["params"].get("scope") != "title" and "배너" in (c["params"].get("phrase") or "")
                and ln and _disclosure_ask(ln[2])):
            kept[i] = _rule(guide, ln, {"type": "judgment", "label": BANNER_ASK_LABEL, "question": "글 맨 위에 협찬 배너를 넣었는가", "banner": "top"})
    # AI가 낸 글자 수 항목도 그 줄에서 숫자 옆에 권장 말이 있으면 꼭 지킬 숫자가 아니에요. 직접 볼 것으로 바꿔요 (2026-12-04 카티 결정)
    for i, c in enumerate(kept):
        ln = line_at(c["guide_quote"]["start"])
        if c["type"] != "length" or not c["countable"] or c.get("source") == "rule" or not ln:
            continue
        m = next((m for m in LENGTH_NUMBER.finditer(ln[2]) if _number(m) == c["params"].get("min")), None)
        if m and _soft(ln[2], m):
            kept[i] = _soft_length(guide, ln, _number(m))
    # ② 협찬 표현이 든 "꼭 넣을 문구"는 협찬 표시예요. 가이드가 예로 든 문구면 문구를 비우고, 자리 말(맨 위 등)이 있으면 담아요
    for c in [c for c in kept if c["type"] == "required_phrase" and c["params"].get("scope") != "title"]:
        phrase, q = c["params"]["phrase"], c["guide_quote"]
        line = _line_of(lines, q["start"]) or q["text"]
        # 받은 것을 밝히지 않는 문구("체험단으로 참여했습니다")도 협찬 표시 자리예요. 꼭 넣을 문구로 두면 초안이 그대로 써요 (2026-12-19 카티 결정)
        unclear = UNCLEAR_PHRASE.search(phrase) and phrases.vague_disclosure(phrase) and (_disclosure_ask(line) or JOINED.search(phrase) and IN_POST.search(line))
        if not phrases.clear_disclosure(phrase) and not REWARD_PHRASE.search(phrase) and not unclear:
            continue
        at = line.find(phrase)
        example = at >= 0 and bool(EXAMPLE_BEFORE.search(line[:at]) or EXAMPLE_AFTER.match(line[at + len(phrase):]))
        if any(k["type"] == "disclosure" and k["guide_quote"]["start"] < q["end"] and q["start"] < k["guide_quote"]["end"] for k in kept):
            _drop(kept, dropped, c, DUPLICATE, "같은 줄에서 협찬 표시가 이미 나왔어요")
            continue
        c.update(type="disclosure", params={"phrase": None if example else phrase, "position": "top" if TOP_PLACE.search(line) else None})
    # ③ 메우기: 블로그 부분의 줄에서만 찾아요
    blog = [ln for ln in lines if not _not_blog(lines, spans, ln[0]) and len(ln[2]) <= MAX_QUOTE]
    has = lambda kind: any(c["type"] == kind for c in kept)
    on = lambda ln, kind: any(c["type"] == kind and c["guide_quote"]["start"] < ln[1] and ln[0] < c["guide_quote"]["end"] for c in kept)
    first = lambda pool: next((ln for ln in pool if TOP_PLACE.search(ln[2])), pool[0])
    asks = [ln for ln in blog if _disclosure_ask(ln[2])]
    banners = [ln for ln in asks if "배너" in ln[2]]
    worded = [ln for ln in asks if PHRASE_ASK.search(EXAGGERATED.sub("", ln[2]))]
    # 배너 줄과 문구 줄이 따로 있으면 둘 다 만들어요 (2026-12-04 카티 결정): 배너는 직접 볼 것까지, 문구는 글에 없으면 고칠 것이에요.
    # 협찬 표시 항목이 다른 줄에서 이미 나왔어도 배너 항목을 만들어요 (2026-12-04 밤). 배너가 문구를 대신하는지는 엔진이 가이드 문장으로 정해요.
    # AI가 배너 줄을 협찬 표시로 읽었으면 그 줄에서 배너 항목을 또 만들지 않아요
    if banners and not any(c["params"].get("banner") for c in kept) and not any(on(ln, "disclosure") for ln in banners):
        # 배너는 그림이라 글자로 셀 수 없어요. 코드가 읽는 배너 문장(fixed_sentences)과 같은 모양으로 만들어요: 점검에서 늘 지킴 아니면
        # 판단 보류예요 ("고칠 것"으로 나오지 않아요). 가이드가 자리를 안 적었어도 맨 위 배너로 봐요 (공정위 기준이 글 맨 앞이라서요)
        kept.append(_rule(guide, first(banners), {"type": "judgment", "label": BANNER_ASK_LABEL, "question": "글 맨 위에 협찬 배너를 넣었는가", "banner": "top"}))
    if worded and not has("disclosure"):
        line = first(worded)
        top = bool(TOP_PLACE.search(line[2]))
        kept.append(_rule(guide, line, {"type": "disclosure", "label": "협찬 문구" + (" (글 맨 위)" if top else ""), "position": "top" if top else None}))
    if not any(c["type"] == "length" and c["countable"] for c in kept):
        found = [(ln, m) for ln in blog for m in [LENGTH_LINE.search(ln[2])] if m and LENGTH_FILL_MIN <= _number(m) <= MAX_MIN]
        must = next(((ln, m) for ln, m in found if not _soft(ln[2], m)), None)
        if must:
            ln, m = must
            spaces = next((value for pattern, value in SPACES if pattern.search(ln[2])), None)      # 가이드가 정했을 때만 담아요
            kept.append(_rule(guide, ln, {"type": "length", "label": f"{_number(m):,}자 이상", "min": _number(m), "count_spaces": spaces}))
        elif found and not any(c["guide_quote"]["start"] < found[0][0][1] and found[0][0][0] < c["guide_quote"]["end"] for c in kept):
            ln, m = found[0]
            kept.append(_soft_length(guide, ln, _number(m)))
    crowded = [ln for ln in blog if sum(bool(p.search(ln[2])) for p in (LENGTH_LINE, PHOTO_FILL, KEYWORD_FILL, LINK_FILL)) >= 2]
    if not has("photo_count"):
        for ln in crowded:
            m = PHOTO_FILL.search(ln[2])
            if m and 1 <= _number(m) <= MAX_MIN and not _soft(ln[2], m) and not photo_subject(ln[2]) and not GIF_COUNT.search(ln[2]):
                video = bool(re.search(r"동영상[을를]?\s*포함", ln[2]))
                kept.append(_rule(guide, ln, {"type": "photo_count", "label": f"사진 {_number(m)}장 이상", "min": _number(m), **({"include_video": True} if video else {})}))
                break
    if not has("keyword_count"):
        for ln in crowded:
            m = KEYWORD_FILL.search(ln[2])
            if m and 1 <= _number(m) <= MAX_MIN and not _soft(ln[2], m):
                # 어떤 키워드인지는 이 줄만으로 몰라요. 자율 키워드처럼 비워 두고 블로거가 조건표에서 적어요 (그때까지 판단 보류)
                scope = "title_and_body" if "제목" in ln[2] and "본문" in ln[2] else "body"
                kept.append(_rule(guide, ln, {"type": "keyword_count", "label": f"키워드 {_number(m)}번 이상", "min": _number(m), "free": True, "scope": scope}))
                break
    if not has("link"):
        for ln in crowded:
            m = LINK_FILL.search(ln[2])
            if m and not MAP_LINE.search(ln[2]) and "배너" not in ln[2] and not LINK_NOT.search(ln[2][m.start():]):
                kept.append(_rule(guide, ln, {"type": "link", "label": "링크 넣기", "min": 1}))
                break
    # 해시태그 개수 (#83): AI가 개수를 옮기지 않았으면 코드가 블로그 줄에서 읽어요. 그 줄에서 AI가 낸 셀 수 없는 조건은 같은 조건이라 버려요
    hit = next(((ln, n) for ln in blog if (n := tag_count(ln[2]))), None)
    if hit and not any(c["type"] == "hashtag" and "min" in c["params"] for c in kept):
        ln, n = hit
        near = lambda c: c["guide_quote"]["start"] < ln[1] and ln[0] < c["guide_quote"]["end"]
        tagged = next((c for c in kept if c["type"] == "hashtag" and near(c)), None)
        if tagged:
            tagged["params"]["min"] = n
        else:
            kept.append(_rule(guide, ln, {"type": "hashtag", "label": f"해시태그 {n}개 이상"}))
        for c in [c for c in kept if c["type"] == "judgment" and c.get("source") != "rule" and not c["params"].get("unverified") and near(c)]:
            _drop(kept, dropped, c, SAME_LINE_COUNTABLE, "같은 가이드 줄에서 셀 수 있는 조건이 이미 나왔어요")
    # 2026-12-11 품질 7회차: 같은 가이드도 읽을 때마다 AI가 놓쳤어요. 가이드 줄의 모양으로 코드가 읽어요
    on_line = lambda ln, kind: any(c["type"] == kind and any(q["start"] < ln[1] and ln[0] < q["end"] for q in (c["guide_quote"], *c.get("extra_quotes", [])))
                                   for c in kept)
    whole = [ln for ln in lines if not _not_blog(lines, spans, ln[0])]
    for before, ln in zip(whole, whole[1:]):
        # 해시태그를 말한 줄 바로 아래 #태그만 있는 줄 → 그 태그 모두
        tags = TAG_ONLY.fullmatch(ln[2]) and re.findall(r"#[^\s#]+", ln[2])
        if tags and len(tags) >= 2 and "해시태그" in before[2] and not TAG_SOME.search(before[2]) and not on_line(ln, "hashtag"):
            kept.append(_rule(guide, ln, {"type": "hashtag", "label": "해시태그 모두 넣기", "tags": list(dict.fromkeys(tags)), "pick": "each"}))
        # 주소·링크를 넣으라는 줄 바로 아래 주소 줄 → 그 주소를 넣는 링크. ponytail: 요청과 주소가 한 줄인 꼴은 AI에 맡겨요
        url = URL_IN.search(ln[2])
        if (url and ADDRESS_ASK.search(before[2]) and not URL_IN.search(before[2]) and not NOT_LINK.search(before[2] + ln[2]) and not on_line(ln, "link")
                and not any(c["type"] == "link" and c["params"].get("url") == url.group(0) for c in kept)):
            kept.append(_rule(guide, ln, {"type": "link", "label": "정해진 링크 넣기", "min": 1, "url": url.group(0)}))


# ── 조용히 버리지 않기 ───────────────────────────────────────────────────
# AI가 낸 조건을 확인하지 못해 버렸으면, 조건표에 "직접 봐 주세요" 안내를 조건 하나로 남겨요 (점검에서는 판단 보류).
# 안내에는 코드가 가이드에서 찾은 줄만 실어요. AI가 쓴 인용이나 라벨은 싣지 않아요.

DISCLOSURE_HEAD = re.compile(r"[\[(]?\s*+(?:공정위|협찬|대가성)\s*+(?:문구|표기|표시|배너)\s*+(?:[(\[]\s*+배너\s*+[)\]]\s*+)?[\])]?")
NOTICE_CODES = (QUOTE_NOT_FOUND, VALUE_NOT_IN_GUIDE, SCHEMA_INVALID, LIMIT_EXCEEDED)
NOTICE_LABEL = "직접 확인할 가이드 항목"
# 값이 비어서 버린 조건(SCHEMA_INVALID)은 안내 이름 뒤에 무슨 조건이었는지 붙여요 (2026-12-03). 화면(apps/web-legacy/app.js의 TYPE)과 같은 이름이에요.
# AI가 쓴 글자는 싣지 않아요: 종류는 정해진 목록 안에서만 골라요
KIND_NAMES = {"title_keyword": "제목 키워드", "keyword_count": "본문 키워드", "length": "글자 수", "photo_count": "사진 수",
              "video_count": "동영상", "link": "링크", "hashtag": "해시태그", "exact_phrase": "이름 표기", "banned_terms": "쓰면 안 되는 말",
              "required_phrase": "꼭 넣을 문구", "disclosure": "협찬 문구"}
# 가이드 줄이 없을 때도 무슨 조건이었는지 이름에 붙여요 (2026-12-10 C2). 셀 수 없는 조건은 정해진 이름으로만
NO_LINE_KINDS = {**KIND_NAMES, "judgment": "글 내용", "outside_draft": "글 밖 조건"}
# 쓰면 안 되는 말 (2026-12-10 C1): 가이드 줄에서 막은 낱말을 코드가 찾아 이름에 붙여요 (AI가 쓴 글자는 싣지 않아요).
# 낱말이 없는 줄은 "쓰면 안 되는 내용", 사진 얘기 줄은 "사진 주의"예요. 낱말이 없는 줄을 AI가 그대로 인용했으면
# 안내가 아니라 글 내용 항목(content_ban)으로 남겨요 (2026-12-11)
# ponytail: 따옴표 안 낱말과 "가, 나, 다 등" 꼴만 찾아요 (우리 기준). 다른 꼴은 낱말 없이 "쓰면 안 되는 내용"으로 남아요
BAN_CONTENT_LABEL = "쓰면 안 되는 내용"
BAN_QUOTE_MAX = 80               # 물음에 실을 가이드 줄 글자 수 (물음은 MAX_NOTE까지)
QUOTED_WORD = re.compile(r"['\"‘’“”「」『』]([^'\"‘’“”「」『』\n]{1,15})['\"‘’“”「」『』]")
LISTED_WORDS = re.compile(r"((?:[가-힣A-Za-z0-9]{1,10}\s*,\s*)+[가-힣A-Za-z0-9]{1,10})\s*(?:등|같은)")
BANNED_WORDS_MAX = 5


def banned_words(line: str) -> list[str]:
    words = [w.strip() for w in QUOTED_WORD.findall(line) if w.strip()]
    if not words and (m := LISTED_WORDS.search(line)):
        words = [w.strip() for w in m.group(1).split(",") if w.strip()]
    return list(dict.fromkeys(words))[:BANNED_WORDS_MAX]


def banned_kind(line: str) -> str:
    if PHOTO_WORD.search(line):
        return "사진 주의"
    words = banned_words(line)
    head = KIND_NAMES["banned_terms"]
    named = f"{head}: {', '.join(words)}"
    return named if words and len(f"{NOTICE_LABEL} ({named})") <= MAX_LABEL else BAN_CONTENT_LABEL


NOTICE_QUESTION = "가이드의 이 부분을 다시 읽고 확인해 주세요"      # 2026-12-11 카티 결정 (전에는 "직접 봐 주세요")
NOTICE_QUESTION_NO_LINE = "가이드를 다시 읽고 확인해 주세요"
MAX_NOTICES = 10
SIMILAR = 0.5                    # 줄과 인용이 이만큼 닮았으면 그 줄로 봐요 (우리 기준, 두 글자씩 묶어 겹치는 비율)


def _pairs(text: str) -> set[str]:
    flat = _flat(text)[0]
    return {flat[i:i + 2] for i in range(len(flat) - 1)}


def locate_line(guide: str, lines: list, quote, line_pairs: list | None = None) -> tuple[tuple[int, int] | None, bool]:
    """AI가 쓴 인용이 가리키는 가이드 줄과, 인용이 원문에 실제로 있었는지.

    그대로 있으면 (그 줄, True), 없으면 (가장 닮은 줄, False), 닮은 줄도 없으면 (None, False).
    """
    if not isinstance(quote, str) or not quote.strip():
        return None, False
    found = find_quote(guide, quote)
    if found:
        return next(((s, e) for s, e, _ in lines if s <= found[0] < e), found), True
    if line_pairs is None:
        line_pairs = []
    if not line_pairs:                    # 줄마다 한 번만 계산해 둬요
        line_pairs.extend(_pairs(text) for _, _, text in lines)
    want = _pairs(quote)
    best, best_score = None, SIMILAR
    for (s, e, _), have in zip(lines, line_pairs):
        score = 2 * len(want & have) / (len(want) + len(have)) if want and have else 0
        if score > best_score:
            best, best_score = (s, e), score
    return best, False


FAMILY = {"video_count": ("video_count", "photo_count"), "title_keyword": ("title_keyword",), "keyword_count": ("keyword_count",), "link": ("link",), "map": ("map",),
          "hashtag": ("hashtag",), "length": ("length",)}


def _answered(kept: list[dict], kind: str | None, span: tuple[int, int]) -> bool:
    """버린 조건과 같은 종류의 조건이 그 줄을 이미 인용했는지 (동영상은 "움짤 또는 동영상"도 같은 조건이에요)."""
    if kind in ("title_keyword", "keyword_count") and any(c["label"] == LISTLESS_TITLE or c["params"].get("free") and c.get("source") == "rule" for c in _cited(kept, span)):
        return True
    return any(c["type"] in FAMILY.get(kind, ()) and (kind != "video_count" or c["type"] == "video_count" or c["params"].get("gif"))
               and not (kind == "title_keyword" and all(KEYWORD_PLACE.search(k) for k in c["params"].get("keywords") or []))
               and any(q["start"] < span[1] and span[0] < q["end"] for q in (c["guide_quote"], *c.get("extra_quotes", []))) for c in kept)


def add_notices(guide: str, kept: list[dict], dropped: list[dict], blocks: list[tuple[int, int]]) -> None:
    lines = _guide_lines(guide)
    line_pairs: list = []
    seen = set()
    for d in dropped:
        if d.get("code") not in NOTICE_CODES:
            continue                      # 같은 조건이라 합친 것(키워드 줄, 겹친 표기 등)은 안내하지 않아요
        span, exact = locate_line(guide, lines, d.get("quote"), line_pairs)
        if exact and any(bs < span[1] and span[0] < be for bs, be in blocks):
            continue                      # 인용이 고정 칸의 줄에 실제로 있으면, 그 줄은 코드가 직접 읽었어요
        if exact and d.get("code") == SCHEMA_INVALID and d.get("type") in ("required_phrase", "exact_phrase", "disclosure") and any(
                c["type"] == "disclosure" and c["guide_quote"]["start"] < span[1] and span[0] < c["guide_quote"]["end"] for c in kept):
            continue                      # 같은 줄에서 협찬 표시 항목이 이미 나왔어요
        if not span and (d.get("type") == "outside_draft" or d.get("type") in ("title_keyword", "keyword_count") and any(c["type"] == d["type"] for c in kept)):
            continue                      # 가이드에 없는 글 밖 조건이나 같은 종류의 조건이 이미 있는 것은 볼 곳이 없어요 (2026-12-17)
        if exact and d.get("type") in ("required_phrase", "disclosure") and (GUIDE_LINK.search(guide[span[0]:span[1]]) or DISCLOSURE_HEAD.fullmatch(guide[span[0]:span[1]].strip()) or re.search(r"배너", guide[span[0]:span[1]])) and any(
                c["type"] == "disclosure" or c["params"].get("banner") for c in kept):
            continue                      # 협찬 표시 칸의 제목 줄과 안내 주소 줄: 협찬 표시 항목이 이미 있어요
        key = span or (d.get("type") if d.get("type") in TYPES else None)
        if key in seen or len(seen) >= MAX_NOTICES:
            continue
        seen.add(key)
        start, end = span or (0, 0)
        kind = KIND_NAMES.get(d.get("type")) if d.get("code") == SCHEMA_INVALID else None
        if span and OPTIONAL.search(guide[span[0]:span[1]]) and not re.search(r"주세요|주십시오|필수", guide[span[0]:span[1]]):
            continue                      # 하지 않아도 된다는 줄은 조건이 아니에요 (2026-12-17)
        if span and (_answered(kept, d.get("type"), span) or any(c.get("source") == "rule" and c["params"].get("about") == "photo" for c in _cited(kept, span))):
            continue                      # 같은 줄의 그 조건을 코드나 다른 조건이 이미 담았어요 (2026-12-17)
        if d.get("type") == "banned_terms" and span:
            line = guide[start:end]
            if OUTSIDE_LINE.search(line) and not re.search(TOLD_NOT, line) and not phrases.NO_CONS.search(line):
                continue                  # 막는 말이 없는 안내 줄이에요
            if PHOTO_WORD.search(line) and phrases.NO_CONS.search(line):      # 나쁜 말과 사진을 같이 막은 줄은 글 내용을 막은 줄이에요 (2026-12-17)
                if not any(phrases.NO_CONS.search(c["guide_quote"]["text"]) for c in kept):
                    kept.append(content_ban(guide, start, end))
                continue
            kind = banned_kind(line)
            # 막은 낱말 없이 내용을 막은 줄: 안내 대신 글 내용 항목 (같은 줄의 내용 항목이 있으면 그것으로 돼요).
            # 인용이 닮기만 했으면 부정적인 내용 줄일 때만이에요 (그 줄인지 코드가 무늬로 알아봐요)
            if not PHOTO_WORD.search(line) and not banned_words(line) and (exact or phrases.NO_CONS.search(line)):
                if not any(c["type"] == "judgment" and c["guide_quote"]["start"] < end and start < c["guide_quote"]["end"] for c in kept):
                    kept.append(content_ban(guide, start, end))
                continue
            # 막은 낱말을 코드가 줄에서 찾았으면 셀 수 있는 항목이에요: 글에서 그 낱말을 직접 찾아 고칠 것·지킴으로 판정해요 (2026-12-11 카티 결정)
            words = [] if PHOTO_WORD.search(line) else banned_words(line)
            if words:
                if not any(c["type"] == "banned_terms" and set(words) <= set(c["params"].get("terms") or []) for c in kept):
                    named = f'{KIND_NAMES["banned_terms"]}: {", ".join(words)}'
                    kept.append({"id": "", "type": "banned_terms", "label": named if len(named) <= MAX_LABEL else KIND_NAMES["banned_terms"],
                                 "countable": True, "params": {"terms": words, "category": None, "scope": "title_and_body"},
                                 "guide_quote": {"text": line, "start": start, "end": end}})
                continue
        elif not span:
            kind = NO_LINE_KINDS.get(d.get("type"))
        kept.append({
            "id": "", "type": "judgment", "label": f"{NOTICE_LABEL} ({kind})" if kind else NOTICE_LABEL, "countable": False,
            "params": {"question": NOTICE_QUESTION if span else NOTICE_QUESTION_NO_LINE, "unverified": True},
            "guide_quote": {"text": guide[start:end], "start": start, "end": end},
        })


# 내용 없는 이름 ("글 순서", "대표 사진 지정", "필수 문장"): 이름만으로는 무엇을 지킬지 몰라요 (2026-12-22).
# ponytail: 이 낱말들로만 된 이름만 봐요 (우리 기준). 가이드 낱말이 하나라도 들었으면 그대로 둬요
EMPTY_NAME = re.compile(r"(?:아래\s내용|해\s*주세요|꼭|어필|포인트|요청|소개|글|본문|제목|포스팅|콘텐츠|순서|구성|형식|양식|필수|대표|사진|이미지|썸네일|문장|문구|내용|미션|표기|지정|설정|조건|포함|삽입|넣기|작성|방법|방식|안내|사항|언급|강조|표시|명시|첨부|등록|준수|확인|지키기|맞추기|따르기|맞게|대로|쓰기|적기|의|및|[\s·,/()]){2,}")
NAME_CUT = 60
ORDER_LINE = re.compile(r"(?:글|본문|포스팅|콘텐츠|원고|작성)\s?(?:의\s?)?(?:순서|차례|흐름)\s?[:：]\s?(?=\S)")      # "글 순서: 외관 → 메뉴판"


def empty_name(label: str) -> bool:
    return bool(EMPTY_NAME.fullmatch(label.strip()))


def name_by_guide(guide: str, kept: list[dict]) -> None:
    """AI가 내용 없는 이름을 붙였으면 그 조건의 가이드 줄을 이름으로 써요. 조건 목록, 점검 결과, 확장이 모두 이 이름을 보여 줘요."""
    lines = _guide_lines(guide)
    for c in kept:
        lines_asked = phrases.missions(c)
        # 글 순서 줄을 "이 내용을 글에 적었는가"로 받으면 점검이 그 줄의 글자를 찾아서 "빠진 것 같아요"라고 해요. 순서를 묻게 바꿔요 (2026-12-22)
        if len(lines_asked) == 1 and ORDER_LINE.match(_bare(lines_asked[0])):
            c["params"]["question"] = "글이 이 순서를 따르는가: " + ORDER_LINE.sub("", _bare(lines_asked[0]), count=1)
            lines_asked = []
        if len(lines_asked) > 1 and c.get("source") != "rule" and empty_name(c["label"]):
            c["label"] = f"{_bare(lines_asked[0])[:MAX_LABEL - 12].rstrip('. ')} 등 {len(lines_asked)}가지"
        plain = c["label"] == NOTICE_LABEL and c["guide_quote"]["end"] > c["guide_quote"]["start"]      # 안내도 무엇을 볼지 이름에서 보이게 (2026-12-22)
        if not plain and (c.get("source") == "rule" or c["params"].get("unverified") or len(lines_asked) > 1 or not empty_name(c["label"])) or c["type"] == "outside_draft":
            continue
        said = " ".join(_bare(_line_of(lines, c["guide_quote"]["start"]) or c["guide_quote"]["text"]).split()).lstrip("ㄴ ").rstrip(". ")
        said = re.sub(r"^#\s+", "", said)
        if len(said) > len(c["label"]) and not empty_name(said.rstrip(":： ")):
            c["label"] = said if len(said) <= NAME_CUT else said[:NAME_CUT - 1].rstrip() + "…"


def build(guide: str, raw: dict, guide_id: str | None = None, form: str | None = None) -> tuple[dict, list[dict]]:
    """LLM이 뽑은 것(raw)을 확인해서 (조건 목록, 버린 목록)으로 만들어요. form: 화면에서 바꾼 가이드 형식(없으면 알아봐요)."""
    try:
        text, at = tidy(guide)
        doc, dropped = _build(text, raw, guide_id, form)
        if text != guide:
            to_source(guide, at, doc)
        return doc, dropped
    finally:
        _flat.cache_clear()      # 붙여 넣은 가이드는 이 일에만 써요. 끝나면(실패해도) 기억해 둔 글을 지워요


def _build(guide: str, raw: dict, guide_id: str | None, form: str | None) -> tuple[dict, list[dict]]:
    kept, dropped = [], []
    items = raw.get("conditions") if isinstance(raw, dict) else None
    for rc in items if isinstance(items, list) else []:
        try:
            if not isinstance(rc, dict):
                raise Drop(SCHEMA_INVALID, "조건 모양이 아니에요")
            if len(kept) >= MAX_CONDITIONS:
                raise Drop(LIMIT_EXCEEDED, "조건이 너무 많아요")
            if FIXED_MARK in str(rc.get("quote")):
                raise Drop(FIXED_FIELD, "코드가 이미 읽은 칸이에요")
            cond = make_condition(guide, {k: v for k, v in rc.items() if k not in ("free", "banner")})   # 자율 키워드와 배너 표시는 코드가 만들어요
            if any(cond == k for k in kept):
                raise Drop(DUPLICATE, "같은 조건이 두 번 나왔어요")
            kept.append(cond)
        except Drop as why:
            safe = rc if isinstance(rc, dict) else {}
            clip = lambda v: " ".join(v.split())[:200] if isinstance(v, str) else None     # 버린 목록도 글자로만, 짧게
            if len(dropped) < MAX_DROPPED:
                dropped.append({"code": why.code, "reason": str(why), "type": clip(safe.get("type")),
                                "label": clip(safe.get("label")), "quote": clip(safe.get("quote"))})
    blocks = apply_fixed(guide, kept, dropped, form)
    drop_made_title_keywords(guide, kept, dropped)
    drop_plain_lines(guide, kept, dropped)   # 선택 줄과 기준 없는 당부
    fix_kinds(guide, kept, dropped)
    for cond in kept:            # 고정 칸 밖에서 AI가 뽑은 제목 키워드도 가이드 문장으로 기준을 정해요 (고정 칸은 코드가 읽은 기준)
        q = cond["guide_quote"]
        outside_blocks = cond.get("source") != "rule" and not any(q["start"] < be and bs < q["end"] for bs, be in blocks)
        if cond["type"] == "title_keyword" and outside_blocks:
            apply_title_rule(guide, cond)
        if cond["type"] == "keyword_count" and outside_blocks and not cond["params"].get("free"):
            apply_body_rule(guide, cond)
    apply_photo_range(guide, kept)
    shape = None if form == GENERAL else form if form in FORM_READERS else detect_form(guide)
    move_other_reviews(guide, kept)          # 블로그가 아닌 부분(방문 리뷰 등)의 조건은 원고 밖으로
    tidy_overlaps(kept, dropped)
    apply_photo_subject(kept)
    if DROP_SAME_LINE_JUDGMENT:
        drop_same_line_judgments(guide, kept, dropped)
    drop_noise_judgments(kept, dropped)
    visit_lines_outside(guide, kept)         # 방문 때 할 일 줄의 꼭 넣을 문구는 글 밖 조건으로 (협찬 바로잡기보다 먼저: "체험단"이 든 말이 많아요)
    fill_gaps(guide, kept, dropped)          # 협찬 문구 바로잡기 → 협찬 표시·글자 수 메우기 (코드가 가이드 원문에서)
    described_disclosure(guide, kept)        # "…임을 알려 주세요"의 조각은 글자 그대로 찾지 않아요
    name = found_name(guide, raw.get("product_name") if isinstance(raw, dict) else None)
    fix_keywords(guide, kept, dropped, name)       # 키워드를 가리키기만 하는 줄, 따옴표로 묶은 키워드 줄
    add_title_quoted(guide, kept)
    rescue_phrases(guide, kept, dropped)     # 문구가 원문과 달라 버린 "꼭 넣을 문구"는 그 줄의 글 조건으로
    split_shots(guide, kept)                 # 사진 줄: 찍을 것마다 조건 하나
    conveyed_lines(guide, kept)              # "…강조"·"…어필"·"…소개" 줄은 꼭 넣을 문구가 아니라 판단 항목
    if shape != "gangnam":                   # 이 형식의 "가이드라인" 칸은 아래 gangnam_guideline_outside가 봐요
        group_missions(guide, kept, dropped, blocks)
    drop_feature_lines(guide, kept, dropped)
    blocks = blocks + add_title_name(guide, kept, dropped, name)      # 제목에 상품명·가게 이름을 넣으라는 줄 (이름 자리 항목은 코드가 하나로)
    add_notices(guide, kept, dropped, blocks)
    gangnam_guideline_outside(guide, kept, shape)
    add_ng_words(guide, kept, dropped)
    add_asked_lines(guide, kept, blocks)     # 얼굴 노출, 막은 표현, 동영상 또는 움짤 줄을 AI가 놓쳤으면 항목으로
    read = ai_read(raw)
    if read and shape != "gangnam":
        add_named_lines(guide, kept, dropped, blocks)       # 이름과 값이 또렷한 줄("글자 수: 800자 이상")을 AI가 빠뜨렸으면 그대로 채워요
        add_missed_lines(guide, kept, dropped, blocks)      # 무엇을 하라는지 분명한 줄을 AI가 빠뜨렸으면 항목으로
    move_outside_lines(guide, kept)
    add_payback(guide, kept)                 # 사고 나서 돌려받는 캠페인이면 그 줄을 "원고 밖" 항목으로 (점검이 인용에서 알아봐요)
    add_no_cons(guide, kept)                 # 부정적인 내용을 막은 줄을 AI가 놓쳤으면 항목으로 (초안의 bans_cons가 봐요)
    add_video(guide, kept)                   # "동영상을 포함하여 사진 N장"은 동영상도 있어야 해요 (2026-12-19)
    add_contact(guide, kept)                 # 연락처를 소개해 달라는 줄을 AI가 놓쳤거나 같은 줄 규칙으로 버렸으면 항목으로 (2026-12-11)
    tidy_banners(kept)
    tidy_maps(kept)                          # 지도는 하나, 자리는 인용한 가이드 줄의 말로만
    if read:
        add_limit_lines(guide, kept, dropped, blocks)       # 최대나 범위를 말한 줄을 AI가 빠뜨렸으면 그대로 채워요
    apply_limits(guide, kept, dropped)       # 위에서 코드가 새로 만든 조건도 같은 기준으로
    if read and shape != "gangnam":          # 이 형식의 "가이드라인" 칸은 원고 밖으로 옮긴 줄이에요
        add_left_lines(guide, kept, dropped, blocks)         # 맨 끝에: 그래도 아무 조건에도 안 잡힌 요구 줄은 "직접 확인할 가이드 항목"으로
    name_by_guide(guide, kept)
    kept.sort(key=lambda c: c["guide_quote"]["start"])     # 가이드에 나온 순서. 같은 자리는 LLM이 낸 순서
    for i, cond in enumerate(kept, 1):
        cond["id"] = f"c{i}"
    doc = {"version": VERSION}
    if guide_id:
        doc["guide_id"] = guide_id
    doc["platform"] = "reviewplace" if shape == "reviewplace" else None
    doc["campaign_type"] = check_campaign_type(guide, raw.get("campaign_type") if isinstance(raw, dict) else None)
    doc["ai_ban"] = ai_ban(guide, kept)    # 생성형 AI 금지: 가이드 문장과 AI가 뽑은 항목 가운데 하나라도 금지면 금지 (판단은 여기 한 곳)
    doc["conditions"] = kept
    if not has_length(doc):
        doc["suggested_chars"] = suggested(raw.get("suggested_chars") if isinstance(raw, dict) else None)
    if name:
        doc["product_name"] = name
    if kind := industry.read(raw):
        doc["industry"] = kind
    return doc, dropped


NAME_MAX = 60                        # 초안 요청의 product_name 한도와 같아요


def found_name(guide: str, name) -> str | None:
    """AI가 찾은 가게·제품 이름 (2026-12-19 카티 결정). 가이드에 그대로 있는 한 줄짜리 이름만 써요. 블로거가 확인하고 고쳐요."""
    name = name.strip() if isinstance(name, str) else ""
    return name if 1 < len(name) <= NAME_MAX and "\n" not in name and name in guide and not re.search(r"[○◯△□]{2,}|ㅇㅇ", name) else None


CHARS_LEAST, CHARS_MOST, CHARS_DEFAULT = 800, 3000, 1000      # 가이드에 글자 수가 없을 때 AI가 정한 길이의 범위와, 못 받았을 때의 길이 (우리 기준. 공백 빼고)


def has_length(doc: dict) -> bool:
    """가이드가 글자 수를 정했는지 (셀 수 있는 글자 수 항목에 min이나 max가 있는지)."""
    return any(c.get("type") == "length" and c.get("countable") is not False and any(isinstance((c.get("params") or {}).get(k), int) for k in ("min", "max"))
               for c in doc.get("conditions") or [])


def suggested(n) -> int:
    """AI가 정한 글 길이 (2026-12-13 카티 결정). 조건이 아니라서 점검은 보지 않아요. 코드는 범위만 봐요."""
    return min(max(n, CHARS_LEAST), CHARS_MOST) if isinstance(n, int) and not isinstance(n, bool) and n > 0 else CHARS_DEFAULT


def drop_counts(dropped: list[dict]) -> dict[str, int]:
    """버린 이유를 "이유 코드:조건 종류" → 개수로. 기록에 남겨도 되는 것만 담아요 (가이드 글과 AI가 쓴 글은 없어요)."""
    out: dict[str, int] = {}
    for d in dropped:
        kind = d.get("type") if d.get("type") in TYPES else "?"       # AI가 낸 종류는 아무 글자나 올 수 있어요
        key = f'{d.get("code") if d.get("code") in DROP_CODES else "?"}:{kind}'
        out[key] = out.get(key, 0) + 1
    return dict(sorted(out.items()))


# ── 캐시 (개발용) ────────────────────────────────────────────────────────

def cache_dir_for(guide_file: Path) -> Path:
    """가이드 파일이 private 폴더 아래에 있으면 private 캐시를, 아니면 보통 캐시를 써요."""
    return PRIVATE_CACHE_DIR if "private" in Path(guide_file).resolve().parts else CACHE_DIR


def cache_path(cache_dir: Path, guide: str, form: str | None = None) -> Path:
    """열쇠는 AI에 실제로 가는 글(코드가 칸을 가린 글)과 모델·지시문 버전이에요. 가리는 코드가 바뀌면 다시 불러요 (2026-12-10 품질 점검)."""
    sent = build_request(guide, form)["messages"][0]["content"]
    key = hashlib.sha256("\n".join((model_name(), prompt_version(), sent)).encode("utf-8")).hexdigest()[:32]
    return Path(cache_dir) / f"{key}.json"


def cached(cache_dir: Path | None, guide: str, form: str | None = None) -> dict | None:
    if cache_dir is None:
        return None
    path = cache_path(cache_dir, guide, form)
    return json.loads(path.read_text(encoding="utf-8"))["raw"] if path.exists() else None


def extract(guide: str, *, llm=None, cache_dir: Path | None = None, guide_id: str | None = None, form: str | None = None):
    """가이드 원문 → (조건 목록, 버린 목록).

    같은 가이드·모델·프롬프트면 cache_dir의 결과를 쓰고 API를 다시 부르지 않아요.
    cache_dir가 없으면 아무것도 파일에 남기지 않아요.
    """
    raw = cached(cache_dir, guide, form)
    if raw is None:
        raw = llm(guide) if llm else call_llm(guide, form) if form else call_llm(guide)
        if cache_dir is not None:
            path = cache_path(cache_dir, guide, form)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({"model": model_name(), "prompt": prompt_version(), "raw": raw},
                                       ensure_ascii=False, indent=2), encoding="utf-8")
    return build(guide, raw, guide_id, form)
