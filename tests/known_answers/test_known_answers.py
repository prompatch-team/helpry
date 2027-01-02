"""정답을 미리 적어 둔 표(cases.jsonl)를 코드와 견줘요. AI는 부르지 않아요. 가이드와 글은 모두 지어낸 것이에요.

줄 더하는 법: cases.jsonl에 한 줄(JSON 하나)을 적으면 돼요. 이 파일은 고치지 않아요. "#"로 시작하는 줄은 안내예요.
  꼭 있어야 하는 칸: "보는 것", "맞는 답", "설명". 나머지는 필요한 것만 적어요. 모르는 칸을 적으면 알려 줘요.
  "맞는 답"은 코드를 돌려 보고 적지 말고, 가이드와 글을 읽고 먼저 적어요.
  "아직 못 고침": "까닭"을 적은 줄은 틀려도 통과해요. 고쳐져서 맞게 되면 시험이 실패하면서 그 칸을 지우라고 알려 줘요.

보는 것마다 맞는 답을 적는 법
  "점검 · <조건 종류>": "지킴", "3 모자람", "1 넘침", "고칠 것", "직접 확인", "짚지 않음"(직접 확인이지만 글의 어느 자리도 짚지 않음).
      둘 다 괜찮으면 "지킴 또는 직접 확인", 그것만 아니면 되면 "고칠 것 아님".
      "가이드"와 "AI 답"(AI가 읽은 값)으로 조건을 만들고 "글", "제목", "사진", "동영상", "움짤", "지도", "링크", "태그", "태그 칸"을 점검해요.
      "글자 수": [띄어쓰기를 뺀 글자, 띄어쓰기], "제목 글자 수": N이면 그만큼 지어서 넣어요.
  "기본 점검 · <이름>": 위와 같고 "알리지 않음"도 있어요.
  "읽기 · <조건 종류>": "3~5", "5 이하", "3 이상", "2개 골라", "직접 확인", "조건 없음".
  "읽기 · 마감일": "2027-01-20" 또는 "비움" ("오늘" 칸이 있어야 해요). "읽기 · AI 금지", "읽기 · 부정 금지": "금지" 또는 "금지 아님".
  "초안 · <이름>": {"있음": [말], "없음": [말], "예시": [말], "예시 아님": [말], "겪은 일로 없음": [말], "차례": [앞에 올 말, 뒤에 올 말], "첫 줄": 말, "알림": [말], "알림 없음": [말],
      "많아야": {말: 번}, "점검": {조건 종류나 기본 점검 이름: "지킴"}, "제목에 없음": [말], "사진 이름에 없음": [말]}.
      "블로거 답"과 "AI가 쓴 글"을 적어요 (짧아서 더 채울 때 AI가 준 문장은 "AI가 채운 글"). "긴 답": true면 블로거 답에 상관없는 이야기를 200자 넘게 더해요.
  "추천 제목": {"있음": [말], "없음": [말], "맨 앞 아님": [말]}. "말투 카드": {"물결표": 백 문장에 쓴 번} 또는 {"인사": "첫인사 줄"} ("글"에 글 여러 개를 적어요).
"""
from __future__ import annotations

import copy
import json
import re
import time
import unittest
from pathlib import Path
from unittest import mock

from packages.checker import engine
from packages.draft import draft
from packages.extractor import extract
from tests.reader import test_reader
from tests.web_legacy.test_fe import run_js

CASES = Path(__file__).with_name("cases.jsonl")
TYPES = {"제목 키워드": "title_keyword", "본문 키워드": "keyword_count", "글자 수": "length", "사진 수": "photo_count", "움짤 수": "photo_count", "동영상 수": "video_count",
         "링크": "link", "지도": "map", "해시태그": "hashtag", "이름 표기": "exact_phrase", "쓰면 안 되는 말": "banned_terms", "꼭 넣을 문구": "required_phrase",
         "협찬 문구": "disclosure", "글 밖에서 할 일": "outside_draft", "눈으로 볼 것": "judgment", "부정적인 말": "judgment", "제목 글자 수": "judgment"}
