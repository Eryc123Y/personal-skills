# Visual Critic Checklist, Hard Veto Red Lines & Inspiration Lookup

After `figcheck.py` passes cleanly, inspect the high-DPI `.png` in **four separate focused passes** (`Pass 0: Cold-Skim Narrative -> Pass 1: Components -> Pass 2: Arrows -> Pass 3: Text & CVD`, synthesizing `bestpaper-writing` + `SciForma`) inside `paper-illustrator` so image reads stay isolated from main-session prompt cache (`> 150k` tokens).

## 1. Hard Veto Red Lines (Automatic Reject if Any Fires; `bestpaper-writing` + `PaperVizAgent` + `Research Soul`)

0. **Top-Conference Visual Narrative Vetos (`Pass 0` Cold Broad-Reviewer Gate):**
   - **Result-before-definition (unexplained symbols/interventions):** plotting swapped outputs, internal layer scores (`$F_3$`, `RN3`), or metric ratios (`$\eta_{\mathrm{bg}}$`) before visually showing the input setup and intervention boundary in an upstream panel or earlier figure.
   - **Abstract formula box without concrete visual anchor:** drawing an evaluation/method overview out of pure equation boxes and error bars without a real input/output example illustrating *why* naive baselines fail.
   - **Bare model-name list or over-abstracted hollow schematic:** comparing model families or baselines using text names alone (or tiny, empty geometric icons that convey zero real architectural mechanism) instead of placing spacious, concretely informative structural schematics/columns right next to the results, or dumping bare numeric main tables with no taxonomy/mechanism/regime explanation.
   - **Upside-down visual hierarchy or vertical-strip image slicing:** shrinking the physical/3D problem setup (e.g., 3D camera baseline placement) or core method mechanism into tiny corner icons, burying high-impact findings in tiny footnotes, or cropping photographs/maps into tall narrow vertical strips (`W/H < 0.70`) or flat slits that hide whole-scene geometry.
   - **Cross-figure asset or claim collision:** repeating the same qualitative map or mechanism sub-panel across two main figures instead of giving each figure one distinct claim in the paper's skim chain.

1. **Scientific Fidelity & Toy-Example Vetos:**
   - Any reversed causal arrow, missing conditioning link, or module contradicting the method text/caption.
   - **Unvalidated toy examples:** any illustrative heatmap, depth order, matrix dimension, or sign inside a schematic inset that is mathematically wrong or flipped relative to the claim (*simpler is fine; wrong is fatal*).
   - **Metric-visual normalization mismatch or indistinguishable fixed-view tiles:** plotting raw uncalibrated maps alongside a scale/shift-invariant metric, choosing a weak anchor where compared states look identical to the naked eye, omitting $\Delta$ shift maps on fixed-view 2D interventions, or picking a diverging-colormap (`RdBu_r`) example where opposing regimes share the same color polarity.
   - **Fabricated statistical indicators:** any error bar, shaded CI band, significance star, or curve value not backed by the verified `--data` JSON/CSV source.
2. **Conciseness & LaTeX Bounding-Box Vetos:**
   - **Box-ified prose (`> 15` words/box):** full sentences or raw multi-line equation dumps pasted inside diagram boxes instead of concise operator concepts.
   - **Non-rectangular LaTeX dead zone:** a protruding legend, stray callout, or lopsided branch that leaves `> 35-40%` of the rectangular float canvas blank (`figcheck.py` `WARN canvas`).
   - **Redundant bar-top numbers (`>= 8` bars):** numeric labels printed atop every bar when a panel has `>= 8` bars (keep direct bar-end labels only on compact `< 8`-bar summaries).
   - **Redundant prose legend:** a text box explaining in prose (`"Blue boxes indicate..."`) what inline labels or standard visual grouping already show.
