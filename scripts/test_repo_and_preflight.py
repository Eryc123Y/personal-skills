#!/usr/bin/env python3
"""Unit and end-to-end tests for check_repo_hygiene.py and typst_preflight.py."""

from __future__ import annotations

import importlib.util
import json
import pathlib
import shutil
import subprocess
import tempfile
import unittest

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
                    "python", str(DECK_CHECK_SCRIPT), str(clean_deck),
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
                    "python", str(DECK_CHECK_SCRIPT), str(bad_deck),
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


if __name__ == "__main__":
    unittest.main()
