# Visual Critic Checklist & Optional Inspiration Lookup

Inspect the rendered high-DPI `.png` directly (and `figcheck.py` output) before declaring any figure ready. In long main research sessions (`> 150k` tokens), run this visual inspection inside `paper-illustrator` so image reads stay isolated from main-session prompt cache.

## 1. Scientific Fidelity (Highest Priority)

- [ ] Every module, input, routing arrow, baseline, and output matches the exact method text and caption.
- [ ] Zero fabricated curves, hallucinated components, or hand-transcribed numbers (quantitative plots trace directly to verified result files).
- [ ] Axis scales, baselines (bars from zero unless explicitly justified), error-bar definitions, and sample counts `n` are honest and stated in the caption.
- [ ] Arrow directions, solid vs dashed semantics, and math notation match the manuscript verbatim.

## 2. Deterministic Print & Typography Gate (`figcheck.py`)

- [ ] Exact slot width (`abs(W - target) <= 0.75 pt`), single page, zero clipping at page edges.
- [ ] All fonts embedded, **zero Type 3 fonts**, consistent **Arial / Helvetica** (or explicit paper-wide editorial override) across all labels.
- [ ] Minimum font size `>= 6.5 pt` at true print width; ticks and legends look close to caption size at 100% PDF zoom.
- [ ] Zero text-on-text collisions, zero accidental lines slicing through text, and minimum stroke width `>= 0.4 pt`.

## 3. Visual Restraint & Composition

- [ ] **No AI-slop artifacts:** no gray-on-gray webpage feel, no ALL-CAPS gray headers, no drop shadows, no glossy pills, no cartoon icons, no globally bolded box labels, no baked-in `Figure 1:` captions.
- [ ] **Balanced whitespace:** boxes fit their text cleanly; arrows bridge gaps cleanly without huge empty spans; side-by-side panels align flush along top/bottom baselines and share a centered gap.
- [ ] **Color & grayscale accessibility:** 2 to 3 semantic accents max, color-blind safe (no red-green contrasts), verified with `scripts/palette_audit.py`, plus redundant encoding (markers, line styles, hatches, or direct labels).
- [ ] **Hybrid insets (Route C):** zero stray AI text/letters/watermarks, pure `#FFFFFF` background, clean margins inside frames, and exact vector label alignment to inset subjects.

## 4. Revision Rule

- Fix defects with targeted coordinate, spacing, tick, or inset edits rather than discarding a working layout.
- Re-render, re-run `figcheck.py`, and re-inspect the updated PNG after each fix pass. Stop as soon as every checklist item passes cleanly.

## 5. Optional Remote Inspiration: CNS Paper Figure Gallery API

When brainstorming multi-panel visual hierarchy, panel rhythm, or publication palettes (without cloning any repository), query the live static JSON index from `daydayup-xq/cns-paper-figure-gallery` via `jina` `read_url` or `curl -sS`:

- Curated top-journal picks: `https://daydayup-xq.github.io/cns-paper-figure-gallery/api/v1/curated.json`
- Full metadata index (filter by `chart_types`, `journal`, `year`, `tags`): `https://daydayup-xq.github.io/cns-paper-figure-gallery/api/v1/index.json`

Use returned entries strictly for layout structure and palette inspiration; never copy third-party content or data, and always keep our own CV/ML Arial/Helvetica typography and venue column widths.
