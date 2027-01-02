"""규칙 엔진: 조건 목록 + 점검 요청 → 점검 결과 (contracts 0.4).

- 셀 수 있는 조건은 전부 여기서 코드로 판정해요. LLM을 부르지 않아요.
- 받은 가이드·원고 글을 화면이나 로그, 파일에 남기지 않아요. 이 파일에서는 출력 함수와 로그 모듈을 쓰지 않아요.
- 위치는 코드 포인트(파이썬 문자열 위치)예요. end는 포함하지 않아요.
- 같은 입력이면 항상 같은 결과가 나와요.
- "도움이 될 팁"(tips)은 판정과 따로예요. 상태가 없고 요약 개수에 들어가지 않아요.
"""
from __future__ import annotations

import bisect
import functools
import itertools
import os
import re
import unicodedata
from collections.abc import Callable

from . import limits, phrases

VERSION = "0.5"      # 점검 결과와 사진 확인 결과의 형식 (2026-12-13: 묶음 값 group을 더하고 근거 글자와 근거 급을 뺐어요)
MARKS = {"[사진]": "photo", "[동영상]": "video", "[지도]": "map"}
# 네이버 글쓰기 화면에서 본문을 복사하면 같이 딸려 오는 편집 화면 줄. 줄 전체가 이것과 같을 때만 빼요.
EDITOR_LINES = {"대표사진 삭제", "대표사진 설정", "AI 활용 설정", "사진 설명을 입력하세요.", "동영상 설명을 입력하세요.",
                # 2026-11-27 글쓰기 화면 복사 시험(samples/editor/)에서 찾은 단추 글자: 대표 지정, 슬라이드 넘기기, 정렬, 지우기
                "대표", "이전 이미지", "다음 이미지", "이전 이미지다음 이미지", "이전 이미지 다음 이미지",
                "오른쪽 정렬", "왼쪽 정렬", "가운데 정렬", "삭제", "사진 삭제", "이미지 삭제", "이미지 썸네일 삭제"}
PHOTO_LINES = ("대표사진 삭제", "대표사진 설정")       # 사진 하나에 이 줄이 하나씩 붙는다고 봐요 (실제 에디터로 확인할 것)
HIDDEN = re.compile("[​⁠﻿\r]")        # 숨은 문자(apps/web-legacy/analyze.js의 zw와 같은 것)와 \r. 글자 수에 넣지 않아요

# 발행된 글을 보기 화면에서 복사하면 딸려 오는 줄 (실제 보기 화면에서 본 모양). 글자 수와 키워드 찾기에서 빼요.
# 줄 전체(공백은 하나로 묶어서)가 이것과 같거나, 아래 모양일 때만 빼요.
VIEWER_LINES = {"프로파일", "URL 복사 이웃추가", "본문 기타 기능", "접기/펴기", "Previous imageNext image", "인쇄", "태그",
                "AI 활용", "이웃추가본문 기타 기능", "이웃추가"}            # 뒤의 둘: 모바일 보기 화면 머리 (2026-11-27)
VIEWER_PREFIX = ("저작자 명시 필수", "블로그 보내기")
# [출처] 제목|작성자 이름 — 본문에 쓴 "[출처] 네이버 지식백과" 같은 인용 줄과 헷갈리지 않게 "|작성자"가 있을 때만
SOURCE_LINE = re.compile(r"\[출처\].*\|작성자.*")
# 작성자 ・ 2026. 11. 15. 12:08, 또는 방금 올린 글의 "2시간 전", "어제"
AUTHOR_DATE = re.compile(r".{1,40}\s・\s(\d{4}\.\s?\d{1,2}\.\s?\d{1,2}\..*|\d+\s*(초|분|시간|일)\s*전|방금\s*전|어제.*)")
LIKES = re.compile(r"공감\s*\d*\s+이 글에 공감한 블로거.*")                          # 공감 12 이 글에 공감한 블로거 … 댓글 쓰기
BARE_DOMAIN = re.compile(r"[a-z0-9-]+(\.[a-z0-9-]+)+", re.I)                          # 링크 카드 맨 아래 도메인 줄
VIDEO_TITLE = re.compile(r".*\(\d+\)")                                                # 접기/펴기 다음 동영상 제목 "글 제목 (1)"
AI_MARK = "AI 활용"           # 보기 화면의 "AI 활용" 표시 줄 (네이버가 붙이는 표시인지는 확인 필요)
HEADER_LINES = 5              # 맨 위 몇 줄 안에 "프로파일"이 있으면 그 위(제목·카테고리)는 머리로 봐요 (우리 기준)
SENTENCE = re.compile(r"[^.!?\n]+")
URL = re.compile(r"https?://[^\s<>\"'()\[\]]+")
INLINE_MARK = re.compile("|".join(re.escape(m) for m in MARKS))      # 줄 가운데에 글자로 들어온 "[사진]" 같은 자리 글자
# AI 초안에서 가져온 글의 표시 (2026-12-19 카티 결정): 글자 수에 넣지 않아요. "[사진 1: 가게 입구]" 같은 자리 줄과 "[예시]" 글자예요. 사진 아래에 쓴 설명은 지금처럼 세요
DRAFT_MARKS = re.compile(r"\[(?:사진|동영상|지도|링크)(?: \d+)?(?:: [^\]\n]*)?\]|\[예시\] ?")
WORD_CHAR = re.compile(r"[0-9A-Za-z가-힣]")



def _setting(name: str, default: int) -> int:
    """환경 변수의 양의 정수 설정. 없거나 잘못된 값이면 기본값이에요."""
    value = os.environ.get(name, "")
    return int(value) if value.isdigit() and int(value) > 0 else default


EXTRA_LINK_LIMIT = 3          # p4: 가이드 필수 링크 밖의 링크가 이 수를 넘으면 알림 (우리 기준)
# p3: 가이드 요구 횟수의 이 배수를 넘으면 "확인해 보세요" (우리 기준. 네이버 공식 숫자는 없어요)
KEYWORD_REPEAT_FACTOR = _setting("PROMPATCH_KEYWORD_REPEAT_FACTOR", 2)
# 글자 수 기준 (2026-11-27 카티 결정): "네이버 블로그 본문 글 블록에 쓴 글자"
#   - 서식(HTML)이 있으면 화면(analyze.js)이 스마트에디터 구조로 글 블록 글자만 draft_text에 넣어요.
#     글 중간에 직접 쓴 #해시태그와 주소도 글 블록이라 세요.
#   - 글만 있으면 보기 화면에서 딸려 온 줄(viewer_skip)을 빼서 최대한 같게 맞추고 "글자만으로 센 값"이라고 적어요.
#   - 사진 설명(캡션): 요청의 captions 자리. 늘 세요 (2026-12-05 카티 결정. 끄는 설정은 없어요).
TITLE_REPEAT_MIN = 2          # p3: 제목 안에 같은 키워드가 이 횟수 이상이면 "직접 볼 것" (우리 기준. 공식 숫자는 없어요)
BODY_FRONT_CHARS = 300        # 본문 키워드 위치 안내: 본문 앞 300자 안에 한 번 나오면 "앞부분" (우리 기준)
MAX_SPANS = 200               # 항목 하나가 돌려주는 위치 개수의 상한 (응답이 한없이 커지는 것을 막아요)
CHARS_PER_PHOTO = 30          # p5: 사진 1장당 공백 제외 글자 수가 이보다 적으면 알림 (우리 기준)
FLAT_MIN_CHARS = 300          # 구조가 빠진 붙여넣기: 서식 없이 띄어쓰기 빼고 이 글자 수 이상인데 (우리 기준)
FLAT_MAX_LINES = 2            # 글 있는 줄이 이 수 이하면 줄바꿈이 빠진 것으로 봐요 (우리 기준)
COPY_CHARS = 20               # p8: 가이드와 띄어쓰기를 빼고 이 글자 수를 넘게 똑같은 구절이면 알림 (우리 기준. 공식 숫자는 없어요)

TITLE_UNKNOWN = "제목을 확인할 수 없어요"
# 가이드가 이름을 넣을 자리로 둔 말 ("[매장명] 방문 후기"의 [매장명]). 글자 그대로 찾을 말이 아니에요 (2026-12-10. 낱말 목록은 우리 기준)
# 점검 요청에는 제품 이름이 없어서 직접 확인으로 둬요. 초안은 블로거가 확인한 이름으로 바꿔요 (packages/draft/draft.py의 named)
NAME_SLOT = re.compile(r"[\[(【<{]?(?<![가-힣])(?:매장|제품|업체|상호|브랜드|가게|상품|업장)명[\])】>}]?")
SLOT_NOTE = "가이드의 {slot} 자리에 실제 이름을 넣었는지 직접 확인해 주세요"
# 협찬 문구·표기에서는 괄호로 감싼 "[출판사명]" 같은 말도 이름 자리로 봐요 (2026-12-10. 초안이 이름을 채우는 NAME_SLOT은 그대로)
ANY_SLOT = re.compile(NAME_SLOT.pattern + r"|[\[【<{][가-힣]{1,6}명[\]】>}]")
SLOT_JOSA = (("으로", "(?:으로|로)"), ("로", "(?:으로|로)"), ("과", "[과와]"), ("와", "[과와]"), ("이", "[이가]"), ("가", "[이가]"),
             ("은", "[은는]"), ("는", "[은는]"), ("을", "[을를]"), ("를", "[을를]"))
SLOT_GAPS_MAX = 2


def phrase_spans(text: str, phrase: str) -> list[tuple[int, int]]:
    """가이드 문구가 든 자리. 문구 속 이름 자리는 아무 이름과 맞고, 바로 뒤 조사는 받침에 따라 달라도 돼요 (2026-12-10).
    이름 자리를 채우지 않고 "[매장명]"·"○○"를 그대로 둔 곳은 문구가 든 자리가 아니에요 (2026-12-10 품질 점검 #3)."""
    parts = ANY_SLOT.split(phrase)
    if len(parts) == 1:
        return [(s, s + len(phrase)) for s in find_all(text, phrase)]
    # 이름 자리마다 되짚기가 30배씩 늘어요. 셋부터는 찾지 않아요 (긴 글에서 서버가 멈추지 않게. 글자 그대로 있으면 채우지 않은 것이에요)
    if len(parts) > SLOT_GAPS_MAX + 1:
        return []
    pattern = re.escape(parts[0])
    for part in parts[1:]:
        josa = next(((j, alt) for j, alt in SLOT_JOSA if part.startswith(j)), ("", ""))
        pattern += r"([^\n]{1,30}?)" + josa[1] + re.escape(part[len(josa[0]):])
    unfilled = lambda gap: ANY_SLOT.fullmatch(gap.strip()) or GUIDE_BLANK.search(gap)
    return [m.span() for m in re.finditer(pattern, text) if not any(unfilled(g) for g in m.groups())]


SLOT_BLANK = r"(?:" + ANY_SLOT.pattern + r"|[○◯△□]{2,}|ㅇㅇ|(?<![A-Za-z])(?:OO|XX)(?![A-Za-z]))"


def slot_left(text: str, phrase: str) -> bool:
    """가이드 문구를 옮겼는데 이름 자리를 "[매장명]" 그대로나 "○○"로 남겼는지 (2026-12-10. 초안은 이름을 모르면 ○○로 채워요)."""
    parts = ANY_SLOT.split(phrase)
    if len(parts) > SLOT_GAPS_MAX + 1:
        return phrase in text
    pattern = re.escape(parts[0])
    for part in parts[1:]:
        josa = next(((j, alt) for j, alt in SLOT_JOSA if part.startswith(j)), ("", ""))
        pattern += SLOT_BLANK + josa[1] + re.escape(part[len(josa[0]):])
    return re.search(pattern, text) is not None


# 화면 문구 (docs/plain-words.md): "(지금 N · 가이드 M 이상)" 모양으로 목표 숫자를 같이 보여 줘요.
# 가이드의 이상·이하를 그대로 써요. "넘게", "보다 많이"로 바꾸지 않아요.
def now(actual: int, need: int, unit: str, op: str = "이상") -> str:
    return f"(지금 {actual:,}{unit} · 가이드 {need:,}{unit} {op})"


def ieyo(unit: str) -> str:
    """단위 뒤의 "이에요/예요" (장이에요, 개예요)."""
    last = unit[-1] if unit else "요"
    return "이에요" if "가" <= last <= "힣" and (ord(last) - 0xAC00) % 28 else "예요"


# ── 원고 읽기 ────────────────────────────────────────────────────────────

class Draft:
    """점검 요청에서 판정에 쓰는 값을 한 번만 계산해 둬요."""

    def __init__(self, request: dict):
        self.req = request
        # 태그 칸까지 세는 방식의 키워드들 (check가 조건을 보고 채워요). 이 키워드는 횟수·반복·제목 키워드를 모두 같은 낱말만으로 봐요
        self.exact_words: set[str] = set()
        self.found: dict[tuple[str, str], list] = {}  # 키워드마다 찾은 자리 (keyword_spots). 조건 여럿이 같은 키워드를 물어도 한 번만 찾아요
        self.title_locked = False                    # 가이드가 제목을 정했는지 (check가 title_lock으로 채워요)
        # 자모가 나뉜 한글(NFD)은 합친 글자(NFC)로 바꿔 찾고 세요. 길이가 달라지니 원래 위치로 돌아갈 표를 둬요.
        self.title, self.title_map = nfc(request.get("title"))      # 제목 None = 모름
        draft, self.body_map = nfc(request["draft_text"])
        self.by_user = request.get("counts_source") == "user"
        self.text_mode = request.get("input_mode") == "text"
        # 체험단 배너가 글 맨 위에 있는지 (화면이 서식에서 찾아요). 글만 붙여 넣으면 그림을 못 봐서 None(모름)
        banner = request.get("banner_top")
        self.banner_top = banner if isinstance(banner, bool) and not self.text_mode else (None if self.text_mode else False)
        # 배너 후보 (2026-12-01): 글 맨 위에 있는 네이버 밖 주소 사진의 사이트 이름 (화면이 서식에서 찾아요). 목록에 없는 체험단 배너일 수 있어요
        guess = request.get("banner_candidate_host")
        self.banner_guess = guess.strip()[:80] if isinstance(guess, str) and guess.strip() and not self.text_mode and not self.banner_top else None

        # 원고를 줄마다 한 번 훑어서 두 가지를 만들어요.
        # - self.text: 찾을 때 쓰는 사본. 편집 화면 줄과 숨은 문자만 있는 줄을 같은 길이의 빈칸으로 바꿔요.
        #   길이가 원고와 같아서, 여기서 찾은 위치가 그대로 원고(draft_text)의 위치예요.
        # - body: 글자 수를 세는 본문. [사진] [동영상] [지도] 줄과 편집 화면 줄을 빼고, 숨은 문자와 \r을 지워요.
        search, counted = [], []
        self.inline_marks = 0          # 줄 가운데에 글자로 들어온 자리 글자 수 (줄바꿈이 빠진 붙여넣기)
        self.editor_lines = self.editor_photos = 0
        lines = draft.split("\n")
        skip = viewer_skip(lines)
        self.viewer_lines = sum(_key(lines[i]) not in EDITOR_LINES for i in skip)    # 편집 화면 줄과 겹치면 편집 화면 줄로만 세요        # 글만 붙여 넣었을 때만: 글쓰기 화면 블록의 동영상 제목·링크 카드 설명·지도 장소 이름과 주소 (서식이 있으면 구조로 이미 빠져요)
        # 맨 아래 태그 칸 (태그 칸까지 세는 키워드 횟수에만 써요, 2026-11-28). 요청의 tag_area(서식에서 찾았거나 블로거가 적은 것)와,
        # 보기 화면 줄 빼기로 뺀 줄 중 "#태그"로만 된 줄을 합쳐요(같은 태그는 한 번). "+11"처럼 접힌 태그는 글자가 없어서 수만 알아요
        tags = [w for i in sorted(skip) if (k := _key(lines[i])) and all(w.startswith("#") for w in k.split()) for w in k.split()]
        given = [nfc(t)[0] for t in request.get("tag_area") or [] if isinstance(t, str) and t.strip()]
        self.tag_area = list(dict.fromkeys(t.strip().lstrip("#") for t in given + tags))
        self.tags_unread = "tag_area" in request and request["tag_area"] is None and not self.tag_area      # 확장이 읽은 글: 태그 칸에 있는지 알 수 없어요
        self.tag_ask = TAG_AREA_CHECK if self.tags_unread else TAG_AREA_ASK
        filled = [i for i, line in enumerate(lines) if _key(line)]
        last = _key(lines[filled[-1]]) if filled else ""
        self.hidden_tags = int(last[1:4301]) if not given and filled and filled[-1] in skip and MORE_TAGS.fullmatch(last) else 0      # 파이썬은 4,300자리까지만 수로 읽어요
        editor = editor_skip(lines) - skip if self.text_mode else set()
        skip |= editor
        self.ai_marks, pos = [], 0
        for i, line in enumerate(lines):
            clean = HIDDEN.sub("", line)
            key = clean.strip()
            if " ".join(key.split()) == AI_MARK:
                at = pos + line.index("AI")
                self.ai_marks.append((at, at + len(AI_MARK)))
            pos += len(line) + 1
            if key in EDITOR_LINES or i in editor:
                self.editor_lines += 1
                self.editor_photos += key in PHOTO_LINES
            drop = key in EDITOR_LINES or i in skip
            if drop and counted and not counted[-1].strip():
                counted.pop()           # 뺀 줄 바로 앞의 빈 줄도 빼요 (서식으로 센 값과 공백 포함 수를 맞춰요)
            search.append(" " * len(line) if not key or drop else line)
            if key not in MARKS and not drop:
                marks = len(INLINE_MARK.findall(clean))
                self.inline_marks += marks
                counted.append(DRAFT_MARKS.sub("", clean))      # 자리 글자는 글자 수에 넣지 않아요
        self.text = "\n".join(search)
        body = "\n".join(counted)
        self.chars = len(re.sub(r"\s", "", body))        # 공백 제외
        # 공백 포함 = 문단 안의 글자와 띄어쓰기만 (2026-11-28 카티 결정). 줄바꿈·빈 줄·줄 앞뒤 공백은 세지 않아요.
        # 그래서 보기 화면·글쓰기 화면·글만 붙여넣기 어디서 복사해도 같은 값이에요
        self.chars_with_spaces = sum(len(line.strip()) for line in counted)
        # 구조가 빠진 붙여넣기 (2026-12-01, 우리 기준): 자리 글자가 줄 가운데에 있거나, 글만 붙여 넣었는데 글이 긴데도 글 있는 줄이
        # 거의 없을 때. 줄바꿈이 없으면 첫 문단과 사진 자리를 알 수 없어요. 서식째 읽은 글(확장, 글쓰기 화면 복사)은 문단이 그대로라서
        # 줄 수로는 보지 않아요 (사진을 아직 안 넣은 쓰는 중인 글을 잘못 알리지 않으려고요)
        self.flat = bool(self.inline_marks) or (self.text_mode and self.chars >= FLAT_MIN_CHARS
                                                and sum(1 for line in counted if line.strip()) <= FLAT_MAX_LINES)

        self.first_para = self._first_paragraph()
        self.sentences = [
            (m.start() + len(m.group()) - len(m.group().lstrip()), m.start() + len(m.group().rstrip()))
            for m in SENTENCE.finditer(self.text)
            if m.group().strip() and m.group().strip() not in MARKS
        ]
        self.sentence_starts = [start for start, _ in self.sentences]
        self.sentence_ends: dict[int, int] = {}        # 문장 번호 → 마침표까지 넣은 끝 (sentence_at)
        self.tag_reach: dict[str, Callable] = {}       # 글 → 해시태그 자리 (in_hashtag)
        self.links = self._links()
        self.links_asked = 0           # 이름이 달라 따로 넣어야 하는 링크 수 (check가 채워요)
        self.guide = None              # 가이드 글 (같이 받았을 때만. check가 채워요)
        self.map_starts = [p for m in request.get("media") or []
                           if m.get("kind") == "map" and (p := self.to_norm(m.get("start"))) is not None]

    def to_norm(self, pos):
        """요청에 적힌 원고 위치 → 찾는 사본(NFC)의 위치. 글자 경계가 아니면 None."""
        if not isinstance(pos, int) or isinstance(pos, bool):
            return None
        if self.body_map is None:
            return pos
        starts = self.body_map[0]
        i = bisect.bisect_left(starts, pos)
        return i if i < len(starts) and starts[i] == pos else None

    def to_orig(self, s: dict) -> None:
        """찾은 위치(NFC 사본 기준)를 받은 원고 그대로의 위치로 바꿔요."""
        table = self.title_map if s.get("field") == "title" else self.body_map
        if table and s["end"] > s["start"]:
            s["start"], s["end"] = table[0][s["start"]], table[1][s["end"] - 1]

    def _first_paragraph(self) -> tuple[int, int]:
        """본문 첫 문단: 첫 글 줄부터 첫 빈 줄(또는 첫 미디어 줄) 전까지."""
        start = end = None
        pos = 0
        for line in self.text.split("\n"):
            blank_or_mark = not line.strip() or line.strip() in MARKS
            if start is None:
                if not blank_or_mark:
                    start = pos
                    end = pos + len(line)
            elif blank_or_mark:
                break
            else:
                end = pos + len(line)
            pos += len(line) + 1
        return (start, end) if start is not None else (0, 0)

    def _links(self) -> list[dict]:
        """요청의 links와 본문에 적힌 주소를 모아, 같은 주소는 하나로 세요."""
        found: dict[tuple, dict] = {}

        def add(url: str, start):
            key = norm_url(url), phrases.tracked(url)      # 추적용 값이 다르면 따로 세요: 링크 수 판정은 전과 같고, 가이드 링크를 그대로 넣었는지도 볼 수 있어요
            if not key[0]:
                return
            span = None
            if isinstance(start, int) and self.text[start:start + len(url)] == url:
                span = body_span(start, start + len(url))
            item = found.setdefault(key, {"url": url, "span": None})
            item["span"] = item["span"] or span

        for link in self.req.get("links") or []:
            add(link.get("url") or "", self.to_norm(link.get("start")))
        for m in URL.finditer(self.text):
            url = m.group().rstrip(".,;:!?")
            add(url, m.start())
        return list(found.values())

    def sentence_at(self, pos: int) -> tuple[int, int]:
        """pos가 든 문장의 위치. 끝에는 마침표(. ! ?)까지 넣어요."""
        i = bisect.bisect_right(self.sentence_starts, pos) - 1
        if i < 0 or pos >= self.sentences[i][1]:
            return pos, pos + 1
        if i not in self.sentence_ends:                # 같은 문장을 여러 번 물어도 마침표는 한 번만 훑어요
            end = self.sentences[i][1]
            while end < len(self.text) and self.text[end] in ".!?":
                end += 1
            self.sentence_ends[i] = end
        return self.sentences[i][0], self.sentence_ends[i]

    def in_hashtag(self, text: str, pos: int) -> bool:
        """pos가 해시태그(#부터 공백 전까지) 안에 있는지. text는 제목이나 본문이에요."""
        if text not in self.tag_reach:
            self.tag_reach[text] = reach(m.span() for m in re.finditer(r"#\S*", text))
        return self.tag_reach[text](pos - 1) >= pos

    @functools.cached_property
    def low_from(self) -> int:
        """마지막 글 줄(빈 줄, 사진 같은 자리 줄, #태그 줄이 아닌 줄)의 시작. 여기부터 뒤로는 글이 없어요."""
        pos = last = 0
        for line in self.text.split("\n"):
            if line.strip() and line.strip() not in MARKS and not all(w.startswith("#") for w in line.split()):
                last = pos
            pos += len(line) + 1
        return last

    def text_after(self, pos: int) -> bool:
        """pos가 있는 줄 뒤에 글 문단이 있는지. 빈 줄, 해시태그 줄, 주소 줄, [사진] 같은 자리 표시 줄은 글이 아니에요."""
        return any(self.is_writing(line) for line in self.text[pos:].split("\n")[1:])

    @staticmethod
    def is_writing(line: str) -> bool:
        words = line.split()
        return bool(words) and line.strip() not in MARKS and not all(w.startswith("#") or URL.fullmatch(w) for w in words)

    def in_first_para(self, pos: int) -> bool:
        return self.first_para[0] <= pos < self.first_para[1]


