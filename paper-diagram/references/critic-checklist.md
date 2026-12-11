# Visual Critic Checklist

Adapted from the diagram critic rubric in `dwzhu-pku/PaperBanana` (Apache-2.0), extended for hybrid AI-inset plus Typst/CeTZ diagrams. Inspect the rendered PNG directly against every item before final delivery.

## 1. Scientific fidelity (highest priority)

- Every module, input, swap/intervention, and output matches the supplied method text and caption.
- No hallucinated components, invented metrics, or unsupported claims appear anywhere in the graphic.
- Arrow directions, source/target endpoints, and branch conditions are exact (no misconnected arrows).
- Illustrative examples, slot indices, and equations are mathematically and notationally consistent with the paper.

## 2. Text, math, and caption hygiene

- No typos, garbled glyphs, clipped characters, or broken subscripts/superscripts.
- All labels remain legible when scaled to paper column width.
- No figure caption (`Figure 1: ...`) is baked into the artwork itself unless explicitly requested as a standalone preview header.
- No redundant standalone color legend box if elements are already directly color-labeled in place.

## 3. Hybrid inset and layout quality

- AI-generated insets contain **zero** stray text, letters, watermarks, or JPEG background haze (background is pure `#FFFFFF`).
- Every inset has clean breathing room inside its frame (no camera body, cone, or corner nearly touching a border).
- Vector labels and alignment ticks sit centered directly beneath or beside their target inset features with clear horizontal whitespace between adjacent labels.
- Parallel columns, stage headers, horizontal hairlines, and row blocks align flush at top and bottom edges.

## 4. Revision rule

- When defects are found, make targeted coordinate, spacing, or inset fixes rather than discarding a working layout.
- Re-render and visually inspect the updated PNG after each fix pass. Stop once every checklist item passes cleanly.
