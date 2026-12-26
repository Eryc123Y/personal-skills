# Route A: Matplotlib Publication Plots

Combines `scripts/paperfig.py` (adapted from `figures4papers`), Princeton `figure-guide` plot hygiene, and `PaperDraw` point-exact layout pitfalls.

## 1. Core Plot Rules

1. **True print size and landscape aspect:** Use `figure_size(venue, span, aspect)` at true column width. Line and scatter plots should be slightly wider than tall (`aspect` around `0.58` to `0.72`). Avoid tall portrait plots and avoid square panels unless plotting a square matrix or 1:1 parity plot.
2. **Typography, sans-serif math, and natural subscripts:** `apply_publication_style()` sets Arial -> Helvetica -> DejaVu Sans at `8 pt` (`7.2 pt` ticks/legends) with `mathtext.fallback = "stixsans"`, `pdf.fonttype = 42`, and `svg.fonttype = "none"`. **Never mutate `matplotlib._mathtext.SHRINK_FACTOR`** (keep natural `0.70` optical scaling so `$F_3$` proportions stay clean; `figcheck.py` permits short adjacent optical scripts down to `4.5 pt` while enforcing `>= 6.5 pt` on base labels). Translate all `snake_case` JSON keys into reader-facing axis/legend names.
3. **Round Y-axis ticks (mandatory):** Never accept raw auto-generated ticks like `30.3, 71.1, 96.9`. Set explicit round ticks (e.g., `[30, 50, 70, 90]` or `[7.5, 8.0, 8.5]`) using `set_round_yticks(ax, ticks)`.
4. **Minimal spines and faint dashed grid:** Keep top and right spines off. For line and scatter plots where readers need to read exact values, add a faint dashed horizontal grid via `style_clean_grid(ax, axis="y")` (`linestyle="--"`, `alpha=0.28`, `zorder=0`).
5. **Sharp bar rectangles from zero (vs high-baseline curves):** Keep bar corners strictly sharp (no rounded bars) with thin black edges (`0.6-0.8 pt`) and hatches when color alone could merge in grayscale. **Bar charts must start at `0`**; by contrast, line curves on high-baseline metrics (e.g., `> 80%` accuracy) may truncate the Y-axis cleanly with round ticks. Print direct numeric bar-end labels only when a panel has `< 8` bars (`PaperVizAgent` conciseness rule).
6. **Direct labels, uncertainty & Route B boundary:** Show 95% CI or seed std (`errors=` on bars, `bands=` on trends); never plot unverified error bars. Label curves directly beside endpoints when space permits, or place a single frameless shared legend above multi-panel plots. **Do not hand-draw complex neural architecture or protocol flowcharts with Matplotlib `Rectangle`/`FancyArrowPatch`** (use Route B standalone TikZ or Typst `Fletcher`/`CeTZ` instead).
7. **Horizontal transposition for crowded labels:** Never rotate x-axis category names vertically (`rotation=90`) under many columns; transpose to a horizontal bar chart so labels read left-to-right.

## 2. Validated Palettes (Built into `paperfig.py` and `palette_audit.py`)

| Palette | Hex Codes | Best Use |
| :--- | :--- | :--- |
| `zlab` (Princeton accent trio) | `#483E8C`, `#1B76D2`, `#DC8969` | Clean 2 to 3 series line/bar plots (indigo, crisp blue, warm coral) |
| `paperfig` (semantic default) | `#0F4D92`, `#8BCF8B`, `#B64342`, `#42949E`, `#9A4D8E`, `#767676` | Proposed method (`blue_main`), variants (greens), baselines (reds), reference (`neutral`) |
| `okabe_ito` (`CB_SAFE_COLORS`) | `#0072B2`, `#E69F00`, `#009E73`, `#D55E00`, `#CC79A7`, `#56B4E9`, `#000000` | 4+ series where strict color-blind separation is required |
| Heatmaps | `viridis` / `magma` (sequential), `RdBu_r` / `PuOr` (diverging, symmetric `vmin`/`vmax`) | Avoid red-green (`RdYlGn`) colormaps; annotate cell values with luminance-aware black/white text |

## 3. Patterns by Research Need

| Research Need | Plot Recipe | Key Detail |
| :--- | :--- | :--- |
| Method vs baselines over control (strength, budget, layers) | `make_trend(..., bands=...)` + shared top legend | Shade operating regime with `axvspan`; match x-axis sampling across methods |
| Ablation study | `make_grouped_bar(..., errors=..., hatches=...)` | Put full method first; variants share one hue family with stepped hatches/alpha |
| Pairwise preference / win rate | Horizontal bars with 95% CI + dashed `0.5` line | State tie handling and unit of CI (clips vs raters) |
| Per-scene / per-layer breakdown | `make_heatmap(..., annotate=True)` | Pair color with numeric cell text; never rely on color alone |
| Convergence / scaling law | `make_trend` on log-log axes + dashed reference slope | Label slope (`O(N^-1)`) directly on the reference line |
| Multi-seed / per-clip spread | Box or violin + jittered points via plain Matplotlib | Prefer distributions over mean-only bars when variance matters |

## 4. Minimal Runnable Template

```python
import sys
from pathlib import Path

sys.path.insert(0, "/path/to/academic-figures/scripts")
import paperfig as pf

pf.apply_publication_style()
fig, axes = pf.create_subplots(1, 2, figsize=pf.figure_size("icml", "double", aspect=0.38))

pf.make_trend(
    axes[0],
    x=[0, 2, 4, 6, 8],
    y_series=[[0.12, 0.28, 0.54, 0.72, 0.81], [0.11, 0.19, 0.31, 0.44, 0.52]],
    labels=["Ours", "Baseline"],
    colors=pf.ZLAB_COLORS[:2],
    markers=["o", "s"],
    xlabel="Layer depth",
    ylabel="Routing score (↑)",
)
pf.style_clean_grid(axes[0], axis="y")
pf.set_round_yticks(axes[0], [0.0, 0.2, 0.4, 0.6, 0.8])
axes[0].legend(loc="upper left")

pf.finalize_figure(fig, Path("figures/routing_curve"), formats=["pdf", "png"])
```

Run and audit:
```bash
uv run --no-project --with matplotlib --with numpy python plot.py
uv run --no-project --with pymupdf python <skill-dir>/scripts/figcheck.py figures/routing_curve.pdf --width 486 --floor 6.5
```

## 5. Known Pitfalls (`PaperDraw` + `paper-figures`)

- **Do not mix `tight_layout()` with manual coordinates:** `create_subplots()` defaults to `layout="constrained"`. If placing panels manually in exact points, disable both `constrained` and `tight_layout`.
- **Hatch fills and `figcheck.py`:** Diagonal hatches drawn behind text can trigger a benign `line passes through text` warning in `figcheck.py`; verify visually on the rendered PNG.
- **Avoid `bbox_inches="tight"` drift when exact slot width is critical:** When `figcheck.py` flags a small width mismatch (`> 0.75 pt`), adjust `figsize` or save with exact `figsize` (`pad=0` or explicit `subplots_adjust`) so `\includegraphics[width=\linewidth]` applies `1.0x` scale.
- **CFF `.otf` CJK fonts:** Matplotlib with `pdf.fonttype = 42` can drop CFF `.otf` CJK glyphs; convert to `.ttf` first if CJK labels are ever needed.