def _key(line: str) -> str:
    return " ".join(HIDDEN.sub("", line).split())


def viewer_skip(lines: list[str]) -> set[int]:
    """보기 화면에서 딸려 온 줄 번호: 머리(제목·카테고리·프로파일·작성자 줄), 꼬리(CCL, 태그 목록, 공감, [출처]),
    링크 카드 글(주소 줄 아래 상품명·설명·도메인), 접기/펴기, 슬라이드 단추 글, 동영상 제목 줄."""
    keys = [_key(l) for l in lines]
    skip = set()
    filled = [i for i, k in enumerate(keys) if k]
    first = filled[:HEADER_LINES]
    for n, i in enumerate(first):
        if keys[i] in PROFILE_LINES:
            skip.update(j for j in range(i))         # 프로파일(모바일은 "프로필") 위는 제목과 카테고리
            skip.add(i)
            # 모바일: 프로필 → 작성자 이름 줄 → 날짜 줄이 따로 와요
            nxt = filled[n + 1:n + 3]
            if len(nxt) == 2 and len(keys[nxt[0]]) <= 20 and DATE_ONLY.fullmatch(keys[nxt[1]]):
                skip.update(nxt)
            break
    skip |= mobile_skip(keys, filled)
    in_tags = False
    for i, k in enumerate(keys):
        if not k:
            continue
        if (k in VIEWER_LINES or k.startswith(VIEWER_PREFIX) or SOURCE_LINE.fullmatch(k) or AUTHOR_DATE.fullmatch(k)
                or LIKES.fullmatch(k)):
            skip.add(i)
            in_tags = k == "태그"
            if k == "접기/펴기":
                nxt = next((j for j in range(i + 1, len(keys)) if keys[j]), None)
                if nxt is not None and VIDEO_TITLE.fullmatch(keys[nxt]):
                    skip.add(nxt)
            continue
        if in_tags and all(w.startswith("#") for w in k.split()):
            skip.add(i)                               # "태그" 아래 태그 목록
            continue
        in_tags = False
        if BARE_DOMAIN.fullmatch(k) and not URL.match(k):
            # 링크 카드: 주소 줄 → (빈 줄) → 상품명·설명 → (빈 줄) → 도메인 줄. 주소 줄을 찾을 때만 그 사이 글을 빼요
            # (주소 줄 자체는 글자 수 규칙 A대로 세고, 링크로도 세요)
            card, j = [i], i - 1
            while j >= 0 and i - j <= 6:
                if URL.fullmatch(keys[j]):
                    skip.update(card)
                    break
                if keys[j]:
                    card.append(j)
                j -= 1
    return skip


# ── 모바일 보기 화면 (2026-11-27 실제 모바일 화면에서 본 모양, 우리 기준) ─────────────────────────────
# 블록마다 앞뒤 기준 줄이 있을 때만 빼요. 블로거가 본문에 직접 쓴 줄은 기준 줄 사이가 아니면 남아요.
PROFILE_LINES = {"프로파일", "프로필"}
DATE_ONLY = re.compile(r"\d{4}\.\s?\d{1,2}\.\s?\d{1,2}\.(\s*\d{1,2}:\d{2})?|\d+\s*(초|분|시간|일)\s*전|방금\s*전|어제.*")
MAP_ANCHOR = "© NAVER Corp."
MAP_TAIL = {"예약", "이 장소의 다른 글", "길찾기", "공유"}       # 끝 줄까지의 사이 줄(체크인 안내 등)도 함께 빠져요
DISTANCE = re.compile(r"\d+(\.\d+)?\s?(m|km)")
CARD_TITLE = re.compile(r".+\s-\s[^-]{1,30}")                                           # 링크 카드 제목 "글 제목 - 사이트"
TAG_LINE = re.compile(r"#[^\s#]+")
MORE_TAGS = re.compile(r"\+\d+")                                                        # 태그 칸의 "+11"
MAP_BACK = 12                 # 지도 블록 앞쪽 장소 정보(영업시간·주차 등)를 찾는 줄 수


def mobile_skip(keys: list[str], filled: list[int]) -> set[int]:
    """모바일 보기 화면의 블록 글 줄 번호 (서식이 있든 없든 써요. 서식에서는 이런 줄이 원래 없어요).
    - 지도: "© NAVER Corp." 줄을 기준으로 뒤의 장소 이름·주소·예약·"이 장소의 다른 글"(그 사이 줄 포함), 앞의 거리 줄,
      그리고 같은 장소 이름이 앞쪽에 다시 나오면 거기부터(영업시간·주차 안내 등).
    - 동영상: 길이 줄(00:02) 뒤 2줄 안에 "재생"이 있을 때, 길이·제목·재생·재생 수·좋아요·좋아요 수·다시 나오는 제목.
    - 상품·링크 카드: 도메인만 있는 줄 위 3줄 안에 "제목 - 사이트" 줄이 있으면 그 줄부터 도메인 줄까지.
    - 태그 칸: 글 맨 끝에 "#태그" 하나씩인 줄이 이어지고, "+숫자" 줄이 있거나 그 태그가 모두 본문에 이미 있을 때."""
    skip = set()
    pos = {i: n for n, i in enumerate(filled)}
    for n, i in enumerate(filled):
        k = keys[i]
        if k == MAP_ANCHOR:
            block = [i]
            after = filled[n + 1:n + 6]
            tail = max((m for m, j in enumerate(after) if keys[j] in MAP_TAIL), default=None)
            name = keys[after[0]] if after else None
            if tail is not None:
                block += after[:tail + 1]
            elif len(after) >= 2 and ADDRESS.fullmatch(keys[after[1]]):
                block += after[:2]
            else:
                name = None
            before = filled[max(0, n - MAP_BACK):n]
            if before and DISTANCE.fullmatch(keys[before[-1]]):
                block.append(before[-1])
            start = next((j for j in before if name and keys[j] == name), None)
            if start is not None:
                block += [j for j in before if j >= start]
            skip.update(block)
        elif DURATION.fullmatch(k):
            after = filled[n + 1:n + 3]
            play = next((m for m, j in enumerate(after) if keys[j] == "재생"), None)
            if play is None:
                continue
            titles = [keys[j] for j in after[:play]]
            block, m = [i] + after[:play + 1], n + play + 2
            for want in ("count", "좋아요", "count"):                # 재생 수 → 좋아요 → 좋아요 수
                if m < len(filled) and (keys[filled[m]].isdigit() if want == "count" else keys[filled[m]] == want):
                    block.append(filled[m])
                    m += 1
            if m < len(filled) and keys[filled[m]] in titles:        # 영상 아래에 다시 나오는 제목
                block.append(filled[m])
            skip.update(block)
        elif BARE_DOMAIN.fullmatch(k) and not URL.match(k):
            above = filled[max(0, n - 3):n]
            top = next((j for j in above if CARD_TITLE.fullmatch(keys[j])), None)
            if top is not None:
                skip.update(j for j in above if j >= top)
                skip.add(i)
    # 태그 칸: 글 맨 끝의 "+숫자"와 그 위 "#태그" 하나씩인 줄들
    end = len(filled)
    more = end > 0 and bool(MORE_TAGS.fullmatch(keys[filled[-1]]))
    if more:
        end -= 1
    run = []
    while end - 1 - len(run) >= 0 and TAG_LINE.fullmatch(keys[filled[end - 1 - len(run)]]):
        run.append(filled[end - 1 - len(run)])
    if run:
        earlier = " ".join(keys[j] for j in filled[:pos[run[-1]]]).split()
        if more or all(keys[j] in earlier for j in run):
            skip.update(run)
            if more:
                skip.add(filled[-1])
    return skip


# 글쓰기 화면에서 글만 복사했을 때 블록 글을 알아보는 모양 (2026-11-27, 우리 기준)
DURATION = re.compile(r"\d{1,2}:\d{2}(:\d{2})?")                                       # 동영상 길이 00:03
VIDEO_BLOCK_END = {"대표", "AI 활용 설정", "동영상 설명을 입력하세요."}
ADDRESS = re.compile(r"(서울|부산|대구|인천|광주|대전|울산|세종|경기|강원|충청|충북|충남|전라|전북|전남|경상|경북|경남|제주)\S*"
                     r"(\s+\S+)*\s+\S+(시|군|구|읍|면|동|로|길)(\s+\S+)*")
SENTENCE_END = re.compile(r".*[.!?~요다]")


def editor_skip(lines: list[str]) -> set[int]:
    """글쓰기 화면에서 글만 복사했을 때 딸려 오는 블록 글의 줄 번호 (서식이 없을 때만 써요).
    - 동영상: 길이 줄(00:03)과 그 뒤 제목 줄(같은 제목이 두 번 올 수 있어요). 길이 줄 뒤 3줄 안에 "대표" 같은 편집 화면 줄이 있을 때만.
    - 링크 카드: "이미지 썸네일 삭제" 줄 뒤 도메인 줄까지의 제목·설명.
    - 지도: 주소 모양 줄(문장으로 끝나지 않는 것)과 바로 위 장소 이름 줄. 본문에 직접 쓴 주소 줄도 빠질 수 있어서
      글만 붙여 넣었을 때만 써요."""
    keys = [_key(l) for l in lines]
    filled = [i for i, k in enumerate(keys) if k]
    skip = set()
    for n, i in enumerate(filled):
        k = keys[i]
        if DURATION.fullmatch(k):
            after = filled[n + 1:n + 4]
            end = next((m for m, j in enumerate(after) if keys[j] in VIDEO_BLOCK_END), None)
            if end is not None:
                skip.add(i)
                skip.update(after[:end])                 # 길이 줄과 편집 화면 줄 사이 = 동영상 제목
        elif k == "이미지 썸네일 삭제":
            after = filled[n + 1:n + 5]
            dom = next((m for m, j in enumerate(after) if BARE_DOMAIN.fullmatch(keys[j]) and not URL.match(keys[j])), None)
            if dom is not None:
                skip.update(after[:dom + 1])
        elif len(k) <= 60 and ADDRESS.fullmatch(k) and not SENTENCE_END.fullmatch(k):
            skip.add(i)
            above = keys[filled[n - 1]] if n > 0 else ""
            if (above and len(above) <= 40 and not SENTENCE_END.fullmatch(above) and above not in MARKS
                    and above not in EDITOR_LINES and not URL.match(above)):
                skip.add(filled[n - 1])
    return skip


def count_posts(text: str) -> int:
    """글 개수: 머리 줄("프로파일"/"프로필") 바로 다음(빈 줄 건너뜀)에 작성자 ・ 날짜 줄이 오거나,
    모바일처럼 작성자 이름 줄과 날짜 줄이 따로 오는 곳의 수. 보기 화면이 아니면 0이에요."""
    keys = [k for k in (_key(l) for l in (text or "").split("\n")) if k]

    def head(i: int) -> bool:
        if keys[i] not in PROFILE_LINES or i + 1 >= len(keys):
            return False
        return bool(AUTHOR_DATE.fullmatch(keys[i + 1])) or (
            i + 2 < len(keys) and len(keys[i + 1]) <= 20 and bool(DATE_ONLY.fullmatch(keys[i + 2])))
    return sum(head(i) for i in range(len(keys)))


# 앞 글자와 합쳐지는 글자: 결합 부호, 한글 가운뎃소리·끝소리 자모 (U+1160~11FF, U+D7B0~D7FF)
def _joins(ch: str) -> bool:
    return bool(unicodedata.combining(ch)) or "\u1160" <= ch <= "\u11ff" or "\ud7b0" <= ch <= "\ud7ff"


def nfc(text):
    """(NFC로 바꾼 글, 위치 표). 이미 NFC면 표는 None이에요.

    표는 (starts, ends): 바꾼 글의 k번째 글자가 원래 글의 starts[k]부터 ends[k] 전까지에서 왔다는 뜻이에요.
    합쳐지는 글자 묶음마다 따로 바꿔요. ponytail: 묶음 사이에서 합쳐지는 드문 글자는 합치지 않아요.
    """
    if text is None or unicodedata.is_normalized("NFC", text):
        return text, None
    out, starts, ends, i = [], [], [], 0
    while i < len(text):
        j = i + 1
        while j < len(text) and _joins(text[j]):
            j += 1
        piece = unicodedata.normalize("NFC", text[i:j])
        out.append(piece)
        starts += [i] * len(piece)
        ends += [j] * len(piece)
        i = j
    return "".join(out), (starts, ends)


norm_url = phrases.norm_url


def reach(ranges) -> Callable[[int], int]:
    """자리 (시작, 끝)들을 받아, "s나 그 앞에서 시작하는 자리 가운데 가장 뒤의 끝"을 돌려주는 함수를 만들어요 (없으면 -1).
    s가 어느 자리 안에 있는지 볼 때 자리를 하나씩 훑지 않아도 돼요."""
    ranges = sorted(ranges)
    starts, far = [a for a, _ in ranges], list(itertools.accumulate((b for _, b in ranges), max))

    def at(s: int) -> int:
        i = bisect.bisect_right(starts, s)
        return far[i - 1] if i else -1
    return at


def find_all(text: str, needle: str) -> list[int]:
    """겹치지 않게 앞에서부터 찾은 위치."""
    out, i = [], 0
    if not needle:
        return out
    while (i := text.find(needle, i)) != -1:
        out.append(i)
        i += len(needle)
    return out


def body_span(start: int, end: int) -> dict:
    return {"start": start, "end": end}


def span(field: str, start: int, end: int) -> dict:
    return {"start": start, "end": end, "field": "title"} if field == "title" else body_span(start, end)


def ordered(spans: list[dict]) -> list[dict]:
    """제목 먼저, 그다음 본문 앞에서부터. 같은 자리는 한 번만."""
    seen, out = set(), []
    for s in sorted(spans, key=lambda s: (s.get("field") != "title", s["start"], s["end"])):
        key = (s.get("field"), s["start"], s["end"])
        if key not in seen:
            seen.add(key)
            out.append(s)
    return out


def fields(d: Draft, scope: str) -> tuple[list[tuple[str, str]], bool]:
    """scope에 맞는 (field, 글) 목록과, 제목을 몰라서 못 본 곳이 있는지."""
    if scope not in ("title", "body", "title_and_body"):
        raise ValueError("scope")
    out, unknown = [], False
    if scope != "body":
        if d.title is None:
            unknown = True
        else:
            out.append(("title", d.title))
    if scope != "title":
        out.append(("body", d.text))
    return out, unknown


def strs(value, allow_empty: bool = False) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(v, str) and v.strip() for v in value):
        raise ValueError("list of strings")
    if not value and not allow_empty:
        raise ValueError("empty list")
    return value


def number(value) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError("number")
    return value


def quoted(items) -> str:
    return ", ".join(f'"{i}"' for i in items)


def capped(spans, note: str) -> tuple[list[dict], str]:
    """위치가 너무 많으면 앞에서부터 MAX_SPANS곳만 남겨요. 개수(actual)는 그대로예요."""
    return ordered(list(spans))[:MAX_SPANS], note


def result(cond: dict, status: str, note: str, spans=(), expected=None, actual=None, unit=None) -> dict:
    spans, note = capped(spans, note)
    return {
        "condition_id": cond["id"],
        "label": cond["label"],
        "status": status,
        "expected": expected,
        "actual": actual,
        "unit": unit,
        "note": note,
        "draft_spans": spans,
    }


# ── 조건별 규칙 ──────────────────────────────────────────────────────────

NESTED = "긴 키워드 안에 든 짧은 키워드는 빼고 셌어요"


def nested_starts(text: str, word: str, words) -> set[int]:
    """더 긴 키워드 안에 있어서 word로 또 세지 않을 자리 ("건성 수분크림" 안의 "수분크림")."""
    return {i for w in words if word != w and word in w for a in find_all(text, w) for i in range(a, a + len(w))}


def rule_title_keyword(c, p, d):
    keywords = strs(p["keywords"])
    slots = [k for k in keywords if NAME_SLOT.search(k)]
    keywords = [k for k in keywords if k not in slots]
    if not keywords:
        return result(c, "hold", SLOT_NOTE.format(slot=slots[0]))
    pick = p.get("pick", "any")
    need = len(keywords) if pick in ("each", "both") else min(pick, len(keywords)) if isinstance(pick, int) else 1      # 정수: "3개 중 2개 이상" (2026-12-29)
    most = limits.said(guide_line(c), r"제목|키워드|검색어", "개")      # "1개만", "2개 이하" (2027-01-02 카티 결정)
    most = most if most and most.hi and most.hi < len(keywords) else None
    need = 1 if most and need > most.hi else need
    if d.title is None:
        return result(c, "hold", TITLE_UNKNOWN, expected=need, unit="개")
    spans, found = [], []
    for k in keywords:
        hits = keyword_hits(d, d.title, k)
        if hits:
            found.append(k)
            spans += [span("title", s, s + len(k)) for s in hits]
    if pick == "both":
        # 가이드가 "전부"인지 "하나 이상"인지 말하지 않은 4개 이상 목록: 두 해석을 같이 보여 줘요 (우리 기준)
        every, one = len(found) == len(keywords), bool(found)
        note = (f"제목에 {quoted(found)}{josa(found[-1], 'ga')} 있어요" if every else
                f"제목에 키워드를 넣어 주세요. 고를 키워드: {quoted(keywords)}" if not one else
                f"키워드를 모두 넣는지 하나만 넣는지 가이드를 확인해 주세요. 제목에 있는 키워드: {quoted(found)}")
        status = "kept" if every else "missing" if not one else "hold"
        return result(c, status, note, spans, need, len(found), "개")
    if most:
        each = {k: [s for s in keyword_hits(d, d.title, k) if s not in nested_starts(d.title, k, keywords)] for k in found}
        own = [k for k in found if each[k] and not ("+" in guide_line(c) and k in guide_line(c))]      # "선택 키워드 1~2개 + 가게 이름"의 가게 이름은 그 수에 안 들어요
        apart = ordered([span("title", s, s + len(k)) for k in own for s in each[k]])
        if len(own) > most.hi:
            clear = most.sure and not most.soft and all(a["end"] <= b["start"] for a, b in zip(apart, apart[1:]))      # 겹쳐 쓴 키워드는 몇 개인지 분명하지 않아요
            note = f"제목의 키워드를 {len(own) - most.hi}개 빼 주세요" if clear else "제목에 키워드를 이만큼 넣어도 되는지 확인해 주세요"
            return result(c, "missing" if clear else "hold", f"{note} {now(len(own), most.hi, '개', '이하')}. 제목에 있는 키워드: {quoted(own)}", spans, need, len(own), "개")
    if len(found) >= need:
        if isinstance(pick, int) and (own := sum(any(s not in nested_starts(d.title, k, keywords) for s in keyword_hits(d, d.title, k)) for k in found)) < need:
            return result(c, "hold", f"제목의 키워드는 {own}개예요 (가이드 {need}개 이상). {NESTED}. 직접 확인해 주세요", spans, need, own, "개")
        return result(c, "kept", f"제목에 {quoted(found)}{josa(found[-1], 'ga')} 있어요", spans, need, len(found), "개")
    if need == 1:
        note = f"제목에 키워드 하나를 넣어 주세요. 고를 키워드: {quoted(keywords)}"
    elif need < len(keywords):
        note = f"제목에 키워드를 {need - len(found)}개 더 넣어 주세요 {now(len(found), need, '개')}. 고를 키워드: {quoted(k for k in keywords if k not in found)}"
    else:
        note = f"제목에 {quoted(k for k in keywords if k not in found)}도 넣어 주세요"
    stuck = next((a for k in keywords if k not in found for a in [attached(d, d.title, k)] if a), None)
    if stuck:
        note += f". {attached_note(stuck)}"
    return result(c, "missing", note, spans, need, len(found), "개")


def body_front_note(d: Draft, spans: list[dict]) -> str:
    """본문 키워드가 글 앞부분에 없으면 붙이는 안내. 판정(상태)은 바꾸지 않아요."""
    body = [s["start"] for s in spans if s.get("field") != "title"]
    if not body:
        return ""
    # 앞의 빈칸(편집 화면 줄)과 빈 줄은 빼고, 첫 글자부터 BODY_FRONT_CHARS자까지를 앞부분으로 봐요
    first = len(d.text) - len(d.text.lstrip())
    return "" if min(body) < first + BODY_FRONT_CHARS else ". 글 앞부분에도 한 번 넣어 보세요"


FREE_EMPTY = "직접 고른 키워드는 저희가 알 수 없어요. 횟수를 직접 확인해 주세요"


def keyword_spots(d: Draft, field: str, text: str, word: str) -> list[tuple[dict, bool]]:
    """키워드를 찾은 자리와, 그 자리가 글 속 #태그 안인지."""
    if (field, word) not in d.found:
        tagged = "#" in text
        d.found[field, word] = [(span(field, s, s + len(word)), tagged and d.in_hashtag(text, s)) for s in find_all(text, word)]
    return d.found[field, word]


def rule_keyword_count(c, p, d):
    need = number(p["min"])
    if p.get("free") is True and not p.get("keywords"):
        # 가이드라인 칸 형식의 자율 키워드: 블로거가 조건표에 적어야 셀 수 있어요
        return result(c, "hold", FREE_EMPTY, (), need, None, "회")
    keywords = strs(p["keywords"])
    if p.get("scope") == "title_body_tags":
        return tag_scope_count(c, p, d, need, keywords)
    texts, unknown = fields(d, p.get("scope", "body"))
    # 본문에 직접 쓴 #해시태그 안의 키워드도 본문 횟수에 세요 (2026-11-27 카티 결정). 맨 아래 태그 칸은 원고(draft_text)에
    # 없어서(서식) 또는 보기 화면 줄 빼기로(글자만) 세지 않아요.
    found = {k: [x for f, t in texts for x in keyword_spots(d, f, t, k)] for k in keywords}
    per = {k: [s for s, _ in v] for k, v in found.items()}
    tags = {k: sum(tag for _, tag in v) for k, v in found.items()}

    def told(k: str) -> str:
        return f'"{k}" {len(per[k])}번'

    def tag_filled(ks: list[str]) -> str:
        """해시태그를 빼면 기준에 못 미치는 키워드 안내 (판정은 지킴 그대로)."""
        short = [k for k in ks if len(per[k]) - tags[k] < need <= len(per[k])]
        if not short:
            return ""
        return f". {quoted(short)}{josa(short[-1], 'eul')} 본문에도 넣어 보세요"

    if p.get("pick") == "both":
        # 가이드가 키워드마다인지 하나만인지 말하지 않았을 때: 두 해석을 같이 보여 줘요 (우리 기준)
        counts = {k: len(per[k]) for k in keywords}
        every, one = all(n >= need for n in counts.values()), any(n >= need for n in counts.values())
        actual = max(counts.values())
        spans = [s for v in per.values() for s in v]
        note = (f"키워드를 모두 충분히 넣었어요 (가이드 각 {need}번 이상)" if every else
                f"키워드를 {need}번 이상 넣어 주세요" if not one else
                f"키워드마다 {need}번인지 하나만 {need}번인지 가이드를 확인해 주세요") + ". 지금: " + ", ".join(told(k) for k in keywords)
        status = "kept" if every else "missing" if not one else "hold"
        note += tag_filled([k for k in keywords if counts[k] >= need])
        if status != "kept" and unknown:
            status = "hold"
        return result(c, status, note + body_front_note(d, spans), spans, need, actual, "회")
    if p.get("pick") == "sum":
        # 미션 칩 형식 "본문 키워드 중 1개 이상을 선택하여 총 5회 이상": 고른 키워드의 합계로 세요
        actual = sum(len(v) for v in per.values())
        spans = [s for v in per.values() for s in v]
        ok = actual >= need
        used = ", ".join(told(k) for k in keywords if per[k])
        if not used:
            note = f"키워드를 합계 {need}번 넣어 주세요 {now(0, need, '번')}. 고를 키워드: {quoted(keywords)}"
        elif ok:
            note = f"키워드를 합계 {actual}번 넣었어요 (가이드 합계 {need}번 이상). {used}"
            if actual - sum(tags.values()) < need:
                note += ". 본문에도 넣어 보세요"
        else:
            note = f"키워드를 합쳐 {need - actual}번 더 넣어 주세요 {now(actual, need, '번')}. {used}"
    elif p.get("pick", "any") == "each":
        short = [k for k in keywords if len(per[k]) < need]
        actual = min(len(v) for v in per.values())
        spans = [s for v in per.values() for s in v]
        ok = not short
        note = (f"키워드를 모두 충분히 넣었어요 (가이드 각 {need}번 이상)" + tag_filled(keywords) if ok else
                f"키워드 {len(short)}개를 더 넣어 주세요 (가이드 각 {need}번 이상). "
                + ", ".join(f'"{k}" {need - len(per[k])}번 더' for k in short) + ". 지금: " + ", ".join(told(k) for k in short))
    else:
        actual = max(len(v) for v in per.values())
        top = [k for k in keywords if len(per[k]) == actual]      # 동률이면 전부
        spans = [s for k in top for s in per[k]]
        each_word = " 각" if len(top) > 1 else ""
        ok = actual >= need
        if ok:
            note = f"{quoted(top)}{josa(top[-1], 'ga')}{each_word} {actual}번 있어요 (가이드 {need}번 이상)"
        elif len(keywords) == 1:
            k = keywords[0]
            note = f'"{k}"{josa(k, "eul")} {need - actual}번 더 넣어 주세요 {now(actual, need, "번")}'
        elif actual == 0:
            note = f"키워드 하나를 {need}번 넣어 주세요 {now(0, need, '번')}. 고를 키워드: {quoted(keywords)}"
        else:
            note = f"키워드 하나를 {need - actual}번 더 넣어 주세요 {now(actual, need, '번')}"
        if len(keywords) > 1 and not ok:       # 모자라면 키워드별 횟수를 모두 보여 줘요
            note += ". 지금: " + ", ".join(told(k) for k in keywords)
        if ok:
            note += tag_filled(top)
    # 2026-12-02 밤 카티 결정: 가이드 협찬 문구 안의 키워드도 횟수에 세요. 대신 몇 번이 문구 안인지 같이 보여 줘요
    far = reach(getattr(d, "disclosure_ranges", []))
    inside = {k: sum(1 for s in per[k] if s.get("field") != "title" and far(s["start"]) > s["start"]) for k in keywords}
    if any(inside.values()):
        said = [f'"{k}" ' if len(keywords) > 1 else "" for k in keywords]
        note += ". " + ", ".join(f"{w}협찬 문구 안 {inside[k]}번 포함" for w, k in zip(said, keywords) if inside[k])
    if not ok and unknown:
        return result(c, "hold", f"본문만으로는 모자라요. {TITLE_UNKNOWN}", spans, need, actual, "회")
    return result(c, "kept" if ok else "missing", note + body_front_note(d, spans), spans, need, actual, "회")


