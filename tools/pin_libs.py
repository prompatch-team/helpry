"""깔 라이브러리를 같이 깔리는 것까지 판과 해시로 적어요 (requirements.lock.txt). 저장소 맨 위 폴더에서: python -m tools.pin_libs

apps/api/requirements.txt나 packages/extractor/requirements.txt를 고치면 이것도 다시 돌려요 (안 맞으면 시험이 실패해요). 아무것도 깔지 않아요.
가장 낮은 파이썬(OLDEST)과 리눅스에 맞는 판을 고르고, 해시는 PyPI에 올라온 모든 파일의 것을 적어요. 그래서 윈도와 맥에서도 같은 파일로 깔려요.
"""
from __future__ import annotations

import json
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASKED = ("apps/api/requirements.txt", "packages/extractor/requirements.txt")
LOCK = ROOT / "requirements.lock.txt"
OLDEST = "3.11"
HEAD = f"""# -*- coding: utf-8 -*-
# 같이 깔리는 것까지 모든 판과 해시예요. 손으로 고치지 말고 python -m tools.pin_libs로 다시 만들어요. 파이썬 {OLDEST}부터 돼요.
# 깔기: python -m pip install --require-hashes -r requirements.lock.txt
# 알려진 취약점 보기 (pip install pip-audit 뒤에): python -m pip_audit --disable-pip --require-hashes -r requirements.lock.txt
"""


def chosen() -> dict[str, str]:
    """pip이 고른 {이름: 판}. 깔지 않고 고르기만 해요."""
    got = subprocess.run([sys.executable, "-m", "pip", "install", "--dry-run", "--quiet", "--ignore-installed", "--only-binary=:all:", "--target", "none", "--python-version", OLDEST,
                          "--platform", "manylinux_2_28_x86_64", "--platform", "manylinux2014_x86_64", "--report", "-", *(a for f in ASKED for a in ("-r", f))],
                         cwd=ROOT, check=True, stdout=subprocess.PIPE)
    return {i["metadata"]["name"].lower().replace("_", "-"): i["metadata"]["version"] for i in json.loads(got.stdout)["install"]}


def hashes(name: str, version: str) -> list[str]:
    with urllib.request.urlopen(f"https://pypi.org/pypi/{name}/{version}/json", timeout=30) as r:
        return sorted({f["digests"]["sha256"] for f in json.load(r)["urls"] if not f["yanked"]})


def main() -> None:
    lines = [" \\\n".join([f"{name}=={version}", *(f"    --hash=sha256:{h}" for h in hashes(name, version))]) for name, version in sorted(chosen().items())]
    LOCK.write_text(HEAD + "\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(lines)}개를 적었어요: {LOCK.name}")


if __name__ == "__main__":
    main()
