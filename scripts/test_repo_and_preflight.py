#!/usr/bin/env python3
"""Unit and end-to-end tests for check_repo_hygiene.py and typst_preflight.py."""

from __future__ import annotations

import importlib.util
import io
import json
import os
import pathlib
import shutil
import socket
import subprocess
import sys
import tarfile
import tempfile
import unittest
import urllib.error
import zipfile

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
HYGIENE_SCRIPT = REPO_ROOT / "scripts" / "check_repo_hygiene.py"
PREFLIGHT_SCRIPT = REPO_ROOT / "academic-figures" / "scripts" / "typst_preflight.py"
DECK_CHECK_SCRIPT = REPO_ROOT / "typst-writer" / "scripts" / "typst_deck_check.py"
FETCH_CFP_SCRIPT = REPO_ROOT / "academic-writing" / "scripts" / "fetch_venue_rules.py"
CHECK_MANUSCRIPT_SCRIPT = REPO_ROOT / "academic-writing" / "scripts" / "check_manuscript.py"
VERIFY_PROOFS_SCRIPT = REPO_ROOT / "academic-writing" / "scripts" / "verify_proofs.py"
EXTRACT_PROTO_SCRIPT = REPO_ROOT / "academic-writing" / "scripts" / "extract_protocol_bindings.py"
LATEX_PREFLIGHT_SCRIPT = REPO_ROOT / "academic-writing" / "scripts" / "latex_pdf_preflight.py"
FIGCHECK_SCRIPT = REPO_ROOT / "academic-figures" / "scripts" / "figcheck.py"
CHECK_FIG_SCRIPTS = REPO_ROOT / "academic-figures" / "scripts" / "check_figure_scripts.py"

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

        # Regression (P0-2): deleting an authorization check must NEVER qualify for fast-track!
        del_auth_diff = (
            "diff --git a/src/auth.py b/src/auth.py\n"
            "--- a/src/auth.py\n"
            "+++ b/src/auth.py\n"
            "@@ -10,2 +10,0 @@\n"
            "-def guard(req):\n"
            "-    authorize(req)\n"
        )
        res_del_auth = prp.analyze_diff_text(del_auth_diff)
        self.assertFalse(res_del_auth["fast_track_eligible"])
        self.assertGreaterEqual(res_del_auth["handwritten_code_loc"], 2)
        self.assertIn("auth_or_permissions", res_del_auth["high_risk_touches"])

        # Regression (P0-2): whole deployment file deletion (`+++ /dev/null`) must be caught!
        del_deploy_diff = (
            "diff --git a/deploy/prod.sh b/deploy/prod.sh\n"
            "deleted file mode 100755\n"
            "--- a/deploy/prod.sh\n"
            "+++ /dev/null\n"
            "@@ -1,2 +0,0 @@\n"
            "-#!/bin/sh\n"
            "-echo deploy\n"
        )
        res_del_deploy = prp.analyze_diff_text(del_deploy_diff)
        self.assertFalse(res_del_deploy["fast_track_eligible"])
        self.assertIn("deploy/prod.sh", res_del_deploy["deleted_files"])
        self.assertIn("deployment_or_ci", res_del_deploy["high_risk_touches"])

        # Empty diff must not silently certify fast-track
        self.assertFalse(prp.analyze_diff_text("")["fast_track_eligible"])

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

        child_bad = {"dataset": "ScanNet", "split": "val", "n_samples": 180, "metrics": {"psnr": float("nan"), "absrel": 0.085}}
        rep_bad = expd.compare_bundles(parent, child_bad)
        self.assertFalse(rep_bad["comparable"])
        self.assertEqual(len(rep_bad["comparability_mismatches"]), 1)
        self.assertEqual(len(rep_bad["non_finite_alerts"]), 1)

        # Regression (P1-4): disjoint bundles with list NaN and missing denominator must NEVER certify comparable=True
        rep_disjoint = expd.compare_bundles({"n": 1}, {"x": ["NaN"]})
        self.assertFalse(rep_disjoint["comparable"])
        self.assertTrue(any("missing on one side" in m for m in rep_disjoint["comparability_mismatches"]))
        self.assertTrue(any("no_shared_metrics" in m for m in rep_disjoint["comparability_mismatches"]))
        self.assertTrue(any("x[0]=NaN" in a for a in rep_disjoint["non_finite_alerts"]))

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

        # Regression (P1-3): sectioned `# 标题\n<actual title>\n\n# 正文\n<body>` must inspect real title, not "标题"
        sectioned_bad = "# 标题\n这是一个超过二十四个中文字符的小红书违规超长标题测试\n\n# 正文\n干货总结。\n\n#数学 #科研 #AI\n"
        res_sec_bad = vqc.audit_copy(sectioned_bad, "rednote")
        self.assertFalse(res_sec_bad["ok"])
        self.assertNotEqual(res_sec_bad["metrics"]["title"], "标题")
        self.assertGreater(res_sec_bad["metrics"]["weighted_title_len"], 20.0)

        sectioned_ok = "# 标题\n矩阵特征值失稳的三个直觉\n\n# 正文\n两张图讲清谱半径判据。\n\n#计算数学 #线性代数 #机器学习\n"
        res_sec_ok = vqc.audit_copy(sectioned_ok, "rednote")
        self.assertTrue(res_sec_ok["ok"], res_sec_ok)
        self.assertEqual(res_sec_ok["metrics"]["title"], "矩阵特征值失稳的三个直觉")

        # Regression (P1-14): check_frames.audit_srt must reject empty SRT files
        cf_script = REPO_ROOT / "manim-video" / "scripts" / "check_frames.py"
        spec_cf = importlib.util.spec_from_file_location("chkf", cf_script)
        assert spec_cf and spec_cf.loader
        chkf = importlib.util.module_from_spec(spec_cf)
        spec_cf.loader.exec_module(chkf)
        with tempfile.TemporaryDirectory() as td_srt:
            empty_srt = pathlib.Path(td_srt) / "empty.srt"
            empty_srt.write_text("\n", encoding="utf-8")
            srt_res = chkf.audit_srt(empty_srt)
            self.assertFalse(srt_res["ok"])
            self.assertIn("srt_empty", " ".join(srt_res["errors"]))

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

    def test_fetch_venue_rules_extraction_and_fallbacks(self) -> None:
        spec_cfp = importlib.util.spec_from_file_location("fvr", FETCH_CFP_SCRIPT)
        assert spec_cfp and spec_cfp.loader
        fvr = importlib.util.module_from_spec(spec_cfp)
        spec_cfp.loader.exec_module(fvr)

        # 1. Clean extraction with English number words + negative-context filtering + 1-hop link follow
        pages = {
            "https://example.conf/Conferences/2027/CallForPapers": (
                200,
                "https://example.conf/Conferences/2027/CallForPapers",
                '<html><title>Conf 2027 CFP</title><body>'
                '<p>All submissions undergo double-blind review. '
                'See <a href="/Conferences/2027/AuthorGuidelines">Author Guidelines</a> for length rules.</p>'
                '</body></html>',
            ),
            "https://example.conf/Conferences/2027/AuthorGuidelines": (
                200,
                "https://example.conf/Conferences/2027/AuthorGuidelines",
                "<html><title>Author Guidelines</title><body>"
                "<p>For the purposes of this policy, a prior publication is a written work longer than four pages.</p>"
                "<p>Papers are limited to eight pages, including figures and tables.</p>"
                "<p>During the camera-ready phase the limit increases to ten pages.</p>"
                "<p>Authors are required to include an Impact Statement and a mandatory LLM Usage Statement.</p>"
                "</body></html>",
            ),
        }

        def mock_ok(url: str, timeout: float):
            if url in pages:
                return pages[url]
            raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)

        res_ok = fvr.fetch_venue_requirements(
            url="https://example.conf/Conferences/2027/CallForPapers",
            fetcher=mock_ok,
        )
        self.assertEqual(res_ok["status"], "ok")
        self.assertFalse(res_ok["agent_fallback_required"])
        self.assertEqual(res_ok["extracted"]["main_page_limit"], 8)
        self.assertTrue(res_ok["extracted"]["double_blind"])
        labels = {s["label"] for s in res_ok["extracted"]["required_sections"]}
        self.assertIn("Impact Statement", labels)
        self.assertIn("LLM Usage Statement", labels)

        # 2. HTTP 403 / 404 failure -> structured fallback_required
        def mock_403(url: str, timeout: float):
            raise urllib.error.HTTPError(url, 403, "Forbidden", {}, None)

        res_403 = fvr.fetch_venue_requirements(venue="aaai", year=2027, fetcher=mock_403)
        self.assertEqual(res_403["status"], "fallback_required")
        self.assertTrue(res_403["agent_fallback_required"])
        self.assertTrue(res_403["suggested_search_queries"])
        self.assertIn("search_web", res_403["fallback_instructions"])

        # 3. JS/anti-bot shell -> fallback_required
        def mock_js(url: str, timeout: float):
            return 200, url, "<html><title>Just a moment...</title><body>Checking your browser. Enable JavaScript.</body></html>"

        res_js = fvr.fetch_venue_requirements(url="https://blocked.conf/cfp", fetcher=mock_js)
        self.assertEqual(res_js["status"], "fallback_required")
        self.assertTrue(res_js["agent_fallback_required"])

        # 4. Partial extraction (anonymity found, page limit missing) -> partial + fallback required
        def mock_partial(url: str, timeout: float):
            body = "<html><title>Partial CFP</title><body><p>" + ("Double-blind reviewing applies to all tracks. " * 10) + "</p></body></html>"
            return 200, url, body

        res_partial = fvr.fetch_venue_requirements(url="https://partial.conf/cfp", fetcher=mock_partial)
        self.assertEqual(res_partial["status"], "partial")
        self.assertTrue(res_partial["agent_fallback_required"])
        self.assertIn("main_page_limit", res_partial["missing_fields"])

    def test_fetch_venue_rules_live_end_to_end(self) -> None:
        try:
            with socket.create_connection(("icml.cc", 443), timeout=3):
                pass
        except OSError:
            self.skipTest("Network unavailable for live CFP end-to-end verification")

        # Live success 1: ICML 2027
        p_icml = subprocess.run(
            [sys.executable, "-B", str(FETCH_CFP_SCRIPT), "--venue", "icml", "--year", "2027", "--json"],
            capture_output=True,
            text=True,
            timeout=25,
        )
        self.assertEqual(p_icml.returncode, 0, p_icml.stderr or p_icml.stdout)
        rep_icml = json.loads(p_icml.stdout)
        self.assertEqual(rep_icml["status"], "ok")
        self.assertFalse(rep_icml["agent_fallback_required"])
        self.assertEqual(rep_icml["extracted"]["main_page_limit"], 8)
        self.assertTrue(rep_icml["extracted"]["double_blind"])
        self.assertTrue(any(s["label"] == "Impact Statement" for s in rep_icml["extracted"]["required_sections"]))

        # Live success 2: CVPR 2027 (verifies English number words + new LLM Usage Statement)
        p_cvpr = subprocess.run(
            [sys.executable, "-B", str(FETCH_CFP_SCRIPT), "--venue", "cvpr", "--year", "2027", "--json"],
            capture_output=True,
            text=True,
            timeout=25,
        )
        self.assertEqual(p_cvpr.returncode, 0, p_cvpr.stderr or p_cvpr.stdout)
        rep_cvpr = json.loads(p_cvpr.stdout)
        self.assertEqual(rep_cvpr["status"], "ok")
        self.assertEqual(rep_cvpr["extracted"]["main_page_limit"], 8)
        self.assertTrue(rep_cvpr["extracted"]["double_blind"])
        self.assertTrue(any(s["label"] == "LLM Usage Statement" for s in rep_cvpr["extracted"]["required_sections"]))

        # Live fallback path: unpublished future year must cleanly return exit 3 + actionable search queries
        p_fb = subprocess.run(
            [sys.executable, "-B", str(FETCH_CFP_SCRIPT), "--venue", "iclr", "--year", "2099", "--json"],
            capture_output=True,
            text=True,
            timeout=25,
        )
        self.assertEqual(p_fb.returncode, 3, p_fb.stderr or p_fb.stdout)
        rep_fb = json.loads(p_fb.stdout)
        self.assertEqual(rep_fb["status"], "fallback_required")
        self.assertTrue(rep_fb["agent_fallback_required"])
        self.assertTrue(rep_fb["suggested_search_queries"])

    def test_check_manuscript_anonymity_rules_json_and_fact_ledger(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdir = pathlib.Path(td)
            rules_ok = tdir / "rules_ok.json"
            rules_ok.write_text(
                json.dumps(
                    {
                        "status": "ok",
                        "agent_fallback_required": False,
                        "extracted": {
                            "main_page_limit": 8,
                            "double_blind": True,
                            "required_sections": [{"label": "Impact Statement", "pattern": "Impact Statement"}],
                        },
                    }
                ),
                encoding="utf-8",
            )
            bib = tdir / "refs.bib"
            bib.write_text("@inproceedings{smith2025,\n  title={Clean Paper},\n  booktitle={ICML},\n  year={2025}\n}\n", encoding="utf-8")

            clean_tex = tdir / "clean.tex"
            clean_tex.write_text(
                "\\begin{abstract}\nOur method achieves 89.2\\% accuracy.\n\\end{abstract}\n"
                "\\section{Introduction}\nWe build on prior work \\citep{smith2025}.\n"
                "Code is at https://anonymous.4open.science/r/demo.\n"
                "\\begin{table}\\begin{tabular}{lr}Ours & 89.2\\%\\\\\\end{tabular}\\label{tab:main}\\end{table}\n"
                "Table~\\ref{tab:main} reports the score.\n"
                "\\section*{Impact Statement}\nSocietal impact discussion.\n",
                encoding="utf-8",
            )
            ledger_ok = tdir / "ledger_ok.json"
            p_ok = subprocess.run(
                [
                    sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT),
                    str(clean_tex), "--bib", str(bib),
                    "--rules-json", str(rules_ok),
                    "--fact-ledger", str(ledger_ok), "--json",
                ],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(p_ok.returncode, 0, p_ok.stderr or p_ok.stdout)
            rep_ok = json.loads(p_ok.stdout)
            self.assertEqual(rep_ok["summary"]["FAIL"], 0)
            self.assertEqual(rep_ok["fact_ledger_summary"]["abstract_values_not_in_tables"], [])

            leaky_tex = tdir / "leaky.tex"
            leaky_tex.write_text(
                "\\begin{abstract}\nOur method reaches 91.4\\% accuracy.\n\\end{abstract}\n"
                "\\section{Introduction}\nCode at https://github.com/realauthor/private-code.\n"
                "\\begin{table}\\begin{tabular}{lr}Ours & 89.2\\%\\\\\\end{tabular}\\label{tab:main}\\end{table}\n"
                "Table~\\ref{tab:main} shows metrics. \\answerTODO{}\n"
                "\\section*{Acknowledgments}\nFunded by NSF grant 12345.\n",
                encoding="utf-8",
            )
            ledger_bad = tdir / "ledger_bad.json"
            p_bad = subprocess.run(
                [
                    sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT),
                    str(leaky_tex), "--bib", str(bib),
                    "--rules-json", str(rules_ok),
                    "--fact-ledger", str(ledger_bad), "--json",
                ],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(p_bad.returncode, 1, p_bad.stderr or p_bad.stdout)
            rep_bad = json.loads(p_bad.stdout)
            rules_hit = {f["rule"] for f in rep_bad["findings"]}
            self.assertIn("ANON.URL", rules_hit)
            self.assertIn("ANON.ACK", rules_hit)
            self.assertIn("PLACEHOLDER", rules_hit)
            self.assertIn("REQ.SECTION", rules_hit)
            self.assertIn("91.4%", rep_bad["fact_ledger_summary"]["abstract_values_not_in_tables"])

            # Chaining a fallback_required rules bundle must emit CFP.FALLBACK warning
            rules_fb = tdir / "rules_fb.json"
            rules_fb.write_text(
                json.dumps(
                    {
                        "status": "fallback_required",
                        "agent_fallback_required": True,
                        "missing_fields": ["main_page_limit", "double_blind"],
                        "suggested_search_queries": ["CONF 2027 call for papers"],
                        "extracted": {"main_page_limit": None, "double_blind": None, "required_sections": []},
                    }
                ),
                encoding="utf-8",
            )
            p_fb = subprocess.run(
                [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(clean_tex), "--bib", str(bib), "--rules-json", str(rules_fb), "--json"],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(p_fb.returncode, 0, p_fb.stderr or p_fb.stdout)
            self.assertIn("CFP.FALLBACK", {f["rule"] for f in json.loads(p_fb.stdout)["findings"]})

    @unittest.skipUnless(
        shutil.which("latexmk") and shutil.which("pdflatex") and shutil.which("uv"),
        "Requires latexmk, pdflatex, and uv for full LaTeX PDF preflight end-to-end verification",
    )
    def test_latex_pdf_preflight_clean_faulty_and_rules_chain(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdir = pathlib.Path(td)
            clean_dir = tdir / "clean_repo"
            clean_dir.mkdir()
            clean_tex = clean_dir / "main.tex"
            para = "Structured stereo evaluation requires balanced layouts and crisp typography across columns. " * 22
            clean_tex.write_text(
                "\\documentclass[twocolumn]{article}\n"
                "\\usepackage[margin=1in]{geometry}\n"
                "\\title{Anonymous Evaluation Draft}\n\\author{Anonymous Authors}\n\\date{}\n"
                "\\begin{document}\n\\maketitle\n"
                "\\section{Introduction}\\label{sec:intro}\n" + para + "\n\n" + para + "\n"
                "\\section{Method}\nAs introduced in Section~\\ref{sec:intro}, " + para + "\n\n" + para + "\n"
                "\\section*{References}\n[1] Clean Reference Entry.\n"
                "\\end{document}\n",
                encoding="utf-8",
            )
            copied_pdf = tdir / "clean_copy.pdf"
            p_ok = subprocess.run(
                [
                    "uv", "run", "--no-project", "--with", "pymupdf", "--with", "pillow",
                    "python", "-B", str(LATEX_PREFLIGHT_SCRIPT), str(clean_tex),
                    "--anonymous", "--page-limit", "2", "--copy-pdf", str(copied_pdf), "--json",
                ],
                capture_output=True, text=True, timeout=90,
            )
            self.assertEqual(p_ok.returncode, 0, p_ok.stderr or p_ok.stdout)
            rep_ok = json.loads(p_ok.stdout)
            self.assertTrue(rep_ok["ok"], rep_ok["findings"])
            # Source repository must remain completely clean (out-of-tree build).
            self.assertEqual(sorted(p.name for p in clean_dir.iterdir()), ["main.tex"])
            self.assertTrue(copied_pdf.is_file())

            # Read-only --skip-compile check against the copied PDF
            p_ro = subprocess.run(
                [
                    "uv", "run", "--no-project", "--with", "pymupdf", "--with", "pillow",
                    "python", "-B", str(LATEX_PREFLIGHT_SCRIPT), str(clean_tex),
                    "--skip-compile", "--pdf", str(copied_pdf), "--anonymous", "--page-limit", "2", "--json",
                ],
                capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(p_ro.returncode, 0, p_ro.stderr or p_ro.stdout)
            self.assertTrue(json.loads(p_ro.stdout)["ok"])

            # Faulty manuscript: undefined ref + severe overfull margin protrusion + anon leaks + page limit exceeded
            bad_dir = tdir / "bad_repo"
            bad_dir.mkdir()
            bad_tex = bad_dir / "main.tex"
            bad_tex.write_text(
                "\\documentclass{article}\n"
                "\\usepackage[margin=1in]{geometry}\n"
                "\\pdfinfo{/Author (Real Author Name)}\n"
                "\\begin{document}\n"
                "\\section{Introduction}\nBroken ref \\ref{sec:does_not_exist}.\n"
                "\\noindent\\hbox to 9in{\\rule{8.8in}{8pt}}\n"
                "Source code: https://github.com/realauthor/secret-repo\n"
                "\\newpage\n"
                "\\section{Second Page}\nMain body spills onto page two.\n"
                "\\section*{Acknowledgments}\nThanks to our university lab.\n"
                "\\end{document}\n",
                encoding="utf-8",
            )
            grid_dir = tdir / "grid_out"
            p_bad = subprocess.run(
                [
                    "uv", "run", "--no-project", "--with", "pymupdf", "--with", "pillow",
                    "python", "-B", str(LATEX_PREFLIGHT_SCRIPT), str(bad_tex),
                    "--anonymous", "--page-limit", "1", "--contact-sheet", str(grid_dir), "--json",
                ],
                capture_output=True, text=True, timeout=90,
            )
            self.assertEqual(p_bad.returncode, 1, p_bad.stderr or p_bad.stdout)
            rep_bad = json.loads(p_bad.stdout)
            self.assertFalse(rep_bad["ok"])
            hit_rules = {f["rule"] for f in rep_bad["findings"]}
            self.assertIn("LOG.UNDEF_REF", hit_rules)
            self.assertIn("LOG.OVERFULL", hit_rules)
            self.assertIn("VIS.D1_MARGIN", hit_rules)
            self.assertIn("PDF.ANON.META", hit_rules)
            self.assertIn("PDF.ANON.URL", hit_rules)
            self.assertIn("PDF.ANON.ACK", hit_rules)
            self.assertIn("PAGE.LIMIT", hit_rules)
            page_lim_finding = next(f for f in rep_bad["findings"] if f["rule"] == "PAGE.LIMIT")
            self.assertIn("2 body line(s)", page_lim_finding["message"])
            self.assertIn("Main body spills onto page two.", page_lim_finding["message"])
            self.assertEqual(rep_bad["pdf_summary"]["page_overflow"]["overflow_body_lines"], 2)
            self.assertGreater(rep_bad["pdf_summary"]["page_overflow"]["overflow_vertical_pt"], 10.0)
            self.assertTrue(pathlib.Path(rep_bad["contact_sheet_png"]).is_file())
            self.assertGreaterEqual(len(rep_bad["zoom_pngs"]), 1)
            self.assertEqual(sorted(p.name for p in bad_dir.iterdir()), ["main.tex"])

    @unittest.skipUnless(
        shutil.which("typst") and shutil.which("uv"),
        "Requires typst and uv for figcheck optical-script, jargon, and density verification",
    )
    def test_figcheck_optical_script_jargon_and_density_gates(self) -> None:
        figcheck_script = REPO_ROOT / "academic-figures" / "scripts" / "figcheck.py"
        with tempfile.TemporaryDirectory() as td:
            tdir = pathlib.Path(td)
            # 1. Clean 8.0pt label with natural 5.6pt subscript ($F_3$) -> 0 errors, optical_script_count >= 1
            sub_typ = tdir / "optical_sub.typ"
            sub_typ.write_text(
                '#set page(width: 234pt, height: 70pt, margin: 8pt)\n'
                '#set text(font: ("Arial", "Helvetica"), size: 8pt)\n'
                'Decoder feature #box[#text(size: 8pt)[F]#sub(size: 5.6pt)[3]] routing delta\n',
                encoding="utf-8",
            )
            p_sub = subprocess.run(
                [
                    "uv", "run", "--no-project", "--with", "pymupdf",
                    "python", "-B", str(PREFLIGHT_SCRIPT), str(sub_typ),
                    "--venue", "icml-single", "--json",
                ],
                capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(p_sub.returncode, 0, p_sub.stderr or p_sub.stdout)
            meta_sub = json.loads(p_sub.stdout)
            self.assertEqual(meta_sub["errors"], 0, meta_sub["findings"])
            self.assertGreaterEqual(meta_sub["optical_script_count"], 1)

            # 2. Jargon + word-overload + standalone tiny 5.5pt tick -> ERROR type + WARN jargon + WARN density
            jargon_typ = tdir / "jargon_dense.typ"
            filler = " ".join(f"Token{i}" for i in range(95))
            jargon_typ.write_text(
                '#set page(width: 234pt, height: 260pt, margin: 8pt)\n'
                '#set text(font: ("Arial", "Helvetica"), size: 8pt)\n'
                f'Raw axis tap_2 from metrics_v2.json {filler}\n\n'
                '#text(size: 5.5pt)[0.5]\n',
                encoding="utf-8",
            )
            p_jarg = subprocess.run(
                [
                    "uv", "run", "--no-project", "--with", "pymupdf",
                    "python", "-B", str(PREFLIGHT_SCRIPT), str(jargon_typ),
                    "--venue", "icml-single", "--json",
                ],
                capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(p_jarg.returncode, 1, p_jarg.stderr or p_jarg.stdout)
            meta_jarg = json.loads(p_jarg.stdout)
            groups = {(f["level"], f["group"]) for f in meta_jarg["findings"]}
            self.assertIn(("ERROR", "type"), groups)
            self.assertIn(("WARN", "jargon"), groups)
            self.assertIn(("WARN", "density"), groups)
            self.assertIn("tap_2", meta_jarg["jargon_hits"])
            self.assertTrue((figcheck_script).is_file())

            # 3. Regression: STIXGeneral serif math mixed with Arial MUST trigger WARN fonts,
            #    while paperfig.apply_publication_style() (Arial + stixsans) passes with 0 warnings.
            p_stix = subprocess.run(
                [
                    "uv", "run", "--no-project", "--with", "matplotlib", "--with", "numpy", "--with", "pymupdf",
                    "python", "-B", "-c",
                    (
                        "import json, sys, pathlib, matplotlib as mpl, matplotlib.pyplot as plt\n"
                        f"sys.path.insert(0, {str(REPO_ROOT / 'academic-figures' / 'scripts')!r})\n"
                        "import figcheck, paperfig as pf\n"
                        f"td = pathlib.Path({str(tdir)!r})\n"
                        "mpl.rcParams.update({'font.family': 'sans-serif', 'font.sans-serif': ['Arial', 'DejaVu Sans'], "
                        "'mathtext.fontset': 'stix', 'pdf.fonttype': 42})\n"
                        "fig, ax = plt.subplots(figsize=(3.25, 1.2))\n"
                        "ax.text(0.1, 0.5, r'Arial label $F_3$ and $\\eta_{\\mathrm{bg}}$', fontsize=8)\n"
                        "ax.axis('off')\n"
                        "bad_pdf = td / 'stix_clash.pdf'\n"
                        "fig.savefig(bad_pdf)\n"
                        "plt.close(fig)\n"
                        "meta_bad, _, _ = figcheck.check(bad_pdf, width=234.0)\n"
                        "pf.apply_publication_style()\n"
                        "fig2, ax2 = plt.subplots(figsize=(3.25, 1.2))\n"
                        "ax2.text(0.1, 0.5, r'Arial label $F_3$ and $\\eta_{\\mathrm{bg}}$', fontsize=8)\n"
                        "ax2.axis('off')\n"
                        "ok_pdf = td / 'stixsans_clean.pdf'\n"
                        "fig2.savefig(ok_pdf)\n"
                        "plt.close(fig2)\n"
                        "meta_ok, _, _ = figcheck.check(ok_pdf, width=234.0)\n"
                        "print(json.dumps({'bad_warnings': meta_bad['warnings'], 'bad_findings': meta_bad['findings'], "
                        "'ok_warnings': meta_ok['warnings']}))\n"
                    ),
                ],
                capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(p_stix.returncode, 0, p_stix.stderr or p_stix.stdout)
            rep_stix = json.loads(p_stix.stdout.strip().splitlines()[-1])
            self.assertGreaterEqual(rep_stix["bad_warnings"], 1, rep_stix)
            self.assertTrue(any("STIXSerif" in f["message"] for f in rep_stix["bad_findings"]), rep_stix)
            self.assertEqual(rep_stix["ok_warnings"], 0, rep_stix)

            # 4. Standalone TikZ preflight (1bp exact PDF width + helvet/newtxsf) & Decimal --data proofreader
            tikz_preflight_script = REPO_ROOT / "academic-figures" / "scripts" / "tikz_preflight.py"
            if shutil.which("pdflatex"):
                data_json = tdir / "metrics.json"
                data_json.write_text(json.dumps({"eta_share": 0.9052, "p_holm": 1.2e-4}), encoding="utf-8")
                clean_tik = tdir / "clean_arch.tex"
                clean_tik.write_text(
                    "\\documentclass[tikz,border=0pt]{standalone}\n"
                    "\\usepackage[T1]{fontenc}\n"
                    "\\usepackage[scaled=0.92]{helvet}\n"
                    "\\renewcommand{\\familydefault}{\\sfdefault}\n"
                    "\\usepackage{amsmath}\n"
                    "\\usepackage{newtxsf}\n"
                    "\\usetikzlibrary{arrows.meta}\n"
                    "\\begin{document}\n"
                    "\\begin{tikzpicture}[x=1bp,y=1bp,>=Latex]\n"
                    "  \\useasboundingbox (0,0) rectangle (234bp,90bp);\n"
                    "  \\draw[line width=0.75pt] (6,8) rectangle (228,82);\n"
                    "  \\node[font=\\sffamily\\fontsize{8}{9.5}\\selectfont] at (117,54) {Tap $F_3$ share 90.5\\%};\n"
                    "  \\node[font=\\sffamily\\fontsize{7.5}{9}\\selectfont] at (117,28) {$p_{\\mathrm{H}} = 1.2\\text{e-}4$};\n"
                    "\\end{tikzpicture}\n"
                    "\\end{document}\n",
                    encoding="utf-8",
                )
                p_tik = subprocess.run(
                    [
                        "uv", "run", "--no-project", "--with", "pymupdf",
                        "python", "-B", str(tikz_preflight_script), str(clean_tik),
                        "--venue", "icml-single", "--json",
                    ],
                    capture_output=True, text=True, timeout=60,
                )
                self.assertEqual(p_tik.returncode, 0, p_tik.stderr or p_tik.stdout)
                meta_tik = json.loads(p_tik.stdout)
                self.assertEqual(meta_tik["errors"], 0, meta_tik["findings"])
                self.assertEqual(meta_tik["warnings"], 0, meta_tik["findings"])

                # Verify --data passes on matched 90.5% / 1.2e-4 and flags stray fabricated 88.4%
                p_data_ok = subprocess.run(
                    [
                        "uv", "run", "--no-project", "--with", "pymupdf",
                        "python", "-B", str(figcheck_script), str(tdir / "clean_arch.pdf"),
                        "--venue", "icml-single", "--data", str(data_json),
                        "--expect-terms", "Tap,90.5%", "--json",
                    ],
                    capture_output=True, text=True, timeout=30,
                )
                meta_dok = json.loads(p_data_ok.stdout)
                self.assertEqual(meta_dok["warnings"], 0, meta_dok["findings"])

                wrong_json = tdir / "wrong.json"
                wrong_json.write_text(json.dumps({"eta_share": 0.712}), encoding="utf-8")
                p_data_bad = subprocess.run(
                    [
                        "uv", "run", "--no-project", "--with", "pymupdf",
                        "python", "-B", str(figcheck_script), str(tdir / "clean_arch.pdf"),
                        "--venue", "icml-single", "--data", str(wrong_json),
                        "--expect-terms", "MissingModule", "--json",
                    ],
                    capture_output=True, text=True, timeout=30,
                )
                meta_dbad = json.loads(p_data_bad.stdout)
                bad_groups = {(f["level"], f["group"]) for f in meta_dbad["findings"]}
                self.assertIn(("WARN", "provenance"), bad_groups)
                self.assertIn(("WARN", "coverage"), bad_groups)

                # 5. Anti-UI-slop hard ERRORs: border-left colored callout bars, chromatic brackets, and colored text abuse
                slop_tik = tdir / "slop_ui.tex"
                slop_tik.write_text(
                    "\\documentclass[tikz,border=0pt]{standalone}\n"
                    "\\usepackage[T1]{fontenc}\n"
                    "\\usepackage[scaled=0.92]{helvet}\n"
                    "\\renewcommand{\\familydefault}{\\sfdefault}\n"
                    "\\definecolor{cB}{HTML}{0072B2}\n"
                    "\\definecolor{cO}{HTML}{D55E00}\n"
                    "\\definecolor{cG}{HTML}{009E73}\n"
                    "\\begin{document}\n"
                    "\\begin{tikzpicture}[x=1bp,y=1bp]\n"
                    "  \\useasboundingbox (0,0) rectangle (234bp,110bp);\n"
                    "  \\draw[draw=cB, line width=1.9pt] (10,72) -- (10,96);\n"
                    "  \\node[anchor=west, text=cB, font=\\sffamily\\fontsize{8}{9}\\selectfont] at (14,88) {Blue callout title};\n"
                    "  \\node[anchor=west, text=cG, font=\\sffamily\\fontsize{7.5}{9}\\selectfont] at (14,76) {Green sublabel};\n"
                    "  \\draw[draw=cO, line width=0.9pt] (12,56) -- (9,56) -- (9,32) -- (12,32);\n"
                    "  \\node[anchor=west, text=cO, font=\\sffamily\\fontsize{8}{9}\\selectfont] at (15,48) {Orange group};\n"
                    "  \\node[anchor=west, text=cB, font=\\sffamily\\fontsize{7.5}{9}\\selectfont] at (15,36) {Fourth colored line};\n"
                    "\\end{tikzpicture}\n"
                    "\\end{document}\n",
                    encoding="utf-8",
                )
                p_slop = subprocess.run(
                    [
                        "uv", "run", "--no-project", "--with", "pymupdf",
                        "python", "-B", str(tikz_preflight_script), str(slop_tik),
                        "--venue", "icml-single", "--json",
                    ],
                    capture_output=True, text=True, timeout=60,
                )
                self.assertEqual(p_slop.returncode, 1, p_slop.stderr or p_slop.stdout)
                meta_slop = json.loads(p_slop.stdout)
                slop_groups = {(f["level"], f["group"]) for f in meta_slop["findings"]}
                self.assertIn(("ERROR", "ink"), slop_groups, meta_slop["findings"])
                self.assertIn(("ERROR", "slop"), slop_groups, meta_slop["findings"])
                self.assertGreaterEqual(meta_slop["callout_stripes"], 1)
                self.assertGreaterEqual(meta_slop["chromatic_brackets"], 1)

    def test_zero_factual_error_anti_recurrence_gates(self) -> None:
        """Verify --anon-bundle, --protocol-spec, LOG.FLOAT_TOO_LARGE, VIS.FOOTER_OVERLAP, and figcheck --scale."""
        with tempfile.TemporaryDirectory() as td:
            tdir = pathlib.Path(td)
            bib = tdir / "refs.bib"
            bib.write_text("@inproceedings{a2026,\n  title={Paper},\n  booktitle={ICML},\n  year={2026}\n}\n", encoding="utf-8")
            tex = tdir / "main.tex"
            tex.write_text(
                "\\begin{abstract}\nClean abstract.\n\\end{abstract}\n"
                "\\section{Method}\nRatios flag $|T_k|>5$ blowups \\citep{a2026}.\n",
                encoding="utf-8",
            )
            spec_json = tdir / "protocol_spec.json"
            spec_json.write_text(
                json.dumps(
                    {
                        "required_patterns": [{"pattern": r"\|T_k\|\s*\{?>\}?\s*2", "description": "|T_k|>2"}],
                        "forbidden_patterns": [{"pattern": r"\|T_k\|\s*\{?>\}?\s*5", "description": "stale |T_k|>5"}],
                    }
                ),
                encoding="utf-8",
            )
            anon_dir = tdir / "anon_pkg"
            (anon_dir / "__pycache__").mkdir(parents=True)
            fake_home = ("/Us" + "ers/alice/repo/mod.py").encode("utf-8")
            (anon_dir / "__pycache__" / "mod.cpython-312.pyc").write_bytes(b"\x00\x01" + fake_home)

            p_chk = subprocess.run(
                [
                    sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT),
                    str(tex), "--bib", str(bib),
                    "--protocol-spec", str(spec_json),
                    "--anon-bundle", str(anon_dir), "--json",
                ],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(p_chk.returncode, 1, p_chk.stderr or p_chk.stdout)
            rep_chk = json.loads(p_chk.stdout)
            rules_hit = {f["rule"] for f in rep_chk["findings"]}
            self.assertIn("PROTO.MISSING", rules_hit)
            self.assertIn("PROTO.MISMATCH", rules_hit)
            self.assertIn("ANON.CACHE", rules_hit)
            self.assertIn("ANON.HOST_PATH", rules_hit)

            if shutil.which("uv"):
                fake_log = tdir / "float.log"
                fake_log.write_text("LaTeX Warning: Float too large for page by 35.37pt on input line 512.\n", encoding="utf-8")
                p_lp = subprocess.run(
                    [
                        "uv", "run", "--no-project", "--with", "pymupdf", "--with", "pillow",
                        "python", "-B", "-c",
                        (
                            "import importlib.util, json, pathlib, sys\n"
                            f"spec = importlib.util.spec_from_file_location('lpp', {str(LATEX_PREFLIGHT_SCRIPT)!r})\n"
                            "lpp = importlib.util.module_from_spec(spec); sys.modules['lpp'] = lpp; spec.loader.exec_module(lpp)\n"
                            f"lsum, lfinds = lpp.summarize_latex_log(pathlib.Path({str(fake_log)!r}))\n"
                            "ok_sub = bool(lpp.VENUE_SUBJECT_ALLOW_RE.search('Proceedings of the International Conference on Machine Learning 2027'))\n"
                            "print(json.dumps({'cnt': lsum['float_too_large_count'], 'rules': [f.rule for f in lfinds], 'ok_sub': ok_sub}))\n"
                        ),
                    ],
                    capture_output=True, text=True, timeout=30,
                )
                self.assertEqual(p_lp.returncode, 0, p_lp.stderr or p_lp.stdout)
                rep_lp = json.loads(p_lp.stdout.strip().splitlines()[-1])
                self.assertEqual(rep_lp["cnt"], 1)
                self.assertIn("LOG.FLOAT_TOO_LARGE", rep_lp["rules"])
                self.assertTrue(rep_lp["ok_sub"])

            if shutil.which("typst") and shutil.which("uv"):
                figcheck_script = REPO_ROOT / "academic-figures" / "scripts" / "figcheck.py"
                borderline_typ = tdir / "scale_check.typ"
                borderline_typ.write_text(
                    '#set page(width: 486pt, height: 80pt, margin: 8pt)\n'
                    '#set text(font: ("Arial", "Helvetica"), size: 6.6pt)\n'
                    'Label that shrinks below 6.5 pt when scaled by 0.92x in LaTeX\n',
                    encoding="utf-8",
                )
                subprocess.run(["typst", "compile", str(borderline_typ), str(tdir / "scale_check.pdf")], check=True, timeout=30)
                p_sc1 = subprocess.run(
                    ["uv", "run", "--no-project", "--with", "pymupdf", "python", "-B", str(figcheck_script), str(tdir / "scale_check.pdf"), "--venue", "icml-double", "--scale", "1.0", "--json"],
                    capture_output=True, text=True, timeout=30,
                )
                p_sc92 = subprocess.run(
                    ["uv", "run", "--no-project", "--with", "pymupdf", "python", "-B", str(figcheck_script), str(tdir / "scale_check.pdf"), "--venue", "icml-double", "--scale", "0.92", "--json"],
                    capture_output=True, text=True, timeout=30,
                )
                self.assertEqual(p_sc1.returncode, 0)
                self.assertEqual(p_sc92.returncode, 1)

    def test_protocol_spec_schema_non_vacuous_v1_and_code_bindings(self) -> None:
        """Verify Gap 1: PROTO.SCHEMA, PROTO.EMPTY, protocol-spec-v1 checks, and AST code_bindings."""
        with tempfile.TemporaryDirectory() as td:
            tdir = pathlib.Path(td)
            bib = tdir / "refs.bib"
            bib.write_text("@inproceedings{a2026,\n  title={Paper},\n  booktitle={ICML},\n  year={2026}\n}\n", encoding="utf-8")
            tex = tdir / "main.tex"
            tex.write_text(
                "\\begin{abstract}\nClean abstract.\n\\end{abstract}\n"
                "\\section{Method}\nThreshold $|T_k|{>}2$ and $\\ge 0.02\\max(\\mathrm{IQR}, 10^{-5})$ \\citep{a2026}.\n"
                "Line break before comment \\\\% |T_k|{>}5 ignored comment\n",
                encoding="utf-8",
            )
            scorer_py = tdir / "scorer.py"
            scorer_py.write_text(
                "DEFAULT_CONTROL_TOL = 1e-5\n"
                "FLAG_BOOL = True\n"
                "VALID_DIRS = frozenset({'small_to_wide', 'wide_to_small'})\n"
                "def check(x):\n"
                "    return abs(x) > 2\n",
                encoding="utf-8",
            )

            # 1. Empty spec must FAIL with PROTO.EMPTY (never vacuously pass!)
            empty_spec = tdir / "empty.json"
            empty_spec.write_text("{}", encoding="utf-8")
            p_emp = subprocess.run(
                [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(tex), "--bib", str(bib), "--protocol-spec", str(empty_spec), "--json"],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(p_emp.returncode, 1)
            rep_emp = json.loads(p_emp.stdout)
            self.assertIn("PROTO.EMPTY", {f["rule"] for f in rep_emp["findings"]})
            self.assertEqual(rep_emp["protocol_spec_assertions"], 0)

            # 2. Malformed schema (unknown top key + invalid regex) must FAIL with PROTO.SCHEMA
            bad_schema = tdir / "bad_schema.json"
            bad_schema.write_text(
                json.dumps({"bogus_key": 1, "checks": [{"name": "bad", "must_contain_regex": "[unclosed"}]}),
                encoding="utf-8",
            )
            p_sch = subprocess.run(
                [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(tex), "--bib", str(bib), "--protocol-spec", str(bad_schema), "--json"],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(p_sch.returncode, 1)
            self.assertIn("PROTO.SCHEMA", {f["rule"] for f in json.loads(p_sch.stdout)["findings"]})

            # 3. Valid v1 checks + AST code_bindings PASS (also verifies \\% comment stripping)
            good_spec = tdir / "good_spec.json"
            good_spec.write_text(
                json.dumps(
                    {
                        "schema": "protocol-spec-v1",
                        "description": "Test spec",
                        "checks": [
                            {"name": "tk", "must_contain": "|T_k|{>}2", "must_not_contain": ["|T_k|{>}5"]},
                            {"name": "iqr", "must_contain_regex": r"\\ge\s*0\.02\\max\(\\mathrm\{IQR\},\s*10\^\{-5\}\)", "must_not_contain_regex": r"> 0\.02\\mathrm\{IQR\}"},
                        ],
                        "code_bindings": [
                            {"name": "tol", "file": "scorer.py", "ast_const": "DEFAULT_CONTROL_TOL", "equals": 1e-5},
                            {"name": "flag", "file": "scorer.py", "ast_const": "FLAG_BOOL", "equals": True},
                            {"name": "dirs", "file": "scorer.py", "ast_const": "VALID_DIRS", "equals": ["small_to_wide", "wide_to_small"]},
                            {"name": "ineq", "file": "scorer.py", "must_contain": "abs(x) > 2"},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            p_ok = subprocess.run(
                [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(tex), "--bib", str(bib), "--protocol-spec", str(good_spec), "--json"],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(p_ok.returncode, 0, p_ok.stderr or p_ok.stdout)
            rep_ok = json.loads(p_ok.stdout)
            self.assertEqual(rep_ok["summary"]["FAIL"], 0)
            self.assertEqual(rep_ok["protocol_spec_assertions"], 8)

            # 4. Code drift (changed constant + bool vs int mismatch True vs 1) -> PROTO.CODE_DRIFT
            drift_spec = tdir / "drift_spec.json"
            drift_spec.write_text(
                json.dumps(
                    {
                        "schema": "protocol-spec-v1",
                        "code_bindings": [
                            {"name": "tol", "file": "scorer.py", "ast_const": "DEFAULT_CONTROL_TOL", "equals": 1e-4},
                            {"name": "bool_strict", "file": "scorer.py", "ast_const": "FLAG_BOOL", "equals": 1},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            p_dr = subprocess.run(
                [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(tex), "--bib", str(bib), "--protocol-spec", str(drift_spec), "--json"],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(p_dr.returncode, 1)
            dr_findings = json.loads(p_dr.stdout)["findings"]
            self.assertEqual(sum(1 for f in dr_findings if f["rule"] == "PROTO.CODE_DRIFT"), 2)

            # 5. Standalone extract_protocol_bindings.py extract + --verify round-trip
            ext_out = tdir / "extracted.json"
            p_ext = subprocess.run(
                [sys.executable, "-B", str(EXTRACT_PROTO_SCRIPT), str(scorer_py), "--rel-to", str(tdir), "--out", str(ext_out)],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(p_ext.returncode, 0, p_ext.stderr)
            p_ver = subprocess.run(
                [sys.executable, "-B", str(EXTRACT_PROTO_SCRIPT), "--verify", str(ext_out)],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(p_ver.returncode, 0, p_ver.stdout)
            self.assertTrue(json.loads(p_ver.stdout)["ok"])

    def test_anon_bundle_live_test_count_readme_and_nested_archive_leaks(self) -> None:
        """Verify Gap 4: ANON.TEST_COUNT_DRIFT (with macros), ANON.README_PATH_MISSING, and nested zip/tar leaks."""
        with tempfile.TemporaryDirectory() as td:
            tdir = pathlib.Path(td)
            bib = tdir / "refs.bib"
            bib.write_text("@inproceedings{a2026,\n  title={Paper},\n  booktitle={ICML},\n  year={2026}\n}\n", encoding="utf-8")
            macros = tdir / "macros.tex"
            macros.write_text("\\newcommand{\\ValScorerTests}{23}\n", encoding="utf-8")
            tex = tdir / "main.tex"
            tex.write_text(
                "\\input{macros}\n"
                "\\begin{abstract}\nClean abstract.\n\\end{abstract}\n"
                "\\section{Repro}\nRunning \\texttt{python3 -B -m unittest discover -s scorer -p \"test\\_*.py\" -v} "
                "(\\ValScorerTests{}/\\ValScorerTests{} passing) verifies tables \\citep{a2026}.\n",
                encoding="utf-8",
            )

            # Build clean bundle with 23 tests in scorer/test_scorer.py and valid README paths
            bundle = tdir / "anon_ok"
            (bundle / "scorer").mkdir(parents=True)
            (bundle / "data").mkdir(parents=True)
            (bundle / "geometry").mkdir()
            (bundle / "geometry/test_shapes.py").write_text("def test_area(): pass\n", encoding="utf-8")
            tests_23 = "import unittest\nclass T(unittest.TestCase):\n" + "".join(
                f"    def test_case_{i}(self): pass\n" for i in range(23)
            )
            (bundle / "scorer" / "test_scorer.py").write_text(tests_23, encoding="utf-8")
            (bundle / "scorer" / "run.py").write_text("print('ok')\n", encoding="utf-8")
            (bundle / "data" / "ex.json").write_text("{}\n", encoding="utf-8")
            (bundle / "README.md").write_text(
                "# Bundle\n1/1 geometry tests passed\n"
                "```bash\n"
                "python3 -B -m unittest discover -s scorer -p \"test_*.py\" -v\n"
                "python3 -B scorer/run.py data/ex.json\n"
                "```\n"
                "- `scorer/test_scorer.py`: regression tests (`23/23` passing).\n",
                encoding="utf-8",
            )

            p_ok = subprocess.run(
                [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(tex), "--bib", str(bib), "--anon-bundle", str(bundle), "--json"],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(p_ok.returncode, 0, p_ok.stderr or p_ok.stdout)
            self.assertEqual(json.loads(p_ok.stdout)["summary"]["FAIL"], 0)

            # Fault injection: add a 24th test method (Round-16 drift 23/23 vs 24), break a README path, and add nested .tar.gz with host path
            (bundle / "scorer" / "test_scorer.py").write_text(
                tests_23 + "    def test_case_23(self): pass\n",
                encoding="utf-8",
            )
            (bundle / "README.md").write_text(
                "# Bundle\n2/2 geometry tests passed\npython3 -B scorer/missing_script.py data/missing.json\n"
                "- `scorer/test_scorer.py`: (`23/23` tests).\n",
                encoding="utf-8",
            )
            nested_tar = bundle / "data" / "nested.tar.gz"
            with tarfile.open(nested_tar, "w:gz") as tf:
                payload = ("path = '/Us" + "ers/leaked/project/a.py'\n").encode("utf-8")
                ti = tarfile.TarInfo("inner/leak.txt")
                ti.size = len(payload)
                tf.addfile(ti, io.BytesIO(payload))

            p_bad = subprocess.run(
                [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(tex), "--bib", str(bib), "--anon-bundle", str(bundle), "--json"],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(p_bad.returncode, 1)
            hit_rules = {f["rule"] for f in json.loads(p_bad.stdout)["findings"]}
            self.assertIn("ANON.TEST_COUNT_DRIFT", hit_rules)
            self.assertTrue(any("geometry" in f["message"] for f in json.loads(p_bad.stdout)["findings"]
                                if f["rule"] == "ANON.TEST_COUNT_DRIFT"))
            self.assertIn("ANON.README_PATH_MISSING", hit_rules)
            self.assertIn("ANON.HOST_PATH", hit_rules)

    def test_check_figure_scripts_ast_linter(self) -> None:
        """Verify Gap 3: FIG.HARDCODED_DIR, FIG.CROSS_ARM_TEXT, FIG.BYTECACHE, and escape hatches."""
        with tempfile.TemporaryDirectory() as td:
            tdir = pathlib.Path(td)
            bad_py = tdir / "make_fig_bad.py"
            bad_py.write_text(
                "import subprocess, sys\n"
                "def plot(ax, eta_f4, ord_f3):\n"
                "    ax.text(0.1, 0.2, 'fwd')\n"
                "    lbl = f'$F_4$ {eta_f4:.3f}; ord {100 * ord_f3:.1f}%'\n"
                "    lbl2 = f'$F_4$ score {ord_f3:.2f}'\n"
                "    subprocess.run([sys.executable, 'helper.py'])\n"
                "    return lbl, lbl2\n",
                encoding="utf-8",
            )
            p_bad = subprocess.run(
                [sys.executable, "-B", str(CHECK_FIG_SCRIPTS), str(bad_py), "--json"],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(p_bad.returncode, 1)
            rep_bad = json.loads(p_bad.stdout)
            rules_bad = [f["rule"] for f in rep_bad["findings"]]
            self.assertIn("FIG.HARDCODED_DIR", rules_bad)
            self.assertGreaterEqual(rules_bad.count("FIG.CROSS_ARM_TEXT"), 2)
            self.assertIn("FIG.BYTECACHE", rules_bad)

            good_py = tdir / "make_fig_good.py"
            good_py.write_text(
                "import subprocess, sys\n"
                "def plot(ax, arm_f4, eta_f3, eta_f4, dir_tag):\n"
                "    ax.text(0.1, 0.2, dir_tag)\n"
                "    ax.set_title('Panel (fwd)')  # figlint: allow-direction-literal\n"
                "    lbl = f\"$F_4$ {arm_f4['eta']:.3f}; ord {100 * arm_f4['ord']:.1f}%\"\n"
                "    delta = f'Delta {eta_f3 - eta_f4:+.2f}'\n"
                "    both = f'$F_3$={eta_f3:.2f}, $F_4$={eta_f4:.2f}'\n"
                "    subprocess.run([sys.executable, '-B', 'helper.py'])\n"
                "    return lbl, delta, both\n",
                encoding="utf-8",
            )
            p_ok = subprocess.run(
                [sys.executable, "-B", str(CHECK_FIG_SCRIPTS), str(good_py), "--json"],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(p_ok.returncode, 0, p_ok.stdout)
            self.assertTrue(json.loads(p_ok.stdout)["ok"])

    @unittest.skipUnless(
        shutil.which("typst") and shutil.which("uv") and shutil.which("latexmk") and shutil.which("pdflatex"),
        "Requires typst, uv, latexmk, and pdflatex for figcheck --manuscript and VIS.TINY_TEXT tests",
    )
    def test_figcheck_manuscript_autoscale_and_pdf_tiny_text(self) -> None:
        """Verify Gap 2: figcheck --manuscript automatic scale extraction and VIS.TINY_TEXT in latex_pdf_preflight."""
        with tempfile.TemporaryDirectory() as td:
            tdir = pathlib.Path(td)
            figs = tdir / "figures"
            figs.mkdir()

            # Build a 486pt vector PDF with 6.7pt text (passes at 1.0x, fails at 0.92x -> 6.16pt < 6.5pt)
            border_typ = figs / "border.typ"
            border_typ.write_text(
                '#set page(width: 486pt, height: 80pt, margin: 8pt)\n'
                '#set text(font: ("Arial", "Helvetica"), size: 6.7pt)\n'
                'Vector label that shrinks below 6.5pt when included at 0.92 textwidth\n',
                encoding="utf-8",
            )
            subprocess.run(["typst", "compile", str(border_typ), str(figs / "border.pdf")], check=True, timeout=30)

            # Build a 486pt vector PDF with 8.0pt text (passes even at 0.85x -> 6.8pt >= 6.5pt)
            clean_typ = figs / "clean.typ"
            clean_typ.write_text(
                '#set page(width: 486pt, height: 80pt, margin: 8pt)\n'
                '#set text(font: ("Arial", "Helvetica"), size: 8.0pt)\n'
                'Comfortable label that remains legible when scaled to 0.85 textwidth\n',
                encoding="utf-8",
            )
            subprocess.run(["typst", "compile", str(clean_typ), str(figs / "clean.pdf")], check=True, timeout=30)

            ms_fail = tdir / "ms_fail.tex"
            ms_fail.write_text(
                "\\begin{figure*}\n"
                "  \\includegraphics[width=0.92\\textwidth]{figures/border.pdf}\n"
                "\\end{figure*}\n",
                encoding="utf-8",
            )
            p_mf = subprocess.run(
                ["uv", "run", "--no-project", "--with", "pymupdf", "python", "-B", str(FIGCHECK_SCRIPT), "--manuscript", str(ms_fail), "--venue", "icml", "--json"],
                capture_output=True, text=True, timeout=45,
            )
            self.assertEqual(p_mf.returncode, 1, p_mf.stdout)
            rep_mf = json.loads(p_mf.stdout)
            self.assertAlmostEqual(rep_mf["figures_audited"][0]["computed_scale"], 0.92, places=2)
            self.assertGreaterEqual(rep_mf["total_errors"], 1)

            ms_ok = tdir / "ms_ok.tex"
            ms_ok.write_text(
                "\\begin{figure*}\n"
                "  \\resizebox{0.85\\textwidth}{!}{\\includegraphics{figures/clean.pdf}}\n"
                "\\end{figure*}\n",
                encoding="utf-8",
            )
            p_mo = subprocess.run(
                ["uv", "run", "--no-project", "--with", "pymupdf", "python", "-B", str(FIGCHECK_SCRIPT), "--manuscript", str(ms_ok), "--venue", "icml", "--json"],
                capture_output=True, text=True, timeout=45,
            )
            self.assertEqual(p_mo.returncode, 0, p_mo.stdout)
            rep_mo = json.loads(p_mo.stdout)
            self.assertAlmostEqual(rep_mo["figures_audited"][0]["computed_scale"], 0.85, places=2)
            self.assertEqual(rep_mo["total_errors"], 0)

            for venue, width in (("neurips", 396), ("cvpr", 495), ("iclr", 396), ("ieee", 515.5)):
                with self.subTest(venue=venue):
                    cmd = p_mo.args.copy()
                    cmd[cmd.index("icml")] = venue
                    cmd.extend(["--floor", "5.0"])
                    run = subprocess.run(cmd, capture_output=True, text=True, timeout=45)
                    self.assertEqual(run.returncode, 0, run.stderr or run.stdout)
                    figure = json.loads(run.stdout)["figures_audited"][0]
                    self.assertAlmostEqual(figure["computed_scale"], 0.85 * width / 486, places=3)

            # Verify VIS.TINY_TEXT in latex_pdf_preflight when embedding an over-shrunk vector figure (~3.8pt)
            tiny_dir = tdir / "tiny_ms"
            tiny_dir.mkdir()
            shutil.copy2(figs / "border.pdf", tiny_dir / "border.pdf")
            tiny_tex = tiny_dir / "main.tex"
            tiny_tex.write_text(
                "\\documentclass{article}\n"
                "\\usepackage[margin=1in]{geometry}\n"
                "\\usepackage{graphicx}\n"
                "\\begin{document}\n"
                "\\section{Results}\n"
                "\\includegraphics[width=0.55\\textwidth]{border.pdf}\n"
                "\\end{document}\n",
                encoding="utf-8",
            )
            p_tt = subprocess.run(
                [
                    "uv", "run", "--no-project", "--with", "pymupdf", "--with", "pillow",
                    "python", "-B", str(LATEX_PREFLIGHT_SCRIPT), str(tiny_tex), "--json",
                ],
                capture_output=True, text=True, timeout=90,
            )
            self.assertEqual(p_tt.returncode, 1, p_tt.stderr or p_tt.stdout)
            rep_tt = json.loads(p_tt.stdout)
            self.assertIn("VIS.TINY_TEXT", {f["rule"] for f in rep_tt["findings"]})

    def test_round1_adversarial_regressions(self) -> None:
        """Regression suite covering every Round 1 Carbon + Astra adversarial counterexample."""
        with tempfile.TemporaryDirectory() as td:
            tdir = pathlib.Path(td)
            bib = tdir / "refs.bib"
            bib.write_text("@inproceedings{a2026,\n  title={Paper},\n  booktitle={ICML},\n  year={2026}\n}\n", encoding="utf-8")

            # 1. C4 + M15 + M16 + M17 + M18 + M19: Duplicate ZIP member, corrupt/truncated archives,
            #    wrapper dir with dir entry, escaping symlink, .npz magic archive, missing suite, ./missing.py
            tex_c = tdir / "main_c.tex"
            tex_c.write_text(
                "\\begin{abstract}\nClean.\n\\end{abstract}\n"
                "\\section{S}\n%\\begin{verbatim}\nEm-dash leak \u2014 here.\n"
                "See \\href{https://example.com/a%20b}{demo} and https://github.com/real/repo.\n"
                "Running \\texttt{python3 -B -m unittest discover -s scorer -p \"test\\_*.py\" -v} (99/99 passing).\n"
                "Partial 1/2 runner tests passed \\citep{a2026}.\n",
                encoding="utf-8",
            )
            # Duplicate ZIP member: leak in first entry, clean in second -> MUST FAIL ANON.BUNDLE + ANON.HOST_PATH
            dup_zip = tdir / "dup.zip"
            with zipfile.ZipFile(dup_zip, "w") as zf:
                zf.writestr("root/", "")
                zf.writestr("root/x.txt", ("/Us" + "ers/alice/secret.py").encode("utf-8"))
                zf.writestr("root/x.txt", b"clean second copy")
                zf.writestr("root/README.md", "python3 ./missing.py\n[Doc](missing_doc.md)\n")
                zf.writestr("root/runner/test_r.py", "def test_a(): pass\ndef test_b(): pass\n")
            p_dup = subprocess.run(
                [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(tex_c), "--bib", str(bib), "--anonymous", "--anon-bundle", str(dup_zip), "--json"],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(p_dup.returncode, 1)
            rep_dup = json.loads(p_dup.stdout)
            rules_dup = {f["rule"] for f in rep_dup["findings"]}
            self.assertIn("F.2", rules_dup, "Commented \\begin{verbatim} must not hide em-dash")
            self.assertIn("ANON.URL", rules_dup, "\\href{%20} must not truncate line before GitHub URL")
            self.assertIn("ANON.BUNDLE", rules_dup, "Duplicate ZIP member must fail")
            self.assertIn("ANON.HOST_PATH", rules_dup, "Leak in first duplicate ZIP member must be scanned")
            self.assertIn("ANON.README_PATH_MISSING", rules_dup, "Wrapper root/ must not disable README checks")
            self.assertIn("ANON.TEST_COUNT_DRIFT", rules_dup, "Missing claimed suite scorer must fail")
            # Legitimate partial 1/2 runner tests when 2 methods exist must NOT trigger drift for runner
            runner_drifts = [f for f in rep_dup["findings"] if f["rule"] == "ANON.TEST_COUNT_DRIFT" and "runner" in f["message"]]
            self.assertEqual(runner_drifts, [])

            # Corrupt ZIP + truncated .tar.gz + magic .npz zip leak -> ALL must fail closed
            bad_zip = tdir / "corrupt.zip"
            bad_zip.write_bytes(b"PK\x03\x04corrupted_not_valid_zip")
            bad_tgz = tdir / "trunc.tar.gz"
            bad_tgz.write_bytes(b"\x1f\x8b\x08\x00truncated_gzip")
            npz_outer = tdir / "with_npz.zip"
            inner_buf = io.BytesIO()
            with zipfile.ZipFile(inner_buf, "w") as izf:
                izf.writestr("meta.txt", b"C:\\Users\\Alice Smith\\data.npy")
            with zipfile.ZipFile(npz_outer, "w") as ozf:
                ozf.writestr("weights.npz", inner_buf.getvalue())
                ozf.writestr("sub\\.git\\config", b"ok")
            for bpath, exp_rule in ((bad_zip, "ANON.BUNDLE"), (bad_tgz, "ANON.BUNDLE"), (npz_outer, "ANON.HOST_PATH")):
                pb = subprocess.run(
                    [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(tex_c), "--bib", str(bib), "--anon-bundle", str(bpath), "--json"],
                    capture_output=True, text=True, timeout=30,
                )
                self.assertEqual(pb.returncode, 1, bpath)
                rh = {f["rule"] for f in json.loads(pb.stdout)["findings"]}
                self.assertIn(exp_rule, rh, (bpath, rh))
                if bpath == npz_outer:
                    self.assertIn("ANON.CACHE", rh)

            # 2. M11 + M12 + M13 + Carbon #6/#7: vacuous schema/regex, reassigned const, comment-only snippet,
            #    bad tolerances (bool/str/null), large int precision, EOL % continuation
            tex_p = tdir / "main_p.tex"
            tex_p.write_text(
                "\\begin{abstract}\nClean.\n\\end{abstract}\n"
                "\\section{M}\nSplit token $|T_k|%\n{>}5$ \\citep{a2026}.\n",
                encoding="utf-8",
            )
            py_m = tdir / "mod.py"
            py_m.write_text(
                "NUM = 2\nNUM += 5\nBIG = 9007199254740992\nSET_V = {2, 10}\n"
                "def f(x):\n    return abs(x) >= 2  # abs(x) > 2\n",
                encoding="utf-8",
            )
            bad_proto = tdir / "bad_proto.json"
            bad_proto.write_text(
                json.dumps(
                    {
                        "schema": "v99",
                        "checks": [
                            {"name": "vac", "must_contain_regex": ".*"},
                            {"name": "eol_split", "must_not_contain": "|T_k|{>}5"},
                        ],
                        "code_bindings": [
                            {"name": "reassigned", "file": "mod.py", "ast_const": "NUM", "equals": 2},
                            {"name": "bad_tol", "file": "mod.py", "ast_const": "BIG", "equals": 100, "rel_tol": True},
                            {"name": "null_tol", "file": "mod.py", "ast_const": "BIG", "equals": 9007199254740993, "abs_tol": None},
                            {"name": "big_int", "file": "mod.py", "ast_const": "BIG", "equals": 9007199254740993, "rel_tol": 0.0, "abs_tol": 0.0},
                            {"name": "comment_only", "file": "mod.py", "must_contain": "abs(x) > 2"},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            pp = subprocess.run(
                [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(tex_p), "--bib", str(bib), "--protocol-spec", str(bad_proto), "--json"],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(pp.returncode, 1)
            pf_list = json.loads(pp.stdout)["findings"]
            pf_rules = [f["rule"] for f in pf_list]
            self.assertIn("PROTO.SCHEMA", pf_rules)
            self.assertIn("PROTO.MISMATCH", pf_rules, "EOL % token split must still match must_not_contain")
            self.assertGreaterEqual(pf_rules.count("PROTO.CODE_DRIFT"), 3, pf_list)

            # Set order-independent equality + exact pass
            ok_set_spec = tdir / "ok_set.json"
            ok_set_spec.write_text(
                json.dumps(
                    {
                        "schema": "protocol-spec-v1",
                        "code_bindings": [
                            {"name": "set_ok", "file": "mod.py", "ast_const": "SET_V", "equals": [10, 2]},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            pv = subprocess.run(
                [sys.executable, "-B", str(EXTRACT_PROTO_SCRIPT), "--verify", str(ok_set_spec)],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(pv.returncode, 0, pv.stdout)
            self.assertTrue(json.loads(pv.stdout)["ok"])

            # Vacuous standalone --verify (only file, no assertion) MUST FAIL
            vac_bind = tdir / "vac_bind.json"
            vac_bind.write_text(json.dumps({"schema": "protocol-spec-v1", "code_bindings": [{"file": "mod.py"}]}), encoding="utf-8")
            pvv = subprocess.run(
                [sys.executable, "-B", str(EXTRACT_PROTO_SCRIPT), "--verify", str(vac_bind)],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(pvv.returncode, 1)

            # 3. M22 + M23 + N1 + Carbon #11: check_figure_scripts adversarial cases
            adv_fig = tdir / "adv_fig.py"
            adv_fig.write_text(
                "import subprocess as sp\n"
                "def unused():\n"
                "    import os\n"
                "    os.environ['PYTHONDONTWRITEBYTECODE'] = '1'\n"
                "def plot(ax, eta_f3, eta_f4, data):\n"
                "    a = f'F3 {eta_f4:.2f} F4 {eta_f3:.2f}'\n"
                "    b = f\"F4 {data.get('ord_f3'):.2f}\"\n"
                "    ax.plot([0, 1], [0, 1], label='fwd')\n"
                "    ax.set_xticklabels(['rev', 'fwd'])\n"
                "    sp.run(['python', 'helper.py', '-B'])\n"
                "    sp.run(args=['uv', 'run', 'python', 'helper.py'])\n"
                "    return a, b\n",
                encoding="utf-8",
            )
            p_af = subprocess.run(
                [sys.executable, "-B", str(CHECK_FIG_SCRIPTS), str(adv_fig), "--json"],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(p_af.returncode, 1)
            af_rules = [f["rule"] for f in json.loads(p_af.stdout)["findings"]]
            self.assertGreaterEqual(af_rules.count("FIG.CROSS_ARM_TEXT"), 2, af_rules)
            self.assertGreaterEqual(af_rules.count("FIG.HARDCODED_DIR"), 2, af_rules)
            self.assertGreaterEqual(af_rules.count("FIG.BYTECACHE"), 2, af_rules)

            # Clean script with print/assert, Rev. 2, Macro F1, python -IB -> MUST PASS
            clean_fig = tdir / "clean_fig.py"
            clean_fig.write_text(
                "import subprocess\n"
                "def plot(ax, eta_f3, eta_f4, f1_score, score_arm_a):\n"
                "    print(f'{eta_f3} {eta_f4}')\n"
                "    assert True, f'{eta_f3} vs {eta_f4}'\n"
                "    ax.set_title('Rev. 2 Benchmark')\n"
                "    lbl = f'Macro F1: {f1_score:.2f} ({score_arm_a:.2f})'\n"
                "    subprocess.run(['python3', '-IB', 'helper.py'])\n"
                "    return lbl\n",
                encoding="utf-8",
            )
            p_cf = subprocess.run(
                [sys.executable, "-B", str(CHECK_FIG_SCRIPTS), str(clean_fig), "--json"],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(p_cf.returncode, 0, p_cf.stdout)

            # 4. M20 + M21: figcheck --manuscript (braced width, minipage \textwidth, \scalebox, multi-image \resizebox)
            #    and VIS.TINY_TEXT (isolated 4pt X / 0 / fwd beside 10pt text)
            if shutil.which("uv"):
                p_geom = subprocess.run(
                    [
                        "uv", "run", "--no-project", "--with", "pymupdf", "--with", "pillow",
                        "python", "-B", "-c",
                        (
                            "import importlib.util, json, pathlib, sys, pymupdf\n"
                            f"sys.path.insert(0, {str(REPO_ROOT / 'academic-figures' / 'scripts')!r})\n"
                            "import figcheck\n"
                            f"td = pathlib.Path({str(tdir)!r})\n"
                            "doc = pymupdf.open(); pg = doc.new_page(width=234, height=100)\n"
                            "pg.insert_text((10, 40), 'Legible', fontsize=10, fontname='helv')\n"
                            "pdf_p = td / 'unit.pdf'; doc.save(pdf_p); doc.close()\n"
                            "tex_f = td / 'scales.tex'\n"
                            "tex_f.write_text("
                            "'\\\\includegraphics[width={.5\\\\linewidth}]{unit.pdf}\\n'"
                            "'\\\\begin{minipage}{0.5\\\\columnwidth}\\\\includegraphics[width=\\\\textwidth]{unit.pdf}\\\\end{minipage}\\n'"
                            "'\\\\scalebox{0.3}{\\\\includegraphics{unit.pdf}}\\n'"
                            "'\\\\resizebox{\\\\columnwidth}{!}{\\\\includegraphics{unit.pdf}\\\\includegraphics{unit.pdf}}\\n'"
                            "'\\\\begin{verbatim}\\\\includegraphics{ghost.pdf}\\\\end{verbatim}\\n')\n"
                            "rep = figcheck.audit_manuscript_figures(tex_f, col_width=234.0, text_width=486.0)\n"
                            "scales = [f['computed_scale'] for f in rep['figures_audited']]\n"
                            # Test VIS.TINY_TEXT on isolated 4pt 'X', '0', and 4pt 'fwd' beside unrelated 10pt text
                            f"spec = importlib.util.spec_from_file_location('lpp', {str(LATEX_PREFLIGHT_SCRIPT)!r})\n"
                            "lpp = importlib.util.module_from_spec(spec); sys.modules['lpp'] = lpp; spec.loader.exec_module(lpp)\n"
                            "d2 = pymupdf.open(); p2 = d2.new_page(width=300, height=200)\n"
                            "p2.insert_text((20, 40), 'X', fontsize=4.0, fontname='helv')\n"
                            "p2.insert_text((20, 80), '0', fontsize=4.0, fontname='helv')\n"
                            "p2.insert_text((20, 120), 'Normal', fontsize=10.0, fontname='helv')\n"
                            "p2.insert_text((62, 120), 'fwd', fontsize=4.0, fontname='helv')\n"
                            "hf, hw = lpp._tiny_rendered_text_samples(p2, min_font_pt=5.5)\n"
                            "d2.close()\n"
                            "print(json.dumps({'scales': scales, 'missing': len(rep['missing_figures']), 'tiny_fail': [t for _, t in hf]}))\n"
                        ),
                    ],
                    capture_output=True, text=True, timeout=45,
                )
                self.assertEqual(p_geom.returncode, 0, p_geom.stderr or p_geom.stdout)
                rg = json.loads(p_geom.stdout.strip().splitlines()[-1])
                self.assertEqual(rg["missing"], 0, rg)
                self.assertEqual(len(rg["scales"]), 5, rg)
                self.assertAlmostEqual(rg["scales"][0], 0.5, places=2)
                self.assertAlmostEqual(rg["scales"][1], 0.5, places=2)
                self.assertAlmostEqual(rg["scales"][2], 0.3, places=2)
                self.assertAlmostEqual(rg["scales"][3], 0.5, places=2)
                self.assertAlmostEqual(rg["scales"][4], 0.5, places=2)
                self.assertIn("X", rg["tiny_fail"])
                self.assertIn("0", rg["tiny_fail"])
                self.assertIn("fwd", rg["tiny_fail"])

    def test_round2_adversarial_regressions(self) -> None:
        """Isolated regression tests for every Round 2 Carbon + Astra finding (C5, M11-M25, N1-N5)."""
        with tempfile.TemporaryDirectory() as td:
            tdir = pathlib.Path(td)
            bib = tdir / "refs.bib"
            bib.write_text("@inproceedings{a2026,\n  title={Paper},\n  booktitle={ICML},\n  year={2026}\n}\n", encoding="utf-8")

            # 1. C5: ZIP archive comment leak, non-empty directory payload, ZIP symlink, canonical duplicate dir/x vs dir/./x
            tex_ok = tdir / "clean.tex"
            tex_ok.write_text("\\begin{abstract}\nClean.\n\\end{abstract}\n\\section{S}\nClean \\citep{a2026}.\n", encoding="utf-8")

            z_comment = tdir / "comment.zip"
            with zipfile.ZipFile(z_comment, "w") as zf:
                zf.comment = b"built by /Us" + b"ers/alice/proj"
                zf.writestr("a.txt", b"ok")
            p_zc = subprocess.run(
                [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(tex_ok), "--bib", str(bib), "--anon-bundle", str(z_comment), "--json"],
                capture_output=True, text=True, timeout=30,
            )
            self.assertIn("ANON.HOST_PATH", {f["rule"] for f in json.loads(p_zc.stdout)["findings"]})

            z_dirpay = tdir / "dirpay.zip"
            with zipfile.ZipFile(z_dirpay, "w") as zf:
                zf.writestr("d/", b"/Us" + b"ers/alice/secret")
            p_zd = subprocess.run(
                [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(tex_ok), "--bib", str(bib), "--anon-bundle", str(z_dirpay), "--json"],
                capture_output=True, text=True, timeout=30,
            )
            rules_zd = {f["rule"] for f in json.loads(p_zd.stdout)["findings"]}
            self.assertIn("ANON.BUNDLE", rules_zd)
            self.assertIn("ANON.HOST_PATH", rules_zd)

            z_sym = tdir / "sym.zip"
            with zipfile.ZipFile(z_sym, "w") as zf:
                zi = zipfile.ZipInfo("link.txt")
                zi.external_attr = (0o120777 << 16)
                zf.writestr(zi, b"../../private")
                zi2 = zipfile.ZipInfo("local_link.txt")
                zi2.external_attr = (0o120777 << 16)
                zf.writestr(zi2, b"target.txt")
            p_zs = subprocess.run(
                [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(tex_ok), "--bib", str(bib), "--anon-bundle", str(z_sym), "--json"],
                capture_output=True, text=True, timeout=30,
            )
            zs_rules = {f["rule"] for f in json.loads(p_zs.stdout)["findings"]}
            self.assertIn("ANON.HOST_PATH", zs_rules)
            self.assertIn("ANON.BUNDLE", zs_rules)

            z_cdup = tdir / "cdup.zip"
            with zipfile.ZipFile(z_cdup, "w") as zf:
                zf.writestr("dir/x.txt", b"a")
                zf.writestr("dir/./x.txt", b"b")
            p_zcd = subprocess.run(
                [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(tex_ok), "--bib", str(bib), "--anon-bundle", str(z_cdup), "--json"],
                capture_output=True, text=True, timeout=30,
            )
            self.assertIn("ANON.BUNDLE", {f["rule"] for f in json.loads(p_zcd.stdout)["findings"]})

            # 2. M15: Absolute ZIP path terminates cleanly instead of infinite loop
            z_abs = tdir / "abs.zip"
            with zipfile.ZipFile(z_abs, "w") as zf:
                zf.writestr("/Us" + "ers/alice/private.py", b"x = 1\n")
            p_zabs = subprocess.run(
                [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(tex_ok), "--bib", str(bib), "--anon-bundle", str(z_abs), "--json"],
                capture_output=True, text=True, timeout=15,
            )
            self.assertEqual(p_zabs.returncode, 1)
            self.assertIn("ANON.HOST_PATH", {f["rule"] for f in json.loads(p_zabs.stdout)["findings"]})

            # 3. M17: Magic-byte gzip-tar stored as data.bin, truncated gzip trailer, UTF-8 host path
            import gzip
            import tarfile
            tar_buf = io.BytesIO()
            with tarfile.open(fileobj=tar_buf, mode="w") as tf:
                ti = tarfile.TarInfo("leak.txt")
                payload = ("/Us" + "ers/王/a.py").encode("utf-8")
                ti.size = len(payload)
                tf.addfile(ti, io.BytesIO(payload))
            gz_bytes = gzip.compress(tar_buf.getvalue())
            z_magic = tdir / "magic.zip"
            with zipfile.ZipFile(z_magic, "w") as zf:
                zf.writestr("data.bin", gz_bytes)
            p_zm = subprocess.run(
                [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(tex_ok), "--bib", str(bib), "--anon-bundle", str(z_magic), "--json"],
                capture_output=True, text=True, timeout=15,
            )
            self.assertIn("ANON.HOST_PATH", {f["rule"] for f in json.loads(p_zm.stdout)["findings"]})

            z_trunc_gz = tdir / "trunc_gz.zip"
            clean_tar = io.BytesIO()
            with tarfile.open(fileobj=clean_tar, mode="w") as tf:
                ti = tarfile.TarInfo("ok.txt")
                ti.size = 2
                tf.addfile(ti, io.BytesIO(b"ok"))
            trunc_tgz = gzip.compress(clean_tar.getvalue())[:-8]
            with zipfile.ZipFile(z_trunc_gz, "w") as zf:
                zf.writestr("clean.tgz", trunc_tgz)
            p_ztg = subprocess.run(
                [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(tex_ok), "--bib", str(bib), "--anon-bundle", str(z_trunc_gz), "--json"],
                capture_output=True, text=True, timeout=15,
            )
            self.assertIn("ANON.BUNDLE", {f["rule"] for f in json.loads(p_ztg.stdout)["findings"]})

            # 4. M18 + M19: Multiple READMEs, `./missing.json` arg, `[Doc](missing.md#sec)`, README suite claim
            z_rm = tdir / "multi_readme.zip"
            with zipfile.ZipFile(z_rm, "w") as zf:
                zf.writestr("src/README.md", "python3 run.py ./missing.json\n[Doc](missing.md#section)\n99/99 scorer tests passed\n")
                zf.writestr("src/run.py", "print(1)\n")
                zf.writestr("other/README.md", "python3 missing2.py\n")
            p_rm = subprocess.run(
                [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(tex_ok), "--bib", str(bib), "--anon-bundle", str(z_rm), "--json"],
                capture_output=True, text=True, timeout=15,
            )
            rm_findings = json.loads(p_rm.stdout)["findings"]
            rm_msgs = "\n".join(f["message"] for f in rm_findings)
            self.assertIn("missing.json", rm_msgs)
            self.assertIn("missing.md", rm_msgs)
            self.assertIn("missing2.py", rm_msgs)
            self.assertIn("ANON.TEST_COUNT_DRIFT", {f["rule"] for f in rm_findings})

            # 5. M11-M14 + M20 + N3 + N5: Same-line verbatim prose, \input {sec}, zero-width regex,
            #    mutable alias/reverse, docstring-only code snippet, exact int/float/OverflowError, ReDoS, _AstSetValue
            sec_inc = tdir / "sec.tex"
            sec_inc.write_text("Included em-dash \u2014 leak.\n", encoding="utf-8")
            tex_v = tdir / "verb_inc.tex"
            tex_v.write_text(
                "\\begin{abstract}\nClean.\n\\end{abstract}\n"
                "\\section{S}\nBefore \u2014 \\begin{verbatim}ok\\end{verbatim}\n"
                "\\input {sec}\n"
                "Ref \\citep{a2026}.\n",
                encoding="utf-8",
            )
            p_vi = subprocess.run(
                [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(tex_v), "--bib", str(bib), "--json"],
                capture_output=True, text=True, timeout=15,
            )
            vi_f = [f for f in json.loads(p_vi.stdout)["findings"] if f["rule"] == "F.2"]
            self.assertEqual(len(vi_f), 2, vi_f)

            py_m2 = tdir / "mod2.py"
            py_m2.write_text(
                '"""x > 2"""\n'
                "L1 = [1, 2]\nL1.reverse()\n"
                "L2 = [1]\nalias = L2\nalias.append(2)\n"
                "BIG1 = 1000000000000\n"
                "BIG2 = 9007199254740993\n"
                "MAP = {'a': {1, 2}}\n"
                "def f(x):\n    return x >= 2\n",
                encoding="utf-8",
            )
            # N5: extract_protocol_bindings handles nested sets cleanly
            p_ext = subprocess.run(
                [sys.executable, "-B", str(EXTRACT_PROTO_SCRIPT), str(py_m2)],
                capture_output=True, text=True, timeout=15,
            )
            self.assertEqual(p_ext.returncode, 0, p_ext.stderr or p_ext.stdout)
            self.assertIn("MAP", {b["ast_const"] for b in json.loads(p_ext.stdout)["code_bindings"]})

            # Individual isolated protocol checks (M11-M14)
            proto_cases = [
                ("zero_width", {"schema": "protocol-spec-v2", "checks": [{"name": "zw", "must_contain_regex": "(?=.)"}]}, "PROTO.MISSING"),
                ("no_schema", {"checks": [{"name": "ok", "must_contain": "Clean"}]}, "PROTO.SCHEMA"),
                ("redos_alt", {"schema": "protocol-spec-v2", "checks": [{"name": "rd", "must_contain_regex": "(a|aa)+$"}]}, "PROTO.SCHEMA"),
                ("reverse_mut", {"schema": "protocol-spec-v2", "code_bindings": [{"name": "r", "file": "mod2.py", "ast_const": "L1", "equals": [1, 2]}]}, "PROTO.CODE_DRIFT"),
                ("alias_mut", {"schema": "protocol-spec-v2", "code_bindings": [{"name": "a", "file": "mod2.py", "ast_const": "L2", "equals": [1]}]}, "PROTO.CODE_DRIFT"),
                ("docstring_only", {"schema": "protocol-spec-v2", "code_bindings": [{"name": "d", "file": "mod2.py", "must_contain": "x > 2"}]}, "PROTO.CODE_DRIFT"),
                ("exact_int", {"schema": "protocol-spec-v2", "code_bindings": [{"name": "i", "file": "mod2.py", "ast_const": "BIG1", "equals": 1000000000001}]}, "PROTO.CODE_DRIFT"),
                ("mixed_exact", {"schema": "protocol-spec-v2", "code_bindings": [{"name": "m", "file": "mod2.py", "ast_const": "BIG2", "equals": 9007199254740992.0, "exact": True}]}, "PROTO.CODE_DRIFT"),
                ("huge_tol", {"schema": "protocol-spec-v2", "code_bindings": [{"name": "h", "file": "mod2.py", "ast_const": "BIG1", "equals": 1000000000000, "rel_tol": 10**400}]}, "PROTO.SCHEMA"),
            ]
            for name, obj, exp_rule in proto_cases:
                sp_f = tdir / f"proto_{name}.json"
                sp_f.write_text(json.dumps(obj), encoding="utf-8")
                pr = subprocess.run(
                    [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(tex_ok), "--bib", str(bib), "--protocol-spec", str(sp_f), "--json"],
                    capture_output=True, text=True, timeout=15,
                )
                self.assertEqual(pr.returncode, 1, (name, pr.stdout))
                self.assertIn(exp_rule, {f["rule"] for f in json.loads(pr.stdout)["findings"]}, (name, pr.stdout))

            # 6. M23 + M24 + N1: check_figure_scripts isolated regressions
            fig_cases = [
                ("standalone_rev", "def f(ax):\n    ax.set_title('rev')\n", "FIG.HARDCODED_DIR", 1),
                ("set_xticks", "def f(ax):\n    ax.set_xticks([0], labels=['fwd'])\n", "FIG.HARDCODED_DIR", 1),
                ("reordered_bad", "def f(ax, eta_f3, eta_f4):\n    ax.text(0, 0, 'F3 {1} F4 {0}'.format(eta_f3, eta_f4))\n", "FIG.CROSS_ARM_TEXT", 1),
                ("reordered_ok", "def f(ax, eta_f3, eta_f4):\n    ax.text(0, 0, 'F3 {1} F4 {0}'.format(eta_f4, eta_f3))\n", None, 0),
                ("shell_late_b", "import subprocess\nsubprocess.run('python helper.py -B', shell=True)\n", "FIG.BYTECACHE", 1),
                ("env_cleared", "import os, subprocess\nos.environ['PYTHONDONTWRITEBYTECODE']='1'\nsubprocess.run(['python', 'helper.py'], env={})\n", "FIG.BYTECACHE", 1),
                ("isolated_i", "import subprocess\nsubprocess.run(['python', '-I', 'helper.py'], env={'PYTHONDONTWRITEBYTECODE': '1'})\n", "FIG.BYTECACHE", 1),
                ("debug_print", "def f(eta_f3, eta_f4):\n    debug_msg = f'{eta_f3} {eta_f4}'\n    print(debug_msg)\n", None, 0),
            ]
            for name, code, exp_rule, exp_rc in fig_cases:
                fp = tdir / f"fig_{name}.py"
                fp.write_text(code, encoding="utf-8")
                pf = subprocess.run(
                    [sys.executable, "-B", str(CHECK_FIG_SCRIPTS), str(fp), "--json"],
                    capture_output=True, text=True, timeout=15,
                )
                self.assertEqual(pf.returncode, exp_rc, (name, pf.stdout))
                if exp_rule:
                    self.assertIn(exp_rule, {f["rule"] for f in json.loads(pf.stdout)["findings"]}, (name, pf.stdout))

            # 7. M21 + M22 + N2: figcheck inside-out transforms, totalheight, dim macro, same-baseline 4pt fwd at (53, 60)
            if shutil.which("uv"):
                p_g2 = subprocess.run(
                    [
                        "uv", "run", "--no-project", "--with", "pymupdf", "--with", "pillow",
                        "python", "-B", "-c",
                        (
                            "import importlib.util, json, pathlib, sys, time, pymupdf\n"
                            f"sys.path.insert(0, {str(REPO_ROOT / 'academic-figures' / 'scripts')!r})\n"
                            "import figcheck\n"
                            f"td = pathlib.Path({str(tdir)!r})\n"
                            "doc = pymupdf.open(); pg = doc.new_page(width=234, height=100)\n"
                            "pg.insert_text((10, 40), 'Legible', fontsize=10, fontname='helv')\n"
                            "pdf_p = td / 'u2.pdf'; doc.save(pdf_p); doc.close()\n"
                            "tex_f = td / 's2.tex'\n"
                            "tex_f.write_text("
                            "'\\\\newcommand{\\\\myw}{0.4\\\\linewidth}\\n'"
                            "'\\\\scalebox{.5}{\\\\resizebox{\\\\columnwidth}{!}{\\\\includegraphics{u2.pdf}}}\\n'"
                            "'\\\\resizebox{\\\\columnwidth}{!}{\\\\scalebox{.5}{\\\\includegraphics{u2.pdf}}}\\n'"
                            "'\\\\begin{minipage}{\\\\myw}\\\\includegraphics[width=\\\\linewidth]{u2.pdf}\\\\end{minipage}\\n'"
                            "'\\\\includegraphics[totalheight=40bp]{u2.pdf}\\n')\n"
                            "rep = figcheck.audit_manuscript_figures(tex_f, col_width=234.0, text_width=486.0)\n"
                            "scales = [round(f['computed_scale'], 3) for f in rep['figures_audited']]\n"
                            # M22: exact (53, 60) and (55, 60) same-baseline 4pt fwd beside 10pt Normal at (20, 60) in BOTH validators!
                            f"spec = importlib.util.spec_from_file_location('lpp', {str(LATEX_PREFLIGHT_SCRIPT)!r})\n"
                            "lpp = importlib.util.module_from_spec(spec); sys.modules['lpp'] = lpp; spec.loader.exec_module(lpp)\n"
                            "d2 = pymupdf.open(); p2 = d2.new_page(width=300, height=200)\n"
                            "p2.insert_text((20, 60), 'Normal', fontsize=10.0, fontname='helv')\n"
                            "p2.insert_text((53, 60), 'fwd', fontsize=4.0, fontname='helv')\n"
                            "p2.insert_text((20, 90), 'Normal', fontsize=10.0, fontname='helv')\n"
                            "p2.insert_text((55, 90), 'rev', fontsize=4.0, fontname='helv')\n"
                            "hf, _ = lpp._tiny_rendered_text_samples(p2, min_font_pt=5.5)\n"
                            "d2_path = td / 'm22.pdf'; d2.save(d2_path); d2.close()\n"
                            "_, _, fc_findings = figcheck.check(d2_path)\n"
                            "fc_msgs = [m for sev, cat, m in fc_findings if sev == 'ERROR' and cat == 'type']\n"
                            # N2: 400 reverse-ordered small spans stay fast (<300ms)
                            "d3 = pymupdf.open(); p3 = d3.new_page(width=2000, height=100)\n"
                            "p3.insert_text((10, 50), 'Base', fontsize=10.0, fontname='helv')\n"
                            "for k in range(400, 0, -1):\n"
                            "    p3.insert_text((35 + k * 2.5, 53), 'a', fontsize=4.5, fontname='helv')\n"
                            "t0 = time.perf_counter(); lpp._tiny_rendered_text_samples(p3, min_font_pt=5.5); dt_ms = (time.perf_counter() - t0) * 1000\n"
                            "d3.close()\n"
                            "print(json.dumps({'scales': scales, 'lpp_fail': [t for _, t in hf], 'fc_type_errs': fc_msgs, 'dt_ms': round(dt_ms, 1)}))\n"
                        ),
                    ],
                    capture_output=True, text=True, timeout=45,
                )
                self.assertEqual(p_g2.returncode, 0, p_g2.stderr or p_g2.stdout)
                rg2 = json.loads(p_g2.stdout.strip().splitlines()[-1])
                self.assertEqual(rg2["scales"], [0.5, 1.0, 0.4, 0.4], rg2)
                self.assertIn("fwd", rg2["lpp_fail"], rg2)
                self.assertIn("rev", rg2["lpp_fail"], rg2)
                self.assertTrue(any("fwd" in m for m in rg2["fc_type_errs"]), rg2)
                self.assertTrue(any("rev" in m for m in rg2["fc_type_errs"]), rg2)
                self.assertLess(rg2["dt_ms"], 300.0, rg2)

                # M25 + M31: strict page-limit boundary (repeated running header ignored; short concluding line counted; Appendix sentence ignored)
                p_m25 = subprocess.run(
                    [
                        "uv", "run", "--no-project", "--with", "pymupdf", "--with", "pillow",
                        "python", "-B", "-c",
                        (
                            f"import importlib.util, json, sys\n"
                            f"spec = importlib.util.spec_from_file_location('lpp', {str(LATEX_PREFLIGHT_SCRIPT)!r})\n"
                            "lpp = importlib.util.module_from_spec(spec); sys.modules['lpp'] = lpp; spec.loader.exec_module(lpp)\n"
                            "body = ['Paper Running Header\\nAppendix A shows the proof.\\nBody text paragraph.' * 2] + ['Paper Running Header\\nBody text paragraph.'] * 7\n"
                            "p9_overflow = '440\\n441\\nPaper Running Header\\nA final line\\nReferences\\n[1] Ref.'\n"
                            "p9_clean = '440\\n441\\nPaper Running Header\\nImpact Statement\\nBroader impact.\\nReferences\\n[1] Ref.'\n"
                            "print(json.dumps({'overflow': lpp._detect_endmatter_page(body + [p9_overflow]), 'clean': lpp._detect_endmatter_page(body + [p9_clean])}))\n"
                        ),
                    ],
                    capture_output=True, text=True, timeout=30,
                )
                self.assertEqual(p_m25.returncode, 0, p_m25.stderr or p_m25.stdout)
                r_m25 = json.loads(p_m25.stdout.strip().splitlines()[-1])
                self.assertEqual(r_m25["overflow"], [9, 9], r_m25)
                self.assertEqual(r_m25["clean"], [9, 8], r_m25)

    def test_round3_adversarial_regressions(self) -> None:
        """Isolated regressions for every Round 3 Astra + Carbon finding (C6, C11, M14-M35, N1-N6)."""
        import tarfile

        with tempfile.TemporaryDirectory() as td:
            tdir = pathlib.Path(td)
            bib = tdir / "refs.bib"
            bib.write_text("@inproceedings{a2026,\n  title={Paper},\n  booktitle={ICML},\n  year={2026}\n}\n", encoding="utf-8")
            tex_ok = tdir / "clean.tex"
            tex_ok.write_text("\\begin{abstract}\nClean.\n\\end{abstract}\n\\section{S}\nClean \\citep{a2026}.\n", encoding="utf-8")

            # 1. C6 + M26 + M27: Raw TeX comment host path, % inside inline lstlisting, non-anchored anonymous-draft URL
            tex_leaks = tdir / "leaks.tex"
            tex_leaks.write_text(
                "% built by /Us" + "ers/alice/secret\n"
                "\\begin{abstract}\nClean.\n\\end{abstract}\n"
                "\\section{S}\n\\begin{lstlisting}x % 2\\end{lstlisting} https://github.com/alice/anonymous-draft TODO \\citep{a2026}.\n",
                encoding="utf-8",
            )
            p_lk = subprocess.run(
                [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(tex_leaks), "--bib", str(bib), "--anonymous", "--json"],
                capture_output=True, text=True, timeout=15,
            )
            lk_rules = {f["rule"] for f in json.loads(p_lk.stdout)["findings"]}
            self.assertIn("ANON.HOST_PATH", lk_rules)
            self.assertIn("ANON.URL", lk_rules)
            self.assertIn("PLACEHOLDER", lk_rules)

            # 2. C11 + M16 + M17 + M18: ZIP extra field, ZIP trailing bytes, UTF-16LE host path, prefixed ZIP,
            #    TAR PAX comment, TAR trailing bytes, TAR canonical duplicate, ZIP dir/file conflict, 4500-digit README
            z_extra = tdir / "extra.zip"
            with zipfile.ZipFile(z_extra, "w") as zf:
                zi = zipfile.ZipInfo("a.txt")
                zi.extra = b"\xef\xbe\x16\x00/Us" + b"ers/alice/secret.py"
                zf.writestr(zi, b"ok")
            self.assertIn("ANON.HOST_PATH", {f["rule"] for f in json.loads(subprocess.run(
                [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(tex_ok), "--bib", str(bib), "--anon-bundle", str(z_extra), "--json"],
                capture_output=True, text=True, timeout=15,
            ).stdout)["findings"]})

            z_trail = tdir / "trail.zip"
            with zipfile.ZipFile(z_trail, "w") as zf:
                zf.writestr("a.txt", b"ok")
            z_trail.write_bytes(z_trail.read_bytes() + b"/Us" + b"ers/alice/tail.py")
            self.assertIn("ANON.HOST_PATH", {f["rule"] for f in json.loads(subprocess.run(
                [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(tex_ok), "--bib", str(bib), "--anon-bundle", str(z_trail), "--json"],
                capture_output=True, text=True, timeout=15,
            ).stdout)["findings"]})

            z_u16 = tdir / "utf16.zip"
            with zipfile.ZipFile(z_u16, "w") as zf:
                zf.writestr("w.bin", ("/Us" + "ers/alice/win.py").encode("utf-16-le"))
            self.assertIn("ANON.HOST_PATH", {f["rule"] for f in json.loads(subprocess.run(
                [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(tex_ok), "--bib", str(bib), "--anon-bundle", str(z_u16), "--json"],
                capture_output=True, text=True, timeout=15,
            ).stdout)["findings"]})

            inner_z = io.BytesIO()
            with zipfile.ZipFile(inner_z, "w") as izf:
                izf.writestr("p.txt", b"/Us" + b"ers/alice/pref.py")
            z_pref = tdir / "pref.zip"
            with zipfile.ZipFile(z_pref, "w") as ozf:
                ozf.writestr("x.bin", b"HEADER1234" + inner_z.getvalue())
            self.assertIn("ANON.HOST_PATH", {f["rule"] for f in json.loads(subprocess.run(
                [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(tex_ok), "--bib", str(bib), "--anon-bundle", str(z_pref), "--json"],
                capture_output=True, text=True, timeout=15,
            ).stdout)["findings"]})

            t_pax = tdir / "pax.tar"
            with tarfile.open(t_pax, "w", format=tarfile.PAX_FORMAT) as tf:
                ti = tarfile.TarInfo("a.txt")
                ti.size = 2
                ti.pax_headers = {"comment": "/Us" + "ers/alice/pax.py"}
                tf.addfile(ti, io.BytesIO(b"ok"))
            self.assertIn("ANON.HOST_PATH", {f["rule"] for f in json.loads(subprocess.run(
                [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(tex_ok), "--bib", str(bib), "--anon-bundle", str(t_pax), "--json"],
                capture_output=True, text=True, timeout=15,
            ).stdout)["findings"]})

            t_dup = tdir / "dup.tar"
            with tarfile.open(t_dup, "w") as tf:
                for nm, body in (("README.md", b"python3 missing.py\n"), ("./README.md", b"ok\n")):
                    ti = tarfile.TarInfo(nm)
                    ti.size = len(body)
                    tf.addfile(ti, io.BytesIO(body))
            self.assertIn("ANON.BUNDLE", {f["rule"] for f in json.loads(subprocess.run(
                [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(tex_ok), "--bib", str(bib), "--anon-bundle", str(t_dup), "--json"],
                capture_output=True, text=True, timeout=15,
            ).stdout)["findings"]})

            z_huge_num = tdir / "huge_num.zip"
            with zipfile.ZipFile(z_huge_num, "w") as zf:
                zf.writestr("README.md", f"{'9' * 4500}/{'9' * 4500} scorer tests passed\n")
            p_hn = subprocess.run(
                [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(tex_ok), "--bib", str(bib), "--anon-bundle", str(z_huge_num), "--json"],
                capture_output=True, text=True, timeout=15,
            )
            self.assertEqual(p_hn.returncode, 1)
            self.assertIn("ANON.TEST_COUNT_DRIFT", {f["rule"] for f in json.loads(p_hn.stdout)["findings"]})

            # 3. M20-M24 + N2 + N3: protocol edge cases (tex code_binding, (?!) forbidden, NUM.pop, nested subscript, note="x > 2",
            #    non-finite 1e999, -0.0 vs 0 exact, ^(a+_?)+$ ReDoS, ^(?:ab|ac)+$ allowed, read-only alias allowed)
            py_m3 = tdir / "mod3.py"
            py_m3.write_text(
                "A = [1]\nremoved = A.pop()\n"
                "B = [[1]]\nB[0].append(2)\n"
                "C = [1, 2]\nalias_c = C\n"
                "INF = 1e999\n"
                "NEGZ = -0.0\n"
                "SET_BOOL = {1, True}\n"
                "def f(x):\n    note = 'x > 2'\n    return x >= 2\n",
                encoding="utf-8",
            )
            for name, spec_obj, exp_rc, exp_rule in (
                ("tex_binding", {"schema": "protocol-spec-v2", "code_bindings": [{"name": "t", "file": "clean.tex", "must_contain": "Clean"}]}, 1, "PROTO.SCHEMA"),
                ("imp_forbid", {"schema": "protocol-spec-v2", "checks": [{"name": "f", "must_not_contain_regex": "(?!)"}]}, 1, "PROTO.SCHEMA"),
                ("pop_mut", {"schema": "protocol-spec-v2", "code_bindings": [{"name": "p", "file": "mod3.py", "ast_const": "A", "equals": [1]}]}, 1, "PROTO.CODE_DRIFT"),
                ("sub_mut", {"schema": "protocol-spec-v2", "code_bindings": [{"name": "s", "file": "mod3.py", "ast_const": "B", "equals": [[1]]}]}, 1, "PROTO.CODE_DRIFT"),
                ("alias_ok", {"schema": "protocol-spec-v2", "code_bindings": [{"name": "c", "file": "mod3.py", "ast_const": "C", "equals": [1, 2]}]}, 0, None),
                ("note_str", {"schema": "protocol-spec-v2", "code_bindings": [{"name": "n", "file": "mod3.py", "must_contain": "x > 2"}]}, 1, "PROTO.CODE_DRIFT"),
                ("nonfinite", {"schema": "protocol-spec-v2", "code_bindings": [{"name": "i", "file": "mod3.py", "ast_const": "INF", "equals": 0}]}, 1, "PROTO.CODE_DRIFT"),
                ("negz_exact", {"schema": "protocol-spec-v2", "code_bindings": [{"name": "z", "file": "mod3.py", "ast_const": "NEGZ", "equals": 0, "exact": True}]}, 1, "PROTO.CODE_DRIFT"),
                ("set_bool", {"schema": "protocol-spec-v2", "code_bindings": [{"name": "sb", "file": "mod3.py", "ast_const": "SET_BOOL", "equals": [1]}]}, 0, None),
                ("redos_opt", {"schema": "protocol-spec-v2", "checks": [{"name": "r", "must_contain_regex": "^(a+_?)+$"}]}, 1, "PROTO.SCHEMA"),
                ("lin_alt_ok", {"schema": "protocol-spec-v2", "checks": [{"name": "l", "must_contain_regex": "(?:Clean|Clot)+"}]}, 0, None),
            ):
                sf = tdir / f"p3_{name}.json"
                sf.write_text(json.dumps(spec_obj), encoding="utf-8")
                pr = subprocess.run(
                    [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(tex_ok), "--bib", str(bib), "--protocol-spec", str(sf), "--json"],
                    capture_output=True, text=True, timeout=15,
                )
                self.assertEqual(pr.returncode, exp_rc, (name, pr.stdout))
                if exp_rule:
                    self.assertIn(exp_rule, {f["rule"] for f in json.loads(pr.stdout)["findings"]}, (name, pr.stdout))

            # 4. M33 + M34 + N6: check_figure_scripts Round 3 regressions
            for name, code, exp_rc, exp_rule in (
                ("generic_arm", "def f(value_q12):\n    return f'Q9 {value_q12}'\n", 1, "FIG.CROSS_ARM_TEXT"),
                ("generic_dir", "def f(ax):\n    ax.set_title('north_to_south')\n", 1, "FIG.HARDCODED_DIR"),
                ("legend_rev", "def f(ax):\n    ax.legend(['rev'])\n", 1, "FIG.HARDCODED_DIR"),
                ("concat_fwd", "def f(ax):\n    ax.text(0, 0, 'f' + 'wd')\n", 1, "FIG.HARDCODED_DIR"),
                ("fmt_sub", "def f(ax, m):\n    ax.text(0, 0, 'F3 {m[f4]}'.format(m=m))\n", 1, "FIG.CROSS_ARM_TEXT"),
                ("py_minus_E", "import subprocess\nsubprocess.run(['python', '-E', 'h.py'], env={'PYTHONDONTWRITEBYTECODE': '1'})\n", 1, "FIG.BYTECACHE"),
                ("cmd_str_var", "import subprocess\ncmd = 'python h.py'\nsubprocess.run(cmd, shell=True)\n", 1, "FIG.BYTECACHE"),
                ("shell_second", "import subprocess\nsubprocess.run('python -B ok.py && python bad.py', shell=True)\n", 1, "FIG.BYTECACHE"),
                ("cmd_remove_b", "import subprocess\ncmd = ['python', '-B', 'app.py']\ncmd.remove('-B')\nsubprocess.run(cmd)\n", 1, "FIG.BYTECACHE"),
                ("warn_bytes", "import subprocess\nsubprocess.run(['python', '-WBytesWarning', 'app.py'])\n", 1, "FIG.BYTECACHE"),
                ("diag_helper", "def helper(eta_f3, eta_f4):\n    return f'{eta_f3} {eta_f4}'\nprint(helper(1, 2))\n", 0, None),
            ):
                fp = tdir / f"f3_{name}.py"
                fp.write_text(code, encoding="utf-8")
                pf = subprocess.run(
                    [sys.executable, "-B", str(CHECK_FIG_SCRIPTS), str(fp), "--json"],
                    capture_output=True, text=True, timeout=15,
                )
                self.assertEqual(pf.returncode, exp_rc, (name, pf.stdout))
                if exp_rule:
                    self.assertIn(exp_rule, {f["rule"] for f in json.loads(pf.stdout)["findings"]}, (name, pf.stdout))

            # 5. M29 + M30 + M32: figcheck stacked height, unequal rows, nested resizebox, angle=90, trim, \dimexpr error, longindependentlabel
            if shutil.which("uv"):
                p_g3 = subprocess.run(
                    [
                        "uv", "run", "--no-project", "--with", "pymupdf", "--with", "pillow",
                        "python", "-B", "-c",
                        (
                            "import importlib.util, json, pathlib, sys, pymupdf\n"
                            f"sys.path.insert(0, {str(REPO_ROOT / 'academic-figures' / 'scripts')!r})\n"
                            "import figcheck\n"
                            f"td = pathlib.Path({str(tdir)!r})\n"
                            "d = pymupdf.open(); p = d.new_page(width=234, height=100)\n"
                            "p.insert_text((10, 40), 'Legible', fontsize=7.5, fontname='helv')\n"
                            "u234 = td / 'u234.pdf'; d.save(u234); d.close()\n"
                            "d2 = pymupdf.open(); p2 = d2.new_page(width=117, height=100)\n"
                            "p2.insert_text((10, 40), 'Legible', fontsize=7.5, fontname='helv')\n"
                            "u117 = td / 'u117.pdf'; d2.save(u117); d2.close()\n"
                            "t_stack = td / 'stack.tex'\n"
                            "t_stack.write_text('\\\\resizebox{!}{100bp}{\\\\includegraphics{u234.pdf}\\\\\\\\\\\\includegraphics{u234.pdf}}\\n')\n"
                            "r_stack = figcheck.audit_manuscript_figures(t_stack, col_width=234.0, text_width=486.0)\n"
                            "t_rows = td / 'rows.tex'\n"
                            "t_rows.write_text('\\\\resizebox{234bp}{!}{\\\\includegraphics{u234.pdf}\\\\\\\\\\\\includegraphics{u117.pdf}}\\n')\n"
                            "r_rows = figcheck.audit_manuscript_figures(t_rows, col_width=234.0, text_width=486.0)\n"
                            "t_nest = td / 'nest.tex'\n"
                            "t_nest.write_text('\\\\resizebox{234bp}{!}{\\\\resizebox{468bp}{!}{\\\\includegraphics{u234.pdf}}\\\\includegraphics{u234.pdf}}\\n')\n"
                            "r_nest = figcheck.audit_manuscript_figures(t_nest, col_width=234.0, text_width=486.0)\n"
                            "t_opts = td / 'opts.tex'\n"
                            "t_opts.write_text("
                            "'\\\\includegraphics[angle=90,width=100bp]{u234.pdf}\\n'"
                            "'\\\\includegraphics[width=117bp,trim=58.5bp 0 58.5bp 0,clip]{u234.pdf}\\n'"
                            "'\\\\includegraphics[trim=58.5bp 0bp 58.5bp 0bp,clip,width=117bp]{u234.pdf}\\n'"
                            "'\\\\includegraphics[width=117bp]{u234.pdf}\\n'"
                            "'\\\\includegraphics[width=\\\\dimexpr\\\\linewidth/2\\\\relax]{u234.pdf}\\n')\n"
                            "r_opts = figcheck.audit_manuscript_figures(t_opts, col_width=234.0, text_width=486.0)\n"
                            f"spec = importlib.util.spec_from_file_location('lpp', {str(LATEX_PREFLIGHT_SCRIPT)!r})\n"
                            "lpp = importlib.util.module_from_spec(spec); sys.modules['lpp'] = lpp; spec.loader.exec_module(lpp)\n"
                            "dt = pymupdf.open(); pt = dt.new_page(width=300, height=200)\n"
                            "pt.insert_text((20, 60), 'Normal', fontsize=10.0, fontname='helv')\n"
                            "pt.insert_text((53, 57), 'fwd', fontsize=4.0, fontname='helv')\n"
                            "pt.insert_text((20, 90), 'Normal', fontsize=10.0, fontname='helv')\n"
                            "pt.insert_text((53, 87), 'longindependentlabel', fontsize=4.0, fontname='helv')\n"
                            "hf, _ = lpp._tiny_rendered_text_samples(pt, min_font_pt=5.5)\n"
                            "dt.close()\n"
                            "print(json.dumps({"
                            "'stack': [round(f['computed_scale'], 3) for f in r_stack['figures_audited']],"
                            "'rows': [round(f['computed_scale'], 3) for f in r_rows['figures_audited']],"
                            "'nest': [round(f['computed_scale'], 3) for f in r_nest['figures_audited']],"
                            "'opts_scales': [round(f['computed_scale'], 3) for f in r_opts['figures_audited'][:4]],"
                            "'opts_errs': [e['message'] for e in r_opts['figures_audited'][-1]['findings'] if e['group']=='scale'],"
                            "'tiny_m32': [t for _, t in hf]"
                            "}))\n"
                        ),
                    ],
                    capture_output=True, text=True, timeout=45,
                )
                self.assertEqual(p_g3.returncode, 0, p_g3.stderr or p_g3.stdout)
                rg3 = json.loads(p_g3.stdout.strip().splitlines()[-1])
                self.assertEqual(rg3["stack"], [0.5, 0.5], rg3)
                self.assertEqual(rg3["rows"], [1.0, 1.0], rg3)
                self.assertAlmostEqual(rg3["nest"][0], 0.667, places=2)
                self.assertAlmostEqual(rg3["nest"][1], 0.333, places=2)
                # Rotation gives 100 bp width. Either trim order leaves 117 bp.
                # Only the untrimmed 234 bp control scales down by half.
                self.assertEqual(rg3["opts_scales"], [1.0, 1.0, 1.0, 0.5], rg3)
                self.assertTrue(any("unresolved width" in msg for msg in rg3["opts_errs"]), rg3)
                self.assertIn("fwd", rg3["tiny_m32"], rg3)
                self.assertIn("longindependentlabel", rg3["tiny_m32"], rg3)

    def test_verify_proofs_three_layer_and_anticheat(self) -> None:
        """Verify 3-layer proof spec stub extraction, statement drift, CAS/SMT gate, and Lean 4 anti-cheat checks."""
        with tempfile.TemporaryDirectory() as td:
            tdir = pathlib.Path(td)
            bib = tdir / "refs.bib"
            bib.write_text("@inproceedings{a2026,\n  title={Paper},\n  booktitle={ICML},\n  year={2026}\n}\n", encoding="utf-8")
            tex = tdir / "paper.tex"
            tex.write_text(
                "\\begin{abstract}\nClean.\n\\end{abstract}\n"
                "\\section{Theory}\nClean \\citep{a2026}.\n"
                "\\begin{proposition}[Scale Invariance]\n\\label{prop:scale}\nFor $a > 0$, $\\eta(a d) = \\eta(d)$.\n\\end{proposition}\n"
                "\\iffalse\n\\begin{theorem}\\label{thm:inactive}Dead branch.\\end{theorem}\n\\fi\n",
                encoding="utf-8",
            )
            stub = tdir / "proof_spec.json"
            p_stub = subprocess.run(
                [sys.executable, "-B", str(VERIFY_PROOFS_SCRIPT), str(tex), "--extract-stub", str(stub)],
                capture_output=True, text=True, timeout=15,
            )
            self.assertEqual(p_stub.returncode, 0, p_stub.stderr)
            spec_obj = json.loads(stub.read_text(encoding="utf-8"))
            self.assertEqual(len(spec_obj["claims"]), 1)
            self.assertEqual(spec_obj["claims"][0]["id"], "prop:scale")

            # 1. Valid `cas_and_smt` tier passes end-to-end via both verify_proofs.py and check_manuscript.py --proof-spec
            cas_py = tdir / "check_cas.py"
            cas_py.write_text(
                "import json\nprint(json.dumps({'ok': True, 'results': [{'proposition': 'prop:scale', 'status': 'PASS'}]}))\n",
                encoding="utf-8",
            )
            spec_obj["cas_script"] = "check_cas.py"
            spec_obj["cas_packages"] = []
            spec_obj["claims"][0]["tier"] = "cas_and_smt"
            spec_obj["claims"][0]["tier_reason"] = "Symbolic rational identity check without Mathlib integration prerequisites."
            spec_obj["claims"][0]["assumptions"] = ["a > 0", "S(d) != 0"]
            stub.write_text(json.dumps(spec_obj, indent=2), encoding="utf-8")

            p_ok = subprocess.run(
                [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(tex), "--bib", str(bib), "--proof-spec", str(stub), "--json"],
                capture_output=True, text=True, timeout=15,
            )
            self.assertEqual(p_ok.returncode, 0, p_ok.stdout or p_ok.stderr)
            rep_ok = json.loads(p_ok.stdout)
            self.assertEqual(rep_ok["proof_spec_claims_verified"], 1)

            # 2. Editing even one symbol in LaTeX triggers PROOF.STATEMENT_DRIFT
            tex_drift = tdir / "paper_drift.tex"
            tex_drift.write_text(tex.read_text(encoding="utf-8").replace("a > 0", "a \\ge 0"), encoding="utf-8")
            p_drift = subprocess.run(
                [sys.executable, "-B", str(VERIFY_PROOFS_SCRIPT), str(tex_drift), "--proof-spec", str(stub), "--skip-exec", "--json"],
                capture_output=True, text=True, timeout=15,
            )
            self.assertEqual(p_drift.returncode, 1)
            self.assertIn("PROOF.STATEMENT_DRIFT", {f["rule"] for f in json.loads(p_drift.stdout)["findings"]})

            # 3. Adding an unbound theorem in LaTeX triggers PROOF.UNBOUND_CLAIM
            tex_extra = tdir / "paper_extra.tex"
            tex_extra.write_text(
                tex.read_text(encoding="utf-8") + "\n\\begin{lemma}\\label{lem:new}New.\\end{lemma}\n",
                encoding="utf-8",
            )
            p_unbound = subprocess.run(
                [sys.executable, "-B", str(VERIFY_PROOFS_SCRIPT), str(tex_extra), "--proof-spec", str(stub), "--skip-exec", "--json"],
                capture_output=True, text=True, timeout=15,
            )
            self.assertEqual(p_unbound.returncode, 1)
            self.assertIn("PROOF.UNBOUND_CLAIM", {f["rule"] for f in json.loads(p_unbound.stdout)["findings"]})

            # 4. Static Lean 4 anti-cheat catches missing autoImplicit=false, sorry/native_decide/axiom, and missing `example` witness
            bad_lean = tdir / "BadProof.lean"
            bad_lean.write_text(
                "-- sorry in comment is ignored\n"
                "/- nested /- sorry -/ block comment ignored -/\n"
                "theorem scale_inv : 1 = 1 := by sorry\n"
                "theorem fast_cheat : True := by native_decide\n",
                encoding="utf-8",
            )
            lean_spec = json.loads(stub.read_text(encoding="utf-8"))
            lean_spec["claims"][0]["tier"] = "lean4_only"
            lean_spec["claims"][0]["lean_file"] = "BadProof.lean"
            lean_spec["claims"][0]["lean_theorems"] = ["scale_inv", "missing_thm"]
            lean_spec_p = tdir / "lean_bad_spec.json"
            lean_spec_p.write_text(json.dumps(lean_spec), encoding="utf-8")
            p_lbad = subprocess.run(
                [sys.executable, "-B", str(VERIFY_PROOFS_SCRIPT), str(tex), "--proof-spec", str(lean_spec_p), "--skip-exec", "--json"],
                capture_output=True, text=True, timeout=15,
            )
            self.assertEqual(p_lbad.returncode, 1)
            lbad_rules = {f["rule"] for f in json.loads(p_lbad.stdout)["findings"]}
            self.assertIn("PROOF.LEAN_AUTO_IMPLICIT", lbad_rules)
            self.assertIn("PROOF.LEAN_FORBIDDEN_TOKEN", lbad_rules)
            self.assertIn("PROOF.LEAN_DECL_MISSING", lbad_rules)
            self.assertIn("PROOF.LEAN_MISSING_WITNESS", lbad_rules)

    def test_related_work_venue_archetype_matrix_and_checker(self) -> None:
        spec_cfp = importlib.util.spec_from_file_location("fvr_rw", FETCH_CFP_SCRIPT)
        assert spec_cfp and spec_cfp.loader
        fvr = importlib.util.module_from_spec(spec_cfp)
        spec_cfp.loader.exec_module(fvr)

        # 1. Timeless convention matrix covers all target venues and aliases without claiming hard mandates.
        for v in ("icml", "neurips", "iclr", "cvpr", "iccv", "eccv", "acmmm", "acm_mm", "acl", "emnlp", "naacl", "arr", "tpami", "ieee_tpami", "jmlr", "tmlr"):
            conv = fvr.resolve_related_work_convention(venue=v, archetype="method")
            self.assertFalse(conv["is_hard_mandate"], v)
            self.assertFalse(conv["related_work_position_mandated"], v)
            self.assertTrue(conv["venue_known"], v)
            self.assertIn("after_intro", conv["accepted_positions"])
            self.assertIn("before_conclusion", conv["accepted_positions"])
            if v in ("acl", "emnlp", "naacl", "arr"):
                self.assertEqual(conv["appendix_only_policy"], "desk_reject")
            else:
                self.assertEqual(conv["appendix_only_policy"], "discouraged")

        self.assertEqual(fvr.normalize_venue("acm_mm"), "acmmm")
        self.assertEqual(fvr.normalize_venue("ieee_tpami"), "tpami")
        self.assertEqual(fvr.normalize_archetype("L5"), "mechanism")
        self.assertEqual(fvr.normalize_archetype("Archetype_B"), "benchmark")
        self.assertEqual(fvr.resolve_related_work_convention("cvpr", "method")["preferred_positions"], ["after_intro"])
        self.assertEqual(fvr.resolve_related_work_convention("cvpr", "mechanism")["preferred_positions"], ["before_conclusion"])
        self.assertEqual(fvr.resolve_related_work_convention("icml", "mechanism")["preferred_positions"], ["before_conclusion"])
        self.assertEqual(fvr.resolve_related_work_convention("icml", "method")["preferred_positions"], ["after_intro", "before_conclusion"])
        self.assertFalse(fvr.resolve_related_work_convention("unknown_conf_xyz", "theory")["venue_known"])

        # Fallback fetch keeps `extracted` empty while still returning non-mandated convention metadata.
        def mock_404(url: str, timeout: float):
            raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)

        rep_tpami = fvr.fetch_venue_requirements(venue="ieee_tpami", archetype="method", fetcher=mock_404)
        self.assertEqual(rep_tpami["status"], "fallback_required")
        self.assertIsNone(rep_tpami["extracted"]["main_page_limit"])
        self.assertEqual(rep_tpami["venue_conventions"]["venue"], "tpami")
        self.assertEqual(rep_tpami["venue_conventions"]["preferred_positions"], ["after_intro"])
        self.assertIn("--venue", rep_tpami["recommended_cli_flags"]["check_manuscript"])
        self.assertIn("--archetype", rep_tpami["recommended_cli_flags"]["check_manuscript"])

        # Invalid --archetype rejected loudly.
        p_bad_arch = subprocess.run(
            [sys.executable, "-B", str(FETCH_CFP_SCRIPT), "--venue", "icml", "--archetype", "bogus_kind"],
            capture_output=True, text=True, timeout=10,
        )
        self.assertNotEqual(p_bad_arch.returncode, 0)

        # 2. End-to-end check_manuscript.py S.8 placement checks (zero false-positive WARN/FAIL on valid slots).
        with tempfile.TemporaryDirectory() as td:
            tdir = pathlib.Path(td)
            sec_dir = tdir / "sec"
            sec_dir.mkdir()
            bib = tdir / "refs.bib"
            bib.write_text("@inproceedings{smith2025,\n  title={Example Work},\n  booktitle={CVPR},\n  year={2025}\n}\n", encoding="utf-8")

            # Mixed inline + \input reading order: Intro (inline) -> Related Work (\input) -> Method (inline) -> Exp -> Concl -> Appendix Extended RW
            (sec_dir / "rw.tex").write_text("\\section{Related Work}\nPrior work \\citep{smith2025}.\n", encoding="utf-8")
            tex_early = tdir / "early.tex"
            tex_early.write_text(
                "\\section{Introduction}\nMotivation.\n"
                "\\input{sec/rw}\n"
                "\\section{Method}\nCore formulation.\n"
                "\\section{Experiments}\nResults.\n"
                "\\section{Conclusion}\nSummary.\n"
                "\\appendix\n\\section{Extended Related Work}\nExtra details.\n",
                encoding="utf-8",
            )
            p_cvpr_early = subprocess.run(
                [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(tex_early), "--bib", str(bib), "--venue", "cvpr", "--archetype", "method", "--fail-on-warn", "--json"],
                capture_output=True, text=True, timeout=15,
            )
            self.assertEqual(p_cvpr_early.returncode, 0, p_cvpr_early.stdout + p_cvpr_early.stderr)
            r_ce = json.loads(p_cvpr_early.stdout)
            self.assertEqual(r_ce["related_work_placement"]["detected_position"], "after_intro")
            self.assertEqual(r_ce["summary"]["FAIL"], 0)
            self.assertEqual(r_ce["summary"]["WARN"], 0)

            # Pre-Conclusion placement passes with 0 FAIL and 0 WARN for BOTH ICML mechanism AND CVPR method!
            tex_late = tdir / "late.tex"
            tex_late.write_text(
                "\\section{Introduction}\nMotivation.\n"
                "\\section{Method Overview}\nCore idea.\n"
                "\\section{Experiments}\nResults.\n"
                "\\section{Related Work}\nPrior work \\citep{smith2025}.\n"
                "\\section{Limitations}\nBounds.\n"
                "\\section{Conclusion and Discussion}\nTakeaways.\n",
                encoding="utf-8",
            )
            for venue_arg, arch_arg in (("icml", "mechanism"), ("cvpr", "method"), (None, None)):
                cmd = [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(tex_late), "--bib", str(bib), "--fail-on-warn", "--json"]
                if venue_arg:
                    cmd.extend(["--venue", venue_arg, "--archetype", arch_arg])
                pr = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
                self.assertEqual(pr.returncode, 0, pr.stdout + pr.stderr)
                rr = json.loads(pr.stdout)
                self.assertEqual(rr["related_work_placement"]["detected_position"], "before_conclusion")
                self.assertEqual(rr["summary"]["FAIL"], 0)
                self.assertEqual(rr["summary"]["WARN"], 0)

            # Method Overview before Related Work followed by Experiments must classify as middle (not after_intro).
            tex_mid = tdir / "mid.tex"
            tex_mid.write_text(
                "\\section{Introduction}\nMotivation.\n"
                "\\section{Method Overview}\nCore idea.\n"
                "\\section{Related Work}\nPrior work \\citep{smith2025}.\n"
                "\\section{Experiments}\nResults.\n"
                "\\section{Conclusion}\nDone.\n",
                encoding="utf-8",
            )
            p_mid = subprocess.run(
                [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(tex_mid), "--bib", str(bib), "--venue", "icml", "--fail-on-warn", "--json"],
                capture_output=True, text=True, timeout=15,
            )
            self.assertEqual(p_mid.returncode, 0, p_mid.stdout + p_mid.stderr)
            self.assertEqual(json.loads(p_mid.stdout)["related_work_placement"]["detected_position"], "middle")

            # Appendix-only Related Work: FAIL on ACL/EMNLP/ARR, WARN on ICML.
            tex_app = tdir / "app_only.tex"
            tex_app.write_text(
                "\\section{Introduction}\nMotivation.\n"
                "\\section{Method}\nCore idea.\n"
                "\\section{Conclusion}\nDone.\n"
                "\\appendix\n\\section{Related Work}\nPrior work \\citep{smith2025}.\n",
                encoding="utf-8",
            )
            p_acl_app = subprocess.run(
                [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(tex_app), "--bib", str(bib), "--venue", "emnlp", "--json"],
                capture_output=True, text=True, timeout=15,
            )
            self.assertEqual(p_acl_app.returncode, 1)
            r_acl = json.loads(p_acl_app.stdout)
            self.assertEqual(r_acl["related_work_placement"]["detected_position"], "appendix_only")
            self.assertTrue(any(f["level"] == "FAIL" and f["rule"] == "S.8.APPENDIX_ONLY" for f in r_acl["findings"]))

            p_icml_app = subprocess.run(
                [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(tex_app), "--bib", str(bib), "--venue", "icml", "--json"],
                capture_output=True, text=True, timeout=15,
            )
            self.assertEqual(p_icml_app.returncode, 0)
            r_icml_app = json.loads(p_icml_app.stdout)
            self.assertTrue(any(f["level"] == "WARN" and f["rule"] == "S.8.APPENDIX_ONLY" for f in r_icml_app["findings"]))

            # Markdown manuscript reading order + --rules-json venue handoff + --venue override.
            md_doc = tdir / "paper.md"
            md_doc.write_text(
                "# Title\n\n## Introduction\nText.\n\n## Related Work\nText.\n\n## Method\nText.\n\n## Conclusion\nText.\n",
                encoding="utf-8",
            )
            rules_json = tdir / "rules.json"
            rules_json.write_text(json.dumps(rep_tpami), encoding="utf-8")
            p_md = subprocess.run(
                [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(md_doc), "--rules-json", str(rules_json), "--json"],
                capture_output=True, text=True, timeout=15,
            )
            self.assertEqual(p_md.returncode, 0, p_md.stdout + p_md.stderr)
            r_md = json.loads(p_md.stdout)
            self.assertEqual(r_md["related_work_placement"]["detected_position"], "after_intro")
            self.assertEqual(r_md["related_work_placement"]["venue"], "tpami")
            self.assertEqual(r_md["summary"]["FAIL"], 0)
            self.assertIn("CFP.FALLBACK", {f["rule"] for f in r_md["findings"]})

            p_ovr = subprocess.run(
                [sys.executable, "-B", str(CHECK_MANUSCRIPT_SCRIPT), str(md_doc), "--rules-json", str(rules_json), "--venue", "icml", "--archetype", "mechanism", "--json"],
                capture_output=True, text=True, timeout=15,
            )
            self.assertEqual(p_ovr.returncode, 0)
            r_ovr = json.loads(p_ovr.stdout)
            self.assertEqual(r_ovr["related_work_placement"]["venue"], "icml")
            self.assertEqual(r_ovr["related_work_placement"]["archetype"], "mechanism")
            self.assertEqual(r_ovr["related_work_placement"]["preferred_positions"], ["before_conclusion"])


if __name__ == "__main__":
    unittest.main()