# 태그 칸까지 세는 키워드 (2026-11-28 카티 확정, 실제 글 검수 통과로 확인): 제목 + 본문(본문 해시태그 포함) + 맨 아래 태그 칸을
# 합쳐, 정확히 같은 낱말만 세요. 다른 업체는 rule_keyword_count의 원래 방식(포함 세기, 태그 칸 뺌) 그대로예요.
PARTICLES = ("에서", "으로", "은", "는", "이", "가", "을", "를", "도", "의", "에", "로", "와", "과")
TAG_AREA_ASK = "태그 칸에 넣은 태그를 적어 주세요"
TAG_AREA_CHECK = "발행할 때 태그 칸에 넣었는지 확인해 주세요"      # 확장: 발행 창의 태그 칸은 읽을 수 없어요 (2027-01-01 카티 결정)


def word_hits(text: str, k: str) -> list[int]:
    """정확히 같은 낱말의 위치: 앞은 낱말 경계(글 처음, 띄어쓰기, 문장부호, #), 뒤는 낱말 경계나 조사 하나 + 경계."""
    def edge(i: int) -> bool:
        return i >= len(text) or not WORD_CHAR.match(text[i])
    out = []
    for s in find_all(text, k):
        e = s + len(k)
        if (s == 0 or not WORD_CHAR.match(text[s - 1])) and (edge(e) or any(
                text.startswith(p, e) and edge(e + len(p)) for p in PARTICLES)):
            out.append(s)
    return out


def exact_words(conds: list[dict]) -> set[str]:
    """태그 칸까지 세는 방식(제목 + 본문 + 태그 칸, 같은 낱말만)으로 세는 키워드들 (2026-12-01).
    횟수만 같은 낱말로 세고 반복 검사와 제목 키워드는 글자가 들어 있으면 세던 것을, 세 검사 모두 같은 기준으로 맞춰요."""
    out: set[str] = set()
    for c in conds:
        p = c.get("params") if isinstance(c.get("params"), dict) else {}
        if c.get("type") == "keyword_count" and c.get("countable") and p.get("scope") == "title_body_tags":
            out.update(k for k in (p.get("keywords") if isinstance(p.get("keywords"), list) else []) if isinstance(k, str) and k)
    return out


def keyword_hits(d: Draft, text: str, k: str) -> list[int]:
    """키워드 자리. 태그 칸까지 세는 방식의 키워드는 같은 낱말만, 그 밖에는 글자가 들어 있으면 세요."""
    return word_hits(text, k) if k in d.exact_words else find_all(text, k)


def attached(d: Draft, text: str | None, k: str) -> tuple[str, str] | None:
    """같은 낱말만 세는 키워드가 다른 말에 붙어 있는 첫 곳: (붙여 쓴 말, 띄어 쓴 모양). 없으면 None."""
    if k not in d.exact_words or not text:
        return None
    same = set(word_hits(text, k))
    for s in find_all(text, k):
        if s in same:
            continue
        left, right = s, s + len(k)
        while left > 0 and WORD_CHAR.match(text[left - 1]):
            left -= 1
        while right < len(text) and WORD_CHAR.match(text[right]):
            right += 1
        return text[left:right], " ".join(part for part in (text[left:s], k, text[s + len(k):right]) if part)
    return None


def attached_note(found: tuple[str, str]) -> str:
    return f"'{found[0]}'{josa(found[0], 'eul')} '{found[1]}'{josa(found[1], 'ro')} 띄어 써 주세요"


def tag_scope_where(d: Draft, k: str) -> tuple[list[dict], list[dict], int]:
    """(제목 위치, 본문 위치, 태그 칸 횟수). 태그 칸은 원고 밖이라 위치 없이 횟수만이에요.
    본문 #해시태그와 태그 칸에 같은 태그가 있어도 따로 세요. 이 형식의 기준이 그래요 (검수를 통과한 실제 글의 정답과 같아요.
    2026-12-01에 한 번만 세게 바꿨다가 실제 사례 비교가 어긋나서 되돌렸어요)."""
    return ([span("title", s, s + len(k)) for s in word_hits(d.title or "", k)],
            [body_span(s, s + len(k)) for s in word_hits(d.text, k)],
            sum(len(word_hits("#" + t, k)) for t in d.tag_area))


def tag_scope_count(c, p, d, need: int, keywords: list[str]):
    where = {k: tag_scope_where(d, k) for k in keywords}
    n = {k: len(t) + len(b) + g for k, (t, b, g) in where.items()}
    told = lambda k: f'"{k}" {n[k]}번 (제목 {len(where[k][0])} + 본문 {len(where[k][1])} + 태그 칸 {where[k][2]})'
    if p.get("pick") == "each":
        short = [k for k in keywords if n[k] < need]
        ok, actual, shown = not short, min(n.values()), short or keywords
        head = "모든 키워드가 기준을 넘어요" if ok else "기준보다 적은 키워드"
    else:                                                 # any: 고른 키워드 중 하나가 기준을 넘으면 지킴
        actual = max(n.values())
        ok, shown = actual >= need, keywords
        head = f"{need}번 이상 쓴 키워드가 있어요" if ok else f"{need}번 이상 쓴 키워드가 없어요"
    spans = [s for k in keywords for part in where[k][:2] for s in part]
    note = f"{head}: " + ", ".join(told(k) for k in shown)
    stuck = None if ok else next((a for k in keywords for text in (d.title, d.text) for a in [attached(d, text, k)] if a), None)
    if stuck:
        note += f". {attached_note(stuck)}"
    status = "kept" if ok else "missing"
    if not ok and d.hidden_tags:
        status, note = "hold", note + f". 접힌 태그 {d.hidden_tags}개는 저희가 확인할 수 없어요. 태그 칸을 펼쳐 확인해 주세요"
    if not ok and not d.tag_area:         # 글쓰기 화면 복사에는 태그 칸이 따라오지 않아요 (화면이 태그 입력칸을 보여 줘요)
        status, note = "hold", note + f". {d.tag_ask}"
    if not ok and d.title is None:
        status, note = "hold", note + f". {TITLE_UNKNOWN}"
    return result(c, status, note, spans, need, actual, "회")


def rule_length(c, p, d):
    """본문 글 블록의 글자. 가이드가 정한 기준(없으면 공백 포함)으로 판정해요."""
    need = number(p["min"])
    count_spaces = p.get("count_spaces")
    with_spaces = count_spaces is not False
    actual = d.chars_with_spaces if with_spaces else d.chars
    if actual >= need:
        note = f"글자 수가 충분해요 {now(actual, need, '자')}"
    else:
        note = f"{need - actual:,}자 더 써 주세요 {now(actual, need, '자')}"
    if not with_spaces:                 # 글쓰기 화면의 글자 수와 다르게 보일 수 있어서 이것만 같이 적어요
        note += ". 띄어쓰기를 뺀 글자 수예요"
    return result(c, "kept" if actual >= need else "missing", note, (), need, actual, "자")


GIF_HOLD = "움짤(GIF) 수를 확인할 수 없어요. 직접 확인해 주세요"


def gif_or_video(c, need: int, gifs, video):
    """동영상 수 + 움짤 수. 아는 수만으로 넘으면 지킴, 모르는 수가 결과를 바꿀 수 있으면 판단 보류예요."""
    known = lambda v: isinstance(v, int) and not isinstance(v, bool)
    total = (gifs if known(gifs) else 0) + (video if known(video) else 0)
    parts = [f"{name} {n}개" for name, n in (("동영상", video), ("움짤", gifs)) if known(n)]
    if total >= need:
        return result(c, "kept", f"동영상과 움짤이 {total}개예요 (가이드 {need}개 이상)", (), need, total, "개")
    if len(parts) < 2:
        what = "움짤" if not known(gifs) else "동영상"
        return result(c, "hold", f"{what} 수를 확인할 수 없어요. 직접 확인해 주세요", (), need, None, "개")
    return result(c, "missing", f"동영상이나 움짤을 {need - total}개 더 넣어 주세요 {now(total, need, '개')}",
                  (), need, total, "개")


def count_rule(key: str, name: str, unit: str):
    def rule(c, p, d):
        need = number(p["min"])
        if key == "photo_count" and p.get("gif") is True:     # 움짤 개수 조건 (사진 수에는 GIF를 1장으로 넣어요, 2026-11-29)
            gifs = d.req.get("gif_count")                     # 화면이 서식에서 센 움짤 수 (2026-12-01). 모르면 직접 볼 것
            if p.get("include_video") is True:                # "동영상 또는 움짤 1개 이상": 둘을 합쳐 세요 (#124)
                return gif_or_video(c, need, None if d.text_mode else gifs, d.req.get("video_count"))
            if not isinstance(gifs, int) or isinstance(gifs, bool) or d.text_mode:
                return result(c, "hold", GIF_HOLD, (), need, None, "개")
            if gifs >= need:
                return result(c, "kept", f"움짤(GIF) {gifs}개예요 (가이드 {need}개 이상)", (), need, gifs, "개")
            return result(c, "missing", f"움짤(GIF)을 {need - gifs}개 더 넣어 주세요 {now(gifs, need, '개')}",
                          (), need, gifs, "개")
        actual = d.req.get(key)
        seen = d.editor_photos if key == "photo_count" else 0       # 편집 화면 줄로 센 사진 수 (확실하지 않은 값)
        if actual is None and not seen:
            return result(c, "hold", f"{name} 수를 확인할 수 없어요", (), need, None, unit)
        if actual is None:          # 받은 숫자가 없을 때만 편집 화면 줄 수를 써요
            actual = seen
        if key == "photo_count" and p.get("include_video") is True:
            # 가이드라인 칸 형식 "동영상을 포함하여 사진은 최소 15장": 동영상도 장수에 넣어요
            video = d.req.get("video_count")
            if video is None:
                return result(c, "hold", "동영상 수를 확인할 수 없어요",
                              (), need, None, unit)
            actual += video
        if actual >= need:
            return result(c, "kept", f"{name} {actual}{unit}{ieyo(unit)} (가이드 {need}{unit} 이상)", (), need, actual, unit)
        return result(c, "missing", f"{name}을 {need - actual}{unit} 더 넣어 주세요 {now(actual, need, unit)}", (), need, actual, unit)
    return rule


MAP_PLACE = "지도 위치는 저희가 확인할 수 없어요. 직접 확인해 주세요"


def rule_map(c, p, d):
    has_map = d.req.get("has_map")
    position = p.get("position")
    if has_map is None:
        return result(c, "hold", "지도를 넣었는지 확인할 수 없어요")
    if not has_map:
        return result(c, "missing", "지도를 넣어 주세요")
    if position is None:
        return result(c, "kept", "지도가 있어요")
    if position != "bottom":
        return result(c, "hold", MAP_PLACE)
    starts = d.map_starts
    if not starts:
        return result(c, "hold", MAP_PLACE)
    last = max(starts)
    spans = [body_span(last, last + len("[지도]"))]
    if d.text_after(last):
        if p.get("strict") is False:      # 가이드라인 칸 형식: 위치가 달라도 검수를 통과한 글이 있어서 확인해 주세요로 (2026-11-28)
            return result(c, "hold", "지도 뒤에 글이 더 있어요. 가이드가 말한 자리가 맞는지 확인해 주세요", spans)
        return result(c, "missing", "지도를 글 맨 아래로 옮겨 주세요. 지금은 지도 뒤에 글이 더 있어요", spans)
    return result(c, "kept", "지도가 글 맨 아래에 있어요", spans)


LINK_COPY = "가이드의 링크를 그대로 복사해 넣었는지 확인해 주세요"      # 같은 페이지인데 가이드 링크의 추적용 값이 없거나 달라요


def rule_link(c, p, d):
    need = number(p.get("min", 1))
    url = p.get("url")
    most = limits.said(guide_line(c), r"링크|주소|URL|url", "개")      # "1개 이하" (2027-01-02 카티 결정)
    if most and most.hi is not None:
        urls, spans = {norm_url(l["url"]) for l in d.links if l["url"]}, [l["span"] for l in d.links if l["span"]]
        limit = now(len(urls), most.hi, "개", "이하")
        if len(urls) > max(most.hi, d.links_asked):
            clear = most.sure and not most.soft and not url and "외부" not in guide_line(c)      # 어느 링크가 "외부"인지는 분명하지 않아요
            return result(c, "missing" if clear else "hold", f"{f'링크를 {len(urls) - most.hi}개 빼 주세요' if clear else '링크를 이만큼 넣어도 되는지 확인해 주세요'} {limit}", spans, need, len(urls), "개")
        if not url and most.lo is None and most.sure:      # 최대만 정했으면 하나도 없어도 돼요
            if d.text_mode:
                return result(c, "hold", "링크 카드는 저희가 확인할 수 없어요. 직접 확인해 주세요", spans, need, len(urls), "개")
            return result(c, "kept", f"링크 수가 맞아요 {limit}", spans, need, len(urls), "개")
    if url:
        hits = [l for l in d.links if l["url"] and norm_url(l["url"]) == norm_url(url)]
        same = [l for l in hits if phrases.tracked(url) <= phrases.tracked(l["url"])]      # 내 링크에만 값이 더 붙은 것은 같은 주소예요
        spans = [l["span"] for l in same or hits if l["span"]]
        if hits:
            return result(c, "kept" if same else "hold", "가이드가 정한 주소의 링크가 있어요" if same else LINK_COPY, spans, 1, 1, "개")
        actual, note = 0, "가이드가 정한 주소의 링크를 넣어 주세요. 지금은 그 주소가 없어요"
    else:
        actual = len(d.links)
        spans = [l["span"] for l in d.links if l["span"]]
        if need <= actual < d.links_asked and phrases.link_names(c):      # 어느 링크가 빠졌는지는 몰라요 (2026-12-22)
            return result(c, "hold", f"링크가 모자라요 {now(actual, d.links_asked, '개')}. 이 링크를 넣었는지 직접 확인해 주세요",
                          spans, need, actual, "개")
        if actual >= need:
            return result(c, "kept", f"링크 {actual}개가 있어요 (가이드 {need}개 이상)",
                          spans, need, actual, "개")
        note = f"링크를 {need - actual}개 더 넣어 주세요 {now(actual, need, '개')}"
    if d.text_mode:
        return result(c, "hold", "링크 카드는 저희가 확인할 수 없어요. 직접 확인해 주세요",
                      (), need if not url else 1, actual, "개")
    return result(c, "missing", note, (), need if not url else 1, actual, "개")


def links_asked(conds: list[dict]) -> int:
    """가이드가 이름을 달리해 따로 넣으라고 한 링크의 수 ("구매 링크"와 "유튜브 링크"). 하나뿐이면 0이에요."""
    apart: list[dict] = []
    for c in countable(conds, "link"):
        if phrases.link_names(c) and all(phrases.other_link(c, a) for a in apart):
            apart.append(c)
    return len(apart) if len(apart) > 1 else 0


def tags_go_last(c: dict) -> bool:
    """가이드가 태그를 글 맨 아래에 넣으라고 한 항목인지. 협찬 문구처럼 가이드 문장의 낱말로 읽어요 (조건 형식에는 태그 자리가 없어요. 2026-12-22).
    "하단에 지도, 태그 5개"처럼 자리가 다른 것에 붙은 말과, "하단에 적힌 태그"처럼 태그가 적힌 곳을 말한 것은 보지 않아요."""
    said = [q.get("text") or "" for q in [c.get("guide_quote") or {}, *(c.get("extra_quotes") or [])]]
    return any(BOTTOM_WORDS.search(part) and not TOP_WORDS.search(part) and not re.search(r"하단\s*+(?:의|에\s*+(?:있는|적|안내|기재|제시|나온))|지도|배너|문구|링크|주소|사진|이미지|영상", part)
               for text in said for part in re.split(r"[,.\n·]", text))


def last_tags(d) -> set[str]:
    """글 맨 아래에 있는 태그: 뒤에 다른 글 줄이 없는 본문 태그와, 태그 칸의 태그(본문에 없는 태그도 태그 칸에 넣은 것으로 봐요)."""
    low: set[str] = set()
    for line in reversed(d.text.split("\n")):
        low |= {t.lower() for t in BODY_TAG.findall(line)}
        if d.is_writing(line):
            break
    body = {t.lower() for t in BODY_TAG.findall(d.text)}
    named = lambda tags: {"#" + h.lstrip("#").lower() for h in tags if isinstance(h, str)}
    return low | named(d.tag_area) | (named(d.req.get("hashtags") or []) - body)


BODY_TAG = re.compile(r"#\w+")
TAG_PLACE = "태그는 있어요. 가이드대로 글 맨 아래에 있는지 직접 확인해 주세요"


def rule_hashtag(c, p, d):
    out = count_tags(c, p, d)
    if out["status"] != "kept" and phrases.nice_tags(c):
        out.update(status="hold", note=f"가이드가 권한 태그예요. {out['note']}")
    if out["status"] != "kept" or not tags_go_last(c):
        return out
    low, tags = last_tags(d), {"#" + t.lstrip("#").lower() for t in p.get("tags") or []}
    need = tags_needed(p, tags)
    if len(low & tags) < need or len(low) < number(p.get("min") or 0):
        out.update(status="hold", note=TAG_PLACE)
    return out


def tags_needed(p: dict, tags) -> int:
    pick = p.get("pick", "each")
    return 0 if not tags else len(tags) if pick == "each" else min(pick, len(tags)) if isinstance(pick, int) else 1


def count_tags(c, p, d):
    least = p.get("min")             # "해시태그 5개 이상": 태그 목록 없이 개수만 정하기도 해요 (#83)
    tags = [t if t.startswith("#") else "#" + t for t in strs(p.get("tags") or [], allow_empty=least is not None)]
    need = tags_needed(p, tags)
    have = {(h if h.startswith("#") else "#" + h).lower() for h in d.req.get("hashtags") or []}
    found = [t for t in tags if t.lower() in have]
    spans = []
    for t in found:
        for s in find_all(d.text, t):
            after = d.text[s + len(t):s + len(t) + 1]
            if not WORD_CHAR.match(after) and after != "_":
                spans.append(body_span(s, s + len(t)))
    if len(found) >= need and least is not None:
        return tag_total(c, number(least), d, spans, f"{', '.join(found)} 태그가 있어요. " if found else "")
    if len(found) >= need:
        return result(c, "kept", f"{', '.join(found)} 태그가 있어요", spans, need, len(found), "개")
    if d.tags_unread:
        left = ", ".join(t for t in tags if t not in found)
        note = f"{left} 태그는 {TAG_AREA_CHECK}" if need == len(tags) else f"태그 {need - len(found)}개를 더 {TAG_AREA_CHECK}. 고를 태그: {left}"
        return result(c, "hold", note, spans, need, len(found), "개")
    if need == 1:
        note = f"태그 하나를 넣어 주세요. 고를 태그: {', '.join(tags)}"
    elif need < len(tags):
        note = f"태그를 {need - len(found)}개 더 넣어 주세요. 고를 태그: {', '.join(t for t in tags if t not in found)}"
    else:
        note = f"{', '.join(t for t in tags if t not in found)} 태그를 넣어 주세요"
    return result(c, "missing", note, spans, need, len(found), "개")


def tag_total(c, least: int, d, spans, head: str):
    """글의 태그 수 (본문 #태그 + 아래 태그 칸, 같은 태그는 하나). 태그 칸을 모르면 모자랄 때 판단 보류예요."""
    total = len({h.lstrip("#").lower() for h in d.req.get("hashtags") or [] if isinstance(h, str)}
                | {t.replace(" ", "").lower() for t in d.tag_area})
    if total >= least:
        return result(c, "kept", f"{head}태그 {total}개예요 (가이드 {least}개 이상)", spans, least, total, "개")
    note = f"{head}태그를 {least - total}개 더 넣어 주세요 {now(total, least, '개')}"
    if d.hidden_tags:
        return result(c, "hold", f"{note}. 접힌 태그 {d.hidden_tags}개는 저희가 확인할 수 없어요. 태그 칸을 펼쳐 확인해 주세요",
                      spans, least, total, "개")
    if d.tags_unread:
        return result(c, "hold", f"{head}본문의 태그는 {total}개예요 (가이드 {least}개 이상). {TAG_AREA_CHECK}", spans, least, total, "개")
    if not d.tag_area:               # 글쓰기 화면 복사에는 태그 칸이 따라오지 않아요
        return result(c, "hold", f"{note}. {TAG_AREA_ASK}", spans, least, total, "개")
    return result(c, "missing", note, spans, least, total, "개")


