#!/usr/bin/env python3
"""printpage: print an HTML/SVG page, Python plot, or LaTeX table to a vector PDF and PNG.

Adapted from xzx34/PaperDraw (Apache-2.0) for standalone CLI usage with system
Arial/Helvetica defaults and optional custom --fonts directories.

Examples:
    uv run --no-project --with pymupdf python printpage.py fig.html fig.pdf
    uv run --no-project --with pymupdf --with fonttools python printpage.py fig.html --fonts ./fonts
    uv run --no-project --with pymupdf python printpage.py table.tex table.pdf --manuscript ./paper --width 234

An HTML page pins its exact print size with `@page { size: Wpt Hpt; margin: 0; }`.
Needs Chrome or Chromium (or CHROME env var) for HTML, and tectonic or latexmk
for LaTeX tables.
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time

import pymupdf

BROWSERS = [
    "google-chrome",
    "google-chrome-stable",
    "chromium",
    "chromium-browser",
    "chrome",
    "microsoft-edge",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
]
CHROME = os.environ.get("CHROME") or next(
    (b for b in BROWSERS if shutil.which(b) or pathlib.Path(b).is_file()),
    None,
)
DEFAULT_FONTS_DIR = pathlib.Path(__file__).resolve().parents[1] / "fonts"


def discover_font_dirs(page: pathlib.Path, explicit_fonts: str | None = None) -> list[pathlib.Path]:
    dirs: list[pathlib.Path] = []
    if DEFAULT_FONTS_DIR.is_dir():
        dirs.append(DEFAULT_FONTS_DIR)
    if explicit_fonts:
        p = pathlib.Path(explicit_fonts).resolve()
        if not p.is_dir():
            raise SystemExit(f"Font directory does not exist: {p}")
        dirs.append(p)
        return dirs
    for parent in page.parents:
        studio = parent / "studio.json"
        if studio.is_file():
            fonts = json.loads(studio.read_text(encoding="utf-8")).get("fonts")
            if fonts:
                cand = (parent / fonts).resolve()
                if cand.is_dir():
                    dirs.append(cand)
            break
    return dirs


def build_font_css(folders: list[pathlib.Path]) -> tuple[str, list[str]]:
    """Build @font-face CSS rules from any .ttf/.otf files found in folders."""
    font_files: list[pathlib.Path] = []
    for folder in folders:
        if not folder.is_dir():
            continue
        for f in sorted(folder.rglob("*")):
            if f.suffix.lower() in (".ttf", ".otf") and f.is_file():
                font_files.append(f)
    if not font_files:
        return "", []
    try:
        from fontTools.ttLib import TTFont
    except ImportError as exc:
        raise SystemExit(
            "Custom font files found, but fontTools is not installed. "
            "Run with: uv run --no-project --with pymupdf --with fonttools python printpage.py ..."
        ) from exc

    rules: dict[tuple[str, int, str], str] = {}
    for f in font_files:
        with TTFont(f, lazy=True) as t:
            family = t["name"].getDebugName(16) or t["name"].getDebugName(1)
            weight = t["OS/2"].usWeightClass
            style = "italic" if (t["OS/2"].fsSelection & 1 or t["post"].italicAngle) else "normal"
        rules[(family, weight, style)] = (
            f'@font-face{{font-family:"{family}";font-weight:{weight};'
            f'font-style:{style};src:url("{f.resolve().as_uri()}")}}'
        )
    css = "<style>" + "".join(rules.values()) + "</style>"
    return css, sorted({family for family, _, _ in rules})


def chrome(page: pathlib.Path, pdf: pathlib.Path) -> None:
    """Print an HTML page to vector PDF using a clean headless Chrome profile."""
    if not CHROME:
        raise SystemExit("No Chrome or Chromium found. Install one, or set CHROME to its path.")
    root = ["--no-sandbox"] if getattr(os, "geteuid", lambda: 1)() == 0 else []
    pdf.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(3):
        with tempfile.TemporaryDirectory(prefix="academic-figures-chrome-", ignore_cleanup_errors=True) as profile:
            start = time.time()
            try:
                subprocess.run(
                    [
                        CHROME,
                        *root,
                        "--headless=new",
                        "--disable-gpu",
                        "--allow-file-access-from-files",
                        "--hide-scrollbars",
                        f"--user-data-dir={profile}",
                        "--no-first-run",
                        "--no-default-browser-check",
                        "--no-pdf-header-footer",
                        "--virtual-time-budget=8000",
                        "--run-all-compositor-stages-before-draw",
                        f"--print-to-pdf={pdf}",
                        page.as_uri(),
                    ],
                    check=True,
                    capture_output=True,
                    timeout=90,
                )
                if pdf.is_file() and pdf.stat().st_size > 0:
                    return
            except (subprocess.TimeoutExpired, subprocess.CalledProcessError):
                if pdf.is_file() and pdf.stat().st_mtime >= start and pdf.stat().st_size > 0:
                    return
                if attempt == 2:
                    raise
        time.sleep(1.0)


def latex(main: str, folder: pathlib.Path, engine: str = "-pdf") -> subprocess.CompletedProcess[str]:
    """Compile LaTeX with tectonic if installed, otherwise latexmk."""
    if shutil.which("tectonic"):
        cmd = ["tectonic", "-X", "compile", main, "--keep-logs", "--keep-intermediates"]
    elif shutil.which("latexmk"):
        cmd = ["latexmk", engine, "-interaction=nonstopmode", main]
    else:
        raise SystemExit("No LaTeX engine found. Install tectonic or latexmk.")
    return subprocess.run(cmd, cwd=folder, capture_output=True, text=True)


def compile_table(
    source: pathlib.Path,
    pdf: pathlib.Path,
    manuscript: str | None = None,
    main: str = "main.tex",
    width: float | None = None,
) -> None:
    """Compile a standalone LaTeX table body inside a temporary copy of its manuscript preamble."""
    if manuscript is None or width is None:
        studio_candidates = [p for p in source.parents if (p / "studio.json").is_file()]
        if studio_candidates:
            studio = studio_candidates[0]
            conf = json.loads((studio / "studio.json").read_text(encoding="utf-8"))
            manuscript = manuscript or str((studio / conf["manuscript"]).resolve())
            main = conf.get("main", main)
            width = width if width is not None else float(conf["width"])
    if not manuscript or width is None:
        raise SystemExit(
            "Compiling a .tex table requires --manuscript DIR and --width PT (or a parent studio.json)."
        )
    ms_dir = pathlib.Path(manuscript).resolve()
    with tempfile.TemporaryDirectory(prefix="academic-figures-table-") as tmp:
        root = shutil.copytree(
            ms_dir,
            pathlib.Path(tmp) / "paper",
            ignore=shutil.ignore_patterns(".git", "*.aux", "*.log"),
        )
        preamble = (root / main).read_text(encoding="utf-8").split(r"\begin{document}")[0]
        (root / "picture.tex").write_text(
            preamble
            + rf"""
