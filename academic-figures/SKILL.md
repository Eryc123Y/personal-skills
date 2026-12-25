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

Before writing plotting or diagram code, lock these four items:

1. **Match diagram topology to paper/claim role** (never default to a generic "left-input -> center-model -> right-output" three-box pipeline unless dataflow is the actual contribution):
   - *Method / Architecture*: pipeline highlighting **only the delta** in accent color; keep frozen/reused stages muted gray.
   - *Mechanism / Probing*: **side-by-side intervention contrast** or **macro-to-micro zoom-in** on the routed circuit.
   - *Benchmark / Evaluation*: **controlled evaluation protocol**, **counterfactual contrast**, or **task/failure matrix**.
   - *Scaling / Empirical Law*: **annotated trend/regime panel** with direct curve labels and operating-zone shading.
   - *Embodied / RL / Iterative*: **explicit closed-loop cycle** where the feedback arrow visually closes back to sensing/state.
2. **Enforce hard capacity budgets (anti-clutter):**
   - Single-column (`234-252 pt`): `<= 5-7` primary blocks, `<= 6-10` arrows, `<= 85` words.
   - Double-column (`396-515 pt`): `<= 8-12` primary blocks, `<= 12-18` arrows, `<= 145` words.
   - Demote secondary stages into faint background zones or move exhaustive sub-pipelines to the Appendix.
3. **Translate internal identifiers into reader language:** Map every code/JSON slug (`tap_2`, `rn3_out`, `no_swap`, `exp5_v2`) to manuscript-matching academic terms and math symbols (`$F_3$`, `RefineNet-3`, `No-swap`). Never print `snake_case` slugs or `.json`/`.pt` filenames on axes or boxes.
4. **Require concrete mechanism details:** If given only an abstract for a method/mechanism diagram, inspect the method section/code or ask for module connections instead of inventing placeholder boxes.

## Core Print Invariants

1. **Typography (Arial / Helvetica default):** Use **Arial** (fallback **Helvetica**, then **DejaVu Sans**) across all plots and diagrams (`Lexend` or `Roboto Serif` only on explicit paper-wide override). Enforce **one typeface** across all figures; pair Arial with sans-serif math fallback (`stixsans`) and never alter Matplotlib's natural `SHRINK_FACTOR` (`0.70`).
2. **True column width (`1.0x` print scale):** Size canvases directly to the venue slot (`icml`: `234 / 486 pt`; `cvpr`/`iccv`: `234 / 495 pt`; `neurips`/`iclr`: `396 pt`; `ieee`: `252 / 515.5 pt`). Keep primary labels/ticks at `6.5-8.5 pt` (short optical sub/superscripts `>= 4.5 pt` adjacent to `>= 6.5 pt` base glyphs).
3. **Vector PDF + embedded TrueType:** Export cropped `.pdf` (`pdf.fonttype = 42` in Matplotlib; headless Chrome via `scripts/printpage.py` for HTML/SVG; `typst compile` via `scripts/typst_preflight.py`) with zero Type 3 fonts.
4. **Scientific honesty:** Load quantitative plots and tables directly from verified result files (`JSON`/`CSV`). Render explicit `DRAFT` placeholders when results do not exist yet.
5. **Visual restraint:** Pure black (`#000000` or `#132737`) primary text, thin borders (`0.75-1.0 pt`), sharp arrows, 2-3 color-blind-safe semantic accents invariant across the paper, and zero webpage/AI-slop chrome (no ALL-CAPS gray kickers, drop shadows, glossy pills, cartoon icons, or baked-in `Figure 1:` captions).

## Route Selection (Progressive Disclosure)

Read **only** the reference matching your figure type:

| Figure Type | Primary Route | Reference | Core Helpers |
| :--- | :--- | :--- | :--- |
| Data plots (lines, bars, ablations, forest CIs, heatmaps, scatter) | **Route A: Matplotlib** | [references/matplotlib-plots.md](references/matplotlib-plots.md) | `scripts/paperfig.py`, `scripts/figcheck.py`, `scripts/palette_audit.py` |
| Architecture pipelines, causal/routing graphs, exact-pt schematics | **Route B: HTML/SVG or Typst/CeTZ** | [references/vector-diagrams.md](references/vector-diagrams.md) | `scripts/printpage.py`, `scripts/typst_preflight.py`, `scripts/figcheck.py` |
| 3D scenes, camera frustums, XR/depth teasers, conceptual Figure 1 | **Route C: Hybrid Banana + Vector** | [references/hybrid-banana.md](references/hybrid-banana.md) | `image-generator`, `scripts/prep_inset.py`, `typst` or `scripts/printpage.py` |
| Results tables, ablation tables, CV qualitative & ROI error grids | **Route D: Tables & Grids** | [references/tables-and-grids.md](references/tables-and-grids.md) | `\tablestyle`/`\shline`, `scripts/onpage.py` |

## Mandatory Quality Gate Loop

1. **Palette Audit:** `python3 -B <skill-dir>/scripts/palette_audit.py --color "#1B76D2" --color "#DC8969"` (or `--palette zlab`).
2. **Render Vector PDF + High-DPI PNG** using the chosen route's helper (`paperfig.py`, `printpage.py`, or `typst_preflight.py`).
3. **Deterministic Print Audit (`figcheck.py`):**
   ```bash
   uv run --no-project --with pymupdf python <skill-dir>/scripts/figcheck.py fig.pdf --venue icml-double --floor 6.5
   ```
   Fix every `ERROR` (slot width, multi-page overflow, unembedded/Type 3 fonts, `< 6.5 pt` labels, collisions, clipping) and resolve `WARN` items (mixed font families, `snake_case` code jargon, word-count overload, thin strokes, line-through-text).
4. **Visual Critic Loop:** Inspect the rendered `.png` against [references/critic-checklist.md](references/critic-checklist.md) (in `paper-illustrator` when main session exceeds `150k` tokens). Optionally preview inside the compiled manuscript via `scripts/onpage.py`.

## Deliverables Contract

Keep editable source beside rendered outputs and report: (1) `.pdf` + `.png`, (2) source (`.py`/`.html`/`.typ`/`.tex`), and (3) compact QC metrics (`width x height pt`, word count, embedded fonts, `figcheck.py` errors/warnings, palette check).