BASICS = {"협찬 표시": "p1", "협찬 표현": "p2", "남은 예시": "p9", "직접 샀다는 말": "p11", "효능 말": "p12"}
MUST = {"보는 것", "맞는 답", "설명"}
KEYS = MUST | {"아직 못 고침", "가이드", "AI 답", "글", "제목", "사진", "동영상", "움짤", "지도", "링크", "태그", "태그 칸", "글자 수", "제목 글자 수", "오늘",
               "블로거 답", "긴 답", "AI가 쓴 글", "AI가 채운 글", "AI가 쓴 제목", "이름", "업종", "AI가 낸 제목"}
DRAFT_KEYS = {"차례", "있음", "없음", "예시", "예시 아님", "겪은 일로 없음", "첫 줄", "알림", "알림 없음", "많아야", "점검", "제목에 없음", "사진 이름에 없음", "사진 이름에 있음"}
FROM = {"답": "memo", "예시": "example", "가이드": "guide", "인사": "style"}
FILLER = "\n".join(f"{n} 접시에는 {what} 무늬가 그려져 있었어요" for n, what in zip(
    ("첫째", "둘째", "셋째", "넷째", "다섯째", "여섯째", "일곱째", "여덟째", "아홉째", "열째", "열한째"), ("토끼", "거북이", "올빼미", "고래", "여우", "다람쥐", "두루미", "고슴도치", "잠자리", "해바라기", "나팔꽃")))
SAY = {"kept": "지킴", "missing": "고칠 것", "hold": "직접 확인"}


class WrongRow(Exception):
    """표를 잘못 적었어요 (코드가 틀린 것이 아니에요)."""


def load(text: str) -> list[tuple[int, dict]]:
    """(줄 번호, 한 줄). 줄 번호는 파일의 줄 번호 그대로예요."""
    rows = []
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        try:
            row = json.loads(line)
        except ValueError as e:
            raise WrongRow(f"{n}번째 줄을 읽을 수 없어요. 따옴표와 쉼표를 봐 주세요. ({e})") from None
        if gone := MUST - set(row):
            raise WrongRow(f"{n}번째 줄에 {', '.join(sorted(gone))} 칸이 없어요.")
        if odd := set(row) - KEYS:
            raise WrongRow(f"{n}번째 줄에 모르는 칸이 있어요: {', '.join(sorted(odd))}")
        rows.append((n, row))
    return rows


def conditions(row: dict, kind: str) -> dict:
    """가이드와 지어낸 AI 답으로 조건을 만들어요. 가이드 읽기 코드를 그대로 지나가요."""
    guide = row.get("가이드") or ""
    said = row.get("AI 답", {} if kind in TYPES else [])
    rows = []
    for one in said if isinstance(said, list) else [said]:
        one = dict(one)
        name = one.pop("종류", kind)
        if name not in TYPES:
            raise WrongRow(f"모르는 조건 종류예요: {name}")
        rows.append({"type": TYPES[name], "label": name, "quote": guide.splitlines()[0] if guide else "", **one})
    return extract.build(guide, {"campaign_type": "체험", "conditions": rows})[0] if guide else {"version": "0.5", "campaign_type": "체험", "conditions": []}


def request(row: dict) -> dict:
    text, title = row.get("글", "잘 다녀왔어요."), row.get("제목", "다녀온 날")
    if "글자 수" in row:
        solid, spaces = row["글자 수"]
        made = "".join("가 " if i < spaces else "가" for i in range(solid))
        text = (text + "\n" if "글" in row else "") + made
    if "제목 글자 수" in row:
        title = "가" * row["제목 글자 수"]
    return {"version": "0.4", "input_mode": "html", "counts_source": "parsed", "title": title, "draft_text": text, "photo_count": row.get("사진", 0), "video_count": row.get("동영상", 0),
            "gif_count": row.get("움짤", 0), "has_map": row.get("지도", False), "links": [{"url": u, "start": None} for u in row.get("링크", [])], "hashtags": row.get("태그", []),
            "tag_area": row.get("태그 칸", []), "media": [{"kind": "map", "start": m.start()} for m in re.finditer(r"(?m)^\[지도\]$", text)], "guide_text": row.get("가이드") or ""}


