#!/usr/bin/env python3
"""onpage: preview a figure PDF or LaTeX table inside its real manuscript page.

Adapted from xzx34/PaperDraw (Apache-2.0) into a standalone CLI that never
modifies the source manuscript directory (operates on a temporary copy).

Examples:
    uv run --no-project --with pymupdf python onpage.py \
      --manuscript /path/to/paper --main main.tex --label fig:overview \
      --picture fig.pdf --width 486 --out page_preview.png

    uv run --no-project --with pymupdf python onpage.py \
      --manuscript /path/to/paper --main main.tex --label tab:main \
      --picture table.tex --table --width 234 --out page_table.png
"""

from __future__ import annotations

import argparse
import pathlib
import re
import shutil
import sys
import tempfile
import unicodedata

import pymupdf

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import printpage  # noqa: E402


def letters(text: str) -> str:
    return re.sub(r"[\s-]", "", unicodedata.normalize("NFKC", text))


def resolve_caption(caption_arg: str | None, picture_path: pathlib.Path) -> str:
    if caption_arg:
        cand = pathlib.Path(caption_arg)
        if cand.is_file():
            return cand.read_text(encoding="utf-8").strip()
        return caption_arg.strip()
    sibling = picture_path.parent / "caption.tex"
    if sibling.is_file():
        return sibling.read_text(encoding="utf-8").strip()
    return ""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manuscript", required=True, help="Path to LaTeX manuscript directory")
    ap.add_argument("--main", default="main.tex", help="Main TeX filename (default: main.tex)")
    ap.add_argument("--label", required=True, help="Existing or new float label (without \\label{...})")
    ap.add_argument("--picture", required=True, help="Replacement figure .pdf or table body .tex")
    ap.add_argument("--out", required=True, help="Output preview PNG path")
    ap.add_argument("--width", type=float, default=234.0, help="Target float width in pt (default: 234)")
    ap.add_argument("--caption", help="Caption string or path to caption .tex file")
    ap.add_argument("--table", action="store_true", help="Treat --picture as a LaTeX table body .tex")
    ap.add_argument("--slot", default="onpage_figure.pdf", help="Relative path inside temp manuscript for copied PDF")
    ap.add_argument("--before", nargs=2, metavar=("FILE", "ANCHOR"), help="Insert a new float before exact ANCHOR in FILE")
    ap.add_argument("--end", help="Optional ending phrase of main body to report page count")
    ap.add_argument("--scale", type=float, default=2.0, help="PNG render scale (default: 2)")
    args = ap.parse_args()

    ms_dir = pathlib.Path(args.manuscript).resolve()
    pic_path = pathlib.Path(args.picture).resolve()
    out_path = pathlib.Path(args.out).resolve()
    main_rel = pathlib.Path(args.main)
    label_cmd = "\\label{" + args.label + "}"
    kind = "table" if args.table else "figure"
    caption = resolve_caption(args.caption, pic_path)

    with tempfile.TemporaryDirectory(prefix="academic-onpage-", ignore_cleanup_errors=True) as hold:
        m = pathlib.Path(hold) / "paper"
        shutil.copytree(
            ms_dir,
            m,
            ignore=shutil.ignore_patterns(".git", "*.aux", "*.log", "drafts", "review"),
        )
        width_str = f"{args.width:g}pt"
        if args.table:
            table_tex = pic_path.read_text(encoding="utf-8")
            body = rf"\begin{{minipage}}{{{width_str}}}\centering" + "\n" + table_tex + "\n" + r"\end{minipage}"
        else:
            slot_path = m / args.slot
            slot_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(pic_path, slot_path)
            body = rf"\includegraphics[width={width_str}]{{{args.slot}}}"

        title = ("\\caption{" + caption + "}\n" + label_cmd) if caption else label_cmd

        if args.before:
            rel_file, anchor = args.before
            wide = args.width > 300
            env = kind + ("*" if wide else "")
            parts = [title, body] if args.table else [body, title]
            block = "\n".join(
                [
                    "\\begin{" + env + "}" + ("[t]" if wide else "[htbp]"),
                    r"\centering",
                    *parts,
                    "\\end{" + env + "}",
                ]
            )
            p = m / rel_file
            txt = p.read_text(encoding="utf-8")
            idx = txt.index(anchor)
            p.write_text(txt[:idx] + block + "\n\n" + txt[idx:], encoding="utf-8")
        else:
            tex_files = list(m.rglob("*.tex"))
            two_col = any(
                re.search(r"\\begin\{(?:figure|table)\*\}", p.read_text(encoding="utf-8", errors="replace"))
                for p in tex_files
            )
            replaced = False
            for p in tex_files:
                txt = p.read_text(encoding="utf-8", errors="replace")
                if label_cmd not in txt:
                    continue
                i = txt.index(label_cmd)
                at = txt.rindex("\\begin{" + kind, 0, i)
                tail = txt[i + len(label_cmd) :]
                end_m = re.search(r"\\end\{" + kind + r"\*?\}", tail)
                if not end_m:
                    continue
                existing_cap = ""
                if not caption:
                    cap_idx = txt.rfind("\\caption{", at, i)
                    if cap_idx != -1:
                        existing_cap = txt[cap_idx:i].strip()
                cap_block = (existing_cap + "\n" + label_cmd) if existing_cap else title
                wide = args.width > 300
                env = kind + ("*" if (two_col and wide) else "")
                parts = [cap_block, body] if args.table else [body, cap_block]
                block = "\n".join(
                    [
                        "\\begin{" + env + "}" + ("[t]" if wide else "[htbp]"),
                        r"\centering",
                        *parts,
                        "\\end{" + env + "}",
                    ]
                )
                p.write_text(txt[:at] + block + tail[end_m.end() :], encoding="utf-8")
                replaced = True
                break
            if not replaced:
                sys.exit(f"Label {label_cmd} not found in any .tex file under {ms_dir}")

        r = printpage.latex(str(main_rel), m)
        pdf = m / main_rel.with_suffix(".pdf")
        log = m / main_rel.with_suffix(".log")
        aux = m / main_rel.with_suffix(".aux")
        if not pdf.is_file():
            sys.exit(f"No PDF produced (exit {r.returncode}): {(r.stderr or r.stdout)[-800:]}")
        with pymupdf.open(pdf) as doc:
            undefined = len(
                re.findall(
                    r"(?:Reference|Citation) `[^']*' .*undefined",
                    log.read_text(encoding="utf-8", errors="replace") if log.is_file() else "",
                )
            )
            aux_txt = aux.read_text(encoding="utf-8", errors="replace") if aux.is_file() else ""
            match = re.search(r"\\newlabel\{" + re.escape(args.label) + r"\}\{\{([^}]*)\}\{(\d+)\}", aux_txt)
            if not match:
                sys.exit(f"Compiled {len(doc)} pages, but could not locate \\newlabel{{{args.label}}} in aux.")
            number, page_num = match.groups()
            print(f"exit {r.returncode}, {len(doc)} pages, {undefined} undefined, {kind} {number} on page {page_num}")
            if args.end:
                end_page = next((i for i, pg in enumerate(doc, 1) if letters(args.end) in letters(pg.get_text())), "?")
                print(f"body ends on page {end_page}")
            out_path.parent.mkdir(parents=True, exist_ok=True)
            doc[int(page_num) - 1].get_pixmap(matrix=pymupdf.Matrix(args.scale, args.scale)).save(out_path)
            print(out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
