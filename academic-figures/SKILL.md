---
name: academic-figures
description: >-
  Unified publication-quality academic figure, diagram, and table system for ML,
  CV, and 3D research papers. Covers four vetted routes: (1) Matplotlib data
  plots at true column width, (2) HTML/CSS + Inline SVG or Typst/CeTZ/TikZ
  vector diagrams compiled to exact-pt PDF, (3) Hybrid Banana 3D/conceptual
  insets via native image-generator with vector typography overlay, and (4)
  three-rule LaTeX tables and CV qualitative comparison grids. Enforces
  Arial/Helvetica default typography, color-blind-safe palettes, deterministic
  PDF print auditing (figcheck.py, typst_preflight.py, palette_audit.py), and
  visual PNG critic loops. Not for software/UML/infrastructure diagrams
  (d2-diagram), interactive web UI widgets (generative_ui), or slide decks
  (unofficial-monash-touying).
---

# Academic Figures

Produce camera-ready figures, diagrams, qualitative grids, and tables for top ML/CV venues (ICML, NeurIPS, ICLR, CVPR, ICCV, ECCV, SIGGRAPH). A reader scanning only the figures, tables, and captions should grasp every core claim without reading the body text.

## Core Print Invariants (Apply to Every Route)

1. **Typography (Arial / Helvetica default):** Use **Arial** (fallback **Helvetica**, then **DejaVu Sans**) across all plots and diagrams so figures match what CV/ML reviewers expect. Use `Lexend` or `Roboto Serif` only when explicitly requested as an editorial override. Enforce **one single typeface** across all figures in a paper.
2. **True column width and legible print size:** Size every figure directly to the venue slot (never draw a giant canvas and shrink it in LaTeX):
   - `icml`: single `3.25 in` (`234 pt`), double `6.75 in` (`486 pt`)
   - `cvpr` / `iccv`: single `3.25 in` (`234 pt`), double `6.875 in` (`495 pt`)
   - `neurips` / `iclr`: full `5.50 in` (`396 pt`)
   - `ieee`: single `3.50 in` (`252 pt`), double `7.16 in` (`515.5 pt`)
   - Keep tick, legend, and annotation sizes close to caption size (`6.5` to `8.5 pt` at print size; never below `6.5 pt`).
3. **Vector PDF export with embedded TrueType fonts:** Export all plots and diagrams as cropped vector `.pdf` (never raster `.png`/`.jpg` for plots or diagrams). Keep `pdf.fonttype = 42` in Matplotlib and print HTML/SVG via headless Chrome (`scripts/printpage.py`) so text stays selectable and zero Type 3 fonts appear.
4. **Scientific honesty:** Never invent, smooth, or hand-transcribe numbers. Load quantitative plots and tables directly from experiment result files (`JSON`/`CSV`). When drafting a layout before results exist, render explicit neutral placeholders and label them as drafts.
5. **Anti-AI-slop restraint:** Use pure black (`#000000` or deep ink `#132737`) for primary text, thin borders, and sharp arrows (never gray-on-gray webpage styling). Avoid ALL-CAPS box titles, bolding whole categories of diagram text, drop shadows, glossy 3D pills, cartoon icons, middle-dot separators, and baked-in `Figure 1:` captions inside artwork. Keep palette discipline to 2 to 3 semantic accents plus neutral gray.
6. **Whole-paper display planning:** Plan the full set of figures and tables together so chart types vary naturally (avoid repeating the same chart back-to-back), figures and tables interleave smoothly, and semantic colors for `Ours` vs baselines stay invariant across the entire paper. For Figure 1 or major method overviews, offer 2 to 3 visibly distinct composition options before polishing one to camera-ready.

## Route Selection

Pick the primary route first and read only its matching reference file:

| Figure Type | Primary Route | Reference to Read | Core Tools |
| :--- | :--- | :--- | :--- |
| Experimental data plots (lines, bars, ablations, heatmaps, scatter, multi-panel) | **Route A: Matplotlib** | [references/matplotlib-plots.md](references/matplotlib-plots.md) | `scripts/paperfig.py`, `scripts/figcheck.py`, `scripts/palette_audit.py` |
| Architecture pipelines, conceptual flowcharts, exact-pt vector schematics | **Route B: HTML/SVG or Typst/CeTZ** | [references/vector-diagrams.md](references/vector-diagrams.md) | `scripts/printpage.py`, `scripts/typst_preflight.py`, `scripts/figcheck.py` |
| 3D scenes, camera frustums, XR/depth teasers, rich conceptual Figure 1 | **Route C: Hybrid Banana + Vector Overlay** | [references/hybrid-banana.md](references/hybrid-banana.md) | native `image-generator`, `scripts/prep_inset.py`, `typst` or `scripts/printpage.py` |
| Results tables, ablation tables, CV qualitative comparisons & ROI error maps | **Route D: LaTeX Tables & Qualitative Grids** | [references/tables-and-grids.md](references/tables-and-grids.md) | `\tablestyle`/`\shline`, `scripts/onpage.py` |

