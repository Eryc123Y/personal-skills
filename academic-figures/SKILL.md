---
name: academic-figures
description: >-
  Publication-grade vector figures, front-door teasers, standalone LaTeX TikZ
  or Typst schematics, Matplotlib data plots, qualitative grids, and LaTeX
  tables for research papers (1:1 venue-pt PDF, pure-black-ink discipline, and
  deterministic anti-UI-slop figcheck audit). Use for all formal manuscripts;
  use research-visuals for report PNGs and d2-diagram for software architecture.
---

# Academic Figures

Produce camera-ready figures, teasers, diagrams, qualitative grids, and tables for top ML/CV venues (ICML, NeurIPS, ICLR, CVPR, ICCV, ECCV, SIGGRAPH). A reader scanning only the figures, tables, and captions should grasp every core claim without reading the body text.

## Step 0: Whole-Paper Narrative Storyboard, Pre-Draw Spec & Capacity Gate (Mandatory)

Before writing plotting or diagram code, lock both **visual narrative architecture** and **physical layout capacity**:

0. **4-Question Broad-Reviewer Skim Storyboard, Informative Density & `Define -> Contrast -> Quantify` Order (mandatory for main-body floats):**
   - **Zero-body cold-skim narrative closure ("broad-reviewer test"):** Before dispatching or drawing main-body figures and tables, align a whole-paper narrative relay across `Abstract + Intro + Main Figures (1..K) + Main Tables (1..M)`. A generalist ML/CV reviewer reading *only* those elements (without reading body prose) must immediately follow the complete research story and answer four questions: **(1) What problem is being solved? (2) How does our method/protocol work? (3) What headline results/discoveries are achieved? (4) What is the contribution/impact to the field?** Zero essential taxonomy or definition may be stranded solely in body prose or the Appendix, and zero qualitative/mechanism assets may be duplicated across main figures.
   - **Narrative & informative density floor (never draw hollow icons or dry score matrices):** Word caps (`<= 15` words/box) forbid *prose sentences*, never *mechanism details*. Give structural and mechanism schematics enough canvas space to depict concrete, informative architectural topology (exact branch splits, tap/intervention sites, merge/scale operators, and tensor flow) so readers see *why* behaviors differ without flipping to the Appendix. Likewise, make main tables narrative and self-explanatory by pairing raw scores with taxonomy badges, structural/mechanism descriptors, or diagnostic regime takeaways (`references/tables-and-grids.md`).
   - **Primary-vs.-Secondary visual hierarchy (never bury the protagonists):** On Figure 1 / Page-1 Teasers, clearly separate protagonists from supporting details. Give unmistakable visual prominence to **(a) the physical/3D setup** (e.g., an enlarged 3D camera rig showing how narrow vs. wide baselines are placed around a target, never a tiny corner stamp), **(b) our core method/intervention mechanism**, and **(c) high-impact quantitative takeaways/contributions**.
   - **Visual prerequisite order (`Define -> Contrast -> Quantify`):** Within every figure, flow left-to-right (or top-to-bottom) from `(1) Concrete Input / Intervention Setup -> (2) Visual or Structural Mechanism Contrast -> (3) Quantitative Law / Verdict`. Never measure or plot an undefined symbol (`$F_3$`, `$\eta_{\mathrm{bg}}$`, `Type A-D`, `no-swap`) before visually grounding what it represents; add brief self-explanatory callouts or footnotes whenever a plotted ratio or inflection point is non-obvious on a cold skim.
   - **Structure adjacent to outcome:** When comparing model families, architectures, or baselines, place spacious, informative structural schematics (with clean `>= 3 bp` breathing gaps between internal blocks) physically adjacent to the quantitative bars/metrics rather than listing bare model names alone.
