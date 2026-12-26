---
name: academic-figures
description: >-
  Publication-grade vector figures, schematics, qualitative grids, and LaTeX
  tables for ML/CV/3D papers (exact-pt PDF + figcheck audit). Use for formal
  manuscripts; use research-visuals for report PNGs, d2-diagram for software
  architecture, and generative_ui for interactive widgets.
---

# Academic Figures

Produce camera-ready figures, diagrams, qualitative grids, and tables for top ML/CV venues (ICML, NeurIPS, ICLR, CVPR, ICCV, ECCV, SIGGRAPH). A reader scanning only the figures, tables, and captions should grasp every core claim without reading the body text.

## Step 0: Pre-Draw Spec & Capacity Gate (Mandatory)

Before writing plotting or diagram code, lock these five items:

1. **Match diagram topology to paper/claim role** (never default to a generic "left-input -> center-model -> right-output" three-box pipeline unless dataflow is the actual contribution):
   - *Method / Architecture*: pipeline highlighting **only the delta** in accent color; keep frozen/reused stages muted gray (split training-only vs inference-time zones when they differ).
   - *Mechanism / Probing*: **side-by-side intervention contrast** or **macro-to-micro zoom-in** on the routed circuit.
   - *Benchmark / Data Pipeline*: **controlled evaluation protocol**, **stage-by-stage data funnel** (with concrete volume counts), or **task/failure matrix**.
   - *Scaling / Empirical Law*: **annotated trend/regime panel** with direct curve labels and operating-zone shading.
   - *Embodied / RL / Iterative*: **explicit closed-loop cycle** where the feedback arrow visually closes back to sensing/state.
2. **Lock Figure 1 semantic palette first:** Settle 2-3 color-blind-safe role colors on Figure 1 and derive every downstream diagram, plot, and table highlight from that fixed role mapping so recurring entities never swap colors across the paper.
3. **Enforce hard capacity budgets (anti-clutter):**
   - Single-column (`234-252 pt`): `<= 5-7` primary blocks, `<= 6-10` arrows, `<= 85` words (`<= 15` words/box).
   - Double-column (`396-515 pt`): `<= 8-12` primary blocks, `<= 12-18` arrows, `<= 145` words (`<= 15` words/box).
   - Demote secondary stages into faint background zones or move exhaustive sub-pipelines to the Appendix.
4. **Translate internal identifiers into reader language:** Map every code/JSON slug (`tap_2`, `rn3_out`, `no_swap`, `exp5_v2`) to manuscript-matching academic terms and math symbols (`$F_3$`, `RefineNet-3`, `No-swap`). Never print `snake_case` slugs or `.json`/`.pt` filenames on axes or boxes.
5. **Require concrete mechanism details:** If given only an abstract for a method/mechanism diagram, inspect the method section/code or ask for module connections instead of inventing placeholder boxes.

## Core Print Invariants

1. **Typography (Arial / Helvetica default):** Use **Arial** (fallback **Helvetica**, then **DejaVu Sans**) across all plots and diagrams (`Lexend` or `Roboto Serif` only on explicit paper-wide override). Enforce **one typeface** across all figures; pair Arial with sans-serif math (`stixsans` in Matplotlib, `newtxsf` in `pdflatex` TikZ) and never alter Matplotlib's natural `SHRINK_FACTOR` (`0.70`).
2. **True column width (`1.0x` print scale):** Size canvases directly to the venue slot (`icml`: `234 / 486 pt`; `cvpr`/`iccv`: `234 / 495 pt`; `neurips`/`iclr`: `396 pt`; `ieee`: `252 / 515.5 pt`). Keep primary labels/ticks at `6.5-8.5 pt` (short optical sub/superscripts `>= 4.5 pt` adjacent to `>= 6.5 pt` base glyphs).
3. **Vector PDF + embedded outlines:** Export cropped `.pdf` (`pdf.fonttype = 42` in Matplotlib; standalone TikZ via `scripts/tikz_preflight.py`; `typst compile` via `scripts/typst_preflight.py`; headless Chrome via `scripts/printpage.py`) with zero Type 3 fonts. Never embed raw `.svg` directly in LaTeX (breaks arXiv/venue `--no-shell-escape` builds).
4. **Scientific honesty:** Load quantitative plots and tables directly from verified result files (`JSON`/`CSV`) and cross-check decimals via `figcheck.py --data`. Render explicit `DRAFT` placeholders when results do not exist yet.
5. **Visual restraint:** Pure black (`#000000` or `#132737`) primary text, thin borders (`0.75-1.0 pt`), sharp arrows, and zero webpage/AI-slop chrome (no ALL-CAPS gray kickers, middle-dot `·` headers, sentence-long `(a)` titles, drop shadows, glossy pills, cartoon icons, or baked-in `Figure 1:` captions).