def rule_exact_phrase(c, p, d):
    allowed = p.get("allowed")
    forbidden = strs(p.get("forbidden") or [], allow_empty=True)
    texts, unknown = fields(d, p.get("scope", "title_and_body"))
    bad_found = [x for x in forbidden if any(find_all(t, x) for _, t in texts)]
    bad = [span(f, s, s + len(x)) for x in forbidden for f, t in texts for s in find_all(t, x)]
    if bad:
        return result(c, "missing", f"표기를 바꿔 주세요. {quoted(bad_found)}{josa(bad_found[0], 'ro') if len(bad_found) == 1 else ''} "
                      f"쓴 곳이 {len(bad)}곳 있어요" + (f'. 가이드 표기는 "{allowed}"{ieyo(allowed)}' if allowed else ""), bad)
    slot = ANY_SLOT.search(allowed) if isinstance(allowed, str) else None
    if slot:                         # "[출판사명]"은 글자 그대로 쓸 표기가 아니에요 (2026-12-10)
        return result(c, "hold", SLOT_NOTE.format(slot=slot.group()))
    if unknown:
        return result(c, "hold", TITLE_UNKNOWN)
    names = [x.strip() for x in allowed.split(",") if x.strip()] if allowed else []      # AI가 이름 여럿을 한 칸에 적기도 해요
    good = [span(f, s, s + len(x)) for x in names for f, t in texts for s in find_all(t, x)]
    if good:
        return result(c, "kept", f'"{allowed}"{josa(allowed, "ro")} 썼어요', good)
    if allowed:                      # 가이드가 정한 이름이 글에 없어요 (2027-01-02 카티 결정. 전에는 지킨 것으로 봤어요)
        names = [re.sub(r"\s", "", x) for x in names]
        shape = re.compile(r"(?<![가-힣A-Za-z0-9])(?:" + "|".join(r"\s?".join(map(re.escape, x)) for x in names) + ")", re.I)      # 띄어쓰기나 대소문자만 다른 이름
        other = [(f, m) for f, t in texts for m in shape.finditer(t) if not d.in_hashtag(t, m.start()) and (not re.match(r"[가-힣A-Za-z0-9]", t[m.end():]) or t.startswith(phrases.PARTICLES, m.end()))]
        other = [(f, m) for f, m in other if m[0] not in allowed]
        if other:
            # 대소문자만 다르거나 가이드도 그렇게 적은 이름이면 틀렸다고 하지 않아요
            clear = all(re.sub(r"\s", "", m[0]) in names and m[0] not in (d.guide or "") for _, m in other)
            note = f'이름을 가이드와 똑같이 써 주세요. 가이드 표기는 "{allowed}"{ieyo(allowed)}' if clear else f'가이드의 이름은 "{allowed}"{ieyo(allowed)}. 이대로 둬도 되는지 확인해 주세요'
            return result(c, "missing" if clear else "hold", note, [span(f, m.start(), m.end()) for f, m in other])
        if not WHEN_SAID.search(guide_line(c)):
            return result(c, "hold", f'"{allowed}"{josa(allowed, "ga")} 글에 없어요. 이름을 이대로 썼는지 확인해 주세요')
    return result(c, "kept", "쓰면 안 되는 표기가 없어요")


# 그 이야기를 할 때만 지키면 되는 표기 ("본점을 언급할 경우 …"). 글에 없어도 괜찮아요
WHEN_SAID = re.compile(r"(?:언급|표기|기재|사용|작성|소개)(?:할|하실|하는)?\s?(?:경우|때|시(?=[\s,에]))|(?:쓸|쓰실|적을|적으실)\s?(?:경우|때)")


def guide_line(c: dict) -> str:
    """이 조건이 나온 가이드 문장."""
    return str((c.get("guide_quote") or {}).get("text") or "")


# "회복" 뒤의 "됐어요", "했어요"는 그 말을 쓴 것이에요 (2026-12-22). "진정한 맛집"처럼 뜻이 바뀌는 "한"은 넣지 않아요
SAME_WORD = re.compile(r"(?<=다)고(?!\w)|되|된|될|됨|됩|됐|돼|했|합니다|해(?:요|줘|줬|주)|시키|시켜|시킨|시켰")


class Words:
    """글 하나의 단어(이어진 글자·숫자) 자리. 금지어마다 글을 앞뒤로 다시 훑지 않게 한 번만 찾아 둬요."""

    def __init__(self, text: str):
        self.text = text
        self.spans = [m.span() for m in re.finditer(WORD_CHAR.pattern + "+", text)]
        self.starts = [a for a, _ in self.spans]
        self.cut: dict[tuple[int, int], str] = {}      # 같은 단어는 글자를 한 번만 잘라요

    def around(self, start: int, length: int) -> str | None:
        """금지어가 다른 단어 안에 들어 있으면 그 단어를, 아니면 None."""
        left, end = start, start + length
        right = end
        i = bisect.bisect_left(self.starts, start) - 1
        if i >= 0 and self.spans[i][1] >= start:
            left = self.starts[i]
        i = bisect.bisect_right(self.starts, end) - 1
        if i >= 0 and self.spans[i][1] > end:
            right = self.spans[i][1]
        if left == start and (right == end or self.text.startswith(phrases.PARTICLES, end, right) or SAME_WORD.match(self.text, end)):
            return None
        if (left, right) not in self.cut:
            self.cut[left, right] = self.text[left:right]
        return self.cut[left, right]


NEXT_WORD = re.compile(r"\s+([가-힣A-Za-z0-9]{2,})")


def guide_besides(c: dict, guide: str | None) -> str:
    """이 조건이 인용한 줄을 뺀 가이드. 막은 말을 가이드가 다른 줄에서 스스로 쓰면, 그대로 옮긴 글은 고칠 것이 아니에요 (2026-12-22)."""
    if not isinstance(guide, str):
        return ""
    said = {(q.get("text") or "").strip() for q in (c.get("guide_quote") or {}, *(c.get("extra_quotes") or []))}
    return "\n".join(line for line in guide.splitlines() if not any(s and (s in line or line.strip() and line.strip() in s) for s in said))


def rule_banned_terms(c, p, d):
    terms = strs(p["terms"])
    texts, unknown = fields(d, p.get("scope", "title_and_body"))
    texts = [(f, t, Words(t)) for f, t in texts]
    guide = squeezed(guide_besides(c, d.guide))[0]
    # 다른 낱말 안에 든 것("최고급" 안의 "최고")은 뜻이 다를 수 있어서 고칠 것으로 세지 않아요 (2026-12-01). 따로 쓴 곳만 세요
    spans, counts, inside, inside_spans, echoed = [], {}, [], [], []
    for term in terms:
        for f, t, words_of in texts:
            for s in find_all(t, term):
                word = words_of.around(s, len(term))
                after = NEXT_WORD.match(t, s + len(term))
                if after and squeezed(term + after[1])[0] in guide:      # 가이드의 다른 줄에도 있는 말 ("반드시 찬물로")
                    echoed.append(span(f, s, s + len(term)))
                elif word:
                    inside.append(word)
                    inside_spans.append(span(f, s, s + len(term)))
                else:
                    spans.append(span(f, s, s + len(term)))
                    counts[term] = counts.get(term, 0) + 1
    words = quoted(dict.fromkeys(inside))
    if spans:
        note = f"쓰면 안 되는 말을 빼 주세요: " + ", ".join(f'"{t}" {n}곳' for t, n in counts.items())
        if inside:
            note += f". 다른 낱말 안에 든 {words}도 확인해 주세요"
        return result(c, "missing", note, spans, 0, len(spans), "곳")
    if inside:
        return result(c, "hold", f"쓰면 안 되는 말이 다른 낱말 안에 있어요: {words}. 직접 확인해 주세요",
                      inside_spans, 0, 0, "곳")
    if echoed:
        return result(c, "hold", "막은 말이 가이드의 다른 문장에도 있어요. 이대로 써도 되는지 직접 확인해 주세요", echoed, 0, 0, "곳")
    if unknown:
        return result(c, "hold", f"본문에는 쓰면 안 되는 말이 없어요. {TITLE_UNKNOWN}", (), 0, 0, "곳")
    return result(c, "kept", "쓰면 안 되는 말이 없어요", (), 0, 0, "곳")


def rule_required_phrase(c, p, d):
    phrase = p["phrase"]
    if not isinstance(phrase, str) or not phrase.strip():
        raise ValueError("phrase")
    slot = NAME_SLOT.search(phrase)
    if slot:
        return result(c, "hold", SLOT_NOTE.format(slot=slot.group()))
    texts, unknown = fields(d, p.get("scope", "body"))
    spans = [span(f, s, s + len(phrase)) for f, t in texts for s in find_all(t, phrase)]
    if not spans:
        if unknown:
            return result(c, "hold", f"본문에는 꼭 넣을 문구가 없어요. {TITLE_UNKNOWN}")
        # "브랜드명 언급"을 확인한 제품 이름으로 채웠을 때: 제품 이름의 한 낱말이라도 있으면 브랜드만 적은 것일 수 있어요 (2026-12-22)
        if str(c.get("label") or "").startswith("브랜드명") and any(find_all(t, w) for _, t in texts for w in phrase.split() if len(w) > 1):
            return result(c, "hold", SLOT_NOTE.format(slot="브랜드명"))
        return result(c, "missing", f'"{phrase}" 문구를 넣어 주세요')
    if wants_bottom(c):                    # 협찬 문구를 글 맨 아래에 넣으라는 가이드
        return bottom_result(c, d, spans, "문구가")
    if p.get("after"):
        return result(c, "hold", f'문구는 있어요. "{p["after"]}" 아래에 있는지 직접 확인해 주세요', spans)
    return result(c, "kept", "꼭 넣을 문구가 있어요", spans)


def disclosure_hits(d: Draft, guide_phrases: list[str], use_terms: bool) -> list[dict]:
    """대가성 표시로 보이는 곳. 가이드 문구는 그 문구 자리, 표현 목록은 그 표현이 든 문장(제목은 전체)."""
    hits = []
    for phrase in guide_phrases:
        if d.title is not None:
            hits += [span("title", s, e) for s, e in phrase_spans(d.title, phrase)]
        hits += [body_span(s, e) for s, e in phrase_spans(d.text, phrase)]
    if use_terms:
        for term in phrases.DISCLOSURE_TERMS:
            if d.title is not None and any(not phrases.denied(d.title, s + len(term)) for s in find_all(d.title, term)):
                hits.append(span("title", 0, len(d.title)))
            hits += [body_span(*d.sentence_at(s)) for s in find_all(d.text, term) if not phrases.denied(d.text, s + len(term))]
    return ordered(hits)


def loose(term: str) -> re.Pattern:
    """띄어쓰기가 달라도 찾는 모양 ("체험 후기" = "체험후기")."""
    return re.compile(r"\s*".join(re.escape(ch) for ch in term if not ch.isspace()))


# 가이드가 협찬 문구의 자리를 글 맨 아래로 정했는지는 가이드 문장의 낱말로 읽어요 (2026-12-01, 낱말 목록은 우리 기준).
# 조건 형식의 자리 칸에는 "맨 위"만 있어요. 형식은 바꾸지 않아요
# "마지막으로, 아래 문구를 …"의 "마지막으로"는 자리가 아니라 차례를 말하는 것이라 빼요
BOTTOM_WORDS = re.compile(r"맨\s*(아래|밑|끝)|최?하단|마지막(?!으로)|말미|끝\s*부분|(글|본문|포스팅|원고)\s*끝")
TOP_WORDS = re.compile(r"맨\s*(위|앞)|최?상단|첫\s*(부분|문단|줄|머리)|서두|도입")
GUIDE_BOTTOM = "가이드는 맨 아래로 정했어요. 첫 부분에도 한 줄 더 넣어 주세요"


def wants_bottom(c: dict) -> bool:
    """가이드가 협찬 문구를 글 맨 아래에 넣으라고 한 항목인지: 협찬 문구 항목이나 협찬 표현이 든 꼭 넣을 문구 항목의 가이드 문장에
    "맨 아래" 같은 말이 있고 "맨 위" 같은 말은 없을 때."""
    p = c.get("params") if isinstance(c.get("params"), dict) else {}
    kind = c.get("type")
    if not c.get("countable") or kind not in ("disclosure", "required_phrase") or p.get("position") == "top":
        return False
    if kind == "required_phrase":
        phrase = re.sub(r"\s+", "", p.get("phrase") if isinstance(p.get("phrase"), str) else "")
        if not any(re.sub(r"\s+", "", term) in phrase for term in phrases.DISCLOSURE_TERMS):
            return False
    quotes = [c.get("guide_quote") or {}, *(c.get("extra_quotes") or [])]
    said = " ".join(str(x) for x in [*(q.get("text") for q in quotes if isinstance(q, dict)), p.get("after")] if isinstance(x, str))
    return bool(BOTTOM_WORDS.search(said)) and not TOP_WORDS.search(said)


def is_bottom(d: Draft, s: dict) -> bool:
    """그 자리가 글 맨 아래인지: 그 줄 뒤에 빈 줄, 사진 같은 자리 줄, #태그 줄 말고는 글이 없을 때 (지도 "하단"과 같은 생각이에요)."""
    return s.get("field") != "title" and s["end"] >= d.low_from


def bottom_result(c, d, hits: list[dict], what: str):
    """가이드가 맨 아래라고 한 문구가 글에 있을 때의 가이드 항목 결과. 맨 아래에 있으면 잘 지킨 것, 다른 곳에만 있으면 직접 볼 것."""
    low = [s for s in hits if is_bottom(d, s)]
    if low:
        return result(c, "kept", f"{what} 글 맨 아래에 있어요", low[-1:])
    return result(c, "hold", f"{what} 있어요. 가이드대로 글 맨 아래에 있는지 직접 확인해 주세요", hits[:1])


def is_top(d: Draft, s: dict) -> bool:
    return s.get("field") == "title" or d.in_first_para(s["start"])


def where_top(s: dict) -> str:
    return "제목에 있어요" if s.get("field") == "title" else "본문 첫 문단에 있어요"


BANNER_TOP_NOTE = "글 맨 위에 체험단 배너가 있어요"
BANNER_UNSEEN = "협찬 문구를 못 찾았어요. 배너로 넣었는지 직접 확인해 주세요"
# 글 맨 위 협찬 배지 (#41): 붙여넣기 서식에도 글자 복사에도 들어오지 않아요. 확장이 읽는 편집 화면에 있는지도 확인하지 않았어요.
# 배지만으로 협찬 표시가 되는지는 근거 문서에 없어서, 결과는 그대로 두고 못 본다는 것만 알려요 (체크 칸은 두지 않아요. 2026-12-05 규칙)
BADGE_UNSEEN = "글 맨 위 협찬 배지는 저희가 확인할 수 없어요"


def banner_guess_note() -> str:
    """글 맨 위 사진이 블로그에 올린 것이 아닐 때의 안내. 체험단 배너일 수 있어서 고칠 것으로 하지 않고 직접 보게 해요."""
    return "글 맨 위 사진이 체험단 배너인지 저희가 확인할 수 없어요. 직접 확인해 주세요"


def banner_unseen(d: Draft, phrase) -> str:
    """글만 붙여 넣어서 배너 그림을 못 볼 때 붙이는 안내 (가이드가 문구를 정했으면 배너로 대신할 수 없어요)."""
    return ". 맨 위에 체험단 배너를 넣었다면 괜찮아요" if d.banner_top is None and not phrase else ""


# 가이드가 맨 위 배너와 협찬 문구를 각각 따로 요구하는지 볼 때 쓰는 말 (우리 기준)
DISCLOSURE_WORDS = re.compile(r"(?:문구|문장|멘트|글귀)(?!\s*+(?:[(\[（]\s*+)?배너)")       # 글자로 적는 것을 말해요 ("문구(배너)"는 배너예요)
DISCLOSURE_ASKED = re.compile(r"주세요|주셔야|주십시오|해야|하셔야|바랍니다|부탁|필수|반드시|꼭|넣어|삽입|기재|적어|명시")
BOTH_ASKED = re.compile(r"둘\s*다|각각|추가로|(?:배너|문구|문장)[와과]\s*함께|(?:배너|문구|문장)[를을은는]?\s*도(?![가-힣])")


def banner_asked_apart(c, d) -> bool:
    """가이드가 배너와 협찬 문구를 각각 따로 요구하는지 (2026-12-04 카티 결정).
    그럴 때만 배너가 문구를 대신하지 않아요: 배너가 있어도 글에 문구가 없으면 고칠 것이에요.
    둘 다 넣으라는 말("문구도", "각각", "둘 다")이 있거나, 배너와 다른 줄에서 문구를 글자로 적어 달라고 문장으로 요구했을 때예요.
    줄 이름뿐인 가이드("협찬 표기" / "협찬 문구(배너)")는 배너가 곧 협찬 표시라서 전처럼 배너만 있어도 돼요. 애매하면 이쪽이에요."""
    q = c.get("guide_quote") or {}
    words, asks = q.get("text") or "", getattr(d, "banner_asks", ())
    if not asks:
        return False
    if BOTH_ASKED.search(words) or any(BOTH_ASKED.search(text) for _, _, text in asks):
        return True
    apart = any(not (s < q.get("end", 0) and q.get("start", 0) < e) for s, e, _ in asks)
    return apart and bool(DISCLOSURE_WORDS.search(words) and DISCLOSURE_ASKED.search(words))


# 가이드가 문구를 정하지 않고 "협찬받은 글이라는 걸 밝혀 주세요"처럼 블로거 말로 밝히라고 한 항목 (2026-12-04 밤 카티 결정).
# 협찬 표현 목록(우리 기준)에서 못 찾아도 "업체 후원으로 다녀왔어요"처럼 다른 말로 밝혔을 수 있어서, 빠짐 대신 직접 볼 것으로 둬요.
# ponytail: 가이드 문장의 낱말로만 알아봐요 (우리 기준). "공정위 문구를 넣어 주세요"처럼 문구를 넣으라는 항목은 그대로 빠짐이에요
OWN_WORDS = re.compile(r"밝히|밝혀|알려|알리|(?:라는|다는|이라는)\s*(?:걸|것|사실|내용|문장)")
OWN_WORDS_NOTE = "협찬 문구를 못 찾았어요. 다른 말로 밝혔는지 직접 확인해 주세요"
# 다른 말로 밝혔을 수 있는 낱말이 글에 있을 때만 직접 볼 것이에요. 이런 말도 없으면 빠짐(고칠 것)이에요 (우리 기준)
MAYBE_SAID = re.compile(r"광고|유료|대가|무상|후원|스폰서|무료로\s*(?:받|제공|이용|체험)|무료\s*체험|(?<![A-Za-z])(?:AD|PPL)(?![A-Za-z])|sponsored", re.I)


# 협찬을 밝히는 자리에 그냥 받았거나 불러서 갔다는 말만 있을 때 (2027-01-01 카티 결정)
GIVEN_NOTE = "협찬인지 분명하지 않아요. 원고료나 제품 제공처럼 받은 것을 분명히 적었는지 확인해 주세요"


def maybe_given(d: Draft) -> list[dict]:
    """제목과 본문 첫 문단의 "무료로 받아서", "업체에서 초대해 주셔서" 자리."""
    return [span("title", *m.span()) for m in phrases.MAYBE_GIVEN.finditer(d.title or "")] \
        + [body_span(*m.span()) for m in phrases.MAYBE_GIVEN.finditer(d.text) if d.in_first_para(m.start())]


def own_words(c: dict) -> bool:
    quotes = [c.get("guide_quote") or {}, *(c.get("extra_quotes") or [])]
    return any(isinstance(q, dict) and isinstance(q.get("text"), str) and OWN_WORDS.search(q["text"]) for q in quotes)


# 가이드가 정한 문구를 그대로 썼는데 그 문구가 받은 것을 밝히지 않을 때 (2026-12-19 카티 결정: 잘 지킨 것이 아니에요).
# 가이드와 공정위 기준이 부딪치는 것이라 고칠 것이 아니라 직접 확인할 것으로 두고, 둘 다 지키는 길을 알려요 (GUIDE_BOTTOM과 같은 생각)
GUIDE_VAGUE = "가이드 문구만으로는 받은 것을 알 수 없어요. 원고료나 제품 제공처럼 받은 것도 분명히 적어 주세요"


def vague_said(conds, d) -> list[dict]:
    """가이드가 정한 애매한 협찬 문구("체험단으로 참여했습니다")를 글에 쓴 자리."""
    return disclosure_hits(d, [c["params"]["phrase"] for c in countable(conds, "disclosure") if phrases.vague_disclosure(c["params"].get("phrase"))], use_terms=False)


def rule_disclosure(c, p, d):
    phrase = p.get("phrase")
    vague = vague_said([c], d)
    alone = (not phrase or bool(vague)) and not banner_asked_apart(c, d)       # 문구를 정하지 않았고(애매한 문구를 쓴 것도) 배너와 문구를 각각 요구하지도 않았을 때만 배너가 문구를 대신해요
    position = p.get("position")
    if position not in (None, "top"):
        return result(c, "hold", "협찬 문구의 위치는 저희가 확인할 수 없어요. 직접 확인해 주세요")
    if phrases.vague_disclosure(phrase):     # 가이드 문구가 '체험단'뿐이면 분명한 협찬 문구를 찾아요 (2026-12-19 카티 결정: 초안도 그 문구를 쓰지 않아요)
        phrase = None
    hits = disclosure_hits(d, [phrase] if phrase else [], use_terms=not phrase)
    top = [s for s in hits if is_top(d, s)]
    slot = ANY_SLOT.search(phrase) if phrase and not hits else None
    if slot and slot_left("\n".join(x for x in (d.title, d.text) if x), phrase):
        # 가이드 문구를 이름 자리째 옮겼어요. 고칠 것이 아니라 직접 확인으로 둬요: 초안 고치기에서 AI가 이름을 지어내지 않게 (2026-12-10)
        return result(c, "hold", f"협찬 문구의 {slot.group()}에 실제 이름을 넣어 주세요")
    if hits and wants_bottom(c):           # 가이드가 글 맨 아래라고 했어요. 가이드 항목은 가이드대로 봐요
        return bottom_result(c, d, hits, "협찬 문구가")
    if position is None and hits:
        return result(c, "kept", "협찬 문구가 있어요", hits[:1])
    if top:
        return result(c, "kept", f"협찬 문구가 {where_top(top[0])}", top[:1])
    if d.banner_top and alone:             # 가이드가 문구를 정하지 않았으면 맨 위 체험단 배너도 대가성 표시예요
        return result(c, "kept", BANNER_TOP_NOTE)
    if d.banner_guess and alone:           # 목록에 없는 배너일 수 있어요
        return result(c, "hold", banner_guess_note(), hits[:1])
    if hits:
        return result(c, "missing", "협찬 문구를 글 맨 앞으로 옮겨 주세요. 지금은 뒤쪽에 있어요" + banner_unseen(d, not alone), hits)
    if vague:
        return result(c, "hold", GUIDE_VAGUE, vague[:1])
    if alone and d.banner_top is None:
        return result(c, "hold", BANNER_UNSEEN + (f". {TITLE_UNKNOWN}" if d.title is None else ""))
    if d.title is None:
        return result(c, "hold", f"본문에서 협찬 문구를 못 찾았어요. {TITLE_UNKNOWN}")
    if not phrase and own_words(c) and MAYBE_SAID.search(" ".join(x for x in (d.title, d.text) if x)):
        return result(c, "hold", OWN_WORDS_NOTE)
    given = maybe_given(d)
    if not phrase and given:
        return result(c, "hold", GIVEN_NOTE, given[:1])
    note = "가이드가 정한 협찬 문구를 넣어 주세요" if phrase else "협찬 문구를 넣어 주세요"
    if alone:
        note += f". {BADGE_UNSEEN}"
    if phrase and any(is_top(d, s) for s in disclosure_hits(d, [], use_terms=True)):
        note += ". 지금 쓴 문구는 가이드와 달라요"
    return result(c, "missing", note)


RULES = {
    "title_keyword": rule_title_keyword,
    "keyword_count": rule_keyword_count,
    "length": rule_length,
    "photo_count": count_rule("photo_count", "사진", "장"),
    "video_count": count_rule("video_count", "동영상", "개"),
    "map": rule_map,
    "link": rule_link,
    "hashtag": rule_hashtag,
    "exact_phrase": rule_exact_phrase,
    "banned_terms": rule_banned_terms,
    "required_phrase": rule_required_phrase,
    "disclosure": rule_disclosure,
}

