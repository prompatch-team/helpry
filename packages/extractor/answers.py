"""조건 뽑기 결과를 사람이 쓴 정답지와 견줘요 (개발용). AI를 부르지 않고, 가이드 글을 찍지 않아요.

정답지 (JSON): 줄 번호는 가이드의 줄 번호예요 (1부터, 빈 줄도 셈).
  must: 나와야 할 조건 [{"id", "kind", "lines", …}]  묶음은 lines의 줄이 모두, 나머지는 lines 가운데 어디를 인용해도 맞아요
        값(있을 때만 봐요): min, max, keywords, tags, pick, phrase, position(top·middle·bottom·front), thing·has·parts(그 조건을 알아보는 말)
  no:   나오면 안 되는 줄 [{"line", "why", "part"}]    amb: 애매해서 세지 않는 줄    out: 블로그 글 밖의 일

틀린 종류 (compare가 돌려주는 이름):
  빠짐        나와야 할 조건이 없음
  종류        나왔는데 종류가 다름 (사진 조건을 글 조건으로, 글 밖의 일을 블로그 조건으로 …)
  합쳐짐      따로 나와야 할 조건 둘이 하나로 나옴
  묶음 빠짐   묶음 안의 미션 줄이 빠짐 (줄마다 하나)
  묶음 섞임   묶음에 다른 칸의 줄이 들어감 (줄마다 하나)
  안 될 것    나오면 안 되는 줄에서 나옴
  더 나옴     정답지에 없는 줄에서 나오거나, 이미 있는 조건의 줄에서 다른 종류가 덧붙음
  값          종류는 맞는데 숫자·키워드·문구가 다름
  자리        가이드가 정한 자리(맨 위, 아래 …)가 조건에 없음
"원고 밖"(outside_draft)으로 나온 조건은 어느 줄에서 나왔든 "더 나옴"으로 세지 않아요 (2026-12-17 카티 결정).
한 요구가 조건 둘로 나뉜 것은 틀린 것이 아니라 "나뉨"으로 따로 세요.
"""
from __future__ import annotations

import json
import re

from . import extract as ex

ERRORS = ("빠짐", "종류", "합쳐짐", "묶음 빠짐", "묶음 섞임", "안 될 것", "더 나옴", "값", "자리")
SPLIT = "나뉨"

_is = lambda *types: lambda c: c["type"] in types
_photo = lambda c: c["type"] == "judgment" and c["params"].get("about") == "photo" or c["type"] == "photo_count" and bool(c["params"].get("subject"))
_text = lambda c: c["type"] == "judgment" and c["params"].get("about") != "photo"
_title_phrase = lambda c: c["type"] in ("required_phrase", "exact_phrase") and c["params"].get("scope") in ("title", "title_and_body")
KINDS = {
    "글자수": lambda c: c["type"] == "length" and c["countable"],
    "사진수": lambda c: c["type"] == "photo_count" and c["countable"],
    "동영상": lambda c: c["type"] == "video_count" or c["type"] == "photo_count" and bool(c["params"].get("gif")),
    "링크": _is("link"), "지도": _is("map"), "해시태그": _is("hashtag"),
    "제목키워드": lambda c: c["type"] == "title_keyword" or c["type"] == "keyword_count" and c["params"].get("scope") == "title",
    "제목이름": lambda c: c["type"] in ("title_keyword", "judgment") or _title_phrase(c),
    "본문키워드": lambda c: c["type"] == "keyword_count" and c["params"].get("scope") != "title",
    "키워드": _is("title_keyword", "keyword_count"),
    "키워드없음": _is("title_keyword", "keyword_count", "hashtag", "judgment"),
    "자율키워드": _is("keyword_count"),
    "글키워드": _is("keyword_count", "required_phrase", "judgment"), "단어": _is("keyword_count", "required_phrase", "judgment"),
    "협찬": lambda c: c["type"] == "disclosure" or bool(c["params"].get("banner")),
    "협찬글": _is("disclosure", "required_phrase", "judgment"),
    "묶음": _text, "글": _text,
    "사진": _photo, "사진금지": _is("judgment"),
    "글사진": lambda c: _photo(c) or _text(c),
    "문구글": _is("required_phrase", "judgment"),
    "사람태그": _is("hashtag", "required_phrase", "judgment"), "표기": _is("exact_phrase", "banned_terms", "judgment"),
    "금지": _is("judgment", "banned_terms"), "금지어": _is("banned_terms"),
    "AI금지": _is("judgment"),
}
ALONE = ("묶음", "글", "사진", "문구글", "글사진")      # 조건 하나가 하나씩만 맡아야 하는 종류
MARK = re.compile(r"^(?:[^\w\s\"'“”‘’(\[【<#]+\s*|\(?\d{1,2}[.)]\s*|[①-⑳]\s*)+")      # 줄 앞의 글머리표·번호. 엔진의 것을 쓰지 않아요: 엔진이 바뀌어도 같은 자로 재요
SHORTEST = 8                    # 이보다 짧은 줄은 물음에 실렸는지 보지 않아요 (흔한 낱말이 우연히 겹쳐요)

