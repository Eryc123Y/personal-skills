#!/usr/bin/env python3
"""Unit tests for check_prerun_gate.py using synthetic fixtures only."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_prerun_gate as cpg


def _valid_plan(archetype: str = "A_mechanism_minimal_repair") -> dict:
    plan = {
        "schema_version": 1,
        "exp_id": "exp-01-routing-probe",
        "parent_exp_id": "root",
        "archetype": archetype,
        "hypothesis": "Zeroing cross-view skip taps removes view-asymmetric depth shift without harming single-view sharpness.",
        "competing_explanation": "Observed shift comes from encoder token normalization rather than decoder skip taps.",
        "discriminating_prediction": "Patching encoder norms leaves shift unchanged while patching skip tap 3 collapses shift >80%.",
        "data_metrics_controls": {
            "split_unit_and_n": "Grouped by physical scene ID, n = 46 pairs.",
            "primary_metrics": ["scale_free_shift_eta", "boundary_f1"],
            "controls": ["frozen_backbone_weights", "matched_input_resolution"],
            "evaluates_or_proposes_ruler": archetype == "B_problem_ruler_baseline",
        },
        "falsification_criteria": "Skip-tap intervention reduces shift by <25% or degrades boundary F1 by >0.03.",
        "decision_map": {
            "if_confirmed": "Proceed to cross-backbone minimal repair verification.",
            "if_refuted": "Record negative result on evidence branch and test encoder hypothesis.",
        },
        "durability_claim": {
            "three_year_replacement_survival": "Isolates an architectural routing bottleneck shared across multi-view DPT decoders independent of model scale.",
            "minimal_intervention_scope": "1-DOF closed-form skip gauge projection with zero added trainable blocks.",
        },
        "stage0_probe": {
            "mode": "frozen_backbone_counterfactual",
            "evidence_path_or_commit": "stage0_summary.json",
            "isolated_mechanism": "Layer-3 skip activation carries 89% of baseline-induced depth drift on synthetic stereo pairs.",
        },
    }
    if archetype == "B_problem_ruler_baseline":
        plan["data_metrics_controls"]["ruler_validation"] = {
            "backbone_independence": "Analytical epipolar geometry + independent optical flow; zero shared weights with generator.",
            "parametric_invariance_test": "Strictly monotonic across 0..8 px synthetic warp jitter; invariant to affine brightness.",
            "external_anchor": "Ray-traced synthetic projective ground truth and offline 2AFC preference archive.",
        }
    return plan


class CheckPrerunGateTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        (self.root / "stage0_summary.json").write_text('{"ok": true}\n', encoding="utf-8")

    def _write_plan(self, obj: dict, name: str = "PRERUN_PLAN.json") -> Path:
        p = self.root / name
        p.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return p

    def test_valid_archetype_a_passes(self) -> None:
        p = self._write_plan(_valid_plan("A_mechanism_minimal_repair"))
        res = cpg.validate_prerun_plan(p, self.root)
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["error_count"], 0)

    def test_valid_archetype_b_ruler_passes(self) -> None:
        p = self._write_plan(_valid_plan("B_problem_ruler_baseline"))
        res = cpg.validate_prerun_plan(p, self.root)
        self.assertTrue(res["ok"], res)

    def test_valid_archetype_d_negative_boundary_passes(self) -> None:
        p = self._write_plan(_valid_plan("D_rigorous_negative_boundary"))
        res = cpg.validate_prerun_plan(p, self.root)
        self.assertTrue(res["ok"], res)

    def test_missing_durability_or_stage0_blocks(self) -> None:
        plan = _valid_plan()
        plan["durability_claim"]["three_year_replacement_survival"] = "   "
        del plan["stage0_probe"]
        p = self._write_plan(plan)
        res = cpg.validate_prerun_plan(p)
        self.assertFalse(res["ok"])
        codes = {e["code"] for e in res["errors"]}
        self.assertIn("FAIL.MISSING_REQUIRED_FIELD", codes)

    def test_archetype_b_missing_ruler_contract_blocks(self) -> None:
        plan = _valid_plan("B_problem_ruler_baseline")
        del plan["data_metrics_controls"]["ruler_validation"]["backbone_independence"]
        p = self._write_plan(plan)
        res = cpg.validate_prerun_plan(p)
        self.assertFalse(res["ok"])
        self.assertTrue(any(e["code"] == "FAIL.MISSING_RULER_CONTRACT" for e in res["errors"]))

    def test_emdash_and_placeholder_and_duplicate_key_and_symlink_block(self) -> None:
        plan = _valid_plan()
        plan["hypothesis"] = "TODO: fill later \u2014 test"
        p = self._write_plan(plan)
        res = cpg.validate_prerun_plan(p)
        self.assertFalse(res["ok"])
        self.assertTrue(any(e["code"] == "FAIL.PLACEHOLDER_OR_EMDASH" for e in res["errors"]))

        dup = self.root / "dup.json"
        dup.write_text('{"exp_id": "a", "exp_id": "b"}\n', encoding="utf-8")
        res_dup = cpg.validate_prerun_plan(dup)
        self.assertFalse(res_dup["ok"])
        self.assertEqual(res_dup["errors"][0]["code"], "FAIL.INVALID_JSON_OR_SYMLINK")

        sym = self.root / "sym_plan.json"
        os.symlink(p, sym)
        res_sym = cpg.validate_prerun_plan(sym)
        self.assertFalse(res_sym["ok"])
        self.assertEqual(res_sym["errors"][0]["code"], "FAIL.INVALID_JSON_OR_SYMLINK")

    def test_repo_commit_verification(self) -> None:
        repo = self.root / "repo"
        repo.mkdir()
        subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.email", "t@example.com"], check=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.name", "Tester"], check=True)
        (repo / "probe.py").write_text("x = 1\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(repo), "add", "probe.py"], check=True)
        subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "Stage 0 probe"], check=True)
        sha = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()

        plan = _valid_plan()
        plan["stage0_probe"]["evidence_path_or_commit"] = sha
        p = self._write_plan(plan)
        self.assertTrue(cpg.validate_prerun_plan(p, repo)["ok"])

        plan["stage0_probe"]["evidence_path_or_commit"] = "f" * 40
        p_bad = self._write_plan(plan, "bad_sha.json")
        res_bad = cpg.validate_prerun_plan(p_bad, repo)
        self.assertFalse(res_bad["ok"])
        self.assertTrue(any(e["code"] == "FAIL.UNVERIFIED_STAGE0_TARGET" for e in res_bad["errors"]))


if __name__ == "__main__":
    unittest.main()
