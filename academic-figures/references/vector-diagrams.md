# Route B: Vector Diagrams (Standalone LaTeX TikZ, Typst CeTZ/Fletcher, HTML/SVG)

Use native vector diagram engines for architecture pipelines, causal/routing graphs, and side-by-side mechanism comparisons (`Prior vs. Ours`). **Never** hand-code complex neural network or protocol flowcharts using Matplotlib `Rectangle`/`FancyArrowPatch`, and **never** embed raw `.svg` files directly in LaTeX (always compile to a `1.0x`-width vector `.pdf`).

## 1. Engine Selection Inside Route B

| Engine | Best For | Single-Command Preflight (`Compile + PNG + figcheck`) |
| :--- | :--- | :--- |
| **Standalone LaTeX `TikZ` (preferred for LaTeX manuscripts & math-rich circuits)** | Compact-to-medium decoder/architecture topologies, causal DAGs, operator circuits (`\oplus`, `\otimes`), diagrams matching exact LaTeX notation (`bestpaper-writing` style) | `uv run --no-project --with pymupdf python <skill-dir>/scripts/tikz_preflight.py fig.tex --venue icml-double` |
| **Typst + `CeTZ 0.5.3` / `Fletcher 0.6.0` / `Tiptoe 0.4.0` (preferred for fast multi-panel layouts & Route C overlays)** | Structured node-edge architectures (`fletcher`), coordinate geometry (`cetz`), lightweight vector callout arrows over 3D insets (`tiptoe`) | `uv run --no-project --with pymupdf python <skill-dir>/scripts/typst_preflight.py fig.typ --venue icml-double` |
| **HTML/CSS Grid + Inline SVG (math-free boards only)** | Multi-column comparison boards with **zero** nontrivial math equations (avoid `TextPath` Bezier math hacks and Bootstrap gray cards) | `uv run --no-project --with pymupdf python <skill-dir>/scripts/printpage.py fig.html fig.pdf` |

*(Scope guardrail from `AutoFigure` / `TikZilla`: keep TikZ structured with modular coordinates or `matrix`/`positioning` at `<= 12` primary blocks; for sprawling multi-panel composite figures combining a schematic with data bars, render the schematic in TikZ/Typst and assemble sub-figures cleanly or keep each panel simple.)*

## 2. Structural Visual Grammar (`PaperVizAgent` + `CCF-Figure` + Princeton Style)

1. **Shape-by-role encoding:** Do not draw every concept as an identical box:
   - *Data / tensors / feature maps*: sharp-cornered rectangles, stacked slices, or compact grids.
   - *Compute / model modules*: clean thin-bordered rectangles (`rounded corners=1.5pt` max; layered stack for `x L` repeated blocks).
   - *Routing / gating / filter decisions*: compact diamond, split junction, or inline operator circle (`\oplus`, `\otimes`).
   - *Memory / KV cache / storage*: cylinder or indexed slot bank.
2. **Connector-by-role encoding:**
   - *Tensor & architecture flow*: crisp straight or orthogonal/elbow arrows (`0.75-0.9 pt`, sharp `Latex` or `Stealth` head).
   - *Feedback / iterative / RL loops*: smooth curved return arc visually closing the loop.
   - *Line style*: solid black/slate = primary forward/inference path; dashed = frozen reference, auxiliary loss, gradient, or training-only path.