\begin{{document}}
\hoffset=-1in \voffset=-1in
\setbox0=\vbox{{\hsize={width:g}pt \linewidth=\hsize \columnwidth=\hsize \centering
{source.read_text(encoding="utf-8")}
\par}}
\shipout\vbox{{\special{{papersize=\the\wd0,\the\dimexpr\ht0+\dp0\relax}}\box0}}
\csname @@end\endcsname
""",
            encoding="utf-8",
        )
        r = latex("picture.tex", root, "-xelatex")
        if not (root / "picture.pdf").is_file():
            raise SystemExit(f"LaTeX failed: {(r.stderr or r.stdout)[-1500:]}")
        pdf.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / "picture.pdf", pdf)


def print_page(
    source: str | pathlib.Path,
    pdf: str | pathlib.Path | None = None,
    fonts: str | None = None,
    scale: float = 3.0,
    manuscript: str | None = None,
    main: str = "main.tex",
    width: float | None = None,
) -> pathlib.Path:
    src = pathlib.Path(source).resolve()
    out_pdf = pathlib.Path(pdf).resolve() if pdf else src.with_suffix(".pdf")
    if src.suffix == ".tex":
        compile_table(src, out_pdf, manuscript=manuscript, main=main, width=width)
    elif src.suffix == ".py":
        r = subprocess.run([sys.executable, str(src)], cwd=src.parent, capture_output=True, text=True)
        if r.returncode:
            raise SystemExit(r.stderr[-1500:] or r.stdout[-1500:])
    else:
        html = src.read_text(encoding="utf-8")
        css, _ = build_font_css(discover_font_dirs(src, fonts))
        if css:
            html = re.sub(r"(<head[^>]*>)", lambda m: m.group(1) + css, html, count=1) if "<head" in html else css + html
        tmp_html = src.with_name("." + src.stem + ".print.html")
        tmp_html.write_text(html, encoding="utf-8")
        try:
            chrome(tmp_html, out_pdf)
        finally:
            if tmp_html.exists():
                tmp_html.unlink()

    with pymupdf.open(out_pdf) as doc:
        rect, pages = doc[0].rect, len(doc)
        png_path = out_pdf.with_suffix(".png")
        doc[0].get_pixmap(matrix=pymupdf.Matrix(scale, scale)).save(png_path)
    over = f"  ({pages} pages: content overflows)" if pages > 1 else ""
    print(f"{out_pdf} -> {png_path}  {rect.width:.1f} x {rect.height:.1f} pt{over}")
    return out_pdf


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", help="Input .html, .py, or .tex file")
    ap.add_argument("pdf", nargs="?", help="Output vector PDF path (default: beside source)")
    ap.add_argument("--fonts", help="Optional directory containing custom .ttf/.otf font files")
    ap.add_argument("--scale", type=float, default=3.0, help="PNG preview render scale (pixels per pt, default 3)")
    ap.add_argument("--manuscript", help="Manuscript directory (required for standalone .tex table compilation)")
    ap.add_argument("--main", default="main.tex", help="Main TeX filename inside --manuscript (default: main.tex)")
    ap.add_argument("--width", type=float, help="Target width in pt for standalone .tex table compilation")
    args = ap.parse_args()
    print_page(
        args.source,
        args.pdf,
        fonts=args.fonts,
        scale=args.scale,
        manuscript=args.manuscript,
        main=args.main,
        width=args.width,
    )


if __name__ == "__main__":
    main()
