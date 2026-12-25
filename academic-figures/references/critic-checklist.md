# Visual Critic Checklist & Optional Inspiration Lookup

Inspect the rendered high-DPI `.png` directly (and `figcheck.py` output) before declaring any figure ready. In long main research sessions (`> 150k` tokens), run this visual inspection inside `paper-illustrator` so image reads stay isolated from main-session prompt cache.

## 1. Scientific Fidelity (Highest Priority)

- [ ] Every module, input, routing arrow, baseline, and output matches the exact method text and caption.
- [ ] Zero fabricated curves, hallucinated components, or hand-transcribed numbers (quantitative plots trace directly to verified result files).
- [ ] Axis scales, baselines (bars from zero unless explicitly justified), error-bar definitions, and sample counts `n` are honest and stated in the caption.
- [ ] Arrow directions, solid vs dashed semantics, and math notation match the manuscript verbatim.

## 2. Deterministic Print, Typography & Density Gate (`figcheck.py`)

- [ ] Exact slot width (`abs(W - target) <= 0.75 pt`), single page, zero clipping at page edges.
- [ ] All fonts embedded, **zero Type 3 fonts**, **zero unintended mixed font families**, consistent **Arial / Helvetica** + `stixsans` math fallback, and natural `0.70` subscript proportions (no `SHRINK_FACTOR` hacks).
- [ ] Base labels/ticks `>= 6.5 pt` at true print width (short adjacent optical sub/superscripts `>= 4.5 pt`).
- [ ] Zero `snake_case` code slugs or `.json`/`.pt` filenames in visible labels (`WARN jargon` = 0), and total words within slot budget (`<= 85` single-col / `<= 145` double-col; primary blocks `<= 5-7` single / `<= 8-12` double).
- [ ] Zero text-on-text collisions, zero accidental lines slicing through text, and minimum stroke width `>= 0.4 pt`.

## 3. Visual Restraint & Composition

- [ ] **No AI-slop artifacts:** no gray-on-gray webpage feel, no ALL-CAPS gray headers, no drop shadows, no glossy pills, no cartoon icons, no globally bolded box labels, no baked-in `Figure 1:` captions.
- [ ] **Balanced whitespace:** boxes fit their text cleanly; arrows bridge gaps cleanly without huge empty spans; side-by-side panels align flush along top/bottom baselines and share a centered gap.
- [ ] **Color & grayscale accessibility:** 2 to 3 semantic accents max, color-blind safe (no red-green contrasts), verified with `scripts/palette_audit.py`, plus redundant encoding (markers, line styles, hatches, or direct labels).
- [ ] **Hybrid insets (Route C):** zero stray AI text/letters/watermarks, pure `#FFFFFF` background, clean margins inside frames, and exact vector label alignment to inset subjects.

## 4. Revision Rule

- Fix defects with targeted coordinate, spacing, tick, or inset edits rather than discarding a working layout.
- Re-render, re-run `figcheck.py`, and re-inspect the updated PNG after each fix pass. Stop as soon as every checklist item passes cleanly.

## 5. Optional Remote Inspiration (Zero Vendored Code)

Skip gallery lookups for routine plots or settled schematics. Use them only when designing a new paper's **Figure 1** or **Method Overview**, ideally inside `paper-illustrator` so reference image reads stay out of the main research session.

### A. Top-Conf Paper Figure Gallery (CS/AI Venues: ICLR, ICML, NeurIPS, CVPR, ACL, AAAI)

Query `qwdwqfwq/topconf-paper-figure-gallery` (`5,595` curated main figures, 2023-2027) via `scripts/query_topconf.py`, which caches `https://topconf-paper-figure-gallery.cn/data/figures.json` outside Git (`~/.cache/academic-figures/`):

```bash
# Metadata shortlist (no images downloaded)
python3 -B <skill-dir>/scripts/query_topconf.py \
  --query "depth,decoder,multi-view,routing" \
  --venue icml,neurips,iclr,cvpr --pattern framework,architecture,pipeline \
  --ar-min 1.6 --ar-max 2.8 --top 8

# Single 2x2 contact sheet for one-shot visual inspection in paper-illustrator
uv run --no-project --with pillow python <skill-dir>/scripts/query_topconf.py \
  --query "depth,decoder,multi-view" \
  --venue icml,neurips,iclr,cvpr --pattern framework,architecture \
  --ar-min 1.6 --ar-max 2.8 --contact-sheet /path/to/refs_contact.jpg
```

**Empirical filtering rules (from controlled A/B/C/D tests):**
- **Ignore `score_gallery`:** missing on most newer entries and biased toward ultra-wide banners (`AR > 3.4`). Filter strictly by domain keywords and `AR 1.6-2.8`.
- **Metadata alone barely moves layout quality:** `aspect_ratio` and `pattern` help size the canvas, while visual structure requires inspecting the compact contact sheet (at most 1-2 strongly task-matched figures usually carry the signal; coarse poster-style oral/spotlight figures often act only as negative examples).
- **Borrow skeleton only, never decor:** take parallel stream symmetry, cross-stream swap bridges, dashed module boundaries, and dual-accent restraint; explicitly reject drop shadows, clip-art icons, rotated input photos, rainbow matrices, and vertical text.
- **High-res PNG review stays mandatory:** `figcheck.py` catches PDF font/collision issues but misses SVG z-order occlusion and raster-inset overlaps.

### B. CNS Paper Figure Gallery API (Multi-Panel Nature/Science/Cell Style)

When brainstorming multi-panel scientific rhythm or publication palettes, query the live static JSON index from `daydayup-xq/cns-paper-figure-gallery` via `jina` `read_url` or `curl -sS`:

- Curated top-journal picks: `https://daydayup-xq.github.io/cns-paper-figure-gallery/api/v1/curated.json`
- Full metadata index (filter by `chart_types`, `journal`, `year`, `tags`): `https://daydayup-xq.github.io/cns-paper-figure-gallery/api/v1/index.json`

Use returned entries strictly for layout structure and palette inspiration; never copy third-party content or data, and always keep our own CV/ML Arial/Helvetica typography and venue column widths.