3. **Highlight only the delta with luminous pastel fills (`12-18%` tint, never opaque bricks or rainbow text):** Keep frozen/passthrough blocks neutral light slate (`#F8FAFC` / `#F1F5F9` fill, `#64748B` `0.65-0.7 pt` border). For active modules, routed pathways, and opposing branches (`PGGT-Loc` / `BDNet` / `4DGT` Spotlight standard), prefer **luminous `12-18%` pastel fills** (`#D9ECF7` ice blue for dominant routes, `#FCE8D5` soft peach for opposing/anti-phase mechanisms, `#FEF9E7` warm cream for active readout heads) paired with `75-90%` saturated borders (`0.85-0.95 pt`) and **100% pure black `#000000` / `#111827` text everywhere**, avoiding harsh `100%`-opaque dark solid bricks with inverted white text against flat grayscale.
4. **Top-Conference Spotlight Geometry & Bus Craft (Avoid Dry Textbook Flowcharts):**
   - **Shape encodes dimensionality & scale:** Draw multi-scale coarse-to-fine pyramid stages (e.g., `RN4 -> RN3 -> RN2 -> RN1`) with **progressively wider stepped widths** along a shared centerline rather than identical flat boxes; draw `[C x H x W]` feature taps as **2-slice offset tensor stacks** (`2 bp` back-slice); draw dense spatial predictions (`Depth`, `Ray`, `Points`) as **double-frame stacked map plates** so tensors, pyramids, operators, and dense maps are distinguishable even with text blurred.
   - **Inline circular operator badges & rounded manifold buses:** Place merge/scale/concat operators (`+`, `\times`, `||`) inside crisp white-filled circular badges (`>= 13 bp` diameter so `figcheck.py` never flags mark-collision), route multi-branch fan-outs via smooth orthogonal buses (`rounded corners=2-3pt`) with `1.8 bp` filled junction dots, and anchor cross-branch interactions directly between the coupled blocks (never float arrows in empty space).
   - **Aligned shared boundaries & single bottom key:** In multi-panel architecture comparisons, align dashed encoder/decoder probe boundaries across vertically stacked panels, trim full-bleed `+` crosshairs into breathing gutters, and consolidate repeated legends into **one compact bottom key strip**.
5. **Positive node, endpoint & informative-density discipline (zero `border-left` stripes, zero hollow icons):** Every readout or endpoint in a diagram must be either **(a)** a clean `0.7 pt` black-bordered white rectangle containing pure black text/math, or **(b)** a sharp black arrow pointing directly to unboxed pure black text/math. **Never** place a colored vertical `border-left` callout stripe beside text. Regular-weight Arial/Helvetica inside nodes, `<= 15` words/box. Do **not** misread the 15-word cap as an excuse to draw tiny, overly abstract boxes that hide how architectures or interventions actually work: allocate enough width so internal tap connections, branch splits (e.g., coupled pyramid vs. dual-head split vs. external scale head vs. flat concat), and operator sites are concretely informative on their own, while body prose/captions point readers to the Appendix only for exhaustive layer-by-layer blueprints.

## 3. Anti-AI-Slop Red Lines (`figcheck.py` Hard `ERROR`s + `PaperDraw` + `PaperVizAgent`)

- **NO `border-left` colored vertical callout bars** (Notion/Markdown quote stripes) and **NO colored sidebar brackets `[`** (`figcheck.py` `ERROR slop`).
- **NO multi-colored blue/orange/green text labels or colored equations** (`figcheck.py` `ERROR ink`); keep text pure black (`#000000`) or neutral gray (`#475569`).
- **NO un-axised web progress-bar gauges** (gray track `#EDF2F7` + partial color bar without axis ticks); either draw a real open-axis plot with ticks or show real visual output plates.
- NO nested rounded gray dashboard cards (`#F8FAFC` card-inside-card web admin look).
- NO ALL-CAPS letter-spaced gray kickers, middle-dot separators (`·`), bold-italic headings, or sentence-long panel titles (`(a) Short 2-5 word noun phrase` only).
- NO decorative placeholder gray bars, drop shadows, conspicuous fill gradients, glossy pills, or cliché icons (robots, gears, magnifying glasses).
- NO AI-default `"violet + teal + orange"` palette combo, and NO baked-in `Figure 1:` caption text inside the canvas.

## 4. Tested Exact-Width Templates

