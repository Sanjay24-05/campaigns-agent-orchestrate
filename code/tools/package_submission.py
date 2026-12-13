"""Stage and zip code.zip per SUBMISSION.md (run from the repo root): python code/tools/package_submission.py

- Copies code/ into submission-stage/ (solution files directly at the zip root), excluding secrets (.env),
  caches of Python bytecode, editor files and any archives; keeps prompts/cache/labels/media_desc/traces/reports.
- Writes a fresh ../code.zip (moves an existing one aside), then lists and test-extracts it.
"""
from __future__ import annotations

import re
import shutil
import sys
import tempfile
import time
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CODE = REPO / "code"
STAGE = REPO / "submission-stage"
EXCLUDE_DIRS = {"__pycache__", ".venv", "venv", "node_modules", ".git", ".idea", ".vscode"}
EXCLUDE_FILES = re.compile(r"(^\.env$|\.pyc$|\.zip$|\.DS_Store$|~$|\.tmp$)")
SECRET = re.compile(r"gsk[_][A-Za-z0-9]{10,}|ghp[_][A-Za-z0-9]{10,}|github[_]pat[_][A-Za-z0-9_]{10,}|AIz[a][0-9A-Za-z_\-]{20,}")


def main() -> int:
    if STAGE.exists():
        shutil.rmtree(STAGE)
    STAGE.mkdir()
    n = 0
    for p in CODE.rglob("*"):
        rel = p.relative_to(CODE)
        if any(part in EXCLUDE_DIRS for part in rel.parts) or p.is_dir() or EXCLUDE_FILES.search(p.name):
            continue
        if p.suffix in (".py", ".md", ".json", ".jsonl", ".txt", ".example", ".csv") or p.name.endswith(".env.example"):
            txt = p.read_text(encoding="utf-8", errors="ignore")
            if SECRET.search(txt):
                print(f"REFUSING: possible secret in {rel}", file=sys.stderr)
                return 1
        dst = STAGE / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, dst)
        n += 1
    out = REPO / "code.zip"
    if out.exists():
        out.rename(REPO / f"code.{time.strftime('%Y%m%d%H%M%S')}.zip.bak")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(STAGE.rglob("*")):
            if p.is_file():
                z.write(p, p.relative_to(STAGE).as_posix())
    with zipfile.ZipFile(out) as z, tempfile.TemporaryDirectory() as td:
        names = z.namelist()
        z.extractall(td)
        for need in ("README.md", "main.py", "evaluation/evaluation.md", "evaluation/usage_report.md"):
            if need not in names:
                print(f"MISSING in zip: {need}", file=sys.stderr)
                return 1
        assert not any(x.endswith(".zip") for x in names), "nested archive"
        assert ".env" not in names, ".env in zip"
    print(f"staged {n} files; code.zip {out.stat().st_size / 1e6:.1f} MB, {len(names)} entries; traces="
          f"{sum(1 for x in names if x.startswith('evaluation/traces/'))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
