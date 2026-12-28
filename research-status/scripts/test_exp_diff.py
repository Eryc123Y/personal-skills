#!/usr/bin/env python3
"""Unit tests for Git-Native exp_diff.py including --git-refs cross-branch comparison."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "exp_diff.py"


class ExpDiffTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def test_git_refs_comparable_and_denominator_drift(self) -> None:
        repo = self.root / "repo"
        repo.mkdir()
        subprocess.run(["git", "-C", str(repo), "init", "-q", "-b", "main"], check=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.email", "t@example.com"], check=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.name", "Tester"], check=True)

        subprocess.run(["git", "-C", str(repo), "checkout", "-q", "-b", "evidence/v1"], check=True)
        (repo / "metrics.json").write_text(
            json.dumps({"dataset": "tum23", "n_samples": 46, "seeds": [0, 1, 2], "psnr": 22.0, "eta": 0.42}),
            encoding="utf-8",
        )
        subprocess.run(["git", "-C", str(repo), "add", "metrics.json"], check=True)
        subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "v1"], check=True)

        subprocess.run(["git", "-C", str(repo), "checkout", "-q", "-b", "evidence/v2"], check=True)
        (repo / "metrics.json").write_text(
            json.dumps({"dataset": "tum23", "n_samples": 46, "seeds": [0, 1, 2], "psnr": 23.5, "eta": 0.11}),
            encoding="utf-8",
        )
        subprocess.run(["git", "-C", str(repo), "commit", "-q", "-am", "v2"], check=True)

        proc_ok = subprocess.run(
            [
                sys.executable,
                "-B",
                str(SCRIPT),
                "--git-refs",
                str(repo),
                "evidence/v1:metrics.json",
                "evidence/v2:metrics.json",
                "--strict",
                "--json",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc_ok.returncode, 0, proc_ok.stderr)
        payload = json.loads(proc_ok.stdout)
        self.assertTrue(payload["comparable"])
        by_m = {d["metric"]: d for d in payload["deltas"]}
        self.assertAlmostEqual(by_m["psnr"]["delta"], 1.5)
        self.assertTrue(by_m["psnr"]["diagnostic_proxy_only"])

        subprocess.run(["git", "-C", str(repo), "checkout", "-q", "-b", "evidence/v3-bad"], check=True)
        (repo / "metrics.json").write_text(
            json.dumps({"dataset": "tum23", "n_samples": 44, "seeds": [0, 1, 2], "psnr": 24.0, "eta": 0.10}),
            encoding="utf-8",
        )
        subprocess.run(["git", "-C", str(repo), "commit", "-q", "-am", "v3 denominator drift"], check=True)

        proc_bad = subprocess.run(
            [
                sys.executable,
                "-B",
                str(SCRIPT),
                "--git-refs",
                str(repo),
                "evidence/v1:metrics.json",
                "evidence/v3-bad:metrics.json",
                "--strict",
                "--json",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc_bad.returncode, 1)
        bad_payload = json.loads(proc_bad.stdout)
        self.assertFalse(bad_payload["comparable"])


if __name__ == "__main__":
    unittest.main()