### A. Standalone LaTeX `TikZ` (`pdflatex`, exact `bp` = `1/72 in` PDF points, zero Type 3)
TeX `1 pt` is `1/72.27 in` (`486pt` = `484.2` PDF pt, which fails slot checks!). Always use **`bp`** (`1 bp = 1/72 in`) in `\useasboundingbox` and `x=1bp, y=1bp`:

```latex
\documentclass[tikz,border=0pt]{standalone}
\usepackage[T1]{fontenc}
\usepackage[scaled=0.92]{helvet}     % Embedded Helvetica Type 1 outlines
\renewcommand{\familydefault}{\sfdefault}
\usepackage{amsmath}
\usepackage{newtxsf}                 % Sans-serif math matching Helvetica ($F_3$, $\eta_{\mathrm{bg}}$)
\usetikzlibrary{arrows.meta,positioning,fit,backgrounds,calc}

\definecolor{cOurs}{HTML}{0072B2}
\definecolor{cWarn}{HTML}{D55E00}
\definecolor{cSafe}{HTML}{009E73}
\definecolor{cFrozBg}{HTML}{F1F5F9}
\definecolor{cFrozEdge}{HTML}{64748B}

\tikzset{
  >=Latex,
  base/.style={font=\sffamily\fontsize{7.5}{9}\selectfont, text=black, align=center},
  frozen/.style={base, draw=cFrozEdge, fill=cFrozBg, line width=0.7pt, rounded corners=1.5pt, inner sep=3.5pt},
  delta/.style={base, draw=cOurs, fill=cOurs!12, line width=0.85pt, rounded corners=1.5pt, inner sep=3.5pt},
  tensor/.style={base, draw=black!80, fill=white, line width=0.7pt, inner sep=3pt},
  flow/.style={-{Latex[length=4.2bp,width=3.2bp]}, line width=0.75pt, draw=black!85},
  swap/.style={-{Latex[length=4.6bp,width=3.5bp]}, line width=1.1pt, draw=cOurs},
}

\begin{document}
\begin{tikzpicture}[x=1bp, y=1bp]
  % Exact ICML double-column width = 486bp (single-column = 234bp):
  \useasboundingbox (0,0) rectangle (486bp, 120bp);
  \node[frozen] (enc) at (70, 60) {Frozen Backbone};
  \node[delta]  (tap) at (220, 60) {Swap Tap $F_3$};
  \node[frozen] (dec) at (380, 60) {Readout $\eta_{\mathrm{bg}} = M/S$};
  \draw[flow] (enc) -- (tap);
  \draw[swap] (tap) -- (dec);
\end{tikzpicture}
\end{document}
```
*(If a figure deliberately uses Computer Modern math to mirror body equations verbatim, omit `\usepackage{newtxsf}` and pass `--allow-tex-math` to `tikz_preflight.py` / `figcheck.py`.)*

### B. Typst + `CeTZ 0.5.3` / `Fletcher 0.6.0` / `Tiptoe 0.4.0` (exact `pt` PDF)

```typst
#import "@preview/cetz:0.5.3" as cetz
#import "@preview/fletcher:0.6.0" as fletcher: diagram, node, edge

#set page(width: 486pt, height: 120pt, margin: 0pt, fill: white)
#set text(font: ("Arial", "Helvetica"), size: 7.5pt, fill: rgb("#111827"))

#place(top + left, dx: 8pt, dy: 14pt)[
  #diagram(
    spacing: (18pt, 12pt),
    node-stroke: 0.75pt + rgb("#64748B"),
    node-fill: rgb("#F1F5F9"),
    node-corner-radius: 1.5pt,
    node((0, 0), [Frozen Backbone]),
    edge("->", stroke: 0.75pt + black),
    node((1, 0), [Swap Tap $F_3$], fill: rgb("#E6F2FA"), stroke: 0.9pt + rgb("#0072B2")),
    edge("->", stroke: 1.0pt + rgb("#0072B2")),
    node((2, 0), [Spacing $eta_"bg" = M / S$]),
  )
]
```
