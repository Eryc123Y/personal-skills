#!/usr/bin/env python3
"""Deterministic structural validator for Git-Native confirmatory PRERUN_PLAN.json files.

Enforces structural completeness, duplicate-key rejection, symlink rejection, strict archetype
and Stage 0 probe enums, ruler validation schema completeness, zero U+2014 em-dashes or unfilled
placeholders, and optional live Git commit / file verification (`--repo`). Python 3.9+ stdlib only.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

VALID_ARCHETYPES = frozenset({
    "A_mechanism_minimal_repair",
    "B_problem_ruler_baseline",
    "C_invariant_bound_consequence",
    "D_rigorous_negative_boundary",
})

VALID_STAGE0_MODES = frozenset({
    "synthetic_controlled",
    "frozen_backbone_counterfactual",
    "analytical_proof_check",
})

SHA40_RE = re.compile(r"^[0-9a-f]{40}$")
PLACEHOLDER_TOKEN_RE = re.compile(r"(?:^|\b)(?:TODO|TBD|FIXME)(?:\b|$)|<fill>|^\s*\.{3,}\s*$")


def _unique_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"duplicate JSON key {k!r}")
        out[k] = v
    return out


def _nonempty_str(val: Any) -> bool:
    return isinstance(val, str) and bool(val.strip())


def _nonempty_str_list(val: Any) -> bool:
    return isinstance(val, list) and len(val) > 0 and all(_nonempty_str(x) for x in val)


def _scan_text_hygiene(obj: Any, path: str, errors: list[dict[str, str]]) -> None:
    if isinstance(obj, str):
        if "\u2014" in obj:
            errors.append({"code": "FAIL.PLACEHOLDER_OR_EMDASH", "field": path, "detail": "contains U+2014 em-dash"})
        if PLACEHOLDER_TOKEN_RE.search(obj):
            errors.append({"code": "FAIL.PLACEHOLDER_OR_EMDASH", "field": path, "detail": "contains unfilled placeholder token"})
    elif isinstance(obj, dict):
        for k, v in obj.items():
            sub = f"{path}.{k}" if path else str(k)
            if "\u2014" in str(k):
                errors.append({"code": "FAIL.PLACEHOLDER_OR_EMDASH", "field": sub, "detail": "key contains U+2014 em-dash"})
            _scan_text_hygiene(v, sub, errors)
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _scan_text_hygiene(item, f"{path}[{idx}]", errors)


def validate_prerun_plan(plan_path: Path, repo_dir: Path | None = None) -> dict[str, Any]:
    errors: list[dict[str, str]] = []

    if plan_path.is_symlink() or not plan_path.is_file():
        errors.append({
            "code": "FAIL.INVALID_JSON_OR_SYMLINK",
            "field": str(plan_path),
            "detail": "file missing or is a symbolic link",
        })
        return {"ok": False, "path": str(plan_path), "errors": errors}

    try:
        raw = plan_path.read_text(encoding="utf-8")
        data = json.loads(raw, object_pairs_hook=_unique_pairs)
    except Exception as exc:
        errors.append({
            "code": "FAIL.INVALID_JSON_OR_SYMLINK",
            "field": str(plan_path),
            "detail": f"JSON parse error: {exc}",
        })
        return {"ok": False, "path": str(plan_path), "errors": errors}

    if not isinstance(data, dict):
        errors.append({
            "code": "FAIL.INVALID_JSON_OR_SYMLINK",
            "field": "$",
            "detail": "root JSON value must be an object",
        })
        return {"ok": False, "path": str(plan_path), "errors": errors}

    _scan_text_hygiene(data, "$", errors)

    for top_str in (
        "exp_id",
        "parent_exp_id",
        "hypothesis",
        "competing_explanation",
        "discriminating_prediction",
        "falsification_criteria",
    ):
        if not _nonempty_str(data.get(top_str)):
            errors.append({
                "code": "FAIL.MISSING_REQUIRED_FIELD",
                "field": top_str,
                "detail": f"{top_str} must be a non-empty string",
            })

    arch = data.get("archetype")
    if not isinstance(arch, str) or arch not in VALID_ARCHETYPES:
        errors.append({
            "code": "FAIL.INVALID_ENUM",
            "field": "archetype",
            "detail": f"archetype must be one of {sorted(VALID_ARCHETYPES)}",
        })

    dmc = data.get("data_metrics_controls")
    if not isinstance(dmc, dict):
        errors.append({
            "code": "FAIL.MISSING_REQUIRED_FIELD",
            "field": "data_metrics_controls",
            "detail": "data_metrics_controls must be an object",
        })
    else:
        if not _nonempty_str(dmc.get("split_unit_and_n")):
            errors.append({
                "code": "FAIL.MISSING_REQUIRED_FIELD",
                "field": "data_metrics_controls.split_unit_and_n",
                "detail": "must specify grouping unit and sample count n",
            })
        if not _nonempty_str_list(dmc.get("primary_metrics")):
            errors.append({
                "code": "FAIL.MISSING_REQUIRED_FIELD",
                "field": "data_metrics_controls.primary_metrics",
                "detail": "must be a non-empty list of metric names",
            })
        if not _nonempty_str_list(dmc.get("controls")):
            errors.append({
                "code": "FAIL.MISSING_REQUIRED_FIELD",
                "field": "data_metrics_controls.controls",
                "detail": "must be a non-empty list of experimental controls",
            })

        needs_ruler = (arch == "B_problem_ruler_baseline") or bool(dmc.get("evaluates_or_proposes_ruler"))
        if needs_ruler:
            rv = dmc.get("ruler_validation")
            if not isinstance(rv, dict):
                errors.append({
                    "code": "FAIL.MISSING_RULER_CONTRACT",
                    "field": "data_metrics_controls.ruler_validation",
                    "detail": "ruler_validation object is required when proposing or evaluating a diagnostic ruler",
                })
            else:
                for rk in ("backbone_independence", "parametric_invariance_test", "external_anchor"):
                    if not _nonempty_str(rv.get(rk)):
                        errors.append({
                            "code": "FAIL.MISSING_RULER_CONTRACT",
                            "field": f"data_metrics_controls.ruler_validation.{rk}",
                            "detail": f"{rk} must be a non-empty string",
                        })

    dmap = data.get("decision_map")
    if not isinstance(dmap, dict):
        errors.append({
            "code": "FAIL.MISSING_REQUIRED_FIELD",
            "field": "decision_map",
            "detail": "decision_map must be an object",
        })
    else:
        for dk in ("if_confirmed", "if_refuted"):
            if not _nonempty_str(dmap.get(dk)):
                errors.append({
                    "code": "FAIL.MISSING_REQUIRED_FIELD",
                    "field": f"decision_map.{dk}",
                    "detail": f"{dk} must be a non-empty string",
                })

    dur = data.get("durability_claim")
    if not isinstance(dur, dict):
        errors.append({
            "code": "FAIL.MISSING_REQUIRED_FIELD",
            "field": "durability_claim",
            "detail": "durability_claim must be an object",
        })
    else:
        for dk in ("three_year_replacement_survival", "minimal_intervention_scope"):
            if not _nonempty_str(dur.get(dk)):
                errors.append({
                    "code": "FAIL.MISSING_REQUIRED_FIELD",
                    "field": f"durability_claim.{dk}",
                    "detail": f"{dk} must be a non-empty string",
                })

    s0 = data.get("stage0_probe")
    if not isinstance(s0, dict):
        errors.append({
            "code": "FAIL.MISSING_REQUIRED_FIELD",
            "field": "stage0_probe",
            "detail": "stage0_probe must be an object",
        })
    else:
        mode = s0.get("mode")
        if not isinstance(mode, str) or mode not in VALID_STAGE0_MODES:
            errors.append({
                "code": "FAIL.INVALID_ENUM",
                "field": "stage0_probe.mode",
                "detail": f"stage0_probe.mode must be one of {sorted(VALID_STAGE0_MODES)}",
            })
        ev_target = s0.get("evidence_path_or_commit")
        if not _nonempty_str(ev_target):
            errors.append({
                "code": "FAIL.MISSING_REQUIRED_FIELD",
                "field": "stage0_probe.evidence_path_or_commit",
                "detail": "evidence_path_or_commit must be a non-empty string",
            })
        if not _nonempty_str(s0.get("isolated_mechanism")):
            errors.append({
                "code": "FAIL.MISSING_REQUIRED_FIELD",
                "field": "stage0_probe.isolated_mechanism",
                "detail": "isolated_mechanism must be a non-empty string",
            })

        if repo_dir is not None and _nonempty_str(ev_target):
            target_s = str(ev_target).strip()
            if SHA40_RE.match(target_s):
                proc = subprocess.run(
                    ["git", "-C", str(repo_dir), "cat-file", "-e", f"{target_s}^{{commit}}"],
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                if proc.returncode != 0:
                    errors.append({
                        "code": "FAIL.UNVERIFIED_STAGE0_TARGET",
                        "field": "stage0_probe.evidence_path_or_commit",
                        "detail": f"commit {target_s} not found in repository {repo_dir}",
                    })
            else:
                cand_a = Path(target_s)
                cand_b = repo_dir / target_s
                if not (cand_a.exists() or cand_b.exists()):
                    errors.append({
                        "code": "FAIL.UNVERIFIED_STAGE0_TARGET",
                        "field": "stage0_probe.evidence_path_or_commit",
                        "detail": f"Stage 0 evidence path {target_s!r} not found locally or under {repo_dir}",
                    })

    return {
        "ok": len(errors) == 0,
        "path": str(plan_path),
        "archetype": arch if isinstance(arch, str) else "",
        "error_count": len(errors),
        "errors": errors,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("plan", type=Path, help="Path to PRERUN_PLAN.json")
    ap.add_argument("--repo", type=Path, default=None, help="Optional Git repository root to verify Stage 0 target")
    ap.add_argument("--json", action="store_true", help="Output structured JSON")
    args = ap.parse_args()

    res = validate_prerun_plan(args.plan, args.repo)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        if res["ok"]:
            print(f"PASS check_prerun_gate archetype={res['archetype']} path={res['path']}")
        else:
            for err in res["errors"]:
                print(f"BLOCK [{err['code']}] {err['field']}: {err['detail']}", file=sys.stderr)
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
