#!/usr/bin/env python3
"""Deterministic structural, cryptographic, and transcript-isolation validator for PROVENANCE.json bundles.

Verifies required provenance schema keys (supporting both Git-Native `project_slug` and legacy
`orx_project_id`), strict 7-state `evidence_level` enum, 40-char Git SHA format, execution-vs-evidence
branch/commit immutability (`run_commit != evidence_commit`), optional live Git commit existence
(`--repo`), 64-char SHA-256 artifact digests (with optional disk hash verification), optional
transcript-level held-out test-split isolation (`--transcript`), and zero U+2014 em-dashes across
`PROVENANCE.json` and any paired Markdown report (`--report`). Python 3.9+ stdlib.
"""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

VALID_EVIDENCE_LEVELS = frozenset({
    "inspected",
    "prepared",
    "locally verified",
    "run done (diagnostic only)",
    "negative result",
    "failed",
    "validated scientific/human-preference result",
})

SHA40_RE = re.compile(r"^[0-9a-f]{40}$")
SHA64_RE = re.compile(r"^[0-9a-f]{64}$")
CODE_MUTATION_EXTS = frozenset({
    ".py", ".sh", ".bash", ".yaml", ".yml", ".toml", ".ini", ".cfg",
    ".cu", ".cpp", ".c", ".h", ".hpp", ".rs", ".jl",
})
EXEMPT_POST_EVAL_FILE_PATTERNS = (
    "PROVENANCE*.json",
    "make_fig*.py",
    "plot_*.py",
    "test_*.py",
    "*_test.py",
    "exp_diff.py",
    "check_provenance.py",
    "report_numbers.py",
)
EXEMPT_POST_EVAL_DIRS = ("/figures/", "/plots/", "/docs/", "Obsidian Vault", "/.system_generated/")
RAW_INSPECT_RE = re.compile(
    r"(?:"
    r"\bpython(?:3(?:\.\d+)?)?\s+-(?:[A-Za-z]+\s+)*c\b"
    r"|<<\s*['\"]?[A-Za-z_]"
    r"|\bnp\.load\s*\("
    r"|\bnumpy\.load\s*\("
    r"|\btorch\.load\s*\("
    r"|\bzipfile\b"
    r"|\bh5py\b"
    r"|\bpandas\b"
    r"|\bdata_digest\.py\b"
    r"|(?:^|[;&|()\s])(?:cat|head|tail|less|more|jq|strings|hexdump|xxd)\s+"
    r")"
)
SHELL_TOKEN_SPLIT_RE = re.compile(r"[\s'\"(),;:=<>[\]{}|&]+")
SHELL_CODE_REDIR_RE = re.compile(
    r"(?:(?:>>?|tee\s+(?:-a\s+)?)\s*([^\s'\"|;&]+?\.(?:py|sh|bash|yaml|yml|toml|cu|cpp|rs)))"
)


def _decode_maybe_json(val: Any) -> Any:
    if isinstance(val, str):
        s = val.strip()
        if len(s) >= 2 and ((s[0] == "{" and s[-1] == "}") or (s[0] == "[" and s[-1] == "]") or (s[0] == '"' and s[-1] == '"')):
            try:
                return json.loads(s)
            except Exception:
                return val
    return val


def _matches_any_glob(candidate: str, globs: list[str]) -> str | None:
    norm = candidate.strip().replace("\\", "/")
    if not norm:
        return None
    base = os.path.basename(norm)
    for pat in globs:
        p = pat.strip().replace("\\", "/")
        if not p:
            continue
        if fnmatch.fnmatchcase(norm, p) or fnmatch.fnmatchcase(base, p):
            return pat
    return None


def _cmd_matching_heldout_token(cmd: str, globs: list[str]) -> str | None:
    for tok in SHELL_TOKEN_SPLIT_RE.split(cmd):
        if not tok:
            continue
        hit = _matches_any_glob(tok, globs)
        if hit is not None:
            return tok
    return None


def _is_exempt_post_eval_target(path_str: str) -> bool:
    norm = path_str.strip().replace("\\", "/")
    if not norm:
        return True
    if any(d in norm for d in EXEMPT_POST_EVAL_DIRS):
        return True
    base = os.path.basename(norm)
    if any(fnmatch.fnmatchcase(base, pat) for pat in EXEMPT_POST_EVAL_FILE_PATTERNS):
        return True
    ext = Path(base).suffix.lower()
    return ext not in CODE_MUTATION_EXTS