squeeze = lambda s: re.sub(r"[\s#]+", "", s or "")
said = lambda c: " ".join(str(v) for v in (c["label"], *(c["params"].get(k) for k in ("question", "subject", "phrase", "after", "category", "allowed"))) if v)


def load_key(text: str) -> dict:
    """정답지: JSON이거나, ```json 칸이 든 글."""
    m = re.search(r"```json\n(.*?)\n```", text, re.S)
    return json.loads(m.group(1) if m else text)


def line_numbers(guide: str, c: dict) -> tuple[set[int], set[int]]:
    """(조건이 인용한 줄들, 물음에 글자 그대로 실린 줄까지 더한 것)."""
    quoted, inside, pos = set(), {}, 0
    question = squeeze(c["params"].get("question"))
    for n, raw in enumerate(guide.splitlines(keepends=True), 1):
        text = raw.strip()
        start = pos + len(raw) - len(raw.lstrip())
        if text and any(q["start"] < start + len(text) and start < q["end"] for q in (c["guide_quote"], *c.get("extra_quotes", []))):
            quoted.add(n)
        own = squeeze(MARK.sub("", text))
        if len(own) >= SHORTEST and own in question:
            inside[n] = own
        pos += len(raw)
    # 다른 줄 안의 낱말일 뿐인 짧은 줄(가게 이름 줄 같은 것)은 실린 줄이 아니에요
    member = {n for n, own in inside.items() if not any(own != other and own in other for other in inside.values())}
    return quoted, quoted | member


def _value(item: dict, c: dict) -> bool:
    """종류가 맞는 조건의 숫자·키워드·문구가 정답과 같은지."""
    p = c["params"]
    if c["type"] == "judgment":
        return True
    if "min" in item and p.get("min") != item["min"] or item.get("max") and p.get("max") != item["max"]:
        return False
    for k in ("keywords", "tags"):
        if item.get(k) and p.get(k) is not None and {squeeze(w) for w in p[k]} != {squeeze(w) for w in item[k]}:
            return False
    if item.get("pick") and len(item.get("keywords") or item.get("tags") or []) > 1 and {item["pick"], p.get("pick")} == {"any", "each"}:
        return False
    return not item.get("phrase") or squeeze(item["phrase"]) in squeeze(" ".join([said(c), *(p.get("keywords") or []), c["guide_quote"]["text"]]))


def _placed(item: dict, c: dict) -> bool:
    """자리는 점검이 쓰는 값(position, banner)으로만 봐요. 이름에 자리 말이 있어도 점검은 그 자리를 보지 않아요."""
    return item["position"] in (c["params"].get("position"), c["params"].get("banner"))


def _knows(item: dict, c: dict) -> bool:
    """같은 줄에서 여럿이 나와야 할 때, 이 조건이 그 항목을 말하는지."""
    words = [item[k] for k in ("thing", "has") if isinstance(item.get(k), str)] + [re.escape(w) for w in item.get("parts") or []]
    return not words or any(re.search(w, said(c)) for w in words)


