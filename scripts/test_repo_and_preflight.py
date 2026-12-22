#!/usr/bin/env python3
"""Unit and end-to-end tests for check_repo_hygiene.py and typst_preflight.py."""

from __future__ import annotations

import importlib.util
import json
import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
HYGIENE_SCRIPT = REPO_ROOT / "scripts" / "check_repo_hygiene.py"
PREFLIGHT_SCRIPT = REPO_ROOT / "academic-figures" / "scripts" / "typst_preflight.py"
DECK_CHECK_SCRIPT = REPO_ROOT / "typst-writer" / "scripts" / "typst_deck_check.py"

spec = importlib.util.spec_from_file_location("crh", HYGIENE_SCRIPT)
assert spec and spec.loader
crh = importlib.util.module_from_spec(spec)
spec.loader.exec_module(crh)


class RepoHygieneAndTypstPreflightTest(unittest.TestCase):
    def test_live_repository_passes_hygiene(self) -> None:
        errs = crh.validate_repo(REPO_ROOT)
        self.assertEqual(errs, [], f"Live repo failed hygiene: {errs}")

    def test_catches_frontmatter_emdash_path_and_readme_gaps(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            (root / "README.md").write_text("# test\n\n`good-skill`\n", encoding="utf-8")
            good = root / "good-skill"
            good.mkdir()
            (good / "SKILL.md").write_text(
                "---\nname: good-skill\ndescription: clean description\n---\n\nClean body.\n",
                encoding="utf-8",
            )
            self.assertEqual(crh.validate_repo(root), [])

            bad = root / "bad-skill"
            bad.mkdir()
            bad_home = "/Users/" + "eric/secret"
            bad_dash = "\u2014"
            (bad / "SKILL.md").write_text(
                f"---\nname: bad-skill\n---\nBody {bad_dash} {bad_home}\n",
                encoding="utf-8",
            )
            errs = crh.validate_repo(root)
            joined = "\n".join(errs)
            self.assertIn("frontmatter missing `description`", joined)
            self.assertIn("not listed", joined)
            self.assertIn("U+2014", joined)
            self.assertIn("hardcoded local home path", joined)

    @unittest.skipUnless(
        shutil.which("typst") and shutil.which("uv"),
        "Requires typst and uv for end-to-end PDF/PNG preflight verification",
    )
    def test_typst_preflight_pass_and_fault_detection(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdir = pathlib.Path(td)
            clean_typ = tdir / "clean_fig.typ"
            clean_typ.write_text(
                '#set page(width: 234pt, height: 90pt, margin: 8pt)\n'
                '#set text(font: ("Arial", "Helvetica"), size: 8pt)\n'
                '#rect(width: 100%, height: 100%, stroke: 0.75pt + black, inset: 6pt)[\n'
                '  Encoder -> Decoder routing overview (8 pt Arial)\n'
                ']\n',
                encoding="utf-8",
            )
            p_ok = subprocess.run(
                [
                    "uv",
                    "run",
                    "--no-project",
                    "--with",
                    "pymupdf",
                    "python",
                    "-B",
                    str(PREFLIGHT_SCRIPT),
                    str(clean_typ),
                    "--venue",
                    "icml-single",
                    "--json",
                ],
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(p_ok.returncode, 0, p_ok.stderr or p_ok.stdout)
            meta_ok = json.loads(p_ok.stdout)
            self.assertTrue(meta_ok["ok"])
            self.assertEqual(meta_ok["errors"], 0)
            self.assertTrue(pathlib.Path(meta_ok["png"]).is_file())

            # Faulty figure: 4.5pt font (< 6.5pt floor) + accidental 2-page overflow.
            # Must NOT crash on multi-page PNG export and MUST exit 1 flagging both faults.
            bad_typ = tdir / "faulty_fig.typ"
            bad_typ.write_text(
                '#set page(width: 200pt, height: 60pt, margin: 6pt)\n'
                '#set text(font: ("Arial", "Helvetica"), size: 4.5pt)\n'
                'Tiny label below 6.5 pt floor\n'
                '#pagebreak()\n'
                'Accidental second page overflow\n',
                encoding="utf-8",
            )
            p_bad = subprocess.run(
                [
                    "uv",
                    "run",
                    "--no-project",
                    "--with",
                    "pymupdf",
                    "python",
                    "-B",
                    str(PREFLIGHT_SCRIPT),
                    str(bad_typ),
                    "--venue",
                    "icml-single",
                    "--json",
                ],
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(p_bad.returncode, 1, p_bad.stderr or p_bad.stdout)
            meta_bad = json.loads(p_bad.stdout)
            self.assertFalse(meta_bad["ok"])
            self.assertGreaterEqual(meta_bad["errors"], 3)
            self.assertEqual(len(meta_bad["all_pngs"]), 2)

    @unittest.skipUnless(
        shutil.which("typst") and shutil.which("uv"),
        "Requires typst and uv for multi-page slide contact-sheet verification",
    )
    def test_typst_deck_check_contact_sheet_and_collision_audit(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdir = pathlib.Path(td)
            clean_deck = tdir / "clean_deck.typ"
            clean_deck.write_text(
                '#set page(width: 480pt, height: 270pt, margin: 24pt)\n'
                '#set text(font: ("Arial", "Helvetica"), size: 16pt)\n'
                '= Slide 1: Problem Framing\n\nClean bullet with generous breathing room.\n'
                '#pagebreak()\n'
                '= Slide 2: Experimental Results\n\nSecond slide without overlap.\n',
                encoding="utf-8",
            )
            p_ok = subprocess.run(
                [
                    "uv", "run", "--no-project", "--with", "pymupdf",
                    "python", "-B", str(DECK_CHECK_SCRIPT), str(clean_deck),
                    "--mode", "slides", "--json",
                ],
                capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(p_ok.returncode, 0, p_ok.stderr or p_ok.stdout)
            rep_ok = json.loads(p_ok.stdout)
            self.assertTrue(rep_ok["ok"])
            self.assertEqual(rep_ok["pages"], 2)
            self.assertTrue(pathlib.Path(rep_ok["contact_sheet_png"]).is_file())
            self.assertEqual(rep_ok["zoom_pngs"], [])

            # Faulty deck: colliding text on Slide 2 -> must exit 1, build contact sheet, and auto-zoom Slide 2.
            bad_deck = tdir / "colliding_deck.typ"
            bad_deck.write_text(
                '#set page(width: 480pt, height: 270pt, margin: 24pt)\n'
                '#set text(font: ("Arial", "Helvetica"), size: 16pt)\n'
                '= Slide 1: Clean\n'
                '#pagebreak()\n'
                '#place(top + left, dx: 20pt, dy: 40pt)[Overlapping headline alpha]\n'
                '#place(top + left, dx: 22pt, dy: 41pt)[Colliding headline beta]\n',
                encoding="utf-8",
            )
            p_bad = subprocess.run(
                [
                    "uv", "run", "--no-project", "--with", "pymupdf",
                    "python", "-B", str(DECK_CHECK_SCRIPT), str(bad_deck),
                    "--mode", "slides", "--json",
                ],
                capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(p_bad.returncode, 1, p_bad.stderr or p_bad.stdout)
            rep_bad = json.loads(p_bad.stdout)
            self.assertFalse(rep_bad["ok"])
            self.assertGreaterEqual(rep_bad["errors"], 1)
            self.assertTrue(pathlib.Path(rep_bad["contact_sheet_png"]).is_file())
            self.assertEqual(len(rep_bad["zoom_pngs"]), 1)

    def test_pr_preflight_fast_track_and_risk_detection(self) -> None:
        pr_script = REPO_ROOT / "pr-review-checklist" / "scripts" / "pr_preflight.py"
        spec_pr = importlib.util.spec_from_file_location("prp", pr_script)
        assert spec_pr and spec_pr.loader
        prp = importlib.util.module_from_spec(spec_pr)
        spec_pr.loader.exec_module(prp)

        trivial_diff = (
            "+++ b/src/math_util.py\n"
            "@@ -1,2 +1,4 @@\n"
            "+def clamp_unit(x: float) -> float:\n"
            "+    return max(0.0, min(1.0, x))\n"
            "+++ b/tests/test_math_util.py\n"
            "@@ -1,1 +1,5 @@\n"
            "+def test_clamp(): assert clamp_unit(2.0) == 1.0\n"
        )
        res_fast = prp.analyze_diff_text(trivial_diff)
        self.assertTrue(res_fast["fast_track_eligible"])
        self.assertEqual(res_fast["handwritten_code_loc"], 2)

        risky_diff = (
            "+++ b/src/runner.py\n"
            "@@ -10,1 +10,4 @@\n"
            "+proc = subprocess.run(cmd, shell=True)  # noqa\n"
            "+msg = 'bad \u2014 dash'\n"
        )
        res_risk = prp.analyze_diff_text(risky_diff)
        self.assertFalse(res_risk["fast_track_eligible"])
        self.assertIn("subprocess_or_shell", res_risk["high_risk_touches"])
        self.assertEqual(len(res_risk["hygiene_findings"]["unjustified_ignores"]), 1)
        self.assertEqual(len(res_risk["hygiene_findings"]["em_dashes"]), 1)

    def test_exp_diff_denominator_nan_and_proxy_tagging(self) -> None:
        exp_script = REPO_ROOT / "research-status" / "scripts" / "exp_diff.py"
        spec_ed = importlib.util.spec_from_file_location("expd", exp_script)
        assert spec_ed and spec_ed.loader
        expd = importlib.util.module_from_spec(spec_ed)
        spec_ed.loader.exec_module(expd)

        parent = {"dataset": "ScanNet", "split": "val", "n_samples": 200, "metrics": {"psnr": 28.4, "absrel": 0.092}}
        child_ok = {"dataset": "ScanNet", "split": "val", "n_samples": 200, "metrics": {"psnr": 29.1, "absrel": 0.085}}
        rep_ok = expd.compare_bundles(parent, child_ok)
        self.assertTrue(rep_ok["comparable"])
        self.assertTrue(any(d["diagnostic_proxy_only"] for d in rep_ok["deltas"]))

        child_bad = {"dataset": "ScanNet", "split": "val", "n_samples": 180, "metrics": {"psnr": float("nan")}}
        rep_bad = expd.compare_bundles(parent, child_bad)
        self.assertFalse(rep_bad["comparable"])
        self.assertEqual(len(rep_bad["comparability_mismatches"]), 1)
        self.assertEqual(len(rep_bad["non_finite_alerts"]), 1)

    def test_metrics_digest_cohort_median_and_unavailable_preservation(self) -> None:
        md_script = REPO_ROOT / "growth-eaar" / "scripts" / "metrics_digest.py"
        spec_md = importlib.util.spec_from_file_location("mdig", md_script)
        assert spec_md and spec_md.loader
        mdig = importlib.util.module_from_spec(spec_md)
        spec_md.loader.exec_module(mdig)

        rows = [
            {"系列": "计算数学", "作品编号": "ep21", "平台": "B站", "形式": "长视频", "发布状态": "已发布", "平台稿件编号": "BV1", "实际公开时间": "2026-12-18 19:50"},
            {"系列": "计算数学", "作品编号": "ep22", "平台": "B站", "形式": "长视频", "发布状态": "已发布", "平台稿件编号": "BV2", "实际公开时间": "2026-12-20 19:50"},
            {"系列": "计算数学", "作品编号": "ep23", "平台": "B站", "形式": "长视频", "发布状态": "已发布", "平台稿件编号": "BV3", "实际公开时间": "2026-12-22 19:50"},
        ]
        metrics = {"BV1": {"views": 1000}, "BV2": {"views": 1500}, "BV3": {"views": 2100}}
        res = mdig.compute_eaar_digest(rows, metrics_by_id=metrics, fixed_cost_usd=200.0)
        cohort = res["cohorts"]["B站 · 长视频"]
        self.assertEqual(cohort["trailing_5_median"]["views"], 1500)
        self.assertEqual(cohort["trailing_5_median"]["ctr_pct"], "unavailable")
        self.assertEqual(cohort["latest_vs_trailing_5_median"]["views"], "+40.0%")

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "Requires ffmpeg and ffprobe")
    def test_visual_asset_qc_image_and_copy_gates(self) -> None:
        vq_script = REPO_ROOT / "audience-packaging" / "scripts" / "visual_asset_qc.py"
        spec_vq = importlib.util.spec_from_file_location("vqc", vq_script)
        assert spec_vq and spec_vq.loader
        vqc = importlib.util.module_from_spec(spec_vq)
        spec_vq.loader.exec_module(vqc)

        clean_copy = "# 矩阵特征值为什么会突然失稳\n\n两张图讲清谱半径判据与阻尼收敛边界。\n\n#计算数学 #线性代数 #机器学习\n"
        ok_copy = vqc.audit_copy(clean_copy, "rednote", cover_text="2x2 临界相图")
        self.assertTrue(ok_copy["ok"], ok_copy)

        bad_copy = "# 这是一个远远超过二十个加权字符上限的小红书违规长标题测试案例\n\n正文含禁用符 \u2014 以及本地文件名 final.mp4。\n"
        fail_copy = vqc.audit_copy(bad_copy, "rednote", cover_text="这是一个远远超过二十个加权字符上限的小红书违规长标题测试案例")
        self.assertFalse(fail_copy["ok"])
        self.assertGreaterEqual(len(fail_copy["errors"]), 3)

        with tempfile.TemporaryDirectory() as td:
            img = pathlib.Path(td) / "cover.png"
            subprocess.run(
                [
                    "ffmpeg", "-v", "error", "-y",
                    "-f", "lavfi", "-i", "color=c=0xF6F3EC:s=1280x720:d=1",
                    "-vf", "drawbox=x=240:y=160:w=800:h=360:color=0x191B1F:t=fill",
                    "-frames:v", "1", str(img),
                ],
                check=True, capture_output=True,
            )
            img_ok = vqc.audit_image(img, "youtube-thumb")
            self.assertTrue(img_ok["ok"], img_ok)


if __name__ == "__main__":
    unittest.main()