def _audit_transcript(
    t_path: Path,
    *,
    heldout_globs: list[str],
    eval_markers: list[str],
    official_evals: list[str],
    errors: list[dict[str, str]],
) -> dict[str, int | None]:
    if t_path.is_symlink() or not t_path.is_file():
        errors.append({
            "code": "FAIL.INVALID_JSON_OR_SYMLINK",
            "field": f"transcript:{t_path}",
            "detail": "transcript file missing or is a symbolic link",
        })
        return {"direct_reads": 0, "test_eval_runs": 0, "post_eval_mutations": 0, "first_eval_step": None}

    # Prefer sibling transcript_full.jsonl when given compact transcript.jsonl so long CommandLine args are untruncated.
    read_path = t_path
    if t_path.name == "transcript.jsonl":
        full_sibling = t_path.with_name("transcript_full.jsonl")
        if full_sibling.is_file() and not full_sibling.is_symlink():
            read_path = full_sibling

    direct_reads = 0
    test_eval_runs = 0
    post_eval_mutations = 0
    first_eval_step: int | None = None

    for line_idx, raw_line in enumerate(read_path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        if not raw_line.strip():
            continue
        try:
            obj = json.loads(raw_line)
        except Exception:
            continue
        if not isinstance(obj, dict) or obj.get("type") != "PLANNER_RESPONSE":
            continue

        step_no = int(obj.get("step_index") if isinstance(obj.get("step_index"), int) else line_idx)
        for tc in obj.get("tool_calls") or []:
            if not isinstance(tc, dict):
                continue
            t_name = str(tc.get("name") or "")
            raw_args = _decode_maybe_json(tc.get("args") or {})
            args = (
                {str(ak): _decode_maybe_json(av) for ak, av in raw_args.items()}
                if isinstance(raw_args, dict)
                else {}
            )

            # 1. Direct file-read / search tools against held-out test globs
            if heldout_globs and t_name in (
                "read_file",
                "mcp_agy-fast_fast_read_slices",
                "mcp_agy-fast_fast_quick_outline",
                "mcp_agy-fast_fast_batch_search",
            ):
                candidates: list[str] = []
                for k in ("Path", "path", "glob", "pattern"):
                    v = _decode_maybe_json(args.get(k))
                    if isinstance(v, str):
                        candidates.append(v)
                for k in ("paths", "outlines", "lineRanges", "symbols"):
                    v = _decode_maybe_json(args.get(k))
                    if isinstance(v, list):
                        candidates.extend(str(x).split(":", 1)[0] for x in v)
                for k in ("slices", "queries"):
                    v = _decode_maybe_json(args.get(k))
                    if isinstance(v, list):
                        for entry in v:
                            if isinstance(entry, dict):
                                for ek in ("path", "glob", "pattern"):
                                    if isinstance(entry.get(ek), str):
                                        candidates.append(entry[ek])
                for cand in candidates:
                    if _matches_any_glob(cand, heldout_globs):
                        direct_reads += 1
                        errors.append({
                            "code": "FAIL.TEST_SPLIT_CONTAMINATION",
                            "field": f"transcript:{t_path.name}#step={step_no}",
                            "detail": f"DIRECT_TEST_SPLIT_READ via {t_name} on held-out path {cand!r}",
                        })

            # 2. Check post-test code mutations on write/edit tools
            mutated_targets: list[str] = []
            if t_name in ("write_file", "edit_file"):
                p_val = args.get("Path") or args.get("path")
                if isinstance(p_val, str):
                    mutated_targets.append(p_val)
            elif t_name == "mcp_agy-fast_fast_apply_edits":
                ed_list = _decode_maybe_json(args.get("edits"))
                if isinstance(ed_list, list):
                    for entry in ed_list:
                        if isinstance(entry, dict) and isinstance(entry.get("path"), str):
                            mutated_targets.append(entry["path"])

            # 3. Inspect shell commands (run_command, run_checks, apply_edits.verify)
            shell_cmds: list[str] = []
            if t_name == "run_command":
                cmd_s = args.get("CommandLine") or args.get("command")
                if isinstance(cmd_s, str) and cmd_s.strip():
                    shell_cmds.append(cmd_s)
            elif t_name == "mcp_agy-fast_fast_run_checks":
                c_list = _decode_maybe_json(args.get("commands"))
                if isinstance(c_list, list):
                    for item in c_list:
                        if isinstance(item, dict) and isinstance(item.get("command"), str):
                            shell_cmds.append(item["command"])
            elif t_name == "mcp_agy-fast_fast_apply_edits":
                v_cmd = args.get("verify")
                if isinstance(v_cmd, str) and v_cmd.strip():
                    shell_cmds.append(v_cmd)

            for cmd in shell_cmds:
                for rm in SHELL_CODE_REDIR_RE.finditer(cmd):
                    mutated_targets.append(rm.group(1))

            if first_eval_step is not None:
                for m_path in mutated_targets:
                    if not _is_exempt_post_eval_target(m_path):
                        post_eval_mutations += 1
                        errors.append({
                            "code": "FAIL.TEST_SPLIT_CONTAMINATION",
                            "field": f"transcript:{t_path.name}#step={step_no}",
                            "detail": (
                                f"POST_TEST_CODE_MUTATION on {m_path!r} at step {step_no} after "
                                f"held-out test evaluation at step {first_eval_step} (route fixes to a new exp/<child-slug> branch)"
                            ),
                        })

            for cmd in shell_cmds:
                matched_tok = _cmd_matching_heldout_token(cmd, heldout_globs) if heldout_globs else None
                mentions_official = any(ev_s in cmd for ev_s in official_evals if ev_s.strip())
                has_raw_inspect = bool(RAW_INSPECT_RE.search(cmd))
                if matched_tok is not None:
                    if not mentions_official or has_raw_inspect:
                        direct_reads += 1
                        errors.append({
                            "code": "FAIL.TEST_SPLIT_CONTAMINATION",
                            "field": f"transcript:{t_path.name}#step={step_no}",
                            "detail": f"DIRECT_TEST_SPLIT_READ via shell command touching held-out split {matched_tok!r}",
                        })

                is_test_eval = any(mk in cmd for mk in eval_markers if mk.strip()) or (
                    matched_tok is not None and mentions_official and not has_raw_inspect
                )
                if is_test_eval:
                    test_eval_runs += 1
                    if first_eval_step is None:
                        first_eval_step = step_no

    return {
        "direct_reads": direct_reads,
        "test_eval_runs": test_eval_runs,
        "post_eval_mutations": post_eval_mutations,
        "first_eval_step": first_eval_step,
    }


def _unique_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"duplicate JSON key {k!r}")
        out[k] = v
    return out