def checked(doc: dict, asked: dict, **more) -> tuple[dict[str, dict], dict[str, dict]]:
    """점검 결과를 (조건 종류마다 첫 결과, 기본 점검 번호마다)로. 셀 수 있는 결과에는 가이드의 최소·최대를 같이 둬요."""
    got, conds = engine.check(doc, asked, **more), {c["id"]: c for c in doc["conditions"]}
    return {conds[r["condition_id"]]["type"]: {**r, "params": conds[r["condition_id"]]["params"]} for r in reversed(got["results"])}, {r["rule_id"]: r for r in got["principles"]}


def verdict(r: dict | None) -> set[str]:
    """점검 결과 하나를 표에 적는 말로. 한 결과를 여러 말로 적을 수 있어요 ("고칠 것"과 "1 모자람")."""
    if r is None:
        return {"알리지 않음", "고칠 것 아님"}
    out = {SAY[r["status"]]} | ({"고칠 것 아님"} if r["status"] != "missing" else set()) | ({"짚지 않음"} if r["status"] == "hold" and not r.get("draft_spans") else set())
    got, least, most = r.get("actual"), r.get("params", {}).get("min"), r.get("params", {}).get("max")
    if r["status"] == "missing" and type(got) is int:
        if type(least) is int and got < least:
            out.add(f"{least - got} 모자람")
        if type(most) is int and got > most:
            out.add(f"{got - most} 넘침")
    return out


def compare(row: dict, got: set[str], shown: str = "") -> str:
    """맞으면 빈 글, 틀리면 무엇이 나왔는지."""
    right = {x.strip() for x in str(row["맞는 답"]).split(" 또는 ")}
    return "" if right & got else f"맞는 답은 '{row['맞는 답']}'인데 '{' / '.join(sorted(got - {'고칠 것 아님', '짚지 않음'})) or '없음'}'이 나왔어요.{shown}"


def check(row: dict, kind: str) -> str:
    got = checked(conditions(row, kind), request(row))[0]
    r = got.get(TYPES[kind]) or got.get("judgment")      # 셀 수 없는 것으로 읽은 조건("1,000자 내외")은 눈으로 볼 것이 돼요
    if r is None:
        return f"맞는 답은 '{row['맞는 답']}'인데 조건이 만들어지지 않았어요."
    return compare(row, verdict(r), f" 화면 글: {r['note']}")


def basic(row: dict, kind: str) -> str:
    r = checked(conditions(row, ""), request(row))[1].get(BASICS[kind])
    return compare(row, verdict(r), f" 화면 글: {r['note']}" if r else "")


def read(row: dict, kind: str) -> str:
    conds = [c for c in conditions(row, kind)["conditions"]]
    c = next((c for c in conds if c["type"] == TYPES[kind]), None)
    if c is None:
        return compare(row, {"직접 확인" if conds else "조건 없음"})
    p = c["params"]
    least, most = p.get("min"), p.get("max")
    out = [f"{least}~{most}" if least is not None and most is not None and least != most else f"{most} 이하" if most is not None and least is None
           else f"{least} 이상" if least is not None else ""] if kind != "제목 키워드" else []
    if len(p.get("keywords") or []) > 1 and p.get("pick") not in ("each", "both", "sum"):
        out.append(f"{1 if p['pick'] == 'any' else p['pick']}개 골라")
    return compare(row, {", ".join(x for x in out if x) or "숫자 없음"})


def ban(row: dict, kind: str) -> str:
    guide = row["가이드"]
    if kind == "AI 금지":
        found = extract.ai_ban(guide)["banned"]
    else:      # 부정 금지: 읽은 조건으로 나쁜 말을 점검했을 때 고칠 것이 되는지로 봐요
        doc = extract.build(guide, {"campaign_type": "체험", "conditions": []})[0]
        found = any(r["status"] == "missing" for r in engine.check(doc, request({"글": "여기는 최악이었어요."}))["results"])
    return compare(row, {"금지" if found else "금지 아님"})


