#!/usr/bin/env python3
"""tikz_preflight: single-command standalone LaTeX/TikZ compile + PNG + figcheck audit.

Compiles a standalone `.tex` diagram inside an isolated temporary directory
(keeping `.aux`/`.log` artifacts out of the paper repository), exports the
cropped vector `<out.pdf>` and a high-DPI `<out.png>` preview via PyMuPDF, and
runs `figcheck.check()` in-process.

Important TeX unit note:
  TeX `1 pt` is `1/72.27 in`, whereas PDF/PostScript points (`figcheck`, Typst,
  Matplotlib, Chrome PDF) use `1 bp = 1/72 in`. Lock exact slot widths in TikZ
  using `bp`:
    \\begin{tikzpicture}[x=1bp, y=1bp]
      \\useasboundingbox (0,0) rectangle (486bp, 140bp);

Usage:
  uv run --no-project --with pymupdf python tikz_preflight.py fig.tex --venue icml-double
  uv run --no-project --with pymupdf python tikz_preflight.py fig.tex --engine xelatex --width 234
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
from typing import Any

sys.dont_write_bytecode = True

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import pymupdf  # noqa: E402
import figcheck  # noqa: E402

ENGINES = ("pdflatex", "xelatex", "lualatex")


def run_preflight(
    tex_path: pathlib.Path,
    out_pdf: pathlib.Path | None = None,
    out_png: pathlib.Path | None = None,
    engine: str = "pdflatex",
    width: float | None = None,
    floor: float = figcheck.DEFAULT_FLOOR,
    width_tol: float = 0.75,
    ppi: int = 300,
    allow_tex_math: bool = False,
) -> tuple[int, dict[str, Any], list[str]]:
    """Compile standalone TikZ `.tex` out-of-tree, render PNG, and run figcheck."""
    tex_path = tex_path.resolve()
    if not tex_path.is_file():
        return 2, {"ok": False, "stage": "input", "error": f"File not found: {tex_path}"}, []

    engine_bin = shutil.which(engine)
    if not engine_bin:
        return 2, {"ok": False, "stage": "engine", "error": f"`{engine}` binary not found on PATH"}, []

    pdf_path = (out_pdf or tex_path.with_suffix(".pdf")).resolve()
    png_path = (out_png or tex_path.with_suffix(".png")).resolve()
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    png_path.parent.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    existing_texinputs = env.get("TEXINPUTS", "")
    env["TEXINPUTS"] = f"{tex_path.parent}{os.pathsep}{existing_texinputs}"

    with tempfile.TemporaryDirectory(prefix="tikz_preflight_") as tmp_dir:
        tdir = pathlib.Path(tmp_dir)
        cmd = [
            engine_bin,
            "-interaction=nonstopmode",
            "-halt-on-error",
            "-no-shell-escape",
            f"-output-directory={tdir}",
            str(tex_path),
        ]
        proc = subprocess.run(
            cmd,
            cwd=tex_path.parent,
            env=env,
            capture_output=True,
            text=True,
            timeout=90,
        )
        built_pdf = tdir / f"{tex_path.stem}.pdf"
        if proc.returncode != 0 or not built_pdf.is_file():
            tail = "\n".join((proc.stdout or proc.stderr or "").splitlines()[-25:])
            return (
                2,
                {
                    "ok": False,
                    "stage": "compile",
                    "tex": str(tex_path),
                    "engine": engine,
                    "error": tail or f"{engine} exited {proc.returncode}",
                },
                [],
            )
        shutil.copy2(built_pdf, pdf_path)

    rendered_pngs: list[str] = []
    with pymupdf.open(pdf_path) as doc:
        for page_idx, page in enumerate(doc):
            pix = page.get_pixmap(dpi=ppi, alpha=False)
            target_png = (
                png_path
                if page_idx == 0
                else png_path.with_name(f"{png_path.stem}-p{page_idx + 1}{png_path.suffix}")
            )
            pix.save(str(target_png))
            rendered_pngs.append(str(target_png))

    meta, facts, findings = figcheck.check(
        pdf_path,
        width=width,
        floor=floor,
        width_tol=width_tol,
        allow_tex_math=allow_tex_math,
    )
    meta["ok"] = meta["errors"] == 0
    meta["stage"] = "figcheck"
    meta["tex"] = str(tex_path)
    meta["engine"] = engine
    meta["png"] = rendered_pngs[0] if rendered_pngs else ""
    meta["all_pngs"] = rendered_pngs

    lines = [
        f"tikz_preflight {'PASS' if meta['ok'] else 'FAIL'}: {tex_path.name} ({engine})",
        f"  outputs    pdf={pdf_path} | png={rendered_pngs[0] if rendered_pngs else 'n/a'}",
    ]
    for f in facts:
        lines.append("  " + f)
    for level, group, msg in findings:
        lines.append(f"  {level:5s} {group}: {msg}")
    lines.append(f"  summary    {meta['errors']} error(s), {meta['warnings']} warning(s)")
    return (0 if meta["ok"] else 1), meta, lines


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("tex", type=pathlib.Path, help="Standalone .tex TikZ file")
    ap.add_argument("--pdf", type=pathlib.Path, default=None, help="Output PDF path (default: <stem>.pdf)")
    ap.add_argument("--png", type=pathlib.Path, default=None, help="Output PNG preview path (default: <stem>.png)")
    ap.add_argument("--engine", choices=ENGINES, default="pdflatex", help="LaTeX engine (default: pdflatex)")
    ap.add_argument("--width", type=float, default=None, help="Expected width in PDF pt / TeX bp (0 skips)")
    ap.add_argument(
        "--venue",
        choices=sorted(figcheck.VENUE_WIDTHS_PT),
        help="Named venue slot width shortcut (overrides --width)",
    )
    ap.add_argument("--width-tol", type=float, default=0.75, help="Allowed width tolerance in pt (default 0.75)")
    ap.add_argument("--floor", type=float, default=figcheck.DEFAULT_FLOOR, help="Minimum font size in pt")
    ap.add_argument("--ppi", type=int, default=300, help="Preview PNG DPI (default 300)")
    ap.add_argument(
        "--allow-tex-math",
        action="store_true",
        help="Allow Computer Modern TeX math alongside sans-serif node labels",
    )
    ap.add_argument("--json", action="store_true", help="Output structured JSON report")
    args = ap.parse_args(argv)

    target_width = VENUE_WIDTHS_PT_LOOKUP(args.venue, args.width)
    rc, meta, lines = run_preflight(
        args.tex,
        out_pdf=args.pdf,
        out_png=args.png,
        engine=args.engine,
        width=target_width,
        floor=args.floor,
        width_tol=args.width_tol,
        ppi=args.ppi,
        allow_tex_math=args.allow_tex_math,
    )
    if args.json:
        print(json.dumps(meta, indent=2, ensure_ascii=False))
    else:
        if meta.get("stage") in ("input", "engine", "compile"):
            print(f"tikz_preflight ERROR ({meta['stage']}):\n{meta.get('error')}", file=sys.stderr)
        else:
            print("\n".join(lines))
    return rc


def VENUE_WIDTHS_PT_LOOKUP(venue: str | None, width: float | None) -> float | None:
    if venue:
        return figcheck.VENUE_WIDTHS_PT[venue]
    return width


if __name__ == "__main__":
    raise SystemExit(main())