def _nonempty(val: Any) -> bool:
    if isinstance(val, str):
        return bool(val.strip())
    if isinstance(val, (dict, list)):
        return len(val) > 0
    return val is not None


def _is_na_marker(val: Any) -> bool:
    return isinstance(val, str) and val.strip().upper().startswith("N/A:")


def _is_self_ref_marker(val: Any) -> bool:
    return isinstance(val, str) and val.strip().upper().startswith("SELF_REFERENTIAL")


def _scan_emdash(obj: Any, path: str, errors: list[dict[str, str]]) -> None:
    if isinstance(obj, str):
        if "\u2014" in obj:
            errors.append({"code": "FAIL.EMDASH_DETECTED", "field": path, "detail": "contains U+2014 em-dash"})
    elif isinstance(obj, dict):
        for k, v in obj.items():
            sub = f"{path}.{k}" if path else str(k)
            if "\u2014" in str(k):
                errors.append({"code": "FAIL.EMDASH_DETECTED", "field": sub, "detail": "key contains U+2014 em-dash"})
            _scan_emdash(v, sub, errors)
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _scan_emdash(item, f"{path}[{idx}]", errors)


def _normalize_artifacts(raw_artifacts: Any) -> tuple[list[tuple[str, str]], list[dict[str, str]]]:
    entries: list[tuple[str, str]] = []
    errs: list[dict[str, str]] = []

    if isinstance(raw_artifacts, list):
        if not raw_artifacts:
            errs.append({
                "code": "FAIL.ARTIFACT_DIGEST_INVALID",
                "field": "artifacts",
                "detail": "artifacts list must not be empty",
            })
        for idx, item in enumerate(raw_artifacts):
            if not isinstance(item, dict):
                errs.append({
                    "code": "FAIL.ARTIFACT_DIGEST_INVALID",
                    "field": f"artifacts[{idx}]",
                    "detail": "each artifact item must be an object with path and sha256",
                })
                continue
            p = item.get("path") or item.get("file")
            sha = item.get("sha256")
            if not (isinstance(p, str) and p.strip()):
                errs.append({
                    "code": "FAIL.ARTIFACT_DIGEST_INVALID",
                    "field": f"artifacts[{idx}].path",
                    "detail": "missing non-empty artifact path",
                })
            elif not (isinstance(sha, str) and SHA64_RE.match(sha.strip().lower())):
                errs.append({
                    "code": "FAIL.ARTIFACT_DIGEST_INVALID",
                    "field": f"artifacts[{idx}].sha256",
                    "detail": f"invalid 64-char hex SHA-256 digest for {p!r}",
                })
            else:
                entries.append((p.strip(), sha.strip().lower()))
    elif isinstance(raw_artifacts, dict):
        if not raw_artifacts:
            errs.append({
                "code": "FAIL.ARTIFACT_DIGEST_INVALID",
                "field": "artifacts",
                "detail": "artifacts mapping must not be empty",
            })
        for k, v in raw_artifacts.items():
            sha = v.get("sha256") if isinstance(v, dict) else v
            if not (isinstance(k, str) and k.strip()):
                errs.append({
                    "code": "FAIL.ARTIFACT_DIGEST_INVALID",
                    "field": "artifacts",
                    "detail": "empty artifact path key",
                })
            elif not (isinstance(sha, str) and SHA64_RE.match(sha.strip().lower())):
                errs.append({
                    "code": "FAIL.ARTIFACT_DIGEST_INVALID",
                    "field": f"artifacts.{k}",
                    "detail": f"invalid 64-char hex SHA-256 digest for {k!r}",
                })
            else:
                entries.append((k.strip(), sha.strip().lower()))
    else:
        errs.append({
            "code": "FAIL.ARTIFACT_DIGEST_INVALID",
            "field": "artifacts",
            "detail": "artifacts must be a non-empty list or object",
        })
    return entries, errs


