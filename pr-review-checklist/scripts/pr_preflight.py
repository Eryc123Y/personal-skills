#!/usr/bin/env python3
"""Deterministic PR diff pre-flight classifier & hygiene scanner for 02-engineering.

Collapses 5-7 exploratory reviewer tool calls into a single <0.3s pre-digest:
1. Classifies touched files (handwritten code vs tests vs docs/styles vs generated/locks).
2. Computes exact handwritten business-logic LOC and evaluates objective
   `FAST_TRACK_PASS` eligibility (`<= 30` LOC across `<= 2` code files, 0 high-risk touches).
3. Scans newly added diff lines (`+`) for Unicode U+2014 em-dashes, unjustified linter
   ignore directives, debug leftovers, and >80-LOC functions in touched code files.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

DOC_EXTS = frozenset({".md", ".mdx", ".txt", ".rst", ".css", ".scss", ".svg", ".png", ".jpg"})
LOCK_NAMES = frozenset(
    {
        "package-lock.json",
        "pnpm-lock.yaml",
        "yarn.lock",
        "bun.lock",
        "bun.lockb",
        "uv.lock",
        "Cargo.lock",
        "poetry.lock",
        "skills-lock.json",
    }
)
MANIFEST_NAMES = frozenset({"package.json", "typst.toml", "pyproject.toml", "Cargo.toml", "flake.nix"})

HIGH_RISK_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("auth_or_permissions", re.compile(r"\b(?:sudo|chmod\s+[0-7]{3,4}|chown|oauth|jwt|csrf|bearer|authorize|permission)\b", re.I)),
    ("subprocess_or_shell", re.compile(r"\b(?:subprocess\.|os\.system|os\.exec|child_process|shell\s*=\s*True|shlex)\b")),
    ("network_or_ssrf", re.compile(r"\b(?:urllib\.request|httpx|requests\.|fetch\(|axios|listen\(|0\.0\.0\.0)\b")),
    ("secrets_or_env", re.compile(r"\b(?:API_KEY|SECRET|TOKEN|PASSWORD|op://|1password|dotenv)\b")),
    ("db_or_migration", re.compile(r"\b(?:CREATE\s+TABLE|ALTER\s+TABLE|DROP\s+TABLE|migration|alembic|prisma|fcntl\.flock)\b", re.I)),
    ("concurrency_or_locks", re.compile(r"\b(?:threading\.Lock|asyncio\.Lock|Semaphore|Mutex|RWLock|atomic)\b")),
    ("user_input_or_regex", re.compile(r"\b(?:re\.compile|RegExp\(|eval\(|exec\()\b")),
]

IGNORE_DIRECTIVE_RE = re.compile(
    r"(#\s*noqa\b|//\s*eslint-disable\b|/\*\s*eslint-disable\b|//\s*@ts-ignore\b|//\s*@ts-expect-error\b|#\s*type:\s*ignore\b|#\[\s*allow\()"
)
DEBUG_LEFTOVER_RE = re.compile(r"\b(?:breakpoint\(\)|pdb\.set_trace\(\)|debugger;)\b")
FUNC_DEF_RE = re.compile(
    r"^(\s*)(?:async\s+def|def|async\s+function|export\s+(?:async\s+)?function|function)\s+([A-Za-z_][A-Za-z0-9_]*)\b"
)


def classify_file(rel_path: str) -> str:
    p = Path(rel_path)
    name = p.name
    low = rel_path.lower()
    if name in LOCK_NAMES or low.endswith((".min.js", ".min.css", ".map", ".pb.go", "_pb2.py")):
        return "generated_or_lock"
    if (
        name.startswith("test_")
        or name.endswith(("_test.py", ".test.ts", ".test.tsx", ".spec.ts", ".spec.js", "_test.go"))
        or "/tests/" in f"/{low}"
        or "/__tests__/" in f"/{low}"
    ):
        return "test"
    if p.suffix.lower() in DOC_EXTS or low.startswith(("docs/", ".github/ISSUE_TEMPLATE")):
        return "doc_or_style"
    return "code"


def _git(repo: Path, args: list[str]) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {proc.stderr.strip()}")
    return proc.stdout


def scan_long_functions(file_path: Path, touched_lines: set[int], max_lines: int = 80) -> list[dict[str, Any]]:
    if not file_path.is_file() or file_path.suffix.lower() not in {".py", ".ts", ".tsx", ".js", ".mjs"}:
        return []
    lines = file_path.read_text(encoding="utf-8", errors="replace").splitlines()
    is_py = file_path.suffix.lower() == ".py"
    findings: list[dict[str, Any]] = []

    for idx, line in enumerate(lines):
        m = FUNC_DEF_RE.match(line)
        if not m:
            continue
        indent = len(m.group(1).expandtabs(4))
        fname = m.group(2)
        start_ln = idx + 1
        end_ln = start_ln

        if is_py:
            for j in range(idx + 1, len(lines)):
                s = lines[j].strip()
                if not s or s.startswith("#"):
                    continue
                cur_indent = len(lines[j][: len(lines[j]) - len(lines[j].lstrip())].expandtabs(4))
                if cur_indent <= indent:
                    break
                end_ln = j + 1
        else:
            depth = 0
            opened = False
            for j in range(idx, len(lines)):
                depth += lines[j].count("{") - lines[j].count("}")
                if "{" in lines[j]:
                    opened = True
                end_ln = j + 1
                if opened and depth <= 0:
                    break

        span = end_ln - start_ln + 1
        if span > max_lines and any(start_ln <= ln <= end_ln for ln in touched_lines):
            findings.append({"function": fname, "start_line": start_ln, "end_line": end_ln, "lines": span})
    return findings


def _resolve_default_base(repo: Path) -> tuple[str, bool]:
    """Resolve full PR merge-base against the repo's default branch instead of HEAD~1."""
    for candidate in ("origin/main", "main", "origin/master", "master"):
        proc = subprocess.run(
            ["git", "-C", str(repo), "merge-base", "HEAD", candidate],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            sha = proc.stdout.strip()
            head_sha = _git(repo, ["rev-parse", "HEAD"]).strip()
            if sha != head_sha:
                return sha, False
    return "HEAD~1", True


def _flag_file_risk(rel_path: str, high_risk_hits: dict[str, list[str]], tag: str = "") -> None:
    if not rel_path:
        return
    if Path(rel_path).name in MANIFEST_NAMES:
        arr = high_risk_hits.setdefault("package_or_release_manifest", [])
        if rel_path not in arr:
            arr.append(rel_path)
    if rel_path.startswith((".github/workflows/", "deploy/", "infra/")):
        arr = high_risk_hits.setdefault("deployment_or_ci", [])
        if rel_path not in arr:
            arr.append(rel_path)
    if tag:
        arr = high_risk_hits.setdefault(tag, [])
        if rel_path not in arr:
            arr.append(rel_path)


def analyze_diff_text(diff_text: str, repo_root: Path | None = None) -> dict[str, Any]:
    files_by_cat: dict[str, list[str]] = {"code": [], "test": [], "doc_or_style": [], "generated_or_lock": []}
    deleted_files: list[str] = []
    renamed_files: list[str] = []
    handwritten_loc = 0
    high_risk_hits: dict[str, list[str]] = {}
    em_dashes: list[str] = []
    unjustified_ignores: list[str] = []
    debug_leftovers: list[str] = []
    touched_lines_by_file: dict[str, set[int]] = {}
    parse_warnings: list[str] = []

    old_file = ""
    cur_file = ""
    cur_cat = "code"
    old_line = 0
    cur_line = 0
    is_deleted_file = False
    hunk_re = re.compile(r"^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@")
    git_hdr_re = re.compile(r"^diff --git a/(.+?) b/(.+)$")

    for raw in diff_text.splitlines():
        gm = git_hdr_re.match(raw)
        if gm:
            old_file = gm.group(1).strip()
            cur_file = gm.group(2).strip()
            is_deleted_file = False
            continue
        if raw.startswith(("old mode ", "new mode ", "deleted file mode ", "new file mode ")):
            if raw.startswith(("old mode ", "new mode ")):
                _flag_file_risk(cur_file or old_file, high_risk_hits, "file_mode_change")
            continue
        if raw.startswith("rename from "):
            old_file = raw[12:].strip()
            continue
        if raw.startswith("rename to "):
            new_rn = raw[10:].strip()
            cur_file = new_rn
            cur_cat = classify_file(cur_file)
            if cur_file not in files_by_cat[cur_cat]:
                files_by_cat[cur_cat].append(cur_file)
            renamed_files.append(f"{old_file} -> {new_rn}")
            _flag_file_risk(old_file, high_risk_hits)
            _flag_file_risk(new_rn, high_risk_hits)
            if cur_cat == "code":
                _flag_file_risk(f"{old_file} -> {new_rn}", high_risk_hits, "code_file_rename")
            continue
        if raw.startswith("Binary files ") or raw.startswith("GIT binary patch"):
            _flag_file_risk(cur_file or old_file or "binary", high_risk_hits, "binary_diff")
            continue
        if raw.startswith("--- a/"):
            old_file = raw[6:].strip()
            continue
        if raw.startswith("--- /dev/null"):
            old_file = ""
            continue
        if raw.startswith("+++ b/"):
            cur_file = raw[6:].strip()
            is_deleted_file = False
            cur_cat = classify_file(cur_file)
            if cur_file not in files_by_cat[cur_cat]:
                files_by_cat[cur_cat].append(cur_file)
            _flag_file_risk(cur_file, high_risk_hits)
            continue
        if raw.startswith("+++ /dev/null"):
            cur_file = old_file
            is_deleted_file = True
            if cur_file:
                cur_cat = classify_file(cur_file)
                if cur_file not in files_by_cat[cur_cat]:
                    files_by_cat[cur_cat].append(cur_file)
                if cur_file not in deleted_files:
                    deleted_files.append(cur_file)
                _flag_file_risk(cur_file, high_risk_hits, "deleted_code_file" if cur_cat == "code" else "")
            else:
                parse_warnings.append("unidentified_deleted_file")
            continue
        hm = hunk_re.match(raw)
        if hm:
            old_line = int(hm.group(1))
            cur_line = int(hm.group(2))
            continue
        if not cur_file:
            continue
        if raw.startswith("+") and not raw.startswith("+++"):
            added = raw[1:]
            loc_ref = f"{cur_file}:{cur_line}"
            touched_lines_by_file.setdefault(cur_file, set()).add(cur_line)
            stripped = added.strip()
            if cur_cat == "code" and stripped and not stripped.startswith(("#", "//", "/*", "*")):
                handwritten_loc += 1
            if "\u2014" in added:
                em_dashes.append(loc_ref)
            ig = IGNORE_DIRECTIVE_RE.search(added)
            if ig:
                tail = added[ig.end() :].strip()
                has_rationale = bool(re.search(r"(?:--|:\s*\S|#\s+\S|//\s+\S|\bwhy\b|\bbecause\b)", tail, re.I))
                if not has_rationale:
                    unjustified_ignores.append(f"{loc_ref} ({ig.group(1).strip()})")
            if cur_cat == "code" and DEBUG_LEFTOVER_RE.search(added):
                debug_leftovers.append(loc_ref)
            if cur_cat == "code":
                for label, pat in HIGH_RISK_RULES:
                    if pat.search(added):
                        arr = high_risk_hits.setdefault(label, [])
                        if len(arr) < 5 and loc_ref not in arr:
                            arr.append(loc_ref)
            cur_line += 1
        elif raw.startswith("-") and not raw.startswith("---"):
            removed = raw[1:]
            loc_ref = f"{cur_file}:-{old_line}"
            stripped = removed.strip()
            if cur_cat == "code" and stripped and not stripped.startswith(("#", "//", "/*", "*")):
                handwritten_loc += 1
            if cur_cat == "code":
                for label, pat in HIGH_RISK_RULES:
                    if pat.search(removed):
                        arr = high_risk_hits.setdefault(label, [])
                        if len(arr) < 5 and loc_ref not in arr:
                            arr.append(loc_ref)
            old_line += 1
        else:
            old_line += 1
            cur_line += 1

    total_files = sum(len(v) for v in files_by_cat.values())
    if not diff_text.strip() or total_files == 0:
        parse_warnings.append("empty_or_unparsed_diff")

    long_fns: list[dict[str, Any]] = []
    if repo_root is not None:
        for rel_f in files_by_cat["code"]:
            if rel_f in deleted_files:
                continue
            for item in scan_long_functions(repo_root / rel_f, touched_lines_by_file.get(rel_f, set())):
                long_fns.append({"file": rel_f, **item})

    code_file_count = len(files_by_cat["code"])
    fast_track = (
        handwritten_loc <= 30
        and code_file_count <= 2
        and len(high_risk_hits) == 0
        and len(em_dashes) == 0
        and len(parse_warnings) == 0
    )
    if fast_track:
        ft_reason = f"Eligible: {handwritten_loc} handwritten code LOC across {code_file_count} code file(s), 0 high-risk touches."
    else:
        reasons = []
        if handwritten_loc > 30:
            reasons.append(f"handwritten_code_loc={handwritten_loc} > 30")
        if code_file_count > 2:
            reasons.append(f"code_files={code_file_count} > 2")
        if high_risk_hits:
            reasons.append(f"high_risk_touches={list(high_risk_hits.keys())}")
        if em_dashes:
            reasons.append(f"em_dashes={len(em_dashes)}")
        if parse_warnings:
            reasons.append(f"parse_warnings={parse_warnings}")
        ft_reason = "Substantive review required: " + ", ".join(reasons)

    return {
        "fast_track_eligible": fast_track,
        "fast_track_reason": ft_reason,
        "recommended_round2_effort": "medium" if handwritten_loc <= 120 and not high_risk_hits else "high",
        "handwritten_code_loc": handwritten_loc,
        "files_by_category": files_by_cat,
        "deleted_files": deleted_files,
        "renamed_files": renamed_files,
        "high_risk_touches": high_risk_hits,
        "parse_warnings": parse_warnings,
        "hygiene_findings": {
            "em_dashes": em_dashes[:20],
            "unjustified_ignores": unjustified_ignores[:20],
            "debug_leftovers": debug_leftovers[:20],
            "long_functions_gt_80_loc": long_fns[:15],
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Deterministic PR diff preflight classifier.")
    ap.add_argument("--repo", default=".", help="Git repository path")
    ap.add_argument("--base", default="", help="Base git ref (e.g. origin/main; auto-resolves merge-base if omitted)")
    ap.add_argument("--head", default="HEAD", help="Head git ref (default: HEAD)")
    ap.add_argument("--diff-file", help="Optional unified diff file instead of running git diff")
    ap.add_argument("--json", action="store_true", help="Output JSON")
    args = ap.parse_args()

    repo = Path(args.repo).resolve()
    if args.diff_file:
        diff_text = Path(args.diff_file).read_text(encoding="utf-8")
        res = analyze_diff_text(diff_text, repo_root=repo if repo.is_dir() else None)
    else:
        head_sha = _git(repo, ["rev-parse", args.head]).strip()
        if args.base:
            base_ref, used_fallback = args.base, False
        else:
            base_ref, used_fallback = _resolve_default_base(repo)
        diff_text = _git(repo, ["diff", "--unified=0", f"{base_ref}...{args.head}"])
        analyzed = analyze_diff_text(diff_text, repo_root=repo)
        if used_fallback:
            analyzed["parse_warnings"].append("base_ref_defaulted_to_HEAD~1")
            if analyzed["fast_track_eligible"]:
                analyzed["fast_track_eligible"] = False
                analyzed["fast_track_reason"] = (
                    "Substantive review required: explicit --base <ref> needed (auto-fell back to HEAD~1)."
                )
        res = {"repo": str(repo), "base": base_ref, "head": args.head, "reviewed_sha": head_sha, **analyzed}

    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"PR Preflight: {'FAST_TRACK_ELIGIBLE' if res['fast_track_eligible'] else 'SUBSTANTIVE_REVIEW'}")
        print(f"  Reason: {res['fast_track_reason']}")
        print(f"  Handwritten Code LOC: {res['handwritten_code_loc']} | Code files: {len(res['files_by_category']['code'])} | Tests: {len(res['files_by_category']['test'])}")
        hf = res["hygiene_findings"]
        print(f"  Hygiene: em_dashes={len(hf['em_dashes'])}, unjustified_ignores={len(hf['unjustified_ignores'])}, debug={len(hf['debug_leftovers'])}, fns>80loc={len(hf['long_functions_gt_80_loc'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
