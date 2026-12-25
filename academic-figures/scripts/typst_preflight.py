#!/usr/bin/env python3
"""typst_preflight: single-command Typst compile + PNG preview + figcheck audit.

Eliminates multi-step compile/render/audit churn on Typst/CeTZ academic figures:
1. Compiles `<input.typ>` once to `<out.pdf>` via `typst compile`.
2. Renders high-DPI `<out.png>` directly from `<out.pdf>` via PyMuPDF (avoiding
   a second `typst compile` invocation and never crashing with Typst's `{p}`
   template error when content accidentally overflows onto page 2).
3. Runs `figcheck.check()` in-process to verify exact slot width (`--venue` or
   `--width`), single-page fit, embedded non-Type3 fonts, minimum font size
   (`--floor 6.5`), text-on-text collisions, page-edge clipping, and stroke widths.

Usage:
  uv run --no-project --with pymupdf python typst_preflight.py fig.typ --venue icml-double
  uv run --no-project --with pymupdf python typst_preflight.py fig.typ --width 234 --ppi 240
"""

from __future__ import annotations

import argparse
import json
import pathlib
import shutil
import subprocess
import sys
from typing import Any

sys.dont_write_bytecode = True

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import pymupdf  # noqa: E402
import figcheck  # noqa: E402


def run_preflight(
    typ_path: pathlib.Path,
    out_pdf: pathlib.Path | None = None,
    out_png: pathlib.Path | None = None,
    width: float | None = None,
    floor: float = figcheck.DEFAULT_FLOOR,
    width_tol: float = 0.75,
    ppi: int = 240,
    root: pathlib.Path | None = None,
    font_paths: list[pathlib.Path] | None = None,
) -> tuple[int, dict[str, Any], list[str]]:
    """Compile Typst source, export PNG preview(s), and run figcheck audit."""
    typ_path = typ_path.resolve()
    if not typ_path.is_file():
        return 2, {"ok": False, "stage": "input", "error": f"File not found: {typ_path}"}, []

    typst_bin = shutil.which("typst")
    if not typst_bin:
        return 2, {"ok": False, "stage": "typst", "error": "`typst` binary not found on PATH"}, []

    pdf_path = (out_pdf or typ_path.with_suffix(".pdf")).resolve()
    png_path = (out_png or typ_path.with_suffix(".png")).resolve()
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    png_path.parent.mkdir(parents=True, exist_ok=True)

    cmd = [typst_bin, "compile"]
    if root is not None:
        cmd.extend(["--root", str(root.resolve())])
    for fp in font_paths or []:
        cmd.extend(["--font-path", str(fp.resolve())])
    cmd.extend([str(typ_path), str(pdf_path)])

    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if proc.returncode != 0:
        err_msg = (proc.stderr or proc.stdout or f"typst exited {proc.returncode}").strip()
        return (
            2,
            {
                "ok": False,
                "stage": "compile",
                "typ": str(typ_path),
                "error": err_msg,
            },
            [],
        )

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
        pdf_path, width=width, floor=floor, width_tol=width_tol
    )
    meta["ok"] = meta["errors"] == 0
    meta["stage"] = "figcheck"
    meta["typ"] = str(typ_path)
    meta["png"] = rendered_pngs[0] if rendered_pngs else ""
    meta["all_pngs"] = rendered_pngs

    lines = [
        f"typst_preflight {'PASS' if meta['ok'] else 'FAIL'}: {typ_path.name}",
        f"  outputs    pdf={pdf_path} | png={rendered_pngs[0] if rendered_pngs else 'n/a'}"
        + (f" (+{len(rendered_pngs) - 1} overflow page PNG)" if len(rendered_pngs) > 1 else ""),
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
    ap.add_argument("typ", type=pathlib.Path, help="Input .typ figure file")
    ap.add_argument("--pdf", type=pathlib.Path, default=None, help="Output PDF path (default: <stem>.pdf)")
    ap.add_argument("--png", type=pathlib.Path, default=None, help="Output PNG preview path (default: <stem>.png)")
    ap.add_argument("--width", type=float, default=None, help="Expected width in pt (0 skips width check)")
    ap.add_argument(
        "--venue",
        choices=sorted(figcheck.VENUE_WIDTHS_PT),
        help="Named venue slot width shortcut (overrides --width)",
    )
    ap.add_argument("--width-tol", type=float, default=0.75, help="Allowed width tolerance in pt (default 0.75)")
    ap.add_argument(
        "--floor",
        type=float,
        default=figcheck.DEFAULT_FLOOR,
        help=f"Minimum font size in pt (default {figcheck.DEFAULT_FLOOR})",
    )
    ap.add_argument("--ppi", type=int, default=240, help="Preview PNG DPI (default 240)")
    ap.add_argument("--root", type=pathlib.Path, default=None, help="Optional Typst --root directory")
    ap.add_argument(
        "--font-path",
        type=pathlib.Path,
        action="append",
        default=[],
        help="Optional extra Typst --font-path directory (repeatable)",
    )
    ap.add_argument("--json", action="store_true", help="Output structured JSON report")
    args = ap.parse_args(argv)

    target_width = args.width
    if args.venue:
        target_width = figcheck.VENUE_WIDTHS_PT[args.venue]

    rc, meta, lines = run_preflight(
        args.typ,
        out_pdf=args.pdf,
        out_png=args.png,
        width=target_width,
        floor=args.floor,
        width_tol=args.width_tol,
        ppi=args.ppi,
        root=args.root,
        font_paths=args.font_path,
    )
    if args.json:
        print(json.dumps(meta, indent=2, ensure_ascii=False))
    else:
        if meta.get("stage") in ("input", "typst", "compile"):
            print(f"typst_preflight ERROR ({meta['stage']}):\n{meta.get('error')}", file=sys.stderr)
        else:
            print("\n".join(lines))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