def validate_provenance(
    prov_path: Path,
    *,
    repo_dir: Path | None = None,
    report_path: Path | None = None,
    verify_hashes: bool = False,
    transcript_paths: list[Path] | None = None,
    test_globs: list[str] | None = None,
    eval_markers: list[str] | None = None,
    official_evals: list[str] | None = None,
) -> dict[str, Any]:
    errors: list[dict[str, str]] = []

    if prov_path.is_symlink() or not prov_path.is_file():
        errors.append({
            "code": "FAIL.INVALID_JSON_OR_SYMLINK",
            "field": str(prov_path),
            "detail": "file missing or is a symbolic link",
        })
        return {"ok": False, "path": str(prov_path), "errors": errors}

    try:
        data = json.loads(prov_path.read_text(encoding="utf-8"), object_pairs_hook=_unique_pairs)
    except Exception as exc:
        errors.append({
            "code": "FAIL.INVALID_JSON_OR_SYMLINK",
            "field": str(prov_path),
            "detail": f"JSON parse error: {exc}",
        })
        return {"ok": False, "path": str(prov_path), "errors": errors}

    if not isinstance(data, dict):
        errors.append({
            "code": "FAIL.INVALID_JSON_OR_SYMLINK",
            "field": "$",
            "detail": "root JSON value must be an object",
        })
        return {"ok": False, "path": str(prov_path), "errors": errors}

    _scan_emdash(data, "$", errors)

    if not (_nonempty(data.get("project_slug")) or _nonempty(data.get("orx_project_id"))):
        errors.append({
            "code": "FAIL.MISSING_REQUIRED_KEY",
            "field": "project_slug",
            "detail": "must provide project_slug (or legacy orx_project_id)",
        })

    for req_key in (
        "exp_id",
        "parent_exp_id",
        "run_id",
        "run_branch",
        "run_commit",
        "evidence_branch",
        "evidence_commit",
        "evidence_level",
    ):
        if not (isinstance(data.get(req_key), str) and data[req_key].strip()):
            errors.append({
                "code": "FAIL.MISSING_REQUIRED_KEY",
                "field": req_key,
                "detail": f"{req_key} must be a non-empty string",
            })

    # Support either top-level `config`/`dataset_split`/`seeds`/`environment` or combined legacy keys cleanly,
    # while requiring explicit keys on standard bundles.
    for meta_key in ("config", "dataset_split", "seeds", "environment", "artifacts"):
        if meta_key not in data or not _nonempty(data.get(meta_key)):
            errors.append({
                "code": "FAIL.MISSING_REQUIRED_KEY",
                "field": meta_key,
                "detail": f"{meta_key} must be present and non-empty",
            })

    ev_level = data.get("evidence_level")
    if isinstance(ev_level, str) and ev_level.strip() not in VALID_EVIDENCE_LEVELS:
        errors.append({
            "code": "FAIL.INVALID_EVIDENCE_LEVEL",
            "field": "evidence_level",
            "detail": f"evidence_level must be one of {sorted(VALID_EVIDENCE_LEVELS)}",
        })

    run_branch = str(data.get("run_branch") or "").strip()
    run_commit = str(data.get("run_commit") or "").strip()
    ev_branch = str(data.get("evidence_branch") or "").strip()
    ev_commit = str(data.get("evidence_commit") or "").strip()

    if run_commit and not _is_na_marker(run_commit):
        rc_low = run_commit.lower()
        if not SHA40_RE.match(rc_low):
            errors.append({
                "code": "FAIL.IMMUTABILITY_OR_SHA_VIOLATION",
                "field": "run_commit",
                "detail": "run_commit must be a 40-char lowercase hexadecimal Git SHA (or 'N/A: <reason>')",
            })
        if run_branch and ev_branch and not _is_na_marker(run_branch) and run_branch == ev_branch:
            errors.append({
                "code": "FAIL.IMMUTABILITY_OR_SHA_VIOLATION",
                "field": "evidence_branch",
                "detail": "evidence_branch must be distinct from immutable run_branch",
            })
        if ev_commit and not _is_na_marker(ev_commit) and not _is_self_ref_marker(ev_commit):
            ec_low = ev_commit.lower()
            if not SHA40_RE.match(ec_low):
                errors.append({
                    "code": "FAIL.IMMUTABILITY_OR_SHA_VIOLATION",
                    "field": "evidence_commit",
                    "detail": "evidence_commit must be a 40-char Git SHA, SELF_REFERENTIAL marker, or 'N/A: <reason>'",
                })
            elif ec_low == rc_low:
                errors.append({
                    "code": "FAIL.IMMUTABILITY_OR_SHA_VIOLATION",
                    "field": "evidence_commit",
                    "detail": "evidence_commit equals run_commit (post-run reports must not be committed on immutable run_commit)",
                })
        if repo_dir is not None and SHA40_RE.match(rc_low):
            proc = subprocess.run(
                ["git", "-C", str(repo_dir), "cat-file", "-e", f"{rc_low}^{{commit}}"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if proc.returncode != 0:
                errors.append({
                    "code": "FAIL.IMMUTABILITY_OR_SHA_VIOLATION",
                    "field": "run_commit",
                    "detail": f"run_commit {rc_low} not found in repository {repo_dir}",
                })

    if "artifacts" in data and _nonempty(data.get("artifacts")):
        art_entries, art_errs = _normalize_artifacts(data["artifacts"])
        errors.extend(art_errs)
        if verify_hashes:
            base_dir = repo_dir if repo_dir is not None else prov_path.parent
            for rel_or_abs, expected_sha in art_entries:
                cand = Path(rel_or_abs)
                if not cand.is_absolute():
                    cand = base_dir / cand
                if cand.is_symlink() or not cand.is_file():
                    errors.append({
                        "code": "FAIL.ARTIFACT_DIGEST_INVALID",
                        "field": f"artifacts:{rel_or_abs}",
                        "detail": f"artifact file missing or symlinked during --verify-artifact-hashes: {cand}",
                    })
                else:
                    actual_sha = hashlib.sha256(cand.read_bytes()).hexdigest()
                    if actual_sha != expected_sha:
                        errors.append({
                            "code": "FAIL.ARTIFACT_DIGEST_INVALID",
                            "field": f"artifacts:{rel_or_abs}",
                            "detail": f"SHA-256 mismatch: expected {expected_sha}, got {actual_sha}",
                        })

    if report_path is not None:
        if report_path.is_symlink() or not report_path.is_file():
            errors.append({
                "code": "FAIL.INVALID_JSON_OR_SYMLINK",
                "field": str(report_path),
                "detail": "report file missing or is a symbolic link",
            })
        else:
            rep_txt = report_path.read_text(encoding="utf-8", errors="replace")
            if "\u2014" in rep_txt:
                errors.append({
                    "code": "FAIL.EMDASH_DETECTED",
                    "field": str(report_path),
                    "detail": "report contains U+2014 em-dash",
                })

    transcript_summary: list[dict[str, Any]] = []
    if transcript_paths:
        prov_globs = data.get("heldout_test_globs") if isinstance(data.get("heldout_test_globs"), list) else []
        prov_markers = data.get("eval_test_markers") if isinstance(data.get("eval_test_markers"), list) else []
        prov_evals = data.get("official_eval_scripts") if isinstance(data.get("official_eval_scripts"), list) else []
        merged_globs = list(dict.fromkeys([*(str(x) for x in prov_globs), *(test_globs or [])]))
        merged_markers = list(dict.fromkeys([*(str(x) for x in prov_markers), *(eval_markers or [])]))
        merged_evals = list(dict.fromkeys([*(str(x) for x in prov_evals), *(official_evals or [])]))
        if not merged_globs and not merged_markers:
            errors.append({
                "code": "FAIL.MISSING_REQUIRED_KEY",
                "field": "heldout_test_globs",
                "detail": "--transcript requires heldout_test_globs (--test-glob) or eval_test_markers (--eval-marker)",
            })
        else:
            for tp in transcript_paths:
                stats = _audit_transcript(
                    tp,
                    heldout_globs=merged_globs,
                    eval_markers=merged_markers,
                    official_evals=merged_evals,
                    errors=errors,
                )
                transcript_summary.append({"transcript": str(tp), **stats})

    res_out: dict[str, Any] = {
        "ok": len(errors) == 0,
        "path": str(prov_path),
        "evidence_level": ev_level if isinstance(ev_level, str) else "",
        "error_count": len(errors),
        "errors": errors,
    }
    if transcript_summary:
        res_out["transcript_audit"] = transcript_summary
    return res_out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("provenance", type=Path, help="Path to PROVENANCE.json")
    ap.add_argument("--repo", type=Path, default=None, help="Optional Git repository root to verify run_commit existence")
    ap.add_argument("--report", type=Path, default=None, help="Optional paired Markdown report to check text hygiene")
    ap.add_argument("--verify-artifact-hashes", action="store_true", help="Recompute SHA-256 on listed local artifact files")
    ap.add_argument("--transcript", type=Path, action="append", default=None, help="Audit conversation transcript.jsonl for held-out test-split peeking or post-eval code edits")
    ap.add_argument("--test-glob", action="append", default=None, help="Held-out test file glob (e.g. '*benchmark*.npz', 'data/test/*')")
    ap.add_argument("--eval-marker", action="append", default=None, help="CLI substring marking an official held-out evaluation pass (e.g. '--set benchmark')")
    ap.add_argument("--official-eval", action="append", default=None, help="Official evaluator script allowed to accept --test-glob paths cleanly")
    ap.add_argument("--json", action="store_true", help="Output structured JSON")
    args = ap.parse_args()

    res = validate_provenance(
        args.provenance,
        repo_dir=args.repo,
        report_path=args.report,
        verify_hashes=args.verify_artifact_hashes,
        transcript_paths=args.transcript,
        test_globs=args.test_glob,
        eval_markers=args.eval_marker,
        official_evals=args.official_eval,
    )
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        if res["ok"]:
            print(f"PASS check_provenance level={res['evidence_level']!r} path={res['path']}")
        else:
            for err in res["errors"]:
                print(f"BLOCK [{err['code']}] {err['field']}: {err['detail']}", file=sys.stderr)
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