# 셀 수 없는 조건은 12/1 범위에서 AI로 판단하지 않아요. 판단 보류로 두고 직접 확인하라고 알려요.
CHECK_YOURSELF = "직접 확인해 주세요"
PHOTO_UNSEEN = "사진에 찍혔는지 확인할 수 없어요. 크롬 확장 프로그램에서 확인해 주세요"      # 확장 패널은 이 뒷말을 바꿔 보여 줘요 (apps/web-legacy/results.js)
HOLD_NOTES = {
    "photo_count": PHOTO_UNSEEN,
}
HOLD_DEFAULT = f"이 항목은 저희가 확인할 수 없어요. {CHECK_YOURSELF}"
# 사진을 봐야 아는 조건 (judgment의 about: "photo". 사진의 분위기·느낌, 장수 없는 장면. 2026-12-01)
HOLD_ABOUT_PHOTO = PHOTO_UNSEEN
# 막은 낱말 없이 내용을 막은 가이드 줄 (2026-12-11). 조건 뽑기(packages/extractor의 content_ban)가 붙인 이름으로 알아봐요.
# 낱말 없이 종류만 있는 쓰면 안 되는 말(category)도 같은 말이에요
BAN_CONTENT_LABEL = "쓰면 안 되는 내용"
BAN_CONTENT_NOTE = "가이드가 쓰지 말라고 한 내용이 글에 없는지 확인해 주세요"
NO_CONS_NOTE = "부정적인 내용이 글에 없는지 확인해 주세요"
HOLD_NOTES["banned_terms"] = BAN_CONTENT_NOTE
# AI가 낸 조건을 코드가 확인하지 못해 "직접 봐 주세요" 안내로 남긴 조건 (params.unverified)은 아래 unverified()가 봐요


def cons_result(c, d):
    """부정을 막은 가이드: 분명하게 나쁜 평가가 있으면 고칠 것, 애매하면 자리만 보여 주고 직접 확인할 것 (2027-01-01 카티 결정)."""
    sure, maybe = phrases.cons_said(d.text)
    if sure:
        return result(c, "missing", f"가이드가 막은 부정적인 말이 {len(sure)}곳 있어요. 빼거나 바꿔 주세요", [body_span(*s) for s in sure])
    if maybe:
        return result(c, "hold", f"아쉬운 말로 보이는 곳이 {len(maybe)}곳 있어요. 그대로 둬도 되는지 확인해 주세요", [body_span(*s) for s in maybe])
    return result(c, "hold", NO_CONS_NOTE)


def title_length(c, line: str, d):
    """제목 글자 수 (2027-01-02 카티 결정). 공백을 넣는지 가이드에 없으면 두 수를 모두 보여 주고, 둘의 답이 다르면 직접 확인할 것이에요.
    같은 줄에 다른 말이 더 있으면 글자 수가 맞아도 지켰다고 하지 않아요."""
    if d.title is None:
        return result(c, "hold", TITLE_UNKNOWN)
    spaces = re.search(r"(?:공백|띄어쓰기)\s*[을를은는]?\s*(제외|빼고|미포함|포함)", line)
    both = [("포함", len(d.title.strip())), ("제외", len(re.sub(r"\s", "", d.title)))]
    counts = both if not spaces else both[:1] if spaces[1] == "포함" else both[1:]
    here, spans = f"지금 {', '.join(f'공백 {k} {n}자' for k, n in counts)}", [span("title", 0, len(d.title))] if d.title else []
    got = limits.said(line, r"제목", "글자|자")
    if not got:
        return result(c, "hold", f"제목 글자 수가 가이드와 맞는지 확인해 주세요 ({here})", spans)
    limit = f"{got.lo}~{got.hi}자" if got.lo and got.hi else f"{got.hi}자 이하" if got.hi else f"{got.lo}자 이상"
    here = f"({here} · 가이드 {f'{got.hi or got.lo}자 정도' if got.soft else limit})"
    out = lambda status, note: result(c, status, note, spans, got.lo or got.hi, counts[0][1], "자")
    fits = {(got.lo is None or n >= got.lo) and (got.hi is None or n <= got.hi) for _, n in counts}
    if got.soft or not got.sure or len(fits) > 1:
        return out("hold", f"제목 글자 수가 가이드와 맞는지 확인해 주세요 {here}")
    if fits == {False}:
        return out("missing", f"제목을 {'늘려' if got.lo and counts[0][1] < got.lo else '줄여'} 주세요 {here}")
    if re.sub(r"제목|사이|공백|띄어쓰기|미포함", "", limits.rest(line, got)):
        return out("hold", f"제목 글자 수는 맞아요 {here}. 같은 줄의 다른 내용도 확인해 주세요")
    return out("kept", f"제목 글자 수가 맞아요 {here}")


def rule_hold(c, p, d):
    """셀 수 없는 조건(outside_draft, judgment, 낱말 없는 banned_terms): 판단 보류."""
    if c.get("type") == "judgment" and p.get("about") == "photo":
        return result(c, "hold", HOLD_ABOUT_PHOTO)
    if c.get("type") == "outside_draft":
        label = (c.get("label") or "").strip().rstrip(".,:")
        if re.search(r"(?:주의|안내|유의|참고)\s*사항$", label):      # 머리 줄만 있어서 무엇을 볼지 모르는 것 (2026-12-19)
            return result(c, "hold", f'가이드의 "{label}"을 읽어 보고 확인해 주세요')
        return result(c, "hold", f"{label}{josa(label, 'eul')} 확인해 주세요" if label else CHECK_YOURSELF)
    if phrases.conflicts(c) and p.get("question"):      # 가이드 안에서 말이 다른 곳: 무엇이 다른지 그대로 보여 줘요
        return result(c, "hold", p["question"])
    if c.get("type") == "judgment":
        said = [s for s in (c.get("label"), p.get("question")) if isinstance(s, str)]
        told = (c.get("guide_quote") or {}).get("text") or ""
        if any(phrases.NO_CONS.search(s) for s in said) or re.search(r"긍정|비방|부정적|단점|악평|아쉬운\s*점", c.get("label") or "") and phrases.NO_CONS.search(told):      # "부정적인 내용 쓰지 않기" (AI가 붙인 같은 뜻의 이름·물음도)
            return cons_result(c, d)
        if line := phrases.title_line(c):
            return title_length(c, line, d)
        if c.get("label") == BAN_CONTENT_LABEL:
            return result(c, "hold", BAN_CONTENT_NOTE)
        if lines := phrases.missions(c):                      # 묶은 미션: 무엇을 볼지 줄마다 적어요. 쓴 줄을 빼는 것은 글 AI(packages/extractor/judge.py)가 본 뒤예요
            return result(c, "hold", f"미션 {len(lines)}개를 글에 모두 적었는지 확인해 주세요: {phrases.mission_list(lines)}")
    return result(c, "hold", HOLD_NOTES.get(c.get("type"), HOLD_DEFAULT))


RULES["outside_draft"] = RULES["judgment"] = rule_hold


def rule_banner(c, d):
    """스폰서(체험단) 배너를 글 맨 위에 넣으라는 가이드 항목 (params.banner: "top". 2026-12-01).
    원칙 점검 p1과 같은 배너 판정을 써요: 화면이 서식에서 찾은 맨 위 배너(주소로 알아봐요). 못 찾았다고 고칠 것으로 하지는 않아요."""
    if d.banner_top:
        return result(c, "kept", BANNER_TOP_NOTE)
    if d.banner_top is None:
        return result(c, "hold", "배너는 저희가 확인할 수 없어요. 글 맨 위에 있는지 직접 확인해 주세요")
    if d.banner_guess:
        return result(c, "hold", banner_guess_note())
    return result(c, "hold", "글 맨 위에서 체험단 배너를 못 찾았어요. 넣었는지 직접 확인해 주세요")

# 기준 숫자(min)가 꼭 있어야 판정할 수 있는 조건. 없으면 1 같은 값을 지어내지 않고 판단 보류예요
# (감자님이 처음 만든 점검에서 가져온 규칙)
NEEDS_MIN = {"keyword_count": "회", "length": "자", "photo_count": "장", "video_count": "개"}
LIMITED = {*NEEDS_MIN, "hashtag"}          # 최대도 있을 수 있는 조건
NO_MIN = "가이드에서 숫자를 못 찾았어요. 가이드를 확인해 주세요"
UNIT_WORD = {"장": "몇 장", "개": "몇 개", "회": "몇 번", "자": "몇 자"}


# 확인하지 못해 남긴 안내 조건의 이름 끝 "(본문 키워드)" 같은 종류 → 무엇을 볼지 한 줄 (2026-12-08 카티 결정:
# 이름만으로는 무엇을 보라는지 몰랐어요). 이름은 조건 뽑기(packages/extractor)가 붙여요.
# 우리가 확인하지 않았다는 것이 보이게 "확인해 주세요"로 끝내요. "없어요"처럼 확인을 마친 말은 쓰지 않아요 (2026-12-11 카티 결정)
CHECK_WHAT = {"제목 키워드": "제목에 가이드 키워드가 들어갔는지 확인해 주세요",
              "본문 키워드": "본문에 가이드 키워드가 정한 횟수만큼 들어갔는지 확인해 주세요",
              "글자 수": "글자 수가 가이드 기준을 넘었는지 확인해 주세요",
              "사진 수": "사진이 가이드가 정한 장수만큼 있는지 확인해 주세요",
              "동영상": "가이드가 정한 동영상을 넣었는지 확인해 주세요",
              "링크": "가이드가 정한 링크를 넣었는지 확인해 주세요",
              "해시태그": "가이드가 정한 해시태그를 넣었는지 확인해 주세요",
              "이름 표기": "이름을 가이드가 정한 대로 썼는지 확인해 주세요",
              "쓰면 안 되는 말": "가이드가 쓰지 말라고 한 말이 글에 없는지 확인해 주세요",
              BAN_CONTENT_LABEL: BAN_CONTENT_NOTE,
              "사진 주의": "가이드가 사진에서 피하라고 한 것이 없는지 확인해 주세요",
              "꼭 넣을 문구": "가이드가 꼭 넣으라고 한 문구가 글에 있는지 확인해 주세요",
              "협찬 문구": "가이드가 정한 협찬 문구를 넣었는지 확인해 주세요",
              "글 내용": "가이드에서 글 내용을 정한 부분을 다시 읽고 확인해 주세요",
              "글 밖 조건": "가이드에서 글 밖 조건을 정한 부분을 다시 읽고 확인해 주세요"}
QUOTE_HEAD = 15          # 종류를 모를 때 보여 줄 가이드 줄 앞부분 글자 수 (우리 기준)


def unverified(cond: dict) -> dict:
    """확인하지 못해 남긴 안내 조건: 설명을 무엇을 볼지 한 줄로 바꿔요. 이름은 조건 뽑기가 붙인 그대로 둬요 (packages/extractor의 약속)."""
    m = re.search(r"\(([^()]+)\)\s*$", cond.get("label") or "")
    kind = m.group(1).split(":")[0].strip() if m else ""          # "쓰면 안 되는 말: 최고, 1등"처럼 막은 낱말이 붙기도 해요 (2026-12-10)
    quote = " ".join(((cond.get("guide_quote") or {}).get("text") or "").split())
    if kind in CHECK_WHAT:
        return result(cond, "hold", CHECK_WHAT[kind])
    if quote and quote.lstrip("-•·*# ").startswith((cond.get("label") or "").rstrip("…. ")[:20] or "\n"):
        return result(cond, "hold", "내 글이 가이드의 이 부분대로인지 확인해 주세요")       # 이름이 이미 가이드 줄이에요 (2026-12-22)
    if quote:
        head = quote if len(quote) <= QUOTE_HEAD else quote[:QUOTE_HEAD] + "…"
        return result(cond, "hold", f'가이드의 "{head}" 부분을 다시 읽고 내 글을 확인해 주세요')
    return result(cond, "hold", "가이드를 다시 읽고 내 글을 확인해 주세요")


# ── 최소·최대 (2026-12-29 카티 결정) ──
# 최대를 넘은 것도 "고칠 것"이고 몇 개 줄이면 되는지 적어요. 틀린 "고칠 것"이 더 나빠서, 어떻게 세어도 넘을 때만이에요. 나머지는 직접 확인할 것.
# 최소만 있는 조건은 이 길로 오지 않아요 (위의 규칙 그대로).

def whole(value) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def limit_text(lo: int | None, hi: int | None, unit: str) -> str:
    return ", ".join(f"{n:,}{unit} {word}" for n, word in ((lo, "이상"), (hi, "이하")) if n is not None)


def rule_range(c: dict, p: dict, d: Draft, rule) -> dict:
    """최대가 있거나(max), 키워드를 몇 개 골라 넣거나(pick 정수), 가이드 숫자가 애매한(unsure) 수 조건."""
    lo, hi, kind = whole(p.get("min")), whole(p.get("max")), c["type"]
    if kind == "keyword_count" and p.get("keywords"):
        return keyword_range(c, p, d, lo, hi)
    out = rule(c, {**p, "min": lo or 0}, d)
    actual, unit = out["actual"], out["unit"]
    out["expected"] = lo if lo is not None else hi            # 옛 화면은 최대만 있으면 이 숫자를 "이하"로 그려요
    if p.get("unsure"):
        if actual is None:
            return out
        about = f"{lo:,}~{hi:,}" if lo and hi and lo != hi else f"{hi or lo:,}"
        how = f"가이드가 {about}{unit} 정도라고 했어요" if p["unsure"] == "soft" else f"가이드 숫자가 꼭 지킬 최소·최대인지 분명하지 않아요 (가이드 {limit_text(lo, hi, unit)})"
        out.update(status="hold", note=f"{how}. 지금 {actual:,}{unit}{ieyo(unit)}. 직접 확인해 주세요")
        return out
    if hi is None:
        return out
    name = {"length": "글자 수", "photo_count": "움짤(GIF)" if p.get("gif") else "사진", "video_count": "동영상", "hashtag": "태그"}[kind]
    if kind == "hashtag":                        # 꼭 넣을 태그가 빠졌으면 그 결과가 먼저예요. 넘친 것은 태그 수로만 봐요
        total = len({h.lstrip("#").lower() for h in d.req.get("hashtags") or [] if isinstance(h, str)} | {t.replace(" ", "").lower() for t in d.tag_area})
        if total > hi:
            out.update(status="missing", actual=total, note=f"태그가 {total - hi}개 많아요 {now(total, hi, '개', '이하')}")
        elif out["status"] == "kept" and (d.hidden_tags or not d.tag_area):
            out.update(status="hold", note=f"지금 센 태그는 {total}개예요 (가이드 {limit_text(lo, hi, '개')}). {d.tag_ask}")
    elif out["status"] == "hold" or actual is None:
        return out
    elif actual > hi:
        least = d.chars if kind == "length" and p.get("count_spaces") is None else actual      # 가이드가 띄어쓰기를 말하지 않았으면 빼고도 넘을 때만
        if least > hi:
            out.update(status="missing", note=f"{name}{'가' if kind == 'length' else '이'} {least - hi:,}{unit} 많아요 {now(least, hi, unit, '이하')}")
            out["actual"] = least
            if least != actual or p.get("count_spaces") is False:
                out["note"] += ". 띄어쓰기를 뺀 글자 수예요"
        else:
            out.update(status="hold", note=f"띄어쓰기를 넣으면 {actual:,}자, 빼면 {least:,}자예요 (가이드 {hi:,}자 이하). 어느 쪽으로 세는지 가이드를 확인해 주세요")
        return out
    elif p.get("gif") and p.get("include_video") and None in (whole(d.req.get("gif_count")), whole(d.req.get("video_count"))):
        out.update(status="hold", note=GIF_HOLD)
    if out["status"] == "missing" and lo is None and actual is not None and actual <= hi and kind != "hashtag":      # 최소가 없으면 모자랄 수 없어요
        out["status"] = "kept"
    if lo is None and out["status"] == "kept":
        out["note"] = f"{name} {actual:,}{unit}{ieyo(unit)} (가이드 {limit_text(lo, hi, unit)})"
        if actual == 0:
            out.update(status="hold", note=f"{name}이 없어요 (가이드 {limit_text(lo, hi, unit)}). 넣지 않아도 되는지 가이드를 확인해 주세요")
    elif lo is not None and actual is not None and actual <= hi:
        out["note"] = out["note"].replace(f"{lo:,}{unit} 이상)", f"{limit_text(lo, hi, unit)})")
    return out


def keyword_range(c: dict, p: dict, d: Draft, lo: int | None, hi: int | None) -> dict:
    """본문 키워드 횟수의 최소·최대. 넘친 것은 확실한 자리(해시태그·협찬 문구·꼭 넣을 문구 안과 더 긴 가이드 키워드의 일부를 뺀 자리)만으로 봐요."""
    words, pick, tagged = strs(p["keywords"]), p.get("pick", "any"), p.get("scope") == "title_body_tags"
    texts, unknown = ([], d.title is None) if tagged else fields(d, p.get("scope", "body"))
    free, spans, most, sure, own, where = reach(d.free_ranges), [], {}, {}, {}, {}
    for k in words:
        if tagged:
            title, body, area = tag_scope_where(d, k)
            where[k], most[k] = title + body, len(title) + len(body) + area
            spans, sure[k], own[k] = spans + where[k], most[k], most[k]
            continue
        found = [(f, t, s, tag) for f, t in texts for s, tag in keyword_spots(d, f, t, k)]
        longer, listed = ({f: nested_starts(t, k, ws) for f, t in texts} for ws in (d.guide_words, words))
        where[k] = [s for f, _, s, _ in found if s["start"] not in listed[f]]
        spans += [s for _, _, s, _ in found]
        most[k], own[k] = len(found), len(where[k])
        sure[k] = sum(not tag and s["start"] not in longer[f] and (f == "title" or free(s["start"]) <= s["start"]) for f, _, s, tag in found)
    unknown = unknown or tagged and (bool(d.hidden_tags) or not d.tag_area)
    top, total, sure_total = max(most.values()), sum(most.values()), sum(sure.values())
    least, limit = lo or 1, limit_text(lo, hi, "번")
    told = "지금: " + ", ".join(f'"{k}" {most[k]}번' for k in words)
    fits = [k for k in words if most[k] >= least and (hi is None or most[k] <= hi)]
    over = [k for k in words if hi is not None and sure[k] > hi]
    out = lambda status, note, actual=top: result(c, status, note, spans, lo if lo is not None else hi, actual, "회")
    if p.get("unsure") == "soft" and lo and top == 0 and not unknown and not limits.advised(c):      # "2~3회 정도"여도 하나도 없으면 고칠 것이에요
        return out("missing", f"키워드를 넣어 주세요 (가이드 {f'{lo}~{hi}' if hi and lo != hi else lo}번 정도). {told}")
    if p.get("unsure"):
        how = f"가이드가 {f'{lo}~{hi}' if lo and hi and lo != hi else hi or lo}번 정도라고 했어요" if p["unsure"] == "soft" else f"가이드 숫자가 꼭 지킬 최소·최대인지 분명하지 않아요 (가이드 {limit})"
        return out("hold", f"{how}. {told}. 직접 확인해 주세요")
    if hi is not None and lo is None and top == 0:
        return out("hold", f"키워드가 없어요 (가이드 {limit}). 넣지 않아도 되는지 가이드를 확인해 주세요")
    less = lambda ks: "줄여 주세요: " + ", ".join(f'"{k}" {sure[k] - hi}번' for k in ks) + f" (가이드 {limit}). {told}"
    ask = f"키워드마다인지 합쳐서인지 가이드를 확인해 주세요 (가이드 {limit}). {told}"
    if len(words) == 1:
        k = words[0]
        if over:
            return out("missing", f'"{k}"{josa(k, "eul")} {sure[k] - hi}번 줄여 주세요 {now(sure[k], hi, "번", "이하")}', sure[k])
        if top < least:
            return out("hold", f"본문만으로는 모자라요. {TITLE_UNKNOWN}" if unknown and not tagged else f"{told}. {d.tag_ask}") if unknown else \
                out("missing", f'"{k}"{josa(k, "eul")} {least - top}번 더 넣어 주세요 (지금 {top}번 · 가이드 {limit})')
        if fits and not unknown:
            return out("kept", f'"{k}"{josa(k, "ga")} {top}번 있어요 (가이드 {limit})')
        return out("hold", f"{told} (가이드 {limit}). {d.tag_ask if tagged and unknown else TITLE_UNKNOWN if unknown else '태그나 협찬 문구 안의 것도 세는지 가이드를 확인해 주세요'}")
    if pick == "sum":
        if hi is not None and sure_total > hi:
            return out("missing", f"키워드를 합쳐 {sure_total - hi}번 줄여 주세요 {now(sure_total, hi, '번', '이하')}. {told}", sure_total)
        if total < least:
            return out("hold" if unknown else "missing", f"키워드를 합쳐 {least - total}번 더 넣어 주세요 (지금 {total}번 · 가이드 {limit}). {told}", total)
        return out("hold" if unknown or hi is not None and total > hi else "kept", f"키워드를 합계 {total}번 넣었어요 (가이드 합계 {limit}). {told}", total)
    if pick == "each":
        short = [k for k in words if most[k] < least] if lo is not None else []
        if over:
            return out("missing", less(over))
        if short:
            return out("hold" if unknown else "missing", "더 넣어 주세요: " + ", ".join(f'"{k}" {least - most[k]}번' for k in short) + f" (가이드 각 {limit}). {told}", min(most.values()))
        clear = not unknown and all(hi is None or n <= hi for n in most.values())
        return out("kept" if clear else "hold", f"키워드마다 가이드대로 넣었어요 (가이드 각 {limit}). {told}" if clear else f"{told} (가이드 각 {limit}). 직접 확인해 주세요")
    if pick == "both":                                        # 키워드마다인지, 하나만인지, 합쳐서인지 가이드가 말하지 않았어요
        if total < least and not unknown:
            return out("missing", f"키워드를 {least - total}번 더 넣어 주세요 (지금 {total}번 · 가이드 {limit}). {told}", total)
        same = len(fits) == len(words) and (hi is None or total <= hi)
        return out("kept" if same and not unknown else "hold", f"키워드를 가이드대로 넣었어요 (가이드 {limit}). {told}" if same and not unknown else ask)
    need = min(pick, len(words)) if isinstance(pick, int) else 1      # 골라 넣는 개수
    # 무엇을 골랐는지는 글로만 알아요. 긴 키워드 안에 든 짧은 키워드는 고른 것으로 또 세지 않아요 (2026-12-29 카티 결정)
    used, fits = [k for k in words if own[k]], [k for k in words if own[k] >= least and (hi is None or own[k] <= hi)]
    told = "지금: " + ", ".join(f'"{k}" {own[k]}번' for k in words) + (f". {NESTED}" if own != most else "")
    if len(fits) >= need and not unknown:                     # 고른 것이 채웠으면 안 고른 키워드가 많아도 괜찮아요
        spans = [s for k in fits for s in where[k]]
        return out("kept", f"{quoted(fits)}{josa(fits[-1], 'eul')} 가이드대로 넣었어요 (가이드 {limit}). {told}", max(own[k] for k in fits))
    if len(used) >= need and len(over) == len(used) and not unknown:      # 쓴 키워드가 모두 넘었으면 무엇을 골랐어도 넘어요
        return out("missing", less(over))
    if need > 1 and len(used) >= need and sum(own.values()) >= least and not over:      # 고른 키워드를 합친 횟수라면 지킨 것일 수 있어요
        return out("hold", f"키워드마다인지 합쳐서인지 가이드를 확인해 주세요 (가이드 {limit}). {told}")
    if unknown or len(used) >= need and any(hi is not None and n > hi for n in own.values()) or sum(most[k] >= least for k in words) >= need:
        return out("hold", f"{told} (가이드 {limit}). 직접 확인해 주세요")
    if need > 1:
        return out("missing", f"키워드를 {need}개 골라 {limit} 넣어 주세요. {told}", max(own.values()))
    top = max(own.values())
    return out("missing", f"키워드 하나를 {least - top}번 더 넣어 주세요 (지금 {top}번 · 가이드 {limit}). {told}", top)