def no_ai(*_a, **_k):
    raise RuntimeError("시험에서는 AI를 부르지 않아요")


class Quiet(draft.own_text.Hand):
    """긴 답을 다듬는 AI는 부르지 않아요."""
    def ask(self, *a, **k):
        return {}


def write(row: dict) -> str:
    """AI가 "AI가 쓴 글"을 냈을 때 코드가 만든 초안을 봐요. 첫 초안 말고는 AI가 아무것도 주지 않아요."""
    want = row["맞는 답"]
    if odd := set(want) - DRAFT_KEYS:
        raise WrongRow(f"맞는 답에 모르는 칸이 있어요: {', '.join(sorted(odd))}")
    guide, name = row.get("가이드") or "", row.get("이름", "모래시계 식당")
    doc = conditions(row, "")
    if "업종" in row:
        doc["industry"] = {"kind": row["업종"], "meet": "visit", "by": "blogger"}
    memo = row["블로거 답"] + ("\n" + FILLER if row.get("긴 답") else "")
    blocks: list[dict] = [{"kind": "text", "parts": []}]
    for line in row["AI가 쓴 글"]:
        head, _, text = line.partition(": ")
        if not line:
            blocks.append({"kind": "text", "parts": []})
        elif head == "사진":
            blocks.append({"kind": "photo", "parts": [{"text": text, "from": ["example"]}]})
        elif head in FROM:
            blocks[-1]["parts"].append({"text": text, "from": [FROM[head]]})
        else:
            raise WrongRow(f"AI가 쓴 글은 '답: ', '예시: ', '가이드: ', '인사: ', '사진: '으로 시작해요: {line}")
    reply = {"title": row.get("AI가 쓴 제목", f"{name} 다녀온 날"), "blocks": [b for b in blocks if b["parts"]]}

    def fake(request):
        schema = request["output_config"]["format"]["schema"]
        fill = row.get("AI가 채운 글", []) if "[채우기]" in request["messages"][0]["content"] else []
        return (copy.deepcopy(reply) if schema is draft.OUTPUT_SCHEMA else {"found": []} if schema is draft.ODD_SCHEMA
                else {"paragraphs": [{"after": 0, "parts": [{"text": t, "from": ["example"]}]} for t in fill]}), {"input_tokens": 1, "output_tokens": 1}

    with mock.patch.object(draft, "call_llm", fake), mock.patch.object(draft.own_text, "Hand", Quiet), mock.patch.object(draft.own_text, "_ask", no_ai):
        made = draft.make(doc, None, memo=memo, product=name, guide_text=guide)
    asked = {**draft.to_request(made, conditions=doc), "guide_text": guide}
    result = engine.check(draft.named(doc, name), asked, title_guide=guide)
    told = [f"{x['label']}: {x['note']}" for x in draft.left(result, made, doc, memo, None, product=name, guide_text=guide)]
    says = [p["text"] for b in made["blocks"] if b["kind"] != "photo" for p in b.get("parts") or []]
    body = "\n".join(b["text"] for b in made["blocks"] if b["kind"] != "photo")
    marked, plain = [[s for s in says if s.startswith(draft.EXAMPLE_MARK) is yes] for yes in (True, False)]
    photos = [b["text"] for b in made["blocks"] if b["kind"] == "photo"]
    kinds, basics = checked(draft.named(doc, name), asked, title_guide=guide)
    seen = {**{k: kinds[t] for k, t in TYPES.items() if t in kinds}, **{k: basics[i] for k, i in BASICS.items() if i in basics}}
    has = lambda w, rows: any(w in t for t in rows)
    bad = [f"'{w}'이 글에 없어요" for w in want.get("있음", ()) if w not in body]
    bad += [f"'{w}'이 글에 남아 있어요" for w in want.get("없음", ()) if w in body]
    bad += [f"'{w}'에 [예시]가 {'없어요' if has(w, plain) else '붙은 문장이 없어요'}" for w in want.get("예시", ()) if not has(w, marked) or has(w, plain)]
    bad += [f"'{w}'이 {'[예시]로 나갔어요' if has(w, marked) else '글에 없어요'}" for w in want.get("예시 아님", ()) if not has(w, plain) or has(w, marked)]
    bad += [f"'{w}'이 [예시] 없이 겪은 일로 나갔어요" for w in want.get("겪은 일로 없음", ()) if has(w, plain)]
    spots = [body.find(w) for w in want.get("차례", ())]
    bad += [f"{' → '.join(want['차례'])} 차례가 아니에요"] if -1 in spots or spots != sorted(spots) else []
    bad += [f"첫 줄에 '{w}'이 없어요" for w in [want.get("첫 줄")] if w and w not in body.lstrip().split("\n")[0]]
    bad += [f"'{w}' 알림이 없어요" for w in want.get("알림", ()) if not has(w, told)]
    bad += [f"'{w}' 알림이 나왔어요" for w in want.get("알림 없음", ()) if has(w, told)]
    bad += [f"'{w}'이 {body.count(w)}번 나왔어요 (많아야 {n}번)" for w, n in want.get("많아야", {}).items() if body.count(w) > n]
    bad += [f"점검에서 {k}이 '{SAY[seen[k]['status']] if k in seen else '없음'}'이에요 (맞는 답 '{v}')" for k, v in want.get("점검", {}).items() if k not in seen or v not in verdict(seen[k])]
    bad += [f"제목에 '{w}'이 있어요" for w in want.get("제목에 없음", ()) if w in made["title"]]
    bad += [f"사진 이름에 '{w}'이 있어요" for w in want.get("사진 이름에 없음", ()) if has(w, photos)] + [f"사진 이름에 '{w}'이 없어요" for w in want.get("사진 이름에 있음", ()) if not has(w, photos)]
    return " · ".join(bad) + f"\n      만든 글: {made['title']} | {' / '.join(says + [f'(사진) {t}' for t in photos])}" + (f"\n      알림: {' | '.join(told)}" if "알림" in want else "") if bad else ""


