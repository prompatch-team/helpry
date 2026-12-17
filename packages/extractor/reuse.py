"""같은 가이드가 다시 오면 앞서 받은 AI 답을 써요. 서버가 조건을 뽑을 때 거쳐요 (apps/api/server.py).

- 파일 이름은 가이드 글 전체와 AI에 보낼 값(모델, 지시문, 응답 형식)으로 만든 지문이에요. 한 글자라도 다르면 이름이 달라져서 새로 뽑아요.
- 가이드에 있는 글은 저장하지 않아요. AI 답에서 가이드와 두 글자 이상 이어서 같은 곳은 글 대신 가이드의 자리(시작, 끝)만 적어요.
  그래서 파일만으로는 되살릴 수 없고, 같은 가이드가 다시 들어와야 풀려요. 글자로 남는 것은 AI가 제 말로 적은 조각뿐이에요.
- 조건 목록이 아니라 가공 전 AI 답을 둬요. 조건으로 만드는 코드는 다시 쓸 때도 새로 돌아요.
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
from pathlib import Path

from . import extract as ex

KEEP_DAYS = 60                # 이보다 오래된 답은 쓰지 않고 지워요 (우리 기준. 마감일을 모르는 가이드를 기기에 두는 날과 같아요)
LEAST = 2                     # 가이드와 이만큼 이어서 같으면 자리로 바꿔요
TEXT = "~"                    # 글자 하나를 나눠 담은 칸의 이름
REUSED, SAVED, NOT_SAVED = "reused", "saved", "not_saved"


def path_of(folder: Path, guide: str, form: str | None = None) -> Path:
    whole = json.dumps([guide, ex.build_request(guide, form)], sort_keys=True)
    return Path(folder) / f"{hashlib.sha256(whole.encode('ascii')).hexdigest()}.json"


def _hide(text: str, guide: str) -> list:
    """글 → [가이드의 자리 [시작, 끝] 또는 가이드에 없는 글자]. 앞에서부터 가장 길게 겹치는 곳을 골라요."""
    out, i = [], 0
    while i < len(text):
        n, at = LEAST, guide.find(text[i:i + LEAST]) if i + LEAST <= len(text) else -1
        if at < 0:
            if out and isinstance(out[-1], str):
                out[-1] += text[i]
            else:
                out.append(text[i])
            i += 1
            continue
        while i + n < len(text) and (more := guide.find(text[i:i + n + 1], at)) >= 0:
            n, at = n + 1, more
        out.append([at, at + n])
        i += n
    return out


def hide(value, guide: str):
    """AI 답의 모든 글자를 자리로 바꿔요."""
    if isinstance(value, str):
        return {TEXT: _hide(value, guide)}
    if isinstance(value, list):
        return [hide(v, guide) for v in value]
    return {k: hide(v, guide) for k, v in value.items()} if isinstance(value, dict) else value


def show(value, guide: str):
    """hide를 되돌려요. 같은 가이드가 있어야 해요."""
    if isinstance(value, list):
        return [show(v, guide) for v in value]
    if not isinstance(value, dict):
        return value
    if set(value) == {TEXT}:
        return "".join(part if isinstance(part, str) else guide[part[0]:part[1]] for part in value[TEXT])
    return {k: show(v, guide) for k, v in value.items()}


def load(folder: Path, guide: str, form: str | None = None) -> dict | None:
    path = path_of(folder, guide, form)
    try:
        if path.stat().st_mtime < time.time() - KEEP_DAYS * 86400:
            return None
        return show(json.loads(path.read_text(encoding="utf-8")), guide)
    except (OSError, ValueError, TypeError, LookupError):      # 없거나 깨진 파일이면 새로 뽑아요
        return None


def save(folder: Path, guide: str, raw: dict, form: str | None = None) -> bool:
    """쓰지 못해도 점검은 이어 가요. 같은 가이드가 오면 다시 뽑을 뿐이에요."""
    path, tmp = path_of(folder, guide, form), None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        # ponytail: 저장할 때마다 폴더를 다 훑어요. 조건 뽑기가 하루 500번까지라 괜찮아요. 한도를 크게 올리면 하루 한 번만 훑게 바꿔요.
        for old in path.parent.glob("*.json"):
            if old.stat().st_mtime < time.time() - KEEP_DAYS * 86400:
                old.unlink(missing_ok=True)
        fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(hide(raw, guide), f, ensure_ascii=False)
        os.replace(tmp, path)                                  # 쓰다 만 파일을 다른 요청이 읽지 않게
        return True
    except OSError:
        if tmp:
            Path(tmp).unlink(missing_ok=True)
        return False


def extract(folder: Path | None, guide: str, form: str | None = None) -> tuple[dict, list[dict], str]:
    """가이드 원문 → (조건 목록, 버린 목록, 저장한 답을 썼는지). folder가 없으면 늘 새로 뽑고 저장하지 않아요."""
    raw = load(folder, guide, form) if folder else None
    if raw is not None:
        return *ex.build(guide, raw, form=form), REUSED
    raw = ex.call_llm(guide, form) if form else ex.call_llm(guide)
    doc, dropped = ex.build(guide, raw, form=form)
    # 조건을 하나도 못 뽑은 답은 두지 않아요. 다시 넣었을 때 또 비어 있지 않게요.
    worth = folder and isinstance(raw, dict) and raw.get("conditions")
    return doc, dropped, SAVED if worth and save(folder, guide, raw, form) else NOT_SAVED
