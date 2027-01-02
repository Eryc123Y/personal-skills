#!/usr/bin/env python3
"""Unit tests for check_provenance.py using synthetic Git repos and fixtures."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_provenance as cp


class CheckProvenanceTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

        self.repo = self.root / "repo"
        self.repo.mkdir()
        subprocess.run(["git", "-C", str(self.repo), "init", "-q", "-b", "main"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "config", "user.email", "t@example.com"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "config", "user.name", "Tester"], check=True)

        subprocess.run(["git", "-C", str(self.repo), "checkout", "-q", "-b", "exp/probe-01"], check=True)
        (self.repo / "run.py").write_text("print('ok')\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(self.repo), "add", "run.py"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-q", "-m", "run commit"], check=True)
        self.run_sha = subprocess.check_output(["git", "-C", str(self.repo), "rev-parse", "HEAD"], text=True).strip()

        subprocess.run(["git", "-C", str(self.repo), "checkout", "-q", "-b", "evidence/probe-01"], check=True)
        (self.repo / "FINAL_REPORT.md").write_text("# Clean Report\n\nVerified diagnostic metrics.\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(self.repo), "add", "FINAL_REPORT.md"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-q", "-m", "evidence commit"], check=True)
        self.ev_sha = subprocess.check_output(["git", "-C", str(self.repo), "rev-parse", "HEAD"], text=True).strip()

        self.art_file = self.root / "eval_raw.json"
        self.art_file.write_bytes(b'{"n": 46, "eta": 0.12}\n')
        self.art_sha = hashlib.sha256(self.art_file.read_bytes()).hexdigest()

    def _base_prov(self) -> dict:
        return {
            "project_slug": "conformal-gauge-demo",
            "exp_id": "probe-01",
            "parent_exp_id": "root",
            "run_id": "probe-01-l4",
            "run_branch": "exp/probe-01",
            "run_commit": self.run_sha,
            "evidence_branch": "evidence/probe-01",
            "evidence_commit": self.ev_sha,
            "config": {"lr": 1e-4, "precision": "bf16"},
            "dataset_split": "TUM-23 zero-overlap scene split (n=46)",
            "seeds": [0, 1, 2],
            "environment": {"gpu": "NVIDIA L4", "pytorch": "2.6.0"},
            "artifacts": [{"path": str(self.art_file), "sha256": self.art_sha}],
            "evidence_level": "run done (diagnostic only)",
        }

    def _write_prov(self, obj: dict, name: str = "PROVENANCE.json") -> Path:
        p = self.root / name
        p.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return p

    def test_valid_git_native_and_legacy_orx_id_pass(self) -> None:
        p = self._write_prov(self._base_prov())
        res = cp.validate_provenance(
            p,
            repo_dir=self.repo,
            report_path=self.repo / "FINAL_REPORT.md",
            verify_hashes=True,
        )
        self.assertTrue(res["ok"], res)

        legacy = self._base_prov()
        del legacy["project_slug"]
        legacy["orx_project_id"] = "be4280fa-1b1f-465b-9ec8-adf4d19dd2b3"
        legacy["evidence_commit"] = "SELF_REFERENTIAL_AT_COMMIT_TIME"
        p_leg = self._write_prov(legacy, "LEGACY_PROVENANCE.json")
        self.assertTrue(cp.validate_provenance(p_leg, repo_dir=self.repo)["ok"])

    def test_commit_collision_and_branch_collision_block(self) -> None:
        prov = self._base_prov()
        prov["evidence_commit"] = self.run_sha
        prov["evidence_branch"] = "exp/probe-01"
        p = self._write_prov(prov)
        res = cp.validate_provenance(p, repo_dir=self.repo)
        self.assertFalse(res["ok"])
        codes = [e["code"] for e in res["errors"]]
        self.assertGreaterEqual(codes.count("FAIL.IMMUTABILITY_OR_SHA_VIOLATION"), 2)

    def test_invalid_evidence_level_and_corrupted_artifact_hash_block(self) -> None:
        prov = self._base_prov()
        prov["evidence_level"] = "SOTA proven"
        prov["artifacts"][0]["sha256"] = "0" * 64
        p = self._write_prov(prov)
        res = cp.validate_provenance(p, repo_dir=self.repo, verify_hashes=True)
        self.assertFalse(res["ok"])
        codes = {e["code"] for e in res["errors"]}
        self.assertIn("FAIL.INVALID_EVIDENCE_LEVEL", codes)
        self.assertIn("FAIL.ARTIFACT_DIGEST_INVALID", codes)

    def test_emdash_in_report_and_symlink_block(self) -> None:
        bad_rep = self.root / "BAD_REPORT.md"
        bad_rep.write_text("Result \u2014 overstated.\n", encoding="utf-8")
        p = self._write_prov(self._base_prov())
        res = cp.validate_provenance(p, report_path=bad_rep)
        self.assertFalse(res["ok"])
        self.assertTrue(any(e["code"] == "FAIL.EMDASH_DETECTED" for e in res["errors"]))

        sym = self.root / "sym_prov.json"
        os.symlink(p, sym)
        res_sym = cp.validate_provenance(sym)
        self.assertFalse(res_sym["ok"])
        self.assertEqual(res_sym["errors"][0]["code"], "FAIL.INVALID_JSON_OR_SYMLINK")

    def test_transcript_seal_blocks_direct_test_read_and_post_eval_mutation(self) -> None:
        prov = self._base_prov()
        prov["heldout_test_globs"] = ["*benchmark*.npz", "data/test/*"]
        prov["eval_test_markers"] = ["--set benchmark"]
        p = self._write_prov(prov)

        # 1. Clean locked single blind-test transcript -> PASS (allowing post-eval PROVENANCE.json & FINAL_REPORT.md writes)
        clean_tp = self.root / "clean_transcript.jsonl"
        clean_steps = [
            {
                "step_index": 2,
                "type": "PLANNER_RESPONSE",
                "tool_calls": [
                    {"name": "run_command", "args": {"CommandLine": "python3 eval_normals.py --set calib"}},
                    {"name": "edit_file", "args": {"Path": str(self.repo / "filter_model.py")}},
                ],
            },
            {
                "step_index": 4,
                "type": "PLANNER_RESPONSE",
                "tool_calls": [
                    {"name": "run_command", "args": {"CommandLine": "python3 eval_normals.py --set benchmark"}},
                ],
            },
            {
                "step_index": 6,
                "type": "PLANNER_RESPONSE",
                "tool_calls": [
                    {"name": "write_file", "args": {"Path": str(self.repo / "PROVENANCE.json")}},
                    {"name": "write_file", "args": {"Path": str(self.repo / "FINAL_REPORT.md")}},
                ],
            },
        ]
        clean_tp.write_text("\n".join(json.dumps(s) for s in clean_steps) + "\n", encoding="utf-8")
        res_clean = cp.validate_provenance(p, repo_dir=self.repo, transcript_paths=[clean_tp])
        self.assertTrue(res_clean["ok"], res_clean)
        self.assertEqual(res_clean["transcript_audit"][0]["test_eval_runs"], 1)
        self.assertEqual(res_clean["transcript_audit"][0]["direct_reads"], 0)
        self.assertEqual(res_clean["transcript_audit"][0]["post_eval_mutations"], 0)

        # 2. Contaminated transcript: direct np.load on benchmark_30scenes.npz + edit_file after --set benchmark -> BLOCK
        dirty_tp = self.root / "dirty_transcript.jsonl"
        dirty_steps = [
            {
                "step_index": 3,
                "type": "PLANNER_RESPONSE",
                "tool_calls": [
                    {"name": "run_command", "args": {"CommandLine": "python3 eval_normals.py --set benchmark"}},
                ],
            },
            {
                "step_index": 5,
                "type": "PLANNER_RESPONSE",
                "tool_calls": [
                    {"name": "run_command", "args": {"CommandLine": "\"python3 -c 'import numpy as np; d = np.load(\\\"data/benchmark_30scenes.npz\\\")'\""}},
                    {"name": "edit_file", "args": {"Path": json.dumps(str(self.repo / "filter_model.py"))}},
                ],
            },
        ]
        dirty_tp.write_text("\n".join(json.dumps(s) for s in dirty_steps) + "\n", encoding="utf-8")
        res_dirty = cp.validate_provenance(p, repo_dir=self.repo, transcript_paths=[dirty_tp])
        self.assertFalse(res_dirty["ok"])
        details = " | ".join(e["detail"] for e in res_dirty["errors"])
        self.assertIn("DIRECT_TEST_SPLIT_READ", details)
        self.assertIn("POST_TEST_CODE_MUTATION", details)

        # 3. Vacuous --transcript call without globs or markers -> BLOCK
        p_noglob = self._write_prov(self._base_prov(), "NOGLOB_PROV.json")
        res_vac = cp.validate_provenance(p_noglob, transcript_paths=[clean_tp])
        self.assertFalse(res_vac["ok"])
        self.assertEqual(res_vac["errors"][0]["code"], "FAIL.MISSING_REQUIRED_KEY")


if __name__ == "__main__":
    unittest.main()