def titles(row: dict) -> str:
    guide = test_reader.GUIDE + ("\n" + row["가이드"] if row.get("가이드") else "")
    doc = test_reader.conds("시장 백반 맛집")
    doc["conditions"] += [{**c, "id": f"x{i}"} for i, c in enumerate(conditions(row, "")["conditions"])]
    first, *more = row["AI가 낸 제목"]
    got = [t["text"] for t in test_reader.run(test_reader.Fake(test_reader.answer(title=first, more_titles=more)), guide, doc)["click"]["titles"]]
    want = row["맞는 답"]
    bad = [f"'{w}'이 추천 제목에 없어요" for w in want.get("있음", ()) if not any(w in t for t in got)] + [f"'{w}'이 추천 제목에 있어요" for w in want.get("없음", ()) if any(w in t for t in got)]
    bad += [f"'{w}'이 맨 앞 추천 제목이에요" for w in want.get("맨 앞 아님", ()) if w in got[0]]
    return f"{' · '.join(bad)} (나온 제목: {' / '.join(got)})" if bad else ""


def browser_code(rows: list[dict]) -> list[str]:
    """화면 코드(마감일, 말투 카드)는 node 한 번에 모두 돌려요."""
    asks = [f"Calendar.deadline({json.dumps(r['가이드'], ensure_ascii=False)}, {json.dumps(r['오늘'])})" if r["보는 것"] == "읽기 · 마감일"
            else f"(c => ({{물결표: c.marks.tilde_per_100, 인사: c.opening}}))(Style.card({json.dumps(r['글'] if isinstance(r['글'], list) else [r['글']], ensure_ascii=False)}, ['']))" for r in rows]
    got = run_js(("calendar.js", "style.js"), f"[{', '.join(asks)}]") if rows else []
    if got is None:
        raise RuntimeError("node가 없어서 마감일과 말투 카드를 보지 못했어요")
    out = []
    for r, g in zip(rows, got):
        want = r["맞는 답"]
        out.append(compare(r, {str(g or "비움")}) if isinstance(want, str) else " · ".join(f"맞는 답은 {k} '{v}'인데 '{g[k]}'이 나왔어요." for k, v in want.items() if g[k] != v))
    return out


