# Route C: Hybrid Banana (3D / Conceptual Insets + Vector Overlay)

Adapted from `dwzhu-pku/PaperBanana` (Apache-2.0) and Eric's `paper-diagram` workflow. Use this route whenever a paper figure needs visual elements that code draws poorly (isometric 3D scenes, camera frustums, optical/XR glasses geometry, point clouds, depth slices, or visual metaphors) while keeping all labels, math, arrows, and alignment ticks 100% vector.

## 1. Mode Choice

1. **Hybrid mode (default, strongly preferred):** Call native `image-generator` **only** for pure-white, zero-text 3D or conceptual insets. Purify, crop, and measure anchors with `scripts/prep_inset.py`. Assemble all text, equations, slots, arrows, and panel frames as vectors in **Typst/CeTZ** (best when math formulas appear) or **HTML/CSS + Inline SVG** (`scripts/printpage.py`).
2. **Full-image teaser mode (exception only):** Use `image-generator` for the whole canvas only on narrative Figure 1 teasers with zero dense math and minimal text. If text legibility or arrow topology degrades after one revision, immediately switch to Hybrid mode.

Do NOT rely on text-to-image models to draw plain block diagrams, flowcharts, plots, or tables (use Route A or B instead).

For a **new paper's Figure 1 / Method Overview**, pair this route with (1) an optional one-shot `scripts/query_topconf.py --contact-sheet` skeleton lookup (`references/critic-checklist.md` §5) to lock dual-stream topology and dashed module boundaries, and (2) `bestpaper-writing` (`references/figures.md`) for a bold takeaway-first, color-matched caption. Keep pure-vector Route A/B for fast-iterating plots and schematics because raster 3D insets require regeneration if camera poses or geometry change. Always run high-res PNG review after `figcheck.py` because PDF text/stroke heuristics do not catch SVG paint-order occlusion or raster-inset overlaps.

## 2. Soft-Tech Palette & Semantic Encoding (NeurIPS / CVPR Style)

Assign color strictly by semantic role and keep it invariant across panels:

- **Backgrounds & scaffolding:** Pure white `#FFFFFF` page canvas; low-saturation zones (`#F5F8FA`, `#E6F1F8`, `#FFF1DC`, `#E0F2F1`) for logical stages; neutral matte gray (`#DCE4EA`, `#B8C6D0`) for shared unchanged 3D geometry so colored focal cues pop.
- **Trainable / active / intervention vs frozen / baseline:** Warm tones (amber `#87501B` / `#FFF1DC`, coral `#DC8969`) vs cool tones (steel blue `#24577C` / `#E6F1F8`, Princeton blue `#1B76D2`, indigo `#483E8C`).
- **CV / 3D / XR cues:** Minimalist matte isometric camera bodies, translucent viewing frustums, crisp ray lines, clean geometric primitives (spheres, blocks, vases, arches) conveying foreground-vs-background depth without photorealistic background clutter.

## 3. Step-by-Step Hybrid Pipeline

### Step 1: Generate Zero-Text Pure-White Insets
Brief native `image-generator` with concrete geometric and negative constraints:
- Solid pure white `#FFFFFF` background with clean margins on all sides (no shadows spilling onto edges, no gray gradient studio backdrop).
- **Zero text, zero letters, zero numbers, zero arrows with labels, zero watermarks.**
- **Ban vague style buzzwords (`CCF-Figure`):** never prompt with `"high-end"`, `"sci-fi"`, `"futuristic"`, or `"tech aesthetic"` (which trigger neon glows and commercial poster chrome); specify flat-shaded matte technical illustration, explicit hex colors matching Figure 1's locked palette, and clear spacing between objects receiving vector callouts.
- Explicit negative suffix: `No drop shadows, glow effects, neon gradients, textures, or poster borders.`

Inspect the raw output image immediately. Regenerate if any stray letter, garbled glyph, wrong object count, or edge-touching crop appears.

### Step 2: Purify, Trim, and Measure Anchors (`prep_inset.py`)
```bash
uv run --no-project --with pillow --with numpy \
  python <skill-dir>/scripts/prep_inset.py raw_inset.jpg clean_inset.png \
  --bg-threshold 246 --pad 12 --anchor-band 0.78:1.0 --json
```
`prep_inset.py` turns near-white JPEG compression haze into exact `#FFFFFF`, trims uneven margins with uniform padding, writes lossless PNG, and outputs `aspect` plus horizontal `center_frac` anchors for every distinct subject inside `--anchor-band` so vector labels align deterministically.

### Step 3: Vector Assembly & Compilation
- **Typography rule:** Match the rest of the paper with **Arial / Helvetica** for labels and consistent sans-serif or TeX math for equations.
- **Typst + `Tiptoe 0.4.0` / `CeTZ 0.5.3` compilation (recommended):** `#import "@preview/tiptoe:0.4.0"` places lightweight configurable vector callout arrows directly over `#image("clean_inset.png")` without full canvas boilerplate; audit in one step via `scripts/typst_preflight.py --venue <slot>`.
- **Standalone LaTeX `TikZ` compilation:** Embed `\includegraphics` inside `\begin{tikzpicture}[x=1bp,y=1bp]` (`\useasboundingbox`) and audit via `scripts/tikz_preflight.py --venue <slot>`.
- **HTML/SVG compilation (math-free fallback):** Embed `<img src="clean_inset.png" />` inside a pinned `@page` HTML/SVG layout and render via `scripts/printpage.py`.
- **Visual critic pass:** Inspect the rendered `.png` in three passes (`Components -> Arrows -> Text`) against `references/critic-checklist.md`, explicitly fact-checking the toy 3D geometry/ordering shown in the inset.

## 4. Host Capability Boundary

If native `image-generator` is unavailable in the active runtime, report that boundary plainly instead of inventing an external API dependency, and offer pure Typst/CeTZ or HTML/SVG vector geometry as an explicit fallback.