1. **Anchor on real top-venue skeletons for Figure 1 / Teaser (mandatory):** Before drawing any new Figure 1, Front-Door Teaser, or Method Overview, run `scripts/query_topconf.py --contact-sheet` (inside `paper-illustrator`) to anchor on real CVPR/ICML/NeurIPS figure layouts instead of inventing infographic dashboards.
2. **CV / 3D / Video Teaser natural/square real-asset rule (anti-slit & anti-area-gaming):** Pair real input RGB photographs with real model outputs (depth, feature cosine, error, or 3D renders on perceptual `viridis`/`magma`/`RdBu_r` colormaps, **never** rainbow `turbo`/`jet`) across **`~35%-55%` balanced visual area**. Every photograph and output tile MUST preserve a **natural or near-square aspect ratio (`0.80 <= W/H <= 1.40`, e.g., `1:1` or `4:3`)** showing the recognizable whole object/scene; **strictly forbid slicing images into tall narrow vertical strips (`W/H < 0.70`) or flat slits** to inflate pixel-area quotas, and **never** fill a CV teaser with text-list KPI progress bars.
3. **Match diagram topology to claim role** (no reflex 3-box `Input -> Model -> Output` pipelines):
   - *Method / Architecture*: pipeline highlighting **only the delta** in accent fill; keep frozen/reused stages muted gray.
   - *Mechanism / Probing*: **side-by-side intervention contrast** or **macro-to-micro zoom-in** on the routed circuit.
   - *Benchmark / Data Pipeline*: **controlled evaluation protocol**, **stage-by-stage data funnel** (with counts), or **task/failure matrix**.
4. **Lock Figure 1 semantic palette first:** Settle 2-3 color-blind-safe role colors for **data marks and active module fills only**; derive every downstream figure and table from that fixed mapping.
5. **Enforce hard capacity budgets:** Single-column (`234-252 pt`): `<= 5-7` blocks, `<= 6-10` arrows, `<= 85` words (`<= 15` words/box). Double-column (`396-515 pt`): `<= 8-12` blocks, `<= 12-18` arrows, `<= 145` words (`<= 15` words/box).
6. **Translate code identifiers & require mechanism details:** Map `snake_case` slugs (`tap_2`, `no_swap`) to manuscript notation (`$F_3$`, `No-swap`), and inspect method equations/code before drawing connections.

## Core Print & Anti-Slop Invariants

1. **Pure-black-ink discipline (`ERROR ink` in `figcheck.py`):** Reserve chromatic accents strictly for **data bars, curves, markers, and at most 1-2 active module fills**. Keep **`>= 95%` of all text labels, equations, group names, arrows, brackets, and axes pure black (`#000000` / `#111827`)** or neutral gray (`#475569`), with white `#FFFFFF` allowed only inside dark filled blocks. Multi-colored blue/orange/green text labels are rejected by `figcheck.py`.
2. **Zero web/Notion UI chrome (`ERROR slop` in `figcheck.py`):** **Never** draw `border-left` colored vertical callout stripes next to text, colored sidebar group brackets `[`, closed gray dashboard cards, axis-free web progress-bar gauges, middle-dot (`·`) headers, drop shadows, cartoon icons, or baked-in `Figure 1:` captions. Use **only** positive academic primitives: `0.7 pt` black-bordered white nodes (or unboxed black text) and plain black row-group labels with subtle `0.5 pt` neutral horizontal dividers.
3. **Typography & `1.0x` column width:** Use **Arial / Helvetica** paired with sans-serif math (`stixsans` in Matplotlib, `newtxsf` in `pdflatex` TikZ) at exact venue width (`icml`: `234 / 486 pt`; `cvpr`/`iccv`: `234 / 495 pt`; `neurips`/`iclr`: `396 pt`), `>= 6.5 pt` base labels (`>= 4.5 pt` natural `0.70` optical scripts), and zero Type 3 fonts or raw `.svg` LaTeX embeds.
4. **Data and labels.** Derive values, directions and labels from verified data. Bind each label and its values to the same record. Use `figcheck.py --data` to verify displayed decimals. Put paper-specific mappings and metric definitions in the paper's optional `protocol_spec.json`. Verify model diagrams against the actual implementation and keep comparisons visually symmetric.