IN_BROWSER = ("읽기 · 마감일", "말투 카드")


def judge(row: dict) -> str:
    """한 줄을 돌려요. 맞으면 빈 글, 틀리면 까닭."""
    what, _, kind = row["보는 것"].partition(" · ")
    if what == "점검" and kind in TYPES:
        return check(row, kind)
    if what == "기본 점검" and kind in BASICS:
        return basic(row, kind)
    if what == "읽기" and kind in ("AI 금지", "부정 금지"):
        return ban(row, kind)
    if what == "읽기" and kind in TYPES:
        return read(row, kind)
    if what == "초안":
        return write(row)
    if what == "추천 제목":
        return titles(row)
    raise WrongRow(f"모르는 '보는 것'이에요: {row['보는 것']}")


def run(rows: list[tuple[int, dict]]) -> dict[int, str]:
    """줄 번호마다 틀린 까닭 (맞으면 빈 글)."""
    screen = [(n, r) for n, r in rows if r["보는 것"] in IN_BROWSER]
    out = dict(zip([n for n, _ in screen], browser_code([r for _, r in screen])))
    with mock.patch.object(draft.client, "call", no_ai):
        for n, r in rows:
            if n not in out:
                try:
                    out[n] = judge(r)
                except WrongRow as e:
                    raise WrongRow(f"{n}번째 줄: {e}") from None
    return out


def report(rows: list[tuple[int, dict]], got: dict[int, str]) -> list[str]:
    """고쳐야 할 줄을 쉬운 말로. "아직 못 고침"은 틀리면 넘어가고, 맞게 되면 알려요."""
    out = []
    for n, r in rows:
        if "아직 못 고침" in r and not got[n]:
            out.append(f"{n}번째 줄이 고쳐졌어요. '아직 못 고침' 칸을 지워 주세요. ({r['보는 것']}: {r['설명']})")
        elif got[n] and "아직 못 고침" not in r:
            out.append(f"{n}번째 줄이 틀렸어요 ({r['보는 것']}). {got[n]}\n      설명: {r['설명']}")
    return out


class KnownAnswers(unittest.TestCase):
    def test_every_line(self):
        rows, began = load(CASES.read_text(encoding="utf-8")), time.perf_counter()
        wrong = report(rows, run(rows))
        self.assertFalse(wrong, "\n\n" + "\n".join(wrong))
        self.assertLess(time.perf_counter() - began, 30, "표를 모두 보는 데 30초가 넘었어요")

    def test_a_wrong_line_is_told_by_its_number(self):
        line = '{"보는 것": "점검 · 사진 수", "가이드": "사진 3장 이상", "AI 답": {"min": 3}, "사진": %d, "맞는 답": "지킴", "설명": "보기"%s}'
        later = ', "아직 못 고침": "보기"'
        rows = load("\n".join(["# 안내", line % (3, ""), line % (2, ""), line % (2, later), line % (3, later)]))
        told = report(rows, run(rows))
        self.assertEqual(len(told), 2, told)
        self.assertIn("3번째 줄이 틀렸어요 (점검 · 사진 수). 맞는 답은 '지킴'인데 '1 모자람 / 고칠 것'이 나왔어요.", told[0])
        self.assertIn("5번째 줄이 고쳐졌어요.", told[1])
        for bad, why in (('{"보는 것": "점검 · 지도"}', "맞는 답, 설명 칸이 없어요"), ("{보는 것}", "1번째 줄을 읽을 수 없어요"), (line % (1, ', "사진들": 1'), "모르는 칸이 있어요: 사진들")):
            with self.assertRaisesRegex(WrongRow, why):
                load(bad)


if __name__ == "__main__":
    unittest.main()