def judge(cond: dict, d: Draft) -> dict:
    kind = cond.get("type")
    params = cond.get("params") or {}
    if params.get("unverified"):
        # 기기에 남은 옛 안내에 막은 낱말이 붙어 있으면("(쓰면 안 되는 말: 최고, 1등)") 그 낱말을 글에서 직접 찾아요 (2026-12-11 카티 결정)
        m = re.search(r"\(쓰면 안 되는 말:\s*+([^()]+)\)\s*$", cond.get("label") or "")
        words = [w.strip() for w in m.group(1).split(",") if w.strip()] if m else []
        if words:
            return rule_banned_terms(cond, {"terms": words, "scope": "title_and_body"}, d)
        return unverified(cond)
    if kind == "judgment" and params.get("banner") == "top":
        return rule_banner(cond, d)
    if not cond.get("countable"):
        return rule_hold(cond, params, d)
    rule = RULES.get(kind)
    if rule is None:
        return result(cond, "hold", HOLD_DEFAULT)
    ranged = kind in LIMITED and (whole(params.get("max")) is not None or bool(params.get("unsure")) or kind == "keyword_count" and isinstance(params.get("pick"), int))
    if kind in NEEDS_MIN and params.get("min") is None and whole(params.get("max")) is None:
        return result(cond, "hold", NO_MIN, unit=NEEDS_MIN[kind])
    try:
        out = rule_range(cond, params, d, rule) if ranged else rule(cond, params, d)
        if params.get("needs_review") is True:      # 가이드 문장에 그 숫자가 없어요. 화면에서 숫자를 고치지 않아서 (2026-12-13) 지킴·빠짐으로 정하지 않아요
            have = f" (지금 {out['actual']:,}{out.get('unit') or ''})" if isinstance(out.get("actual"), int) else ""
            return result(cond, "hold", f"가이드에서 {UNIT_WORD.get(out.get('unit'), '숫자가 몇')}인지 못 찾았어요. 가이드를 확인해 주세요{have}")
        return out
    except (KeyError, TypeError, ValueError):
        return result(cond, "hold", "이 항목은 저희가 확인할 수 없어요. 가이드를 확인해 주세요")


# ── 원칙 점검 (네이버·공정위) ────────────────────────────────────────────

def principle(rule_id: str, label: str, status: str, note: str, spans=()) -> dict:
    spans, note = capped(spans, note)
    return {
        "rule_id": rule_id,
        "label": label,
        "status": status,
        "note": note,
        "draft_spans": spans,
    }


# 화면의 묶음 (2026-12-13 카티 결정: 화면은 이 값만 봐요): 고칠 것 fix, 사진에서 확인할 것 photo, 직접 확인할 것 look, 조언 advice, 잘 지킨 것 kept.
# 숫자를 우리가 정한 기본 점검이 판단 보류면 조언이에요. 협찬 표시와 닿는 것(p1·p2·p11)은 직접 확인할 것이에요
ADVICE_RULES = ("p3", "p4", "p5", "p7", "p8", "p10")


def group_of(item: dict, cond: dict | None = None) -> str:
    if item["status"] != "hold":
        return "fix" if item["status"] == "missing" else "kept"
    params = (cond or {}).get("params") or {}
    # 배너 항목(banner: "top")도 그림이라 글자로 찾을 수 없어요. 사진에서 확인할 것이에요 (2026-12-20 카티 결정. 전에는 직접 확인할 것)
    if cond and (cond.get("type") == "photo_count" or params.get("about") == "photo" or params.get("banner") == "top"):
        return "photo"
    return "advice" if item.get("rule_id") in ADVICE_RULES or cond and phrases.nice_tags(cond) else "look"


def grouped(out: dict, conds: list[dict]) -> dict:
    """결과와 기본 점검의 항목마다 묶음 값을 붙여요 (그 자리에서 고쳐요).
    같은 내용은 한 묶음에만 둬요 (2026-12-15 카티 결정): 가이드가 글자 수나 사진 수를 정했으면 그 항목이 이미 말하니, 우리 숫자로 본 "사진과 글의 양"(p5)은 조언에서 빼요."""
    by_id = {c["id"]: c for c in conds}
    for item in out["results"] + out["principles"]:
        item["group"] = group_of(item, by_id.get(item.get("condition_id")))
    if any(c.get("type") in ("length", "photo_count") and not (c.get("params") or {}).get("gif") for c in conds):
        out["principles"] = [p for p in out["principles"] if not (p["rule_id"] == "p5" and p["group"] == "advice")]
    return out


def countable(conds: list[dict], kind: str) -> list[dict]:
    return [c for c in conds if c.get("type") == kind and c.get("countable") and isinstance(c.get("params"), dict)]


def guide_disclosures(conds) -> list[str]:
    """가이드가 정한 협찬 문구들. 받은 것을 밝히지 않는 문구("체험단으로 참여했습니다")는 협찬 표시로 보지 않아서 빼요 (2026-12-19 카티 결정)."""
    return [c["params"]["phrase"] for c in countable(conds, "disclosure")
            if isinstance(c["params"].get("phrase"), str) and c["params"]["phrase"].strip() and not phrases.vague_disclosure(c["params"]["phrase"])]


def p1(conds, d):
    label = "협찬 표시 위치"
    hits = disclosure_hits(d, guide_disclosures(conds), use_terms=True)
    top = [s for s in hits if is_top(d, s)]
    if top:
        return principle("p1", label, "kept", f"협찬 표시가 {where_top(top[0])}", top[:1])
    if d.banner_top:
        return principle("p1", label, "kept", BANNER_TOP_NOTE)
    if d.banner_guess:                  # 목록에 없는 체험단 배너일 수 있어요. 협찬 표시가 없다고 하지 않아요
        return principle("p1", label, "hold", banner_guess_note(), hits[:1])
    if hits and any(wants_bottom(c) for c in conds):
        # 가이드와 공정위 지침이 부딪쳐요 (2026-12-01): 가이드대로 맨 아래에 쓴 글을 고칠 것으로 하지 않고, 둘 다 지키는 길을 알려요
        return principle("p1", label, "hold", GUIDE_BOTTOM, hits)
    if hits:
        return principle("p1", label, "missing",
                         "협찬 표시를 글 맨 앞으로 옮겨 주세요. 지금은 뒤쪽에 있어요" + banner_unseen(d, None), hits)
    vague = vague_said(conds, d)
    if vague:
        return principle("p1", label, "hold", GUIDE_VAGUE, vague[:1])
    if d.banner_top is None:            # 글만 붙여 넣어서 배너 그림을 볼 수 없어요. 없다고 하지 않아요
        return principle("p1", label, "hold", BANNER_UNSEEN + (f". {TITLE_UNKNOWN}" if d.title is None else ""))
    if d.title is None:
        return principle("p1", label, "hold", f"본문에서 협찬 표시를 못 찾았어요. {TITLE_UNKNOWN}")
    given = maybe_given(d)
    if given:
        return principle("p1", label, "hold", GIVEN_NOTE, given[:1])
    return principle("p1", label, "missing",
                     f"협찬 표시를 넣어 주세요. {BADGE_UNSEEN}")


def unclear_top(conds, d) -> tuple[list[dict], str | None]:
    """협찬 표시 자리(제목, 본문 첫 문단)에 '체험단'·'체험 후기'만 적은 곳과 그 표현.
    분명한 협찬 표시(가이드가 정한 문구, 대가성 표현, 맨 위 배너)가 글 어디에도 없을 때만 봐요. 본문 중간의 "체험 후기"는 건드리지 않아요."""
    if d.banner_top or disclosure_hits(d, guide_disclosures(conds), use_terms=True):
        return [], None
    spans, word = [], None
    for term in phrases.UNCLEAR_TERMS:
        pattern = loose(term)
        found = [span("title", m.start(), m.end()) for m in pattern.finditer(d.title)] if d.title is not None else []
        found += [body_span(m.start(), m.end()) for m in pattern.finditer(d.text) if d.in_first_para(m.start())]
        if found:
            spans, word = spans + found, word or term
    return ordered(spans), word


def p2(conds, d):
    label = "협찬 표현"
    spans = []
    for term in phrases.VAGUE_TERMS:
        pattern = loose(term)
        if d.title is not None:
            spans += [span("title", m.start(), m.end()) for m in pattern.finditer(d.title)]
        spans += [body_span(m.start(), m.end()) for m in pattern.finditer(d.text)]
    notes = ["\"받을 수 있음\" 같은 애매한 표현을 분명하게 고쳐 주세요"] if spans else []
    unclear, word = unclear_top(conds, d)
    if unclear:
        notes.append(f"\"{word}\"만으로는 협찬인지 알기 어려워요. 원고료나 제품 제공처럼 받은 것을 분명히 적어 주세요" + banner_unseen(d, None))
    if spans or unclear:
        # 글만 붙여 넣어 배너 그림을 못 볼 때는 고치라고 하지 않아요. 맨 위 배너가 협찬 표시일 수 있어요
        # 가이드가 시킨 애매한 문구를 쓴 것도 고치라고 하지 않아요 (GUIDE_VAGUE)
        status = "missing" if spans or d.banner_top is not None and not vague_said(conds, d) else "hold"
        return principle("p2", label, status, ". ".join(notes), spans + unclear)
    return principle("p2", label, "kept", "애매한 협찬 표현이 없어요")


def repeat_free_ranges(conds, d) -> list[tuple[int, int]]:
    """p3이 반복으로 세지 않는 본문 자리. 이 안의 키워드는 블로거가 고른 반복이 아니에요.
    - 가이드가 정한 문구(협찬 문구, 꼭 넣을 문구)가 있는 자리
    - 가이드가 협찬 문구를 정하지 않았거나 정한 문구가 글에 그대로는 없으면, 협찬 표시로 인정한 문장 하나만:
      본문 첫 문단에서 협찬 표현이 든 첫 문장 (협찬 표시가 제목에 있어도 이 문장은 빼요. 첫 문단 밖은 건드리지 않아요).
      제목에도 첫 문단에도 없을 때는, 가이드가 자리를 정하지 않은 협찬 항목이 "잘 지킨 것"으로 보여 주는 그 문장"""
    asked = countable(conds, "disclosure")
    said = [c["params"].get("phrase") for c in asked + countable(conds, "required_phrase")]
    out = [(s, s + len(p)) for p in said if isinstance(p, str) and p.strip() for s in find_all(d.text, p)]
    given = [c["params"]["phrase"] for c in asked if isinstance(c["params"].get("phrase"), str) and c["params"]["phrase"].strip()]
    # 가이드가 문구를 정했어도 글에는 조금 다르게 쓸 수 있어요. 그 문구를 글에서 못 찾았으면 아래처럼 협찬 문장을 알아봐서 빼요 (2026-12-01)
    if not any(find_all(d.text, p) for p in given):
        hits = disclosure_hits(d, [], use_terms=True)
        top = [s for s in hits if is_top(d, s)]
        anywhere = any(c["params"].get("position") is None for c in asked)     # 가이드가 자리를 정하지 않은 협찬 항목
        first = [s for s in top if s.get("field") != "title"]
        seen = first[0] if first else hits[0] if anywhere and hits and not top else None
        if seen:
            out.append((seen["start"], seen["end"]))
    return out


def title_repeats(conds, d) -> list[tuple[str, list[int]]]:
    """제목 안에서 TITLE_REPEAT_MIN번 이상 나오는 가이드 키워드와 그 자리 (우리 기준).
    가이드의 제목 키워드와 본문 키워드를 함께 봐요. 제목을 모르면 보지 않아요.
    긴 키워드부터 세고, 그 안에 든 짧은 키워드는 따로 세지 않아요 ("부산대 카페" 안의 "카페").
    가이드가 제목에 그대로 쓰라고 정한 표기·문구(제품명 등) 안에 든 키워드도 세지 않아요: 정한 말끼리 낱말을 나눈 것은 반복이 아니에요
    (2026-12-02 밤 카티 결정. 키워드 "수분크림" + 제품명 "이슬결 수분크림". 협찬 문구 안 키워드를 반복으로 안 세는 것과 같아요)."""
    if d.title is None:
        return []
    words: list[str] = []
    for kind in ("title_keyword", "keyword_count"):
        for c in countable(conds, kind):
            try:
                words += strs(c["params"]["keywords"])
            except (KeyError, TypeError, ValueError):
                continue
    taken, out = [], []
    for n in sorted({n for n in title_names(conds) if n not in words}, key=len, reverse=True):
        taken += [(s, s + len(n)) for s in find_all(d.title, n)]
    for k in sorted(dict.fromkeys(words), key=len, reverse=True):
        hits = [s for s in keyword_hits(d, d.title, k) if not any(a <= s and s + len(k) <= b for a, b in taken)]
        taken += [(s, s + len(k)) for s in hits]
        if len(hits) >= TITLE_REPEAT_MIN:
            out.append((k, hits))
    return out


def title_names(conds) -> list[str]:
    """제목에 그대로 쓰라고 정한 표기(exact_phrase의 allowed)와 꼭 넣을 문구(required_phrase): 제목이 범위에 들 때만."""
    out = [c["params"].get("allowed") for c in countable(conds, "exact_phrase") if c["params"].get("scope", "title_and_body") != "body"]
    out += [c["params"].get("phrase") for c in countable(conds, "required_phrase") if c["params"].get("scope", "body") != "body"]
    return [n for n in out if isinstance(n, str) and n.strip()]


def p3(conds, d):
    """같은 키워드 반복. 넘어도 고칠 것이 아니라 직접 볼 것이에요 (횟수 기준이 우리 기준이라서. 2026-12-02 카티 결정)."""
    label = "키워드 반복"
    # 제목 안의 되풀이: 고치라고 하지 않고 "직접 볼 것"으로만 알려요 (횟수 기준이 우리 기준이라서).
    # 가이드가 제목을 정했으면 알리지 않아요 (2026-12-10: 가이드가 먼저. 블로거가 고칠 수 없는 제목이에요)
    in_title = [] if d.title_locked else title_repeats(conds, d)
    title_spans = [span("title", s, s + len(k)) for k, hits in in_title for s in hits]
    title_note = ""
    if in_title:
        said = ". ".join(f'제목에 "{k}"{josa(k, "ga")} {len(hits)}번 나와요' for k, hits in in_title)
        title_note = f"{said}. 한 번으로 줄여 보세요"
    limits: dict[str, int] = {}
    for c in countable(conds, "keyword_count"):
        try:
            need = number(c["params"]["min"])
            for k in strs(c["params"]["keywords"]):
                limits[k] = max(limits.get(k, 0), need)
        except (KeyError, TypeError, ValueError):
            continue
    if not limits:
        if title_note:
            return principle("p3", label, "hold", title_note, title_spans)
        return None          # 가이드에 키워드 횟수가 없으면 볼 것이 없어서 결과에 넣지 않아요 (2026-12-08 카티 결정: 해당 없는 항목은 빼요)

    spans, notes, most = [], [], None
    free = reach(repeat_free_ranges(conds, d))
    for k, need in limits.items():
        # 해시태그 안의 키워드는 반복으로 치지 않아요 (가이드가 태그에 넣으라고 한 것일 수 있어요).
        # 가이드가 정한 문구와 협찬 표시 문장 안의 키워드도 치지 않아요 (가이드가 시킨 대로 쓴 것이에요)
        # 같은 낱말만 세는 키워드(태그 칸까지 세는 방식)는 반복도 같은 낱말만 봐요. 횟수에 안 들어간 붙여 쓴 말을 반복으로 세지 않아요
        hits = [s for s in keyword_hits(d, d.text, k) if not d.in_hashtag(d.text, s) and free(s) <= s]
        if most is None or len(hits) > most[1]:
            most = (k, len(hits), need)
        if len(hits) > need * KEYWORD_REPEAT_FACTOR:
            spans += [body_span(s, s + len(k)) for s in hits]
            notes.append(f'"{k}"{josa(k, "eul")} {len(hits)}번 썼어요 (가이드 {need}번 이상)')
        # 키워드가 든 문장 번호를 찾고, 번호가 이어진 문장들의 키워드 위치를 모아요.
        # (문장마다 전부 훑지 않아요. 큰 원고와 많은 키워드로 서버를 붙잡는 것을 막아요.)
        where: dict[int, list[int]] = {}
        for s in hits:
            i = bisect.bisect_right(d.sentence_starts, s) - 1
            if i >= 0 and s < d.sentences[i][1]:
                where.setdefault(i, []).append(s)
        twice = [body_span(s, s + len(k)) for i in sorted(where) if i + 1 in where or i - 1 in where for s in where[i]]
        if twice:
            spans += twice
            notes.append(f'이어진 두 문장에 "{k}"{josa(k, "ga")} 반복돼요')
    if notes:
        note = f"{'. '.join(notes)}. 줄여 보세요" + (f". {title_note}" if title_note else "")
        return principle("p3", label, "hold", note, title_spans + spans)
    if title_note:
        return principle("p3", label, "hold", title_note, title_spans)
    k, n, need = most
    return principle("p3", label, "kept",
                     f'"{k}"{josa(k, "eul")} {n}번 썼어요')


# 네이버 안의 주소 (지도·플레이스·블로그·스마트스토어 등). 근거 문장이 "외부로 이동하는" 링크라서 바깥 링크로 세지 않아요 (2026-12-01 카티 결정)
NAVER_LINK = re.compile(r"^(?:https?:)?(?://)?(?:[^/?#@]*@)?(?:[a-z0-9-]+\.)*(?:naver\.com|naver\.me|naver\.net|pstatic\.net)(?:[:/?#]|$)", re.I)


def p4(conds, d):
    """가이드에 없는 바깥 링크가 많은지. 넘어도 고칠 것이 아니라 직접 볼 것이에요 (숫자가 우리 기준이고, 검수를 통과한 실제 글도 넘었어요. 2026-12-01)."""
    label = "바깥 링크"
    inside = [l for l in d.links if NAVER_LINK.match(l["url"].strip())]
    outside = [l for l in d.links if l not in inside]
    required = 0                                      # 가이드가 넣으라고 한 링크 가운데 바깥 것 (주소 없이 개수만 정한 것은 바깥으로 쳐요)
    for c in countable(conds, "link"):
        try:
            url = c["params"].get("url")
            required += (0 if NAVER_LINK.match(url.strip()) else 1) if isinstance(url, str) and url.strip() else number(c["params"].get("min", 1))
        except ValueError:
            continue
    extra = max(0, len(outside) - required)
    taken = len(outside) - extra                      # 가이드가 넣으라고 한 링크로 보고 뺀 수
    said = f"{'가이드에 없는 ' if taken else ''}바깥 링크가 {extra}개예요"
    if extra > EXTRA_LINK_LIMIT:
        return principle("p4", label, "hold", f"{said}. 줄여 보세요", [l["span"] for l in outside if l["span"]])
    return principle("p4", label, "kept", said if extra else "가이드에 없는 바깥 링크가 없어요")


def p5(d):
    """사진에 비해 글이 충분한지. 모자라도 고칠 것이 아니라 조언이에요 (글자 수 기준이 우리 기준이라서. 2026-12-02 카티 결정).
    사진 수를 모르거나, 줄바꿈이 빠져서 센 수를 믿을 수 없으면 결과에 넣지 않아요 (2026-12-15: 조언할 것이 없고, 사진 수는 가이드 항목이 말해요)."""
    label = "사진과 글의 양"
    photos = d.req.get("photo_count")
    if photos is None or (d.flat and not d.by_user):
        return None
    if photos == 0:
        return principle("p5", label, "kept", "사진이 없어요")
    per = d.chars / photos
    if per < CHARS_PER_PHOTO:
        return principle("p5", label, "hold", f"사진 1장당 글이 약 {round(per)}자예요. 글을 더 써 보세요")
    return principle("p5", label, "kept", f"사진 1장당 글이 약 {round(per)}자예요")


def p6():
    """기자단 가이드일 때만 나와요. 셀 수 없는 판단이라 AI 후보 문장이 붙기 전까지 판단 보류예요."""
    return principle("p6", "체험한 것처럼 쓴 표현", "hold", f"기자단 글인데 직접 체험한 것처럼 읽히는 곳이 있는지 {CHECK_YOURSELF}")


# "AI 활용" 표시 줄 (p7). 가이드가 생성형 AI를 막으면 문제가 될 수 있다고 알리고, 아니면 "참고"로만 보여요.


def ai_ban(conditions: dict) -> dict | None:
    """가이드가 생성형 AI로 글 쓰는 것을 막으면 조건 목록의 ai_ban 칸({banned, quotes}), 아니면 None.
    엔진은 판단하지 않아요 (2026-12-03). 판단은 가이드를 읽는 코드(packages/extractor/extract.py의 ai_ban) 한 곳에서 하고, 여기는 그 칸만 읽어요.
    칸이 없는 조건 목록(옛 저장 캠페인)은 서버가 같이 받은 가이드 글로 다시 판단해서 채워요 (apps/api/server.py의 judged_ban)."""
    ban = conditions.get("ai_ban") if isinstance(conditions, dict) else None
    return ban if isinstance(ban, dict) and ban.get("banned") is True else None


def p7(d, conditions: dict):
    """본문에 "AI 활용" 표시 줄이 있을 때의 항목. 상태는 늘 판단 보류예요."""
    spans = [body_span(s, e) for s, e in d.ai_marks]
    note = ("가이드가 AI 사용을 막아요. 본문의 \"AI 활용\" 표시를 확인해 주세요" if ai_ban(conditions)
            else "본문에 \"AI 활용\" 표시가 있어요. 가이드가 AI 사용을 막는지 확인해 주세요")
    return principle("p7", "\"AI 활용\" 표시", "hold", note, spans)


# ── p8: 가이드 문장을 그대로 옮긴 곳 (2026-12-01. 점검 요청에 가이드 글이 있을 때만) ──────────────────


def squeezed(text: str) -> tuple[str, list[int]]:
    """띄어쓰기와 줄바꿈을 뺀 글과, 그 글자마다의 원래 자리."""
    at = [i for i, ch in enumerate(text) if not ch.isspace()]
    return "".join(text[i] for i in at), at


def guide_wants(conds: list[dict]) -> list[str]:
    """가이드가 글에 그대로 넣으라고 한 글자들: 꼭 넣을 문구, 협찬 문구, 정해 준 표기, 링크 주소, 키워드, 태그. 옮겨 써야 하는 것이라 세지 않아요."""
    out = []
    for c in conds:
        p = c.get("params") if isinstance(c.get("params"), dict) else {}
        out += [p.get(key) for key in ("phrase", "allowed", "url")]
        out += [v for key in ("keywords", "tags") for v in (p.get(key) if isinstance(p.get(key), list) else [])]
    return [s for s in out if isinstance(s, str) and s.strip()]


def copied_spans(guide: str, d, conds: list[dict]) -> list[tuple[int, int]]:
    """가이드와 내 글에 띄어쓰기를 빼고 COPY_CHARS자 넘게 똑같이 나오는 구절의 자리 (내 글 기준, 앞에서부터).

    가이드의 (COPY_CHARS + 1)자 조각을 모두 모아 두고, 내 글을 한 글자씩 밀며 같은 조각이 있는지 봐요. 이어지는 조각은 한 곳으로 묶어요.
    가이드가 넣으라고 한 글자(guide_wants)와 주소(URL)는 옮겨 써야 하는 것이라, 찾은 구절에서 그 글자 수를 빼고도 COPY_CHARS자를 넘을 때만 세요
    (꼭 넣을 문구만 옮긴 곳은 세지 않고, 키워드가 든 문장을 통째로 옮긴 곳은 세요).
    """
    n = COPY_CHARS + 1
    source = squeezed(nfc(guide)[0])[0]
    flat, at = squeezed(d.text)
    if len(source) < n or len(flat) < n:
        return []
    wanted = bytearray(len(flat))                    # 가이드가 넣으라고 한 글자와 주소의 자리
    for literal in {squeezed(nfc(s)[0])[0] for s in guide_wants(conds)}:
        start = flat.find(literal) if literal else -1
        while start >= 0:
            wanted[start:start + len(literal)] = b"\x01" * len(literal)
            start = flat.find(literal, start + 1)
    for m in [*URL.finditer(d.text), *DRAFT_MARKS.finditer(d.text)]:      # 사진 자리의 장면 말은 올릴 글이 아니에요 (2026-12-19)
        a, b = bisect.bisect_left(at, m.start()), bisect.bisect_left(at, m.end())
        wanted[a:b] = b"\x01" * (b - a)
    pieces = {source[i:i + n] for i in range(len(source) - n + 1)}
    runs: list[list[int]] = []
    for i in range(len(flat) - n + 1):
        if flat[i:i + n] in pieces:
            if runs and i < runs[-1][1]:             # 조각이 겹쳐 이어질 때만 한 곳이에요 (맞닿기만 한 것은 따로 세요)
                runs[-1][1] = i + n
            else:
                runs.append([i, i + n])
    return [(at[a], at[b - 1] + 1) for a, b in runs if (b - a) - sum(wanted[a:b]) > COPY_CHARS]


