# Academic Diagram Style Guide

Adapted from the NeurIPS 2025 diagram style guide in `dwzhu-pku/PaperBanana` (Apache-2.0) and tailored for hybrid AI-inset plus Typst/CeTZ publication figures.

## 1. Core aesthetic: Soft Tech and Scientific Pastels

- Prefer pure white `#FFFFFF` page backgrounds with low-saturation tinted zones (`#F5F8FA`, `#E6F1F8`, `#FFF1DC`, `#E0F2F1`, `#F3E5F5`) to group logical stages or runs.
- Reserve higher saturation strictly for active focal components, swapped/highlighted paths, errors, or final outputs.
- Avoid heavy pure-black `#000000` strokes and saturated primary-color fills; use deep slate ink (`#132737`), muted slate (`#4D6272`), and soft hairline borders (`#CEDAE1`).

## 2. Semantic color encoding

Assign color by semantic role rather than decoration, and keep that mapping invariant across panels:

- **Trainable vs. frozen:** warm tones (amber `#87501B` / `#FFF1DC`, terracotta, coral) for trainable or active interventions; cool tones (steel blue `#24577C` / `#E6F1F8`, slate grey) for frozen weights or baseline paths.
- **Comparison pairs:** high-contrast color-blind-safe pairings such as blue/amber, teal/coral, or indigo/ochre.
- **Neutral scaffolding:** light grey (`#DCE4EA`, `#B8C6D0`, `#F2F5F7`) for shared scenes, reference geometry, and unchanged structures so colored interventions pop immediately.

## 3. Shapes, containers, and hierarchy

- **Process modules:** subtle rounded or crisp bordered boxes with consistent stroke weight (`0.7pt` to `1.0pt`).
- **Tensors and slots:** uniform grids, aligned slot tiles, or isometric stacks when spatial depth matters.
- **Grouping:** align parallel panels or comparison rows cleanly along shared top and bottom baselines. Use dashed borders for optional scopes, stages, or zoomed-in macro-micro callouts.

## 4. Lines and arrows

- **Orthogonal / straight segments:** default for network architectures, aligned ablation runs, and tensor routing.
- **Curved / Bezier connectors:** use for high-level system loops or narrative flow when straight paths would cross boxes.
- **Flow semantics:** solid lines for forward data flow; dashed lines for auxiliary paths (gradients, skip connections, alternate baselines, or losses).

## 5. Typography and math separation

- **Labels and headers:** clean sans-serif (`Libertinus Sans`, `Inter`, `Helvetica`, or `Arial`). Bold for titles and key anchors; regular muted ink for subtitles and notes.
- **Math variables and formulas:** serif italic math notation rendered natively by Typst (`$y_"p"$`, `$frac(y_"p" - y_"r", y_"d" - y_"r")$`). Never bake equations into raster AI insets when Typst can render them as vectors.

## 6. Domain-specific visual cues

- **Computer Vision / 3D / XR:** minimalist isometric camera bodies, translucent viewing frustums, ray lines, point clouds, and clean matte geometric scenes (spheres, vases, blocks, arches) that convey foreground-vs-background depth without photorealistic clutter.
- **Agent / LLM systems:** clean modular cards, concise document/tool badges, and clear left-to-right or loop orchestration without visual clutter.
- **Theory / Optimization:** restrained grayscale with a single accent color, clean geometric manifolds, and crisp graph nodes.

## 7. Anti-patterns to avoid

- PowerPoint default heavy outlines or saturated rainbow boxes.
- Embedding figure captions (`Figure 1: ...`) inside the artwork canvas.
- Asking an image generator to render dense labels, subscripts, or formulas when Hybrid Typst composition is available.
- Mixing inconsistent perspectives or letting inset artwork touch its frame border without breathing room.
- Adding a separate text legend box when direct color-coded labels on the diagram already explain every color.