3. **Readability, Pure-Black-Ink & Anti-Slop Vetos:**
   - **Multi-colored text / web UI chrome (`figcheck.py` `ERROR ink` / `ERROR slop`):** blue/orange/green colored labels or formulas, Notion-style `border-left` colored vertical callout stripes, colored sidebar group brackets `[`, or un-axised web progress-bar gauges.
   - **Image-starved or distorted-crop CV/3D teasers:** a CV/3D Figure 1 / Teaser lacking real RGB reference photographs (`< 35%` visual plate area), slicing images into unnatural vertical strips (`W/H < 0.70`), or using rainbow `turbo`/`jet` colormaps on ordered depth/scalar maps instead of `viridis`/`magma`.
   - **Red-green colorblind (CVD) confusion pairs (`figcheck.py` `WARN cvd`):** pairing two distinct series colors whose Deuteranopia or Protanopia CIE Lab distance falls below `11.0` (such as terracotta `#C95B32` with ochre `#B07D2B`, or blue `#1F5A96` with violet `#6D59A6`) without switching to Okabe-Ito (`#0072B2`, `#D55E00`, `#009E73`, `#E69F00`, `#CC79A7`, `#334155`) plus redundant markers/line styles.
   - Occluded labels, legends covering curves/bars, chaotic spaghetti arrow crossings, or unembedded / Type 3 / mismatched `STIXGeneral` serif math fonts (`figcheck.py` `ERROR` / `WARN`).
   - Webpage gray-card-inside-card dashboards, middle-dot (`·`) headers, sentence-long `(a)` panel titles, drop shadows, conspicuous gradients, cartoon icons, or baked-in `Figure 1:` captions.

## 2. Four-Pass Narrative & Visual Inspection Protocol (`bestpaper-writing` + `SciForma`)

- **Pass 0 (Cold Broad-Reviewer 30-Second Skim Narrative):** Cover the body text and read the figure as a generalist ICML/CVPR reviewer: verify left-to-right / top-to-bottom `Setup -> Visual/Structural Contrast -> Quantitative Verdict` flow, zero undefined forward-referenced symbols, structural cues adjacent to outcomes, and one self-contained claim matching the caption's opening takeaway sentence.
- **Pass 1 (Components & Hierarchy):** Check Figure-1-locked semantic color roles, frozen-gray vs active-accent contrast, rectangular canvas balance, aligned top/bottom panel baselines, and uniform white gutters.
- **Pass 2 (Arrows & Routing):** Verify arrow directions, solid (primary/inference) vs dashed (frozen/aux/training) consistency, clean terminations at box borders (zero overshoot into labels), and inline `\oplus`/`\otimes` junctions.
- **Pass 3 (Text, Math & CVD):** Verify `>= 6.5 pt` print legibility, single sans-serif family (`Arial/Helvetica` + `stixsans` or `newtxsf`), round axis ticks, zero `snake_case` slugs, colorblind-safe Okabe-Ito separation, and zero stray AI glyphs on Route C 3D insets.

## 3. Structural vs. Cosmetic Revision Discipline (Prevent Multi-Turn Drift)

- **Triage first (`CCF-Figure`):** If the topology itself fails to convey the core contrast, switch topology immediately instead of nudging coordinates.
- **Patch incrementally (`PaperVizAgent` / `PaperBanana-Interact`):** Once structure is sound, fix defects via **minimal coordinate, tick, or label patches** (max 3 rounds). Never rewrite a working figure script from scratch on round 2-3, which causes layout regression and forgotten alignments.

## 4. Optional Remote Skeleton Lookup (New Figure 1 / Overview Only)

Skip gallery lookups for routine plots. Use them only when designing a **new Figure 1 or Method Overview**, strictly inside `paper-illustrator`:

1. **Top-Conf Paper Figure Gallery (`5,595` CS/AI figures, 2023-2027):**
   ```bash
   uv run --no-project --with pillow python <skill-dir>/scripts/query_topconf.py \
     --query "depth,decoder,multi-view" --venue icml,neurips,iclr,cvpr \
     --pattern framework,architecture --ar-min 1.6 --ar-max 2.8 \
     --contact-sheet /tmp/refs_contact.jpg
   ```
   Ignore `score_gallery`; filter by domain keywords + `AR 1.6-2.8`; borrow **structural skeleton only** (parallel stream symmetry, cross-stream bridges, dashed boundaries), never clip-art icons or drop shadows.
2. **CNS Paper Figure Gallery API (`Nature/Science/Cell` multi-panel rhythm):** query `https://daydayup-xq.github.io/cns-paper-figure-gallery/api/v1/curated.json` for multi-panel layout proportions and restrained palettes.