# ── p11: 사고 나서 돌려받는 캠페인의 "직접 샀다"는 말 (2026-12-03 카티 결정 20·21·22) ──────────────────
def payback_quotes(conds: list[dict]) -> list[dict]:
    """사고 나서 돌려받는 캠페인이면 그렇게 본 가이드 문장들 (조건의 인용에서 찾아요). 아니면 빈 목록.
    점검은 가이드 원문을 못 봐요. 가이드를 읽는 코드(packages/extractor/extract.py의 add_payback)가 그 줄을 "원고 밖" 항목으로 실어 줘요.
    낱말 규칙은 packages/checker/phrases.py 한 곳에 있어요 (payback)."""
    quotes = [q for c in conds for q in (c.get("guide_quote"), *(c.get("extra_quotes") or [])) if isinstance(q, dict)]
    return [q for q in quotes if phrases.payback(q.get("text"))]


def p11(conds, d):
    """돌려받는 캠페인의 글에 직접 샀다는 말이 있으면 "직접 볼 것"으로 알려요. 늘 판단 보류예요 (막지 않아요: 사실일 수 있어요).
    돌려받는 캠페인이 아니거나 그런 말이 없으면 결과에 넣지 않아요.
    공식 근거로 말하는 것은 "돌려받는 글도 협찬 표시가 필요해요"까지예요 (2026-12-04 카티 결정). 직접 샀다는 말을 짚는 것은 우리 기준이에요."""
    if not payback_quotes(conds):
        return None
    spans = [span("title", m.start(), m.end()) for m in phrases.BOUGHT.finditer(d.title or "")] \
        + [body_span(m.start(), m.end()) for m in phrases.BOUGHT.finditer(d.text)]
    if not spans:
        return None
    return principle("p11", "직접 샀다는 말", "hold",
                     f"직접 샀다는 말이 {len(spans)}곳 있어요. 돌려받는 캠페인이라 협찬 표시와 맞는지 확인해 주세요", spans)


def p12(d):
    """병이나 증상이 나았다는 말 (2027-01-01 카티 결정). 블로거가 겪은 일일 수 있어서 늘 판단 보류예요. 없으면 결과에 넣지 않아요."""
    spans = [span("title", *m.span()) for m in phrases.HEALED.finditer(d.title or "")] + [body_span(*m.span()) for m in phrases.HEALED.finditer(d.text)]
    if not spans:
        return None
    return principle("p12", "효능으로 읽히는 말", "hold", f"병이나 증상이 나았다는 말이 {len(spans)}곳 있어요. 이대로 써도 되는지 확인해 주세요", spans)


EXAMPLE_TAG = "[예시]"          # AI 초안의 예시 문장 표시 (packages/draft/draft.py의 EXAMPLE_MARK)


def p9(d, press: bool = False):
    """AI 초안의 [예시] 표시가 남아 있는지 (2026-12-02 카티 결정). 남았으면 고칠 것이에요: 블로거가 자기 경험으로 바꿔 쓸 자리라서요.
    초안 점검과 점검 결과 모두 이 규칙을 써요. 남은 게 없으면 결과에 넣지 않아요."""
    spans = [span("title", s, s + len(EXAMPLE_TAG)) for s in find_all(d.title or "", EXAMPLE_TAG)] \
        + [body_span(s, s + len(EXAMPLE_TAG)) for s in find_all(d.text, EXAMPLE_TAG)]
    if not spans:
        return None
    return principle("p9", "남은 예시 문장", "missing", f"예시 문장이 {len(spans)}곳 남아 있어요. 내 {'말로' if press else '경험으로'} 바꿔 주세요", spans)      # 기자단은 겪은 일을 쓰지 않아요


LIST_MIN = 3                  # p10: 제목에 가이드 낱말(키워드·이름·태그)이 이만큼 이상이고 (우리 기준)
LIST_REST = 4                 # 그 밖의 글자(기호·띄어쓰기 빼고)가 이 수 이하면 "키워드 나열 같음" (우리 기준)


def guide_words(conds: list[dict]) -> list[str]:
    """가이드가 정한 낱말: 키워드, 이름 표기, 꼭 넣을 문구, 태그. 긴 것부터."""
    out = []
    for c in conds:
        p = c.get("params") if isinstance(c.get("params"), dict) else {}
        if c.get("type") in ("title_keyword", "keyword_count"):
            out += strs(p.get("keywords") or [], allow_empty=True)
        elif c.get("type") == "exact_phrase" and isinstance(p.get("allowed"), str):
            out.append(p["allowed"])
        elif c.get("type") == "required_phrase" and isinstance(p.get("phrase"), str):
            out.append(p["phrase"])
        elif c.get("type") == "hashtag":
            out += [t.lstrip("#") for t in strs(p.get("tags") or [], allow_empty=True)]
    return sorted({w.strip() for w in out if w.strip()}, key=len, reverse=True)


def p10(conds, d):
    """제목이 키워드 나열 같은지 (2026-12-02 밤). 걸릴 때만 "직접 볼 것"으로 나와요. 몇 개부터인지는 우리 기준이에요."""
    if not d.title or d.title_locked:          # 가이드가 정한 제목은 알리지 않아요 (2026-12-10)
        return None
    rest, found = d.title, 0
    for w in guide_words(conds) + sorted(d.tag_area, key=len, reverse=True):
        if w and w in rest:
            found += 1
            rest = rest.replace(w, " ")
    if found < LIST_MIN or len(re.sub(r"[^0-9A-Za-z가-힣]", "", rest)) > LIST_REST:
        return None
    # 가이드가 제목에 키워드를 모두 넣으라고 했으면 빼라고 하지 않고, 모두 넣되 문장으로 이으라고 해요 (가이드가 먼저. 2026-12-02 밤 카티 결정)
    every = any(c["params"].get("pick") in ("each", "both") for c in countable(conds, "title_keyword"))
    return principle("p10", "제목의 키워드 나열", "hold",
                     "제목에 키워드만 이어져 있어요. " + ("키워드는 모두 두고 한 문장으로 이어 보세요" if every else "읽히는 한 문장으로 바꿔 보세요"),
                     [span("title", 0, len(d.title))])


def p8(conds, d, guide: str):
    """가이드 문장을 그대로 옮긴 곳. 고치라고 하지 않고 "직접 볼 것"으로만 알려요 (글자 수 기준이 우리 기준이라서)."""
    label = "가이드와 같은 문장"
    found = copied_spans(guide, d, conds)
    if not found:
        return principle("p8", label, "kept", "가이드와 똑같은 긴 문장이 없어요")
    return principle("p8", label, "hold",
                     f"가이드와 똑같은 문장이 {len(found)}곳 있어요. 내 말로 바꿔 보세요",
                     [body_span(s, e) for s, e in found])


# ── 조언: 검색에 잘 뜨게 · 더 많이 눌리게 (2026-12-02 밤 카티 결정) ─────────────────
# 업계에서 많이 권하는 방법이에요. 효과가 확인된 건 아니에요. 판정이 아니라서 tips에 group·grade를 붙여 담고, 요약 개수에 넣지 않아요.
# 내 글에서 짚을 자리가 있을 때만 카드로 내요. 일반 조언 한 줄은 화면이 묶음 아래에 따로 보여 줘요.
HEAD_MAX = 30                 # 소제목: 이 글자 수 이하의 한 줄, 문장 끝이 없고 앞이나 뒤가 빈 줄·사진 (우리 기준)
HEAD_END = re.compile(r"[.!?…~]$|[요다죠음함임됨듯까네]$")
HEADS_FROM = 600              # 띄어쓰기 빼고 이 글자 수 이상인데 소제목이 없으면 알려요 (우리 기준)
LONG_PARA = 200               # 띄어쓰기 빼고 이 글자 수를 넘는 문단은 "긴 문단" (우리 기준)
COVER_AFTER = 400             # 첫 사진이 글 이 글자 수(띄어쓰기 빼고) 뒤에 나오면 알려요 (우리 기준)
# 인사·들어가는 말 (우리 기준): 협찬 문구 다음 세 문장이 모두 이런 말이면 "첫 두세 줄에 결론" 카드를 내요
INTRO = re.compile(r"안녕|반가|이웃님|여러분|오늘은|포스팅|소개해|소개할|가져왔|리뷰해 ?볼|다녀왔|알려 ?드릴")
INTRO_LINES = 3
FIRST_LINE_FRAME = "결론부터 말하면, ○○이 가장 좋았어요."      # 제안 첫 줄 (빈칸 틀. 블로거가 채워요)
# 가이드가 그 자리를 정했는지 보는 낱말 (애매하면 카드를 숨겨요. 가이드가 먼저)
GUIDE_TITLE = re.compile(r"제목")
# 키워드·태그 항목은 "제목에 키워드를 넣어 주세요"처럼 늘 제목을 말해요. 그건 제목 모양을 정한 게 아니라서, 모양을 말할 때만 숨겨요 (2026-12-02 밤)
# "아래 제목을 그대로"는 제목을 정한 것, "제목:" 뒤에 넣을 낱말 종류만 적은 줄("브랜드 이름, 키워드 하나 골라서")은 아니에요 (2026-12-10)
TITLE_SHAPE = re.compile(r"제목.{0,20}(형식|양식|틀|말머리|시작|끝나|끝맺|\[|\+|순서)|제목[은을를이]?\s*(?:아래\s*|위\s*)?그대로"
                         r"|제목\s*[:：](?![^\n]*(?:이름|키워드|골라|고를|고른|선택|포함|자유))")
# 꼭 넣을 문구·표기도 "제목에 이 말을 넣어 주세요"일 뿐이라 같이 봐요 (2026-12-10 코디네이터 판단: 제목 조언이 다시 나와요)
WORD_ITEMS = ("title_keyword", "keyword_count", "hashtag", "required_phrase", "exact_phrase")
GUIDE_OPENING = re.compile(r"첫\s*(문단|줄|문장|부분)|도입|서두|시작\s*(부분|문단)|인사")
GUIDE_HEADS = re.compile(r"소제목")
GUIDE_PARAS = re.compile(r"문단[^\n]{0,12}(?:나눠|나누|짧게|줄|문장)")
GUIDE_COVER = re.compile(r"대표\s*(사진|이미지)|썸네일|첫\s*(번째\s*)?(사진|이미지)")
# 이어진 숫자·쉼표·점은 묶음마다 한 번만 봐요. 묶음 앞의 쉼표와 점은 빼고 1번 칸만 써요
NUM_UNIT = re.compile(r"(?<![\d,.])[,.]*+(\d[\d,.]*+\s?(?:원|분|시간|일|주|개월|년|개|가지|곳|번|장|명|층|kg|g|ml|mL|%|cm|평))")
KEYWORD_VIEW_MAX = 10


def head_lines(d: Draft) -> list[tuple[int, int]]:
    """소제목으로 보이는 줄의 자리 (우리 기준). 줄바꿈이 빠진 붙여넣기면 찾지 않아요."""
    if d.flat:
        return []
    out, pos = [], 0
    lines = d.text.split("\n")
    for i, line in enumerate(lines):
        key = line.strip()
        tail = re.sub(r"[^0-9A-Za-z가-힣.!?…~]+$", "", key) if len(key) <= HEAD_MAX else ""      # 긴 줄은 소제목이 아니라서 끝을 보지 않아요
        before = lines[i - 1].strip() if i else ""
        after = lines[i + 1].strip() if i + 1 < len(lines) else ""
        if (tail and key not in MARKS and not key.startswith("#") and not URL.search(key)
                and not HEAD_END.search(tail) and EXAMPLE_TAG not in key and i + 1 < len(lines)
                and (not before or not after or before in MARKS or after in MARKS)):
            start = pos + line.index(key)
            out.append((start, start + len(key)))
        pos += len(line) + 1
    return out


def paragraphs(d: Draft) -> list[tuple[int, int]]:
    """빈 줄이나 사진 자리로 나뉜 글 문단의 자리."""
    out, pos, start, end = [], 0, None, None
    for line in d.text.split("\n") + [""]:
        key = line.strip()
        if not key or key in MARKS:
            if start is not None:
                out.append((start, end))
            start = None
        else:
            start = pos if start is None else start
            end = pos + len(line.rstrip())
        pos += len(line) + 1
    return out


def line_end(text: str, at: int) -> int:
    """그 자리가 든 줄의 끝 (제안 첫 줄을 인사 줄 다음에 넣을 자리)."""
    end = text.find("\n", at)
    return len(text) if end < 0 else end


def guide_says(conds: list[dict], pattern: re.Pattern) -> bool:
    """가이드 항목(이름·가이드 문장)이 그 자리를 말하는지. 말하면 그 자리의 조언은 숨겨요 (2026-12-02 밤 카티 결정: 가이드가 먼저)."""
    for c in conds:
        quotes = [c.get("guide_quote") or {}] + list(c.get("extra_quotes") or [])
        if pattern.search(" ".join([c.get("label") or ""] + [q.get("text") or "" for q in quotes if isinstance(q, dict)])):
            return True
    return False


# 지역 이름. packages/draft/draft.py와 packages/reader가 써요
REGION = re.compile(r"(?<![가-힣])[가-힣]{2,5}(?:동|구|역|시|군|읍|면|리)(?![가-힣])")      # 앞이 두 글자 이상 ("자리"는 지역이 아니에요)

# ── 가이드가 제목을 정했나 (2026-12-10): 초안·독자 엔진·점검이 모두 title_lock 하나로 봐요. 같은 가이드면 늘 같은 답이에요 ──
GUIDE_BLANK = re.compile(r"[○◯△□]{2,}|ㅇㅇ|(?<![A-Za-z])(?:OO|XX)(?![A-Za-z])|" + NAME_SLOT.pattern)      # 가이드의 빈자리 (블로거가 채울 몫)
TITLE_GIVEN = r"제목\s*+(?:(?:은|는|을|를|이)\s*+)?(?:(?:아래|위)\s*+)?그대로"      # "아래 제목을 그대로 써 주세요", "제목은 아래 그대로"
# "제목:" 뒤에 넣을 낱말 종류(키워드, 이름, 상품명, 택 N개, +, 포함, 자유)만 적은 줄은 정한 제목이 아니에요
TITLE_KINDS = r"키워드|이름|(?:상품|제품|매장|업체|상호|브랜드|가게|업장)명|택\s*\d|선택|골라|고르|고를|고른|포함|자유|\+"
# "제목:" 뒤가 글자 수·숫자 기준뿐인 줄("30자 이내", "25~35자")도 정한 제목이 아니에요
TITLE_SIZE = r"(?=[^\n]*\d)[\d\s~\-–,./()자글이내상하외정도미만초과사까지]+$"
# ponytail: 가이드 줄의 낱말로만 봐요 (우리 기준). 돌려 말한 가이드는 놓쳐요. 놓치면 낱말을 늘려요
TITLE_LOCK = re.compile(r"제목\s*+(?:(?:은|는|:|：)\s*+)?(?:형식|양식|틀|예시|고정|그대로)|" + TITLE_GIVEN
                        + r"|제목\s*+[:：]\s*+(?![^\n]*(?:" + TITLE_KINDS + r"))(?!" + TITLE_SIZE + r")\S")


def title_lock(conditions: dict | list | None, guide_text: str | None = None) -> dict:
    """가이드가 제목을 정했는지: {"locked": bool, "title": 글자 그대로 쓰라고 한 제목 또는 None}.
    제목 전체를 정한 것만 잡아요 (2026-12-10 코디네이터 판단): 그대로 쓰라고 한 제목 키워드 항목,
    가이드 글 줄과 항목에 딸린 가이드 문장의 "제목 형식·양식·틀·고정·그대로"와 "제목:" 뒤에 정한 제목.
    가이드 글이 없으면 항목과 그 가이드 문장만 봐요 (초안 점검처럼 가이드 글 대신 항목 문장을 받아도 같은 답이에요).
    꼭 넣을 문구·표기는 범위가 제목이어도 잠그지 않아요: 그 말이 들어가야 한다는 뜻일 뿐이에요 (쪼개지 않는 규칙은 따로 있어요).
    제목 글자는 항목에서만 줘요: 가이드 글의 "제목:" 줄은 잠그기만 해요 ("제목: 30자 이내"가 제목이 되지 않게)."""
    conds = (conditions.get("conditions") if isinstance(conditions, dict) else conditions) or []
    title = None
    for c in conds:
        words = [w for w in (c.get("params") or {}).get("keywords") or [] if isinstance(w, str) and w.strip() and not GUIDE_BLANK.search(w)]
        if (c.get("type") == "title_keyword" and c.get("countable") is not False and len(words) == 1
                and re.search(TITLE_GIVEN, (c.get("guide_quote") or {}).get("text") or "")):
            title = words[0].strip()
            break
    # "아래 제목을 그대로 써 주세요" 줄 바로 다음 줄이 제목 하나뿐인 제목 키워드 항목이면 그 제목이에요 (2026-12-11 카티 결정: 글자 그대로 써요)
    for c in ([] if title or not guide_text else conds):
        words = [w for w in (c.get("params") or {}).get("keywords") or [] if isinstance(w, str) and w.strip() and not GUIDE_BLANK.search(w)]
        q = c.get("guide_quote") or {}
        s, e = q.get("start"), q.get("end")
        if (c.get("type") == "title_keyword" and c.get("countable") is not False and len(words) == 1 and isinstance(s, int) and isinstance(e, int)
                and guide_text[s:e] == q.get("text") and " ".join(words[0].split()) == " ".join(
                    guide_text[guide_text.rfind("\n", 0, s) + 1:(guide_text.find("\n", e) + 1 or len(guide_text) + 1) - 1].split()).strip("-•·* ")
                and re.search(TITLE_GIVEN, guide_text[:guide_text.rfind("\n", 0, s) + 1].rstrip().rsplit("\n", 1)[-1])):
            title = words[0].strip()
            break
    return {"locked": bool(title or any(TITLE_LOCK.search(ln) for ln in guide_lines(conds, guide_text))), "title": title}


def guide_lines(conds: list[dict], guide_text: str | None = None) -> list[str]:
    """가이드 글의 줄과 항목에 딸린 가이드 문장의 줄."""
    quotes = [q.get("text") for c in conds for q in [c.get("guide_quote") or {}, *(c.get("extra_quotes") or [])] if isinstance(q, dict)]
    return "\n".join([guide_text or "", *(q for q in quotes if isinstance(q, str))]).splitlines()


# 가이드가 제목의 글자 수를 말한 줄 ("제목은 30자 이내", "제목: 25~35자"). 두 자리까지만 봐요: 본문 글자 수("1,000자")가 아니에요
# ponytail: 같은 줄의 낱말로만 봐요 (우리 기준). 애매하면 우리 길이 조언을 말하지 않는 쪽이에요
TITLE_CHARS = re.compile(r"제목(?:(?!본문|원고)[^\n]){0,20}?(?<![\d,.])\d{1,2}\s*(?:글자|자)(?!리)")


def title_chars_said(conditions: dict | list | None, guide_text: str | None = None) -> bool:
    """가이드가 제목 글자 수를 정했는지 (2026-12-13). 그러면 우리 제목 길이는 말하지 않아요 (가이드가 먼저)."""
    conds = (conditions.get("conditions") if isinstance(conditions, dict) else conditions) or []
    return any(TITLE_CHARS.search(ln) for ln in guide_lines(conds, guide_text))


def advice(conds: list[dict], d: Draft) -> list[dict]:
    """조언 카드 (내 글에 맞춘 것만). 판정을 바꾸지 않아요. 가이드와 부딪히면 그 카드는 내지 않아요 (가이드가 먼저).
    suggest가 있으면 화면이 "이렇게 바꿔 볼 수도 있어요"로 보여 주고, 블로거가 누를 때만 바꿔 넣어요."""
    out = []
    title_rule = (d.title_locked or guide_says([c for c in conds if c["type"] not in WORD_ITEMS], GUIDE_TITLE)
                  or guide_says([c for c in conds if c["type"] in WORD_ITEMS], TITLE_SHAPE))

    def add(kind, group, label, note, spans=(), suggest=None):
        spans, note = capped(list(spans), note)
        out.append({"tip_id": f"a{len(out) + 1}", "kind": kind, "group": group, "label": label, "note": note,
                    "templates": [], "draft_spans": spans, **({"suggest": suggest} if suggest else {})})

    # 검색에 잘 뜨게 ① 키워드는 제목 앞쪽에 (업계 글 여러 곳)
    words = [w for c in countable(conds, "title_keyword") for w in strs(c["params"].get("keywords") or [], allow_empty=True)]
    words += [w for c in countable(conds, "keyword_count") if c["params"].get("scope") in ("title", "title_and_body", "title_body_tags")
              for w in strs(c["params"].get("keywords") or [], allow_empty=True)]
    if d.title and words and not title_rule:
        lead = re.match(r"\s*(?:[\[【][^\]】]*[\]】]\s*)?", d.title).end()        # 맨 앞 대괄호는 습관이라 건너뛰어요
        hits = sorted((s, w) for w in dict.fromkeys(words) for s in keyword_hits(d, d.title, w))
        if hits and hits[0][0] > lead:
            at, w = hits[0]
            add("title_front", "search", "키워드는 제목 앞쪽에",
                f"키워드가 제목 뒤쪽에 있어요. \"{w}\"{josa(w, 'eul')} 앞쪽에 둬 보세요",
                [span("title", at, at + len(w))])
    # 검색에 잘 뜨게 ② 소제목·문단 나누기 (네이버 서치어드바이저 안내 + 업계 글)
    heads = head_lines(d)
    heads_said = guide_says(conds, GUIDE_HEADS)      # 가이드가 소제목을 정했으면 그 항목이 말해요 (가이드가 먼저, 같은 내용은 한 묶음에만. 2026-12-15)
    if not d.flat and d.chars >= HEADS_FROM and not heads and not heads_said:
        add("heads", "search", "소제목으로 나누기",
            "소제목이 없어요. 2~3개로 나눠 보세요")
    long_ones = [(a, b) for a, b in paragraphs(d) if len(re.sub(r"\s", "", d.text[a:b])) > LONG_PARA] if not d.flat else []
    if long_ones and not guide_says(conds, GUIDE_PARAS):
        add("paragraphs", "search", "짧은 문단",
            f"긴 문단이 {len(long_ones)}곳이에요. 2~3문장씩 나눠 보세요",
            [body_span(a, b) for a, b in long_ones])
    # 소제목과 태그에 없는 가이드 말 (키워드, 이름 표기)
    words = [w for c in countable(conds, "title_keyword") + countable(conds, "keyword_count") for w in strs(c["params"].get("keywords") or [], allow_empty=True)]
    words += [c["params"]["allowed"] for c in countable(conds, "exact_phrase") if isinstance(c["params"].get("allowed"), str)]
    head_text = " ".join(d.text[a:b] for a, b in heads)
    tags = {t.replace(" ", "").lstrip("#") for t in [*d.tag_area, *(h for h in d.req.get("hashtags") or [] if isinstance(h, str))]}
    asked = {t.replace(" ", "").lstrip("#") for c in countable(conds, "hashtag") for t in strs(c["params"].get("tags") or [], allow_empty=True)}      # 빠진 필수 태그는 고칠 것이 말해요
    unused = [w for w in dict.fromkeys(words) if w.strip() and w not in head_text and w.replace(" ", "") not in tags and not w.startswith(("http", "#"))
              and w.replace(" ", "") not in asked][:3]
    if heads and unused and not heads_said:
        add("guide_words", "search", "소제목과 태그", f"{quoted(unused)}{josa(unused[-1], 'ga')} 소제목과 태그에 없어요. 한 번 넣어 보세요")
    # 더 많이 눌리게 ① 첫 두세 줄에 결론 (업계 글 여러 곳)
    shown = disclosure_hits(d, guide_disclosures(conds), True)
    after = max((s["end"] for s in shown if s.get("field") != "title" and s["start"] < BODY_FRONT_CHARS), default=0)
    # 협찬 문구 → 인사 다음 두세 줄 안에 결론이 있으면 괜찮아요 (2026-12-02 밤: 우리 초안 차례와 같게). 세 문장이 모두 인사·들어가는 말일 때만 알려요
    opening = [(a, b) for a, b in d.sentences if a >= after and d.text[a:b].strip() not in MARKS][:INTRO_LINES]
    if len(opening) == INTRO_LINES and all(INTRO.search(d.text[a:b]) for a, b in opening) and not guide_says(conds, GUIDE_OPENING):
        add("first_lines", "click", "첫 두세 줄에 결론",
            "글 첫머리가 모두 인사예요. 가장 좋았던 점을 먼저 써 보세요",
            [body_span(opening[0][0], opening[-1][1])], {"field": "body", "at": line_end(d.text, opening[0][1]), "text": FIRST_LINE_FRAME})
    # 더 많이 눌리게 ② 대표 사진 (업계 글)
    photo = next((m.start() for m in re.finditer(r"(?m)^[^\S\n]*\[사진\][^\S\n]*$", d.text)), None)
    banner_rule = any(c["params"].get("banner") == "top" for c in conds)
    if guide_says(conds, GUIDE_COVER):
        pass                                          # 가이드가 대표 사진·첫 사진을 정했으면 말하지 않아요
    elif d.banner_top:
        # 배너를 내리면 협찬 표시가 첫 부분에서 빠져요(공정위 기준). 배너는 그대로 두라고 먼저 말해요 (2026-12-02 밤 카티 결정)
        if not banner_rule:
            add("cover_photo", "click", "대표 사진 고르기",
                "협찬 배너는 그대로 두고, 대표 사진을 따로 정해 보세요")
    elif photo is not None and len(re.sub(r"\s", "", d.text[:photo])) > COVER_AFTER:
        add("cover_photo", "click", "대표 사진 고르기",
            "첫 사진이 글 뒤쪽에 나와요. 가장 눈에 띄는 한 장을 대표 사진으로 골라 보세요")
    # 더 많이 눌리게 ③ 제목에 구체적인 숫자 (업계 글 여러 곳). 본문에 실제로 있는 숫자만 보여 줘요
    # [예시] 문장(블로거가 바꿔 쓸 자리)의 숫자는 고르지 않아요. 블로거가 쓴 문장과 메모에서 온 문장(표시가 없는 문장)만 (2026-12-02 밤)
    own = " ".join(d.text[a:b] for a, b in d.sentences if EXAMPLE_TAG not in d.text[a:b])
    nums = list(dict.fromkeys(m.group(1).replace(" ", "") for m in NUM_UNIT.finditer(own)))[:3]
    if d.title and not re.search(r"\d", d.title) and nums and not title_rule:
        add("title_number", "click", "제목에 구체적인 숫자",
            f"본문에 {', '.join(chr(39) + n + chr(39) for n in nums)}{josa(nums[-1], 'ga')} 있어요. 제목에도 숫자를 넣어 보세요")
    return out