## Route Selection (Progressive Disclosure)

Read **only** the reference matching your figure type:

| Figure Type | Primary Route | Reference | Core Helpers |
| :--- | :--- | :--- | :--- |
| Data plots (lines, bars, ablations, forest CIs, heatmaps, scatter) | **Route A: Matplotlib** (never hand-draw neural flowcharts with Matplotlib `Rectangle`) | [references/matplotlib-plots.md](references/matplotlib-plots.md) | `scripts/paperfig.py`, `scripts/figcheck.py`, `scripts/palette_audit.py` |
| Architecture pipelines, causal/routing graphs, math-heavy schematics | **Route B: Standalone LaTeX TikZ or Typst (`CeTZ`/`Fletcher`)** (HTML/SVG fallback for math-free boards) | [references/vector-diagrams.md](references/vector-diagrams.md) | `scripts/tikz_preflight.py`, `scripts/typst_preflight.py`, `scripts/printpage.py`, `scripts/figcheck.py` |
| 3D scenes, camera frustums, XR/depth teasers, conceptual Figure 1 | **Route C: Hybrid Banana + Vector Overlay** | [references/hybrid-banana.md](references/hybrid-banana.md) | `image-generator`, `scripts/prep_inset.py`, `scripts/typst_preflight.py`, `scripts/tikz_preflight.py` |
| Results tables, ablation tables, CV qualitative & ROI error grids | **Route D: Tables & Grids** | [references/tables-and-grids.md](references/tables-and-grids.md) | `\tablestyle`/`\shline`, `scripts/onpage.py` |

## Mandatory Quality Gate Loop

1. **Palette Audit:** `python3 -B <skill-dir>/scripts/palette_audit.py --color "#0072B2" --color "#D55E00"`.
2. **Render Vector PDF + High-DPI PNG** using `paperfig.py`, `tikz_preflight.py`, `typst_preflight.py`, or `printpage.py`.
3. **Deterministic Print & Provenance Audit (`figcheck.py`):**
   ```bash
   uv run --no-project --with pymupdf python <skill-dir>/scripts/figcheck.py fig.pdf --venue icml-double --floor 6.5 --data results.json
   ```
   Fix every `ERROR` (slot width, overflow, unembedded/Type 3 fonts, `< 6.5 pt` labels, collisions, clipping) and resolve `WARN` items (serif-math clashes, `snake_case` jargon, word/bold overload, tilted text, dead canvas margins, thin/heavy strokes, line-through-text, unmatched decimals).
4. **Visual Critic Loop:** Inspect the rendered `.png` in three focused passes (`Components -> Arrows -> Text`) against [references/critic-checklist.md](references/critic-checklist.md) (inside `paper-illustrator` when main session exceeds `150k` tokens).

## Deliverables Contract

Keep editable source beside rendered outputs and report: (1) `.pdf` + `.png`, (2) source (`.tex`/`.typ`/`.py`/`.html`), and (3) compact QC metrics (`width x height pt`, canvas utilization, word count, embedded fonts, `figcheck.py` errors/warnings, palette check).
