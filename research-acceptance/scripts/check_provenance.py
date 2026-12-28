#!/usr/bin/env python3
"""Deterministic structural and cryptographic validator for Git-Native PROVENANCE.json bundles.

Verifies required provenance schema keys (supporting both Git-Native `project_slug` and legacy
`orx_project_id`), strict 7-state `evidence_level` enum, 40-char Git SHA format, execution-vs-evidence
branch/commit immutability (`run_commit != evidence_commit`), optional live Git commit existence
(`--repo`), 64-char SHA-256 artifact digests (with optional disk hash verification), and zero U+2014
em-dashes across `PROVENANCE.json` and any paired Markdown report (`--report`). Python 3.9+ stdlib.
"""

from __future__ import annotations

import argparse
import hashlib
import json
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

    return {
        "ok": len(errors) == 0,
        "path": str(prov_path),
        "evidence_level": ev_level if isinstance(ev_level, str) else "",
        "error_count": len(errors),
        "errors": errors,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("provenance", type=Path, help="Path to PROVENANCE.json")
    ap.add_argument("--repo", type=Path, default=None, help="Optional Git repository root to verify run_commit existence")
    ap.add_argument("--report", type=Path, default=None, help="Optional paired Markdown report to check text hygiene")
    ap.add_argument("--verify-artifact-hashes", action="store_true", help="Recompute SHA-256 on listed local artifact files")
    ap.add_argument("--json", action="store_true", help="Output structured JSON")
    args = ap.parse_args()

    res = validate_provenance(
        args.provenance,
        repo_dir=args.repo,
        report_path=args.report,
        verify_hashes=args.verify_artifact_hashes,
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