def keyword_view(conds: list[dict], d: Draft) -> dict | None:
    """키워드 보기: 가이드 키워드와 블로거가 적은 키워드가 제목·본문·소제목·태그에 몇 번 있는지. 바깥 데이터 없이 세기만 해요."""
    guide = list(dict.fromkeys(w for c in conds if c.get("type") in ("title_keyword", "keyword_count") and isinstance(c.get("params"), dict)
                               for w in strs(c["params"].get("keywords") or [], allow_empty=True) if w.strip()))
    mine = [w.strip()[:40] for w in d.req.get("my_keywords") or [] if isinstance(w, str) and w.strip()]
    mine = [w for w in dict.fromkeys(mine) if w not in guide]
    heads = head_lines(d)
    tags = {t.replace(" ", "") for t in d.tag_area} | {h.lstrip("#") for h in d.req.get("hashtags") or [] if isinstance(h, str)}
    if any((c["params"].get("min") or 0) > 0 for c in countable(conds, "keyword_count")):
        return None                   # 가이드가 횟수를 정했으면 조건 결과가 세어 줘요 (2026-12-13 카티 결정)
    rows = []
    for word, source in [(w, "guide") for w in guide] + [(w, "mine") for w in mine]:
        hits = keyword_hits(d, d.text, word)
        in_heads = sum(any(a <= s < b for a, b in heads) for s in hits)
        rows.append({"word": word, "source": source, "title": len(keyword_hits(d, d.title, word)) if d.title else 0,
                     "body": len(hits) - in_heads, "heads": in_heads, "tags": sum(word.replace(" ", "") in t for t in tags)})
    return {"rows": rows[:KEYWORD_VIEW_MAX]} if rows else None


# ── 도움이 될 팁 ─────────────────────────────────────────────────────────
# 판정이 아니에요. results·principles·summary에 넣지 않고 tips에만 담아서, 팁이 있어도 "고칠 곳" 수는 그대로예요.
# 가이드가 생성형 AI 이용을 막는 경우가 많아서 문장을 써 주지 않아요. 위치와, 빈칸(○○)이 있는 짧은 고정 틀만 알려요.
# 키워드 조건이 "빠짐"으로 판정됐을 때만 만들어요 (판단 보류면 모자란지 알 수 없어서 만들지 않아요).
TIP_KEYWORDS = 3          # pick이 each인 조건 하나에서 자리 추천 팁을 만드는 키워드 수 (우리 기준)
TIP_PLACES = 2            # 자리 추천 팁 하나가 짚는 문단 수
TIP_MIN_CHARS = 10        # 이보다 짧은 문단(공백 제외)은 짚지 않아요 (우리 기준)
TIP_MAX = 10              # 한 번에 돌려주는 팁 수의 상한 (우리 기준). 큰 입력으로 서버를 붙잡는 것도 막아요


def squash(text: str) -> tuple[str, list[int]]:
    """띄어쓰기(공백·탭)를 뺀 글과, 그 글자마다의 원래 위치. 줄바꿈은 남겨서 줄을 넘어 찾지 않아요."""
    at = [i for i, ch in enumerate(text) if ch not in " \t\u00a0"]
    return "".join(text[i] for i in at), at


def loose_hits(squashed: tuple[str, list[int]], keyword: str) -> list[tuple[int, int]]:
    """띄어쓰기만 다른 형태까지 찾은 키워드 자리 (start, end). "부산맛집" → "부산 맛집"도 찾아요.
    정규식을 쓰지 않고 글자 찾기(find)로만 해요. 긴 키워드와 큰 원고로 서버를 붙잡는 것을 막아요."""
    text, at = squashed
    needle = "".join(keyword.split())
    return [(at[i], at[i + len(needle) - 1] + 1) for i in find_all(text, needle)]


JOSA = {"ro": ("으로", "로"), "eul": ("을", "를"), "ga": ("이", "가"), "wa": ("과", "와")}
TAIL_SOUND = {**dict.fromkeys("036", 1), **dict.fromkeys("178", 8), **dict.fromkeys("LlRr", 8), **dict.fromkeys("MmNn", 1)}      # 소리 내 읽을 때 받침이 있는 숫자와 영어 글자 (8 = ㄹ)


def josa(word: str, kind: str) -> str:
    """받침을 보고 고른 조사 (JOSA). 숫자와 영어는 읽는 소리로, 괄호 같은 문장부호는 건너뛰고 봐요."""
    last = next((ch for ch in reversed(word) if ch.isalnum()), "가")
    final = (ord(last) - 0xAC00) % 28 if "가" <= last <= "힣" else TAIL_SOUND.get(last, 0)
    return JOSA[kind][0 if final and not (kind == "ro" and final == 8) else 1]


def region_of(keyword: str) -> str | None:
    """키워드 앞머리의 지역 이름 ("부산맛집" → "부산", "솔밭동 카페" → "솔밭동"). 아니면 None (우리 기준)."""
    k = "".join(keyword.split())
    for name in sorted(phrases.REGIONS, key=len, reverse=True):
        if k.startswith(name) and len(k) > len(name):
            return name
    for kind in phrases.PLACE_KINDS:
        head = k[:-len(kind)] if k.endswith(kind) else ""
        if len(head) >= 2 and head.endswith(phrases.REGION_ENDS):
            return head
    return None


def short_keywords(c: dict, r: dict, d: Draft) -> tuple[list[tuple[str, int]], list[tuple[str, str]]]:
    """빠짐으로 판정된 키워드 조건에서 기준에 못 미친 (키워드, 모자란 횟수)와 찾아본 글. 아니면 빈 목록.
    세는 법은 판정 규칙(rule_keyword_count, rule_title_keyword)과 같아요."""
    if r["status"] != "missing" or not c.get("countable") or c.get("type") not in ("keyword_count", "title_keyword"):
        return [], []
    p = c["params"]
    keywords = list(dict.fromkeys(p["keywords"]))
    if c["type"] == "title_keyword":
        return [(k, 1) for k in keywords if not keyword_hits(d, d.title, k)], [("title", d.title)]
    if p.get("scope") == "title_body_tags":       # 태그 칸까지 세는 방식: 판정과 같이 제목 + 본문 + 태그 칸, 같은 낱말만
        texts = ([("title", d.title)] if d.title is not None else []) + [("body", d.text)]
        counts = {k: (lambda t, b, g: len(t) + len(b) + g)(*tag_scope_where(d, k)) for k in keywords}
    else:
        texts, _ = fields(d, p.get("scope", "body"))
        counts = {k: sum(len(find_all(t, k)) for _, t in texts) for k in keywords}
    if whole(p.get("min")) is None or r["draft_spans"] and whole(p.get("max")) is not None and max(counts.values()) > p["max"]:      # 많아서 고칠 것이면 더 넣을 자리를 권하지 않아요
        return [], []
    if p.get("pick") == "sum":          # 합계 기준: 어느 키워드를 넣어도 돼요. 많이 쓴 것부터
        lack = p["min"] - sum(counts.values())
        return [(k, lack) for k in sorted(keywords, key=lambda k: -counts[k])], texts
    return [(k, p["min"] - n) for k, n in counts.items() if n < p["min"]], texts


def tip_places(d: Draft, keyword: str, starts: list[int]) -> list[dict]:
    """키워드가 어울리는 문단 1~2곳 (우리 기준: 지역 이름, "다녀왔"·"추천" 같은 낱말, 첫·끝 문단).
    starts는 본문에서 이 키워드(띄어쓰기만 다른 형태 포함)가 있는 자리예요.
    ponytail: 낱말 목록으로 고르는 단순한 방법이에요. 가게 이름은 조건 목록에 없어서 보지 않아요.
    - 키워드가 이미 있는 문단, 대가성 문구 줄, 해시태그·주소만 있는 줄, [사진] 줄은 빼요.
    - 키워드가 든 문장 바로 옆 문장도 빼요. 거기에 넣으면 p3 "이어진 두 문장에 같은 키워드"에 걸려요."""
    region = region_of(keyword)
    has = set()                         # 키워드가 든 문장 번호. 해시태그 안의 키워드는 p3처럼 반복으로 치지 않아요
    for s in starts:
        i = bisect.bisect_right(d.sentence_starts, s) - 1
        if i >= 0 and s < d.sentences[i][1] and not d.in_hashtag(d.text, s):
            has.add(i)
    paras, pos = [], 0
    for line in d.text.split("\n"):
        start, pos = pos, pos + len(line) + 1
        words = line.split()
        if (words and line.strip() not in MARKS and not all(w.startswith("#") or URL.fullmatch(w) for w in words)
                and not any(term in line for term in (*phrases.DISCLOSURE_TERMS, *phrases.UNCLEAR_TERMS))):
            paras.append((start, start + len(line)))
    found = []
    for n, (start, end) in enumerate(paras):
        lo, hi = bisect.bisect_left(d.sentence_starts, start), bisect.bisect_left(d.sentence_starts, end)
        safe = [i for i in range(lo, hi) if not has & {i - 1, i, i + 1}]
        at = bisect.bisect_left(starts, start)
        if (at < len(starts) and starts[at] < end) or not safe:      # 이 문단에 키워드가 이미 있어요
            continue
        s, e = d.sentences[safe[0]][0], d.sentences[safe[-1]][1]
        while e < end and d.text[e] in ".!?":
            e += 1
        text = d.text[s:e]
        if len("".join(text.split())) < TIP_MIN_CHARS:
            continue
        score = ((n in (0, len(paras) - 1)) + (3 if region and region in text else 0)
                 + sum(weight for weight, cues in phrases.PLACE_CUES if any(cue in text for cue in cues)))
        if score:
            found.append((-score, s, e, safe[0], safe[-1]))
    picked = []
    for _, s, e, a, b in sorted(found):
        if all(a > last + 1 or b < first - 1 for _, _, first, last in picked):      # 고른 두 곳도 서로 이어지지 않게
            picked.append((s, e, a, b))
        if len(picked) == TIP_PLACES:
            break
    return [body_span(s, e) for s, e, _, _ in sorted(picked)]


def tips(conds: list[dict], results: list[dict], d: Draft) -> list[dict]:
    """도움이 될 팁: 띄어쓰기 안내(keyword_spacing)와 넣을 자리 추천(keyword_place). 판정(results)을 읽기만 해요.
    팁은 TIP_MAX개까지만 만들어요. 넘으면 거기서 멈춰요 (조건과 키워드가 아주 많아도 일이 한없이 늘지 않아요)."""
    out, seen = [], set()
    squashed: dict[str, tuple[str, list[int]]] = {}      # 띄어쓰기를 뺀 제목·본문. 처음 쓸 때 한 번만 만들어요
    wanted: dict[str, Callable] = {}                     # 가이드가 넣으라고 한 글자(태그, 문구, 표기, 링크 주소)와 주소의 자리

    def add(kind, c, keyword, label, note, spans, frames=()):
        key = (kind, keyword, tuple((s.get("field"), s["start"]) for s in spans))
        if key in seen:               # 같은 키워드를 두 조건이 말할 때 같은 팁을 두 번 내지 않아요
            return
        seen.add(key)
        spans, note = capped(spans, note)
        out.append({"tip_id": f"t{len(out) + 1}", "kind": kind, "condition_id": c["id"], "label": f'{label}: "{keyword}"',
                    "note": note, "templates": list(frames), "draft_spans": spans})

    for c, r in zip(conds, results):
        short, texts = short_keywords(c, r, d)
        if not short:
            continue
        in_body = c["type"] == "keyword_count" and c["params"].get("scope", "body") != "title"
        # 자리 추천: each는 모자란 키워드마다(앞에서부터 몇 개), 나머지는 기준에 가장 가까운 키워드 하나만
        place = short[:TIP_KEYWORDS] if c["params"].get("pick") == "each" else sorted(short, key=lambda x: x[1])[:1]
        for k, lack in short:
            if len(out) >= TIP_MAX:
                return out
            hits = {}
            for f, t in texts:
                if f not in squashed:
                    squashed[f] = squash(t)
                    # 필수 해시태그나 꼭 넣을 문구, 링크 주소는 띄어 쓸 수 없어요. 그 안은 짚지 않아요 (2026-12-01)
                    wanted[f] = reach([m.span() for m in URL.finditer(t)] + [
                        (s, s + len(lit)) for lit in set(guide_wants(conds)) for s in find_all(t, lit)])
                hits[f] = loose_hits(squashed[f], k)
            spaced = [(f, s, e) for f, t in texts for s, e in hits[f]
                      if t[s:e] != k and (s == 0 or not WORD_CHAR.match(t[s - 1]))
                      and wanted[f](s) < e]
            if spaced:
                add("keyword_spacing", c, k, "띄어쓰기 안내",
                    f'"{k}"{josa(k, "wa")} 띄어쓰기가 다른 곳이 {len(spaced)}곳 있어요. 가이드와 똑같이 써 주세요',
                    [span(f, s, e) for f, s, e in spaced[:MAX_SPANS + 1]])       # 위치는 상한까지만 만들어요 (개수는 전부 센 값)
            if not in_body or (k, lack) not in place or len(spaced) >= lack:      # 띄어 쓴 곳만 고쳐도 채워지면 자리 추천은 안 해요
                continue
            frames = phrases.TIP_FRAMES_REGION if region_of(k) else phrases.TIP_FRAMES_GENERAL
            frames = [f.format(k=k, ro=josa(k, "ro"), eul=josa(k, "eul")) for f in frames]
            spans = tip_places(d, k, [s for s, _ in hits["body"]])
            if spans:
                note = "표시한 문단에 넣으면 자연스러워요"
            else:
                note = "방문 이유나 마무리 문단에 넣으면 자연스러워요"
            add("keyword_place", c, k, "넣을 자리 추천", note, spans, frames)
    return out[:TIP_MAX]


# ── 구조가 빠진 붙여넣기 (2026-12-01) ─────────────────────────────────────────
FLAT_NOTICE = "줄바꿈과 사진 정보가 빠진 채로 붙여 넣어졌어요. 글쓰기 화면에서 다시 복사하거나 확장으로 점검해 주세요."


def flat_holds(conds: list[dict], results: list[dict], principles: list[dict], d: Draft) -> None:
    """줄바꿈이 빠지면 첫 문단, 사진 자리, 글자 수를 믿을 수 없어요. 그것에 기대는 판정만 직접 볼 것으로 바꿔요 (그 자리에서 고쳐요).
    - 글자 수: 줄 가운데의 자리 글자는 뺀 값을 보여 주고 직접 볼 것
    - 사진·동영상 수: 블로거가 직접 적은 수가 아니면 직접 볼 것
    - 협찬 문구의 자리(가이드 항목의 "맨 위"와 "맨 아래", 원칙 점검 p1): 본문에서 찾은 문구가 글 앞인지 알 수 없어서 직접 볼 것. 문구가 아예 없으면 그대로예요"""
    typed = lambda key: d.by_user and d.req.get(key) is not None
    in_body = lambda item: any(s.get("field") != "title" for s in item["draft_spans"])
    for c, r in zip(conds, results):
        kind, p = c.get("type"), c.get("params") if isinstance(c.get("params"), dict) else {}
        if not c.get("countable") or r["status"] == "hold":
            continue
        if kind == "length":
            r["status"] = "hold"
            r["note"] = f"글자 수는 정확하지 않을 수 있어요. 직접 확인해 주세요 {now(r['actual'], r['expected'], '자')}"
        elif kind in ("photo_count", "video_count") and not typed(kind):
            name = "사진" if kind == "photo_count" else "동영상"
            r.update(status="hold", actual=None, note=f"{name} 수를 확인할 수 없어요")
        elif kind == "disclosure" and p.get("position") == "top" and in_body(r):
            r.update(status="hold", note="협찬 문구가 글 앞에 있는지 확인할 수 없어요. 직접 확인해 주세요")
        elif wants_bottom(c) and in_body(r):          # 줄바꿈이 없으면 어디든 "맨 아래"로 보여요
            r.update(status="hold", note="문구가 글 맨 아래에 있는지 확인할 수 없어요. 직접 확인해 주세요")
    for item in principles:
        if item["rule_id"] == "p1" and item["status"] != "hold" and in_body(item):
            item.update(status="hold", note="협찬 표시가 글 앞에 있는지 확인할 수 없어요. 직접 확인해 주세요")


# ── 전체 ─────────────────────────────────────────────────────────────────

def check(conditions: dict, request: dict, title_guide: str | None = None) -> dict:
    """조건 목록(conditions 0.4)과 점검 요청(check-request 0.4)을 받아 점검 결과(check-result 0.4)를 돌려줘요.
    title_guide: 제목을 정했는지 볼 가이드 글 (없으면 요청의 guide_text). 초안 점검은 p8에 항목 문장만 싣고, 제목은 가이드 글 전체로 봐요."""
    d = Draft(request)
    conds = conditions.get("conditions") or []
    d.guide = request.get("guide_text") if title_guide is None else title_guide
    d.title_locked = title_lock(conds, d.guide)["locked"]
    d.exact_words = exact_words(conds)
    d.links_asked = links_asked(conds)
    # 가이드가 맨 위 배너를 요구한 줄들 (rule_disclosure가 배너와 문구를 각각 요구했는지 볼 때 써요)
    d.banner_asks = [(q.get("start", 0), q.get("end", 0), q.get("text") or "") for c in conds if (c.get("params") or {}).get("banner") == "top"
                     for q in [c.get("guide_quote") or {}]]
    # 본문에서 가이드가 정한 협찬 문구가 있는 자리 (키워드 횟수 결과에 "협찬 문구 안 N번 포함"을 붙일 때 써요)
    d.disclosure_ranges = [r for c in countable(conds, "disclosure") for ph in [c["params"].get("phrase")]
                           if isinstance(ph, str) and ph.strip() for r in phrase_spans(d.text, ph)]
    d.guide_words = list(dict.fromkeys(k for kind in ("title_keyword", "keyword_count") for c in countable(conds, kind) for k in c["params"].get("keywords") or [] if isinstance(k, str) and k))
    d.free_ranges = repeat_free_ranges(conds, d) if any(whole(c["params"].get("max")) is not None for c in countable(conds, "keyword_count")) else []
    results = [judge(c, d) for c in conds]
    principles = [p for p in (p1(conds, d), p2(conds, d), p3(conds, d), p4(conds, d), p5(d)) if p]      # 해당 없는 원칙(None)은 빼요
    if conditions.get("campaign_type") == "기자단":
        principles.append(p6())
    if d.ai_marks:
        principles.append(p7(d, conditions))
    guide = request.get("guide_text")
    if isinstance(guide, str) and guide.strip():      # 가이드 글을 같이 보냈을 때만 (없으면 결과가 지금과 같아요)
        principles.append(p8(conds, d, guide))
    listed = p10(conds, d)
    if listed:                                        # 제목이 키워드 나열 같을 때만 (없으면 결과가 지금과 같아요)
        principles.append(listed)
    left_over = p9(d, conditions.get("campaign_type") == "기자단")
    if left_over:                                     # [예시] 표시가 남았을 때만 (없으면 결과가 지금과 같아요)
        principles.append(left_over)
    bought = p11(conds, d)
    if bought:                                        # 돌려받는 캠페인의 글에 직접 샀다는 말이 있을 때만 (없으면 결과가 지금과 같아요)
        principles.append(bought)
    healed = p12(d)
    if healed:                                        # 병이나 증상이 나았다는 말이 있을 때만 (없으면 결과가 지금과 같아요)
        principles.append(healed)
    if d.flat:
        flat_holds(conds, results, principles, d)
    # 링크 위치처럼 여러 항목이 같은 위치 객체를 나눠 쓰기도 해요. 객체마다 한 번만 바꿔요.
    extra = tips(conds, results, d) + advice(conds, d)    # 판정이 끝난 뒤에 읽기만 해요. 요약(summary)에는 들어가지 않아요
    view = keyword_view(conds, d)
    done: set[int] = set()
    for item in results + principles + extra:
        for s in item["draft_spans"]:
            if id(s) not in done:
                done.add(id(s))
                d.to_orig(s)
    out = {"version": VERSION, "summary": summarize(conds, results), "results": results, "principles": principles,
           "tips": extra}
    if view:                      # 셀 키워드가 있을 때만 (2026-12-02 밤)
        out["keyword_view"] = view
    said = guide_disclosures(conds)
    fixed = phrases.fixed_disclosure(guide)
    if said or fixed != phrases.DISCLOSURE_EXAMPLE:      # 협찬 문구 예시: 가이드가 정한 문구, 없으면 원고료·페이백 문구 (2026-12-19). 둘 다 아니면 화면의 고정 문구예요
        out["disclosure_example"] = said[0] if said else fixed
    if d.flat:                    # 안내가 있을 때만 칸을 넣어요 (없으면 결과가 지금과 같아요)
        out["notices"] = [{"kind": "flat_paste", "note": FLAT_NOTICE}]
    return grouped(out, conds)


def summarize(conds: list[dict], results: list[dict]) -> dict:
    """원고 밖 조건(outside_draft)은 결과 목록에는 있지만 요약 개수에서는 빼요."""
    return {s: sum(r["status"] == s for c, r in zip(conds, results) if c.get("type") != "outside_draft")
            for s in ("kept", "missing", "hold")}
