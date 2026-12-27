#!/usr/bin/env python3
"""Unit and end-to-end tests for check_repo_hygiene.py and typst_preflight.py."""

from __future__ import annotations

import importlib.util
import json
import os
import pathlib
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest
import urllib.error

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
HYGIENE_SCRIPT = REPO_ROOT / "scripts" / "check_repo_hygiene.py"
PREFLIGHT_SCRIPT = REPO_ROOT / "academic-figures" / "scripts" / "typst_preflight.py"
DECK_CHECK_SCRIPT = REPO_ROOT / "typst-writer" / "scripts" / "typst_deck_check.py"
FETCH_CFP_SCRIPT = REPO_ROOT / "academic-writing" / "scripts" / "fetch_venue_rules.py"
CHECK_MANUSCRIPT_SCRIPT = REPO_ROOT / "academic-writing" / "scripts" / "check_manuscript.py"
LATEX_PREFLIGHT_SCRIPT = REPO_ROOT / "academic-writing" / "scripts" / "latex_pdf_preflight.py"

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


if __name__ == "__main__":
    unittest.main()