## Route Selection (Progressive Disclosure)

Read **only** the reference matching your figure type:

| Figure Type | Primary Route | Reference | Core Helpers |
| :--- | :--- | :--- | :--- |
| Data plots (lines, bars, ablations, forest CIs, heatmaps, scatter) | **Route A: Matplotlib** (never hand-draw neural flowcharts with Matplotlib `Rectangle`) | [references/matplotlib-plots.md](references/matplotlib-plots.md) | `scripts/paperfig.py`, `scripts/figcheck.py`, `scripts/palette_audit.py` |
| Architecture pipelines, causal/routing graphs, math-heavy schematics | **Route B: Standalone LaTeX TikZ or Typst (`CeTZ`/`Fletcher`)** (HTML/SVG fallback for math-free boards) | [references/vector-diagrams.md](references/vector-diagrams.md) | `scripts/tikz_preflight.py`, `scripts/typst_preflight.py`, `scripts/printpage.py`, `scripts/figcheck.py` |
| 3D scenes, camera frustums, XR/depth teasers, conceptual Figure 1 | **Route C: Hybrid Banana + Real Visual Plates + Vector Overlay** | [references/hybrid-banana.md](references/hybrid-banana.md) | `image-generator`, `scripts/prep_inset.py`, `scripts/tikz_preflight.py`, `scripts/typst_preflight.py` |
| Results tables, ablation tables, CV qualitative & ROI error grids | **Route D: Tables & Grids** | [references/tables-and-grids.md](references/tables-and-grids.md) | `\tablestyle`/`\shline`, `scripts/onpage.py` |

## Mandatory Quality Gate Loop

1. **Palette & Colorblindness (CVD) Audit:** `python3 -B <skill-dir>/scripts/palette_audit.py --color "#0072B2" --color "#D55E00" --fail-on cvd` (enforcing WCAG background contrast plus Deuteranopia/Protanopia CIE Lab separation `>= 12.0`).
2. **Render Vector PDF + High-DPI PNG** via `paperfig.py`, `tikz_preflight.py`, `typst_preflight.py`, or `printpage.py`.
3. **Deterministic Print, Ink, CVD, Scale & Script AST Audit (`figcheck.py` + `check_figure_scripts.py`):**
   ```bash
   uv run --no-project --with pymupdf python -B <skill-dir>/scripts/figcheck.py fig.pdf --venue icml-double --floor 6.5 --data results.json
   uv run --no-project --with pymupdf python -B <skill-dir>/scripts/figcheck.py --manuscript main.tex --venue icml
   python3 -B <skill-dir>/scripts/check_figure_scripts.py figures/
   ```
   Choose the manuscript venue (e.g. `icml`, `neurips`, `cvpr`, `iclr` or `ieee`). The parser uses the trimmed graphic width before applying ordered size and rotation options. Checkpoint 4 accepts zero figures and skips script lint when there are no Python figure scripts. Use Typst preflight for `.typ` sources.
   Fix every `ERROR` (`page`, `fonts`, `ink`, `slop`, `type`, `collisions`, `FIG.HARDCODED_DIR`, `FIG.CROSS_ARM_TEXT`, `FIG.BYTECACHE`) and resolve all `WARN` items (`cvd`, `jargon`, `density`, `canvas`, `strokes`, `scale`, `provenance`).
4. **4-Pass Narrative & Visual Critic Loop:** Inspect the rendered `.png` (`Pass 0: Cold-Skim Narrative -> Pass 1: Components -> Pass 2: Arrows -> Pass 3: Text & CVD`) against [references/critic-checklist.md](references/critic-checklist.md) inside `paper-illustrator`.

## Deliverables Contract

Keep editable source beside rendered outputs and report: (1) `.pdf` + `.png`, (2) source (`.tex`/`.typ`/`.py`/`.html`), and (3) compact QC metrics (`width x height pt`, canvas utilization, word count, chromatic text lines, embedded fonts, `figcheck.py` `0 error / 0 warning`).
