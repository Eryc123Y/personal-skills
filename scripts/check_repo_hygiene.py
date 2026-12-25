#!/usr/bin/env python3
"""Zero-dependency repository hygiene validator for personal-skills.

Checks every top-level skill folder and repository text file for:
1. Valid `SKILL.md` YAML frontmatter containing non-empty `name` and `description`.
2. Zero Unicode em-dashes (`U+2014`) across `.md`, `.py`, `.sh`, and `.json` files.
3. Zero hardcoded macOS owner home paths or retired orchestrator runtime names.
4. Zero `__pycache__` directories or `.pyc` bytecode artifacts.
5. Complete directory coverage in `README.md`.
"""

from __future__ import annotations

import argparse
import os
import pathlib
import re
import sys

EM_DASH = "\u2014"
FORBIDDEN_HOME = "/Users/" + "eric"
FORBIDDEN_RUNTIME_RE = re.compile(r"(?i)\b" + ("or" + "ca") + r"\b")
TEXT_SUFFIXES = frozenset({".md", ".py", ".sh", ".json"})
MAX_DESC_CHARS = 650


def _parse_frontmatter(text: str) -> dict[str, str]:
    m = re.match(r"^---\n(.*?)\n---(?:\n|$)", text, re.S)
    if not m:
        return {}
    out: dict[str, str] = {}
    current_key = ""
    for line in m.group(1).splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        km = re.match(r"^([A-Za-z0-9_-]+)\s*:\s*(.*)$", line)
        if km:
            current_key = km.group(1)
            val = km.group(2).strip()
            out[current_key] = "" if val in (">", ">-", "|", "|-") else val.strip("'\"")
        elif current_key and line.startswith((" ", "\t")):
            out[current_key] = (out[current_key] + " " + line.strip()).strip()
    return out


def validate_repo(repo_root: pathlib.Path) -> list[str]:
    repo_root = repo_root.resolve()
    errors: list[str] = []

    readme_path = repo_root / "README.md"
    readme_text = readme_path.read_text(encoding="utf-8") if readme_path.is_file() else ""
    if not readme_text:
        errors.append("README.md: missing or empty")

    skill_dirs = sorted(
        p for p in repo_root.iterdir()
        if p.is_dir() and not p.name.startswith(".") and (p / "SKILL.md").is_file()
    )
    if not skill_dirs:
        errors.append("No top-level skill directories containing SKILL.md found")

    for sdir in skill_dirs:
        skill_md = sdir / "SKILL.md"
        fm = _parse_frontmatter(skill_md.read_text(encoding="utf-8"))
        if not fm:
            errors.append(f"{sdir.name}/SKILL.md: missing YAML frontmatter block")
        else:
            for req in ("name", "description"):
                if not fm.get(req):
                    errors.append(f"{sdir.name}/SKILL.md: frontmatter missing `{req}`")
            desc_len = len(fm.get("description", ""))
            if desc_len > MAX_DESC_CHARS:
                errors.append(
                    f"{sdir.name}/SKILL.md: frontmatter `description` is {desc_len} chars "
                    f"(exceeds {MAX_DESC_CHARS}-char progressive-disclosure cap)"
                )
        if readme_text and f"`{sdir.name}`" not in readme_text:
            errors.append(f"README.md: skill folder `{sdir.name}` is not listed")

    for root, dirs, files in os.walk(repo_root):
        if ".git" in dirs:
            dirs.remove(".git")
        if "__pycache__" in dirs:
            rel_pc = pathlib.Path(root, "__pycache__").relative_to(repo_root)
            errors.append(f"{rel_pc}: stray __pycache__ directory")
            dirs.remove("__pycache__")

        for fn in sorted(files):
            fp = pathlib.Path(root) / fn
            rel = fp.relative_to(repo_root).as_posix()
            if fn.endswith((".pyc", ".pyo")):
                errors.append(f"{rel}: stray Python bytecode file")
                continue
            if fp.suffix not in TEXT_SUFFIXES:
                continue
            txt = fp.read_text(encoding="utf-8", errors="replace")
            em_cnt = txt.count(EM_DASH)
            if em_cnt:
                errors.append(f"{rel}: contains {em_cnt} Unicode em-dash(es) (U+2014)")
            if FORBIDDEN_HOME in txt:
                errors.append(f"{rel}: contains hardcoded local home path")
            if FORBIDDEN_RUNTIME_RE.search(txt):
                errors.append(f"{rel}: contains retired runtime reference")

    return errors


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--root",
        type=pathlib.Path,
        default=pathlib.Path(__file__).resolve().parents[1],
        help="Path to personal-skills repository root",
    )
    args = ap.parse_args(argv)
    errs = validate_repo(args.root)
    if errs:
        print(f"HYGIENE_FAIL ({len(errs)} issue(s)):")
        for e in errs:
            print(f"  - {e}")
        return 1
    print(f"HYGIENE_OK: {args.root.resolve()} passed all checks (0 issues).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