def compare(guide: str, doc: dict, key: dict) -> list[dict]:
    """틀린 것마다 {"error", "kind"(정답 종류), "type"(나온 종류), "item", "lines"}. 글자는 담지 않아요."""
    conds = [c for c in doc["conditions"] if not c["label"].startswith(ex.CONFLICT)]      # 가이드 안 모순 알림은 조건이 아니에요
    where = {id(c): line_numbers(guide, c) for c in conds}
    errors, used = [], set()

    def add(error, item=None, c=None, lines=()):
        errors.append({"error": error, "kind": item and item["kind"], "type": c and c["type"], "item": item and item.get("id"), "lines": sorted(lines)})

    real = lambda c: not c["params"].get("unverified")
    spots = lambda item: set(item["lines"]) | set(item.get("heads") or [])
    # 키워드 조건은 안내 줄 대신 키워드가 적힌 줄을 인용해도 같은 조건이에요
    words = lambda d: {squeeze(w) for w in d.get("keywords") or d.get("tags") or []}
    near = lambda item: [c for c in conds if where[id(c)][1] & spots(item)
                         or words(item) and KINDS[item["kind"]](c) and words(c["params"]) == words(item)]
    missing = []
    owner: dict[int, dict] = {}                     # 하나씩만 맡는 조건 → 맡은 항목
    # 알아보는 말이 있는 항목부터 짝을 지어요 (말이 없는 항목이 먼저 가져가지 않게)
    for item in sorted(key["must"], key=lambda m: not (m.get("thing") or m.get("has") or m.get("parts"))):
        fits = KINDS[item["kind"]]
        good = [c for c in near(item) if real(c) and fits(c)]
        if item["kind"] == "묶음":
            _group(guide, item, good, near(item), where, key, add, used)
            continue
        if item["kind"] == "자율키워드":
            good += [c for c in conds if c["params"].get("free")]        # 코드가 키워드 칸 줄을 인용해 만들어요
        if item["kind"] == "AI금지" and any(where[id(q)][0] & spots(item) for q in _bans(doc, where, guide)):
            used.update(id(c) for c in good)
            continue
        if item["kind"] in ALONE:
            sharp = [c for c in good if _knows(item, c)]
            rivals = [m for m in key["must"] if m is not item and m["kind"] in ALONE and set(m["lines"]) & set(item["lines"])]
            pool = sharp if sharp or rivals else good
            free = [c for c in pool if id(c) not in owner]
            if free:
                # 여러 줄을 인용한 것보다 이 항목만 인용한 것을 먼저
                best = min(free, key=lambda c: len(where[id(c)][1] - spots(item)))
                owner[id(best)] = item
                used.add(id(best))
                continue
            if pool:
                add("합쳐짐", item, pool[0], item["lines"])
                continue
            missing.append(item)
            continue
        if not good:
            missing.append(item)
            continue
        used.update(id(c) for c in good)
        if not any(_value(item, c) for c in good):
            add("값", item, good[0], item["lines"])
        if item.get("position") and not any(_placed(item, c) for c in good):
            add("자리", item, good[0], item["lines"])
    taken: list[tuple[dict, dict]] = []             # (항목, 종류가 틀린 채 그 항목을 말한 조건)
    for item in missing:                            # 같은 줄에서 다른 종류로 나왔으면 종류가 틀린 것, 아니면 빠진 것
        wrong = next((c for c in near(item) if id(c) not in used and (not KINDS[item["kind"]](c) and _knows(item, c) or not real(c))), None)
        if wrong:
            used.add(id(wrong))
            taken.append((item, wrong))
        both = item["kind"] in ALONE and next((c for m, c in taken if c is not wrong and set(m["lines"]) & set(item["lines"]) and _knows(item, c)), None)
        add("종류" if wrong else "합쳐짐" if both else "빠짐", item, wrong or both or None, item["lines"])

    no, amb, out = ({x["line"] for x in key[k]} for k in ("no", "amb", "out"))
    for c in conds:
        quoted, member = where[id(c)]
        if c["type"] == "outside_draft" or c["params"].get("free"):
            continue
        if id(c) in used:
            _mixed(c, member, key, add, owner.get(id(c)))
            continue
        same = [m for m in key["must"] if quoted & spots(m)]
        if quoted & no and not any(KINDS[m["kind"]](c) for m in same):
            add("안 될 것", None, c, quoted & no)
        elif quoted & amb:
            continue
        elif quoted & out:
            add("종류", None, c, quoted & out)
        elif any(KINDS[m["kind"]](c) and real(c) for m in same):
            add(SPLIT, same[0], c, quoted)
        else:
            add("더 나옴", None, c, quoted)
    return errors


def _bans(doc: dict, where: dict, guide: str) -> list[dict]:
    """조건 목록의 ai_ban 칸에 실린 가이드 문장들을 조건처럼 줄 번호로 바꿔요."""
    out = []
    for q in (doc.get("ai_ban") or {}).get("quotes") or []:
        c = {"params": {}, "guide_quote": q}
        where[id(c)] = line_numbers(guide, c)
        out.append(c)
    return out


def _group(guide, item, good, touching, where, key, add, used) -> None:
    """묶음: 안의 미션 줄이 모두 나왔는지."""
    want, heads = set(item["lines"]), set(item.get("heads") or [])
    got = set().union(*(where[id(c)][1] for c in good)) & want if good else set()
    used.update(id(c) for c in good)
    if not good:
        wrong = next((c for c in touching if id(c) not in used and where[id(c)][1] & want), None)
        if wrong:
            used.add(id(wrong))
        add("종류" if wrong else "빠짐", item, wrong, want)
        return
    for n in sorted(want - got):
        add("묶음 빠짐", item, None, [n])
    for _ in good[1:]:
        add(SPLIT, item, good[0], want)


def _mixed(c: dict, member: set[int], key: dict, add, own: dict | None) -> None:
    """여러 줄을 묶은 글 조건에 다른 칸의 줄이나 조건이 아닌 줄이 들어갔는지."""
    if c["type"] != "judgment" or len(member) < 2:
        return
    homes = [m for m in key["must"] if m["kind"] == "묶음" and member & set(m["lines"])]
    home = max(homes, key=lambda m: len(member & set(m["lines"])), default=own)
    if not home:
        return
    allowed = set(home["lines"]) | set(home.get("heads") or []) | {x["line"] for x in key["amb"]}
    if len(homes) > 1:
        add("합쳐짐", home, c, member)
    for n in sorted(member - allowed - {i for m in homes for i in m["lines"]}):
        add("묶음 섞임", home, c, [n])
