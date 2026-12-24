#!/usr/bin/env python3
"""Deterministic parent-child experiment metric & provenance differ for 01-research.

Eliminates manual LLM metric transcription, verifies identical sample denominators N,
dataset/split/hardware comparability, detects NaN/Inf values, and enforces the boundary
between diagnostic proxy metrics and human stereo comfort claims.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path
from typing import Any

DIAGNOSTIC_PROXY_TOKENS = (
    "psnr",
    "ssim",
    "lpips",
    "isqoe",
    "siou",
    "met3r",
    "absrel",
    "abs_rel",
    "rmse",
    "delta1",
    "chamfer",
    "fscore",
)
DENOMINATOR_KEYS = ("n", "n_samples", "num_samples", "sample_count", "eval_samples", "total_frames", "num_clips")
META_PARITY_KEYS = ("dataset", "split", "arm", "gpu", "gpu_type", "accelerator", "precision")
CANDIDATE_JSON_NAMES = ("PROVENANCE.json", "metrics.json", "results.json", "summary.json", "eval_results.json")


def _load_run_bundle(target: str) -> dict[str, Any]:
    p = Path(target)
    if p.is_file():
        return json.loads(p.read_text(encoding="utf-8"))
    if p.is_dir():
        merged: dict[str, Any] = {}
        for name in CANDIDATE_JSON_NAMES:
            fp = p / name
            if fp.is_file():
                data = json.loads(fp.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    merged.update(data)
        if not merged:
            raise FileNotFoundError(f"No recognized JSON artifact ({', '.join(CANDIDATE_JSON_NAMES)}) in {p}")
        return merged
    raise FileNotFoundError(f"Experiment artifact path not found: {target}")


def _flatten_metrics(obj: Any, prefix: str = "") -> tuple[dict[str, float], list[str]]:
    nums: dict[str, float] = {}
    non_finite: list[str] = []
    skip_top = {"timestamp", "created_at", "started_at", "finished_at", "pid", "port", "epoch"}
    if isinstance(obj, dict):
        for k, v in obj.items():
            key = f"{prefix}.{k}" if prefix else str(k)
            if not prefix and str(k).lower() in skip_top:
                continue
            if isinstance(v, bool) or v is None:
                continue
            if isinstance(v, (int, float)):
                fv = float(v)
                if not math.isfinite(fv):
                    non_finite.append(f"{key}={v}")
                else:
                    nums[key] = fv
            elif isinstance(v, str) and v.strip().lower() in ("nan", "inf", "-inf", "+inf"):
                non_finite.append(f"{key}={v}")
            elif isinstance(v, (dict, list, tuple)):
                sub_n, sub_nf = _flatten_metrics(v, key)
                nums.update(sub_n)
                non_finite.extend(sub_nf)
    elif isinstance(obj, (list, tuple)):
        for idx, item in enumerate(obj):
            key = f"{prefix}[{idx}]" if prefix else f"[{idx}]"
            if isinstance(item, bool) or item is None:
                continue
            if isinstance(item, (int, float)):
                fv = float(item)
                if not math.isfinite(fv):
                    non_finite.append(f"{key}={item}")
                else:
                    nums[key] = fv
            elif isinstance(item, str) and item.strip().lower() in ("nan", "inf", "-inf", "+inf"):
                non_finite.append(f"{key}={item}")
            elif isinstance(item, (dict, list, tuple)):
                sub_n, sub_nf = _flatten_metrics(item, key)
                nums.update(sub_n)
                non_finite.extend(sub_nf)
    return nums, non_finite


def _extract_key_ci(bundle: dict[str, Any], candidates: tuple[str, ...]) -> dict[str, Any]:
    """Extract all occurrences using full qualified paths so nested fields never collide."""
    found: dict[str, Any] = {}

    def _walk(d: Any, prefix: str = "") -> None:
        if isinstance(d, dict):
            for k, v in d.items():
                kl = str(k).lower()
                qpath = f"{prefix}.{kl}" if prefix else kl
                if kl in candidates and not isinstance(v, (dict, list)):
                    found[qpath] = v
                elif isinstance(v, (dict, list)):
                    _walk(v, qpath)
        elif isinstance(d, list):
            for idx, item in enumerate(d):
                if isinstance(item, (dict, list)):
                    _walk(item, f"{prefix}[{idx}]")

    _walk(bundle)
    return found


def compare_bundles(parent: dict[str, Any], child: dict[str, Any]) -> dict[str, Any]:
    p_nums, p_nf = _flatten_metrics(parent)
    c_nums, c_nf = _flatten_metrics(child)

    p_denoms = _extract_key_ci(parent, DENOMINATOR_KEYS)
    c_denoms = _extract_key_ci(child, DENOMINATOR_KEYS)
    p_meta = _extract_key_ci(parent, META_PARITY_KEYS)
    c_meta = _extract_key_ci(child, META_PARITY_KEYS)

    mismatches: list[str] = []
    # Compare union of denominators so missing denominator on either side is flagged!
    for k in sorted(set(p_denoms) | set(c_denoms)):
        if k not in p_denoms or k not in c_denoms:
            mismatches.append(f"denominator `{k}` missing on one side: parent={p_denoms.get(k)} vs child={c_denoms.get(k)}")
        elif p_denoms[k] != c_denoms[k]:
            mismatches.append(f"denominator `{k}` mismatch: parent={p_denoms[k]} vs child={c_denoms[k]}")
    for k in sorted(set(p_meta) | set(c_meta)):
        if k not in p_meta or k not in c_meta:
            mismatches.append(f"metadata `{k}` missing on one side: parent={p_meta.get(k)} vs child={c_meta.get(k)}")
        elif str(p_meta[k]).strip() != str(c_meta[k]).strip():
            mismatches.append(f"metadata `{k}` mismatch: parent={p_meta[k]} vs child={c_meta[k]}")

    p_seeds = parent.get("seeds") or parent.get("seed")
    c_seeds = child.get("seeds") or child.get("seed")
    if isinstance(p_seeds, list) and isinstance(c_seeds, list) and len(p_seeds) != len(c_seeds):
        mismatches.append(f"seed count mismatch: parent={len(p_seeds)} vs child={len(c_seeds)}")

    shared_keys = sorted(set(p_nums) & set(c_nums))
    deltas: list[dict[str, Any]] = []
    has_proxy = False
    for k in shared_keys:
        leaf = k.split(".")[-1].split("[")[0].lower()
        if leaf in DENOMINATOR_KEYS or leaf == "seed":
            continue
        pv = p_nums[k]
        cv = c_nums[k]
        diff = cv - pv
        rel_pct = (100.0 * diff / abs(pv)) if abs(pv) > 1e-12 else None
        kl = k.lower()
        is_proxy = any(tok in kl for tok in DIAGNOSTIC_PROXY_TOKENS)
        if is_proxy:
            has_proxy = True
        deltas.append(
            {
                "metric": k,
                "parent": round(pv, 6),
                "child": round(cv, 6),
                "delta": round(diff, 6),
                "rel_pct": round(rel_pct, 3) if rel_pct is not None else None,
                "diagnostic_proxy_only": is_proxy,
            }
        )

    if len(deltas) == 0:
        mismatches.append("no_shared_metrics: parent and child have 0 overlapping numeric metrics")

    non_finite_all = [f"parent:{x}" for x in p_nf] + [f"child:{x}" for x in c_nf]
    comparable = (len(mismatches) == 0) and (len(non_finite_all) == 0) and (len(deltas) > 0)

    return {
        "comparable": comparable,
        "comparability_mismatches": mismatches,
        "non_finite_alerts": non_finite_all,
        "denominators": {"parent": p_denoms, "child": c_denoms},
        "context_parity": {"parent": p_meta, "child": c_meta},
        "shared_metric_count": len(deltas),
        "deltas": deltas,
        "scientific_boundary_note": (
            "Engineering diagnostics only: automatic image/geometry proxies never prove human stereo comfort."
            if has_proxy
            else "Verified numerical diff from machine artifacts."
        ),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Deterministic parent-child experiment metric differ.")
    ap.add_argument("parent", nargs="?", help="Parent run JSON file or directory")
    ap.add_argument("child", nargs="?", help="Child run JSON file or directory")
    ap.add_argument("--orx-runs", nargs=2, metavar=("PARENT_RUN_ID", "CHILD_RUN_ID"), help="Fetch read-only via `orx metrics`")
    ap.add_argument("--json", action="store_true", help="Output JSON")
    ap.add_argument("--strict", action="store_true", help="Exit 1 on denominator mismatch or NaN/Inf")
    args = ap.parse_args()

    if args.orx_runs:
        orx_cand = Path.home() / ".local/bin/orx"
        cmd = [str(orx_cand) if orx_cand.is_file() else "orx", "metrics", args.orx_runs[0], args.orx_runs[1], "--json"]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30, check=False)
        if proc.returncode != 0 or not proc.stdout.strip():
            out = {"comparable": False, "status": "unavailable (no Trackio metrics logged)", "stderr": proc.stderr.strip()[:240]}
            print(json.dumps(out, ensure_ascii=False, indent=2))
            return 1 if args.strict else 0
        raw = json.loads(proc.stdout)
        if isinstance(raw, dict):
            p_bundle = raw.get("parent") if isinstance(raw.get("parent"), dict) else {}
            c_bundle = raw.get("child") if isinstance(raw.get("child"), dict) else {}
        elif isinstance(raw, list) and len(raw) >= 2 and isinstance(raw[0], dict) and isinstance(raw[1], dict):
            p_bundle, c_bundle = raw[0], raw[1]
        else:
            out = {"comparable": False, "status": "invalid_orx_metrics_payload", "payload_type": type(raw).__name__}
            print(json.dumps(out, ensure_ascii=False, indent=2))
            return 1 if args.strict else 0
    else:
        if not args.parent or not args.child:
            ap.error("Provide <parent> <child> paths or --orx-runs PARENT_RUN_ID CHILD_RUN_ID")
        p_bundle = _load_run_bundle(args.parent)
        c_bundle = _load_run_bundle(args.child)

    res = compare_bundles(p_bundle, c_bundle)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        verdict = "COMPARABLE_OK" if res["comparable"] else "COMPARABILITY_ALERT"
        print(f"Experiment Diff: {verdict} ({res['shared_metric_count']} shared metrics)")
        for m in res["comparability_mismatches"]:
            print(f"  [MISMATCH] {m}")
        for nf in res["non_finite_alerts"]:
            print(f"  [NON-FINITE] {nf}")
        for d in res["deltas"][:25]:
            tag = " [proxy-only]" if d["diagnostic_proxy_only"] else ""
            pct_s = f" ({d['rel_pct']:+.2f}%)" if d["rel_pct"] is not None else ""
            print(f"  {d['metric']}: {d['parent']} -> {d['child']} (delta {d['delta']:+.6g}{pct_s}){tag}")
        print(f"  Note: {res['scientific_boundary_note']}")

    if args.strict and not res["comparable"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
