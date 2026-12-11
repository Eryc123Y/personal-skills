---
name: paper-diagram
description: >-
  Create publication-quality academic method diagrams, pipeline overviews, and
  Figure 1 conceptual illustrations for ML, CV, and 3D papers in Antigravity
  using a Planner-Stylist-Generate-Critic workflow. Defaults to a hybrid
  pipeline (text-free 3D or conceptual insets via native image-generator plus
  vector typography, math, arrows, and layout in Typst/CeTZ) and supports
  full-image generation for narrative teasers. Not for experimental data plots
  (paper-figures), software/UML/infrastructure diagrams (d2-diagram),
  explanatory comics or storyboards (paper-comic), or AIGC slide decks
  (paper-deck).
---

# Paper diagram

Produce camera-ready academic method diagrams and conceptual illustrations by combining structured visual planning, top-venue styling, native image generation (`image-generator`), Typst/CeTZ vector assembly, and visual critique.

## Mode selection

Choose the rendering mode before generating anything:

1. **Hybrid mode (default for method, architecture, and protocol diagrams):** Use native `image-generator` only for **pure-white, zero-text** 3D or conceptual visual assets (camera frustums, 3D scenes, sensor setups, visual metaphors). Render all labels, equations, arrows, slots, brackets, and borders in **Typst/CeTZ** so typography and math stay razor-sharp and trivially editable.
2. **Full-image mode (for narrative Figure 1 or visual teasers without dense equations):** Run the full Planner -> Stylist -> `image-generator` -> Critic loop directly on the whole canvas. Switch to Hybrid mode if text legibility, math notation, or arrow topology degrades after one revision.

When the figure's overall narrative or paradigm is still undecided, clarify the claim first (or consult `figure-designer` when enabled). Never invent experimental results, metrics, baselines, or method components.

## Workflow

### 1. Plan (Planner)

- Read the exact method section, caption, or user spec. Identify the single claim the figure carries, its inputs, transformations, outputs, and comparison baseline.
- Choose one compact visual metaphor (left-to-right pipeline, aligned comparison rows, layered stack, macro-micro breakout, or control loop).
- Pick a domain style from [references/neurips-diagram-style.md](references/neurips-diagram-style.md) (Computer Vision / 3D, Agent / LLM, or Theory / Optimization).
- Lock a consistent semantic color map across the entire figure (for example: trainable warm vs. frozen cool, or donor amber vs. recipient steel blue).
- If the user provides 1 to 3 reference figures from target papers, match their visual hierarchy and restraint without copying their content.

### 2. Style (Stylist)

- Apply [references/neurips-diagram-style.md](references/neurips-diagram-style.md) to refine container backgrounds, border weights, line styles (solid forward flow vs. dashed auxiliary flow), and typography separation (sans-serif labels vs. serif italic math variables).
- Preserve all scientific semantics verbatim; styling never alters method logic.
- Exclude figure captions (`Figure 1: ...`) from inside the image artwork unless the user explicitly asks for an embedded title bar (such as a standalone preview card).

### 3. Generate and assemble

**In Hybrid mode:**

1. Generate each conceptual inset with native `image-generator` using explicit constraints:
   - Pure solid white `#FFFFFF` background with clean margins.
   - **Zero text, zero letters, zero numbers, zero watermarks.**
   - Exact palette hex codes matching the Typst theme and clear spatial separation between sub-elements that will receive vector callouts.
2. Inspect the raw generated image directly before using it. Regenerate if it contains stray text, wrong object count, or broken geometry.
3. Clean and measure the inset with `scripts/prep_inset.py`:
   ```bash
   uv run --no-project --with pillow --with numpy \
     python <skill-dir>/scripts/prep_inset.py input.jpg inset.png \
     --anchor-band 0.78:1.0 --json
   ```
   Use the reported `aspect` and `anchors` horizontal center fractions to align Typst labels and tick marks deterministically.
4. Author the Typst/CeTZ canvas at realistic single-column (~240 pt) or double-column (~500 to 730 pt) proportions, then compile both vector PDF and preview PNG:
   ```bash
   typst compile figure.typ figure.pdf
   typst compile --format png --ppi 240 figure.typ figure.png
   ```

**In Full-image mode:**

1. Write a concrete visual specification (composition, zones, exact short labels, arrow connectivity, color palette, aspect ratio).
2. Generate with native `image-generator`, then inspect the output directly.

### 4. Visual Critic loop (Mandatory)

Inspect every rendered PNG directly against [references/critic-checklist.md](references/critic-checklist.md). Check:

- Scientific fidelity to the method text and caption (no hallucinated blocks, no misconnected arrows).
- Text and math rendering (no collisions, clipping, illegible tiny font, or broken subscripts).
- Visual polish (balanced panel heights, clean breathing room inside frames, exact tick-to-subject alignment, no redundant color legends).

Perform at least one targeted fix pass whenever any defect is found, then re-render and re-inspect before delivering.

## Host capability boundary

This skill assumes native host image generation (`image-generator` in Antigravity). If native image generation is unavailable in the current client, report that limitation plainly instead of silently substituting a different workflow, and offer pure Typst/CeTZ or D2 as an explicit alternative.

## Deliverables

Provide the preview PNG, vector PDF, editable `.typ` source (in Hybrid mode), and any processed inset assets, along with a concise summary of what was verified visually.
