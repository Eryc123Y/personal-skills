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
Brief native `image-generator` with explicit negative constraints:
- Solid pure white `#FFFFFF` background with clean margins on all sides (no shadows spilling onto edges, no gray gradient studio backdrop).
- **Zero text, zero letters, zero numbers, zero arrows with labels, zero watermarks.**
- Explicit hex colors matching the target vector palette and clear horizontal/vertical spacing between sub-objects that will receive vector callouts.

Inspect the raw output image immediately. Regenerate if any stray letter, garbled glyph, wrong object count, or edge-touching crop appears.

### Step 2: Purify, Trim, and Measure Anchors (`prep_inset.py`)
```bash
uv run --no-project --with pillow --with numpy \
  python <skill-dir>/scripts/prep_inset.py raw_inset.jpg clean_inset.png \
  --bg-threshold 246 --pad 12 --anchor-band 0.78:1.0 --json
```
`prep_inset.py` turns near-white JPEG compression haze into exact `#FFFFFF`, trims uneven margins with uniform padding, writes lossless PNG, and outputs `aspect` plus horizontal `center_frac` anchors for every distinct subject inside `--anchor-band` so vector labels align deterministically.

### Step 3: Vector Assembly & Compilation
- **Typography rule:** Match the rest of the paper with **Arial / Helvetica** for labels and native Typst math italic (`$y_"p"$`, `$Delta d$`) for variables and equations.
- **Typst/CeTZ compilation:**
  ```bash
  typst compile figure.typ figure.pdf
  typst compile --format png --ppi 240 figure.typ figure.png
  ```
- **HTML/SVG compilation (alternative when math is simple):** Embed `<img src="clean_inset.png" />` inside a pinned `@page` HTML/SVG layout and render via `scripts/printpage.py`.
- **Deterministic check:** Run `scripts/figcheck.py` on the resulting vector `.pdf` to verify exact width, embedded fonts, legible text size, and zero vector label collisions, then visually inspect the rendered `.png` against `references/critic-checklist.md`.

## 4. Host Capability Boundary

If native `image-generator` is unavailable in the active runtime, report that boundary plainly instead of inventing an external API dependency, and offer pure Typst/CeTZ or HTML/SVG vector geometry as an explicit fallback.