For visual review standards and optional remote layout/palette inspiration (CNS Paper Figure Gallery JSON API and Top-Conf Paper Figure Gallery via `scripts/query_topconf.py`), read [references/critic-checklist.md](references/critic-checklist.md). Skip gallery lookups for routine plots or settled schematics; reserve them for designing a new Figure 1 or Method Overview inside `paper-illustrator` (pair with Route C Hybrid insets and `bestpaper-writing` takeaway-first captions when 3D geometry is involved).

## Mandatory Execution & Quality Gate Loop

Every figure must pass this deterministic + visual loop before handoff:

1. **Plan & Palette Audit:** Lock the single takeaway claim, target width (`pt` / `in`), and semantic palette. Audit any custom hex palette with zero-dependency stdlib Python:
   ```bash
   python3 -B <skill-dir>/scripts/palette_audit.py --palette zlab
   python3 -B <skill-dir>/scripts/palette_audit.py --color "#1B76D2" --color "#DC8969" --color "#483E8C"
   ```
2. **Author & Render Vector PDF + Preview PNG:**
   - **Route A (Matplotlib):** Copy or import `scripts/paperfig.py` and run via `uv run --no-project --with matplotlib --with numpy python plot.py`.
   - **Route B (HTML/CSS + Inline SVG):** Author a self-contained `.html` with `@page { size: Wpt Hpt; margin: 0; }` and render via:
     ```bash
     uv run --no-project --with pymupdf python <skill-dir>/scripts/printpage.py fig.html fig.pdf
     ```
     (Pass `--with fonttools` as well if supplying custom `.ttf`/`.otf` files via `--fonts DIR`.)
   - **Route B (Typst/CeTZ):** Run the single-command deterministic pre-flight (`typst compile` + PyMuPDF 240-DPI PNG preview without multi-page `{p}` crashes + in-process `figcheck.py` audit):
     ```bash
     uv run --no-project --with pymupdf python <skill-dir>/scripts/typst_preflight.py fig.typ --venue icml-double
     ```
   - **Route C (Hybrid Banana):** Generate zero-text pure-white insets with `image-generator`, purify/trim/measure anchors via `uv run --no-project --with pillow --with numpy python <skill-dir>/scripts/prep_inset.py raw.jpg inset.png --json`, then overlay vector text/math/arrows in Typst or HTML/SVG.
3. **Deterministic Print Audit (`figcheck.py`):** Run on every generated PDF to verify exact slot width, single page, embedded fonts, zero Type 3 glyphs, minimum font size (`>= 6.5 pt`), zero text-on-text collisions, zero page-edge clipping, and stroke widths `>= 0.4 pt`:
   ```bash
   uv run --no-project --with pymupdf python <skill-dir>/scripts/figcheck.py fig.pdf --width 234 --floor 6.5
   ```
4. **Visual Critic Inspection (Isolated Context Preferred):** Inspect the rendered 3x `.png` directly against [references/critic-checklist.md](references/critic-checklist.md). For multi-round visual polish inside long main research sessions, delegate execution to the `paper-illustrator` subagent (`Gemini Neon (XHigh)`) so PNG reads never bloat main-session prompt cache.
5. **Optional In-Page Preview (`onpage.py`):** When checking scale and balance inside a real LaTeX paper without editing the manuscript, render the full compiled page:
   ```bash
   uv run --no-project --with pymupdf python <skill-dir>/scripts/onpage.py \
     --manuscript /path/to/paper --main main.tex --label fig:overview \
     --picture fig.pdf --width 486 --out page_preview.png
   ```

## Deliverables Contract

Always keep the editable source right beside the rendered output and deliver:
1. Vector `.pdf` (camera-ready) and high-DPI preview `.png`.
2. Editable source (`.py`, `.html`, `.typ`, or `.tex`) plus cleaned insets if Hybrid.
3. Compact QC summary (`width x height pt`, embedded fonts, `figcheck.py` error/warning counts, palette audit status, and visual checks passed).
