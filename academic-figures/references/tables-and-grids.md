# Route D: Publication LaTeX Tables & CV Qualitative Grids

Combines Princeton / Kaiming He (MAE) three-rule LaTeX table standards, `PaperDraw` open/banded table hygiene, and CV qualitative comparison + ROI error-map boards.

## 1. LaTeX Table Rules (Kaiming He / Princeton Standard)

1. **Zero vertical lines:** Never use `|` in `\begin{tabular}{...}`. Horizontal hierarchy and clean column spacing carry the structure.
2. **Equal numeric column widths:** Use fixed-width centered `x{...}` columns for numbers so headers center cleanly over equal-width columns.
3. **Generous row spacing:** Do not squeeze rows tightly. Use `\tablestyle{4pt}{1.1}` (or `1.05` when tight) for balanced breathing room.
4. **Bold only the best value per column:** Never bold entire rows, method names, or every header. Optionally underline the second-best value when standard in the sub-field.
5. **Consistent numeric precision:** Use 1 decimal place (`81.2`) in most benchmark tables unless the metric standard demands 2 or 3 (e.g., LPIPS `0.042`). Match precision across every cell in a column.
6. **Generated from data, never hand-typed:** Generate table bodies programmatically from verified result JSON/CSV files. When restyling a table, compare old vs new cell numbers by script to prove zero transcription drift.
7. **Narrative & self-contained informative design (zero bare number dumps):** Main-body tables are core storytelling instruments in the Zero-Body Skim Chain (`Abstract + Intro + Figures + Tables`), not passive spreadsheets:
   - *Conceptual positioning tables (Table 1)*: Contrast closest prior works across explicit mechanism, boundary, invariance, and verification columns grouped under 2-tier `\cmidrule` super-headers (muting absent baseline features in neutral slate `#64748B` and shading our row lightly in `#EEF4FA`) so a scanner grasps our structural delta in 5 seconds.
   - *Taxonomy- & mechanism-grounded empirical tables*: When comparing heterogeneous architectures, regimes, or protocol checks, do not print bare model names next to raw numbers. Pair metrics with **(a)** clear class/family visual hierarchy (e.g., colorblind-safe outlined taxonomy pills `\clspill` for primary classes plus `\subrow` `$\llcorner$` indentation for within-family variants), **(b)** a concise **Mechanism / Topology column** stating the structural difference driving the numbers, and **(c)** a **Diagnostic Takeaway / Regime column** summarizing the scientific verdict per row.

### Standard MAE / Princeton Preamble Macros & Template
```latex
\usepackage{array}
\newcolumntype{x}[1]{>{\centering\arraybackslash}p{#1pt}}

\newlength\savewidth
\newcommand\shline{\noalign{\global\savewidth\arrayrulewidth
  \global\arrayrulewidth 1pt}\hline\noalign{\global\arrayrulewidth\savewidth}}

\newcommand{\tablestyle}[2]{\setlength{\tabcolsep}{#1}%
  \renewcommand{\arraystretch}{#2}\centering\footnotesize}
```

```latex
\begin{table}[t]
{\tablestyle{4pt}{1.1}
\begin{tabular}{lx{52}x{52}x{52}}
method & metric A ($\uparrow$) & params (M) & latency (ms) \\
\shline
Baseline A & 76.1 & 25.6 & 14.2 \\
Baseline B & 81.8 & 86.6 & 31.5 \\
\rowcolor{gray!10}
ours & \textbf{83.1} & 28.4 & \textbf{9.8} \\
\shline
\end{tabular}}
\caption{Comparison with prior methods on Benchmark X. Bold denotes the best result per column.}
\label{tab:main}
\end{table}
```

### Open vs Banded Variants & Pitfalls (`PaperDraw`)
- **Open (appendix / compact):** `booktabs` (`\toprule`, `\midrule`, `\bottomrule`) with `@{}` flush edges; group headers via `\addlinespace[3pt]` + `\multicolumn{n}{@{}l@{}}{\textbf{Group}}` + `\cmidrule(l{0pt}r{0pt}){1-n}`.
- **Banded (dense main tables):** When using `\rowcolor` alternating bands with `booktabs`, set `\setlength{\aboverulesep}{0pt}\setlength{\belowrulesep}{0pt}` and omit `@{}` edge trimming so tint bands meet rules cleanly without white gaps or overhang.
- **Avoid `\multicolumn{1}{c}{...}` overflow:** A header wider than its `p` or `x` column silently widens the column; stack two-line headers cleanly and verify on the compiled PDF with `scripts/onpage.py`.
- **Table captions:** Follow venue policy (ICML/NeurIPS place captions above tables; CVPR often places them below). Match `\captionsetup{font=footnotesize}` or venue default so captions visually separate from body text.

## 2. CV Qualitative Comparison Grids & ROI Error Heatmaps

For vision, depth, stereo, 3DGS, and generative papers, concrete visual examples are mandatory (never report only numbers):

1. **Consistent row/column alignment:** Columns = Input / Baselines / **Ours** / GT; rows = distinct scenes or failure/challenge regimes. Keep identical aspect ratios and tight `2` to `4 pt` white gutters (no thick colored borders around every tile).
2. **Enlarged ROI crops + magnified error maps:** Draw crisp color-coded bounding boxes on the full frame and place nearest-neighbor enlarged crops beside or beneath each method. Pair reconstruction outputs with `|Pred - GT|` error heatmaps on a **single shared `vmin`/`vmax` scale** across all compared methods (using `magma` or `inferno`, never red-green), and include the colorbar once on the right edge.
3. **Subtle `[Ours]` emphasis:** Highlight our column via a clean label `(Ours)` or a thin accent bar rather than loud neon borders in camera-ready papers (reserve bright green borders strictly for internal diagnostic galleries).
4. **Include failure cases:** Show representative failure modes honestly in the Experiments or Appendix section so readers understand real operating boundaries.
5. **Metric-visual normalization parity & fixed-target shift maps:**
   - **Match metric invariance:** Apply the exact affine/scale normalization of the accompanying metric before colormapping (for example, plot scale-free $\tilde{d}(x) = (\hat{d}(x) - \hat{d}_{\mathrm{far}})/S$ when reporting $\eta_{\mathrm{bg}}$, never raw uncalibrated depth `[p2, p98]` whose background/near dynamic range compresses mid-plane shifts into `< 5%` of the colorbar).
   - **Programmatic anchor ranking & polarity check:** Rank all benchmark scenes programmatically before choosing a teaser or qualitative row so flagship demonstrations use strong, representative shifts rather than near-zero anchors (`|\Delta| < 0.02`). On diverging colormaps (`RdBu_r` `[-1, +1]`), verify pixel RGB polarity (`mean(R - B)`) in code so opposing regimes display unmistakable warm-red vs cool-blue contrast.
   - **Explicit $\Delta$ shift maps on fixed-target 2D interventions:** When comparing predictions on an identical 2D target view (where object silhouettes do not translate pixels), pair state maps with signed or magnitude difference maps ($\Delta \tilde{d} = \tilde{d} - \tilde{d}_{\mathrm{ref}}$) on a shared scale and assert quantitative pixel L1 separation in the asset generator.

## 3. Non-Destructive In-Page Check (`onpage.py`)

Verify how a table or figure sits inside the real two-column or single-column manuscript without modifying the manuscript files:
```bash
uv run --no-project --with pymupdf python <skill-dir>/scripts/onpage.py \
  --manuscript /path/to/paper --main main.tex --label tab:main \
  --picture table_body.tex --table --width 234 --out page_table.png
```
