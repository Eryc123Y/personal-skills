# Route B: Vector Diagrams (HTML/SVG -> Chrome PDF, Typst/CeTZ, TikZ)

Use pure vector code for architecture pipelines, dataflow schematics, causal/routing graphs, and side-by-side method comparisons (`Old vs. Ours`). Code keeps every label editable, arrows exact, and text infinitely sharp when zoomed in the PDF.

## 1. Tool Selection Inside Route B

| Tool | Best For | Compilation Command |
| :--- | :--- | :--- |
| **HTML/CSS Grid + Inline SVG (recommended default)** | Architecture diagrams, multi-panel conceptual overviews, clean side-by-side comparisons, rapid multi-option layout exploration (3 options in one `.html`) | `uv run --no-project --with pymupdf python <skill-dir>/scripts/printpage.py fig.html fig.pdf` |
| **Typst + CeTZ / Fletcher** | Math-heavy schematics (equations inside nodes, subscripts, integrals, tensor slots), Hybrid Banana vector overlays | `typst compile fig.typ fig.pdf && typst compile --format png --ppi 240 fig.typ fig.png` |
| **LaTeX TikZ** | Small inline math diagrams that must share exact LaTeX preamble macros | `latexmk -pdf -interaction=nonstopmode fig.tex` |

## 2. Topology & Princeton Academic Diagram Style Rules

1. **Choose topology by claim role (no reflex 3-box pipelines):** Do not force every paper into `Input -> Model -> Output`. Use *side-by-side contrast* or *local zoom-in* for mechanism/probing papers, *controlled protocol/matrix* for evaluation benchmarks, and *closed-loop cycles* (with a visibly closed feedback arrow) for embodied/RL/iterative systems.
2. **Hard capacity budget (one core storyline):** Cap single-column diagrams (`234-252 pt`) at `5-7` primary blocks, `6-10` arrows, and `<= 85` words; cap double-column diagrams (`396-515 pt`) at `8-12` primary blocks, `12-18` arrows, and `<= 145` words. Move secondary sub-pipelines to the appendix, and translate all `snake_case` code identifiers into manuscript terms/symbols.
3. **Side-by-side contrast (`Prior vs. Ours`):** When isolating a failure or proposing a cleaner mechanism, pair baseline and proposed paths with identical module notation and concrete numbers/shapes so the delta reads in 3 seconds.
4. **Pure black primary ink:** Text, thin box borders (`0.75` to `1.0 pt`), and arrows default to pure black (`#000000`) or deep slate (`#132737`). Gray is strictly secondary; never make medium gray the darkest ink on the canvas (webpage look).
5. **Do not bold diagram text globally:** Regular weight Arial/Helvetica reads cleaner inside boxes. Bold at most 1 to 2 focal words or panel headers (`(a)`, `(b)`).
6. **Tight box fit and short arrows:** Size boxes cleanly around their labels (no cavernous empty padding on all four sides). Keep arrows short so they bridge the gap cleanly rather than leaving giant empty spans with tiny floating arrows.
7. **Thin, sharp, borderless arrows:** Use crisp straight/orthogonal black arrows with sharp triangular arrowheads (`markerWidth="6" markerHeight="6"`). Use solid lines for primary forward flow and dashed lines for auxiliary/residual/frozen paths.
8. **Colored background blocks instead of dividing lines:** Group related stages with pale tinted background panels (`#F4F7FA`, `#EEF5FC`, `#FDF3EC`) separated by clean white gaps rather than heavy divider lines. Dark fill + crisp white text works well for highlighting one key operator block.
9. **Closed containers:** Large colored prompt or stage boxes must close cleanly on all four sides.

## 3. Anti-AI-HTML Checklist (Avoid These Webpage Artifacts)

- NO ALL-CAPS category labels (`INPUT LAYER`, `ENCODER STAGE`) in letter-spaced gray text.
- NO soft CSS `box-shadow` cards, gradient buttons, rounded glossy pills, or cartoon emoji/icons.
- NO gray curved bezier noodles when orthogonal or straight black arrows are clearer.
- NO baked-in figure caption (`Figure 1: ...`) inside the HTML canvas.

## 4. Exact-Point HTML + Inline SVG Template

Every HTML diagram MUST pin its print dimensions in points via `@page` and match `body` exactly so `printpage.py` prints a single exact-width vector PDF:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <style>
    @page { size: 486pt 160pt; margin: 0; }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    html, body {
      width: 486pt;
      height: 160pt;
      background: #ffffff;
      font-family: Arial, Helvetica, "DejaVu Sans", sans-serif;
      font-size: 8pt;
      color: #000000;
      -webkit-print-color-adjust: exact;
      print-color-adjust: exact;
    }
    .canvas {
      position: relative;
      width: 486pt;
      height: 160pt;
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 10pt;
      padding: 6pt;
    }
    .panel {
      background: #f5f7fa;
      padding: 8pt;
      display: flex;
      flex-direction: column;
      gap: 6pt;
    }
    .panel-title { font-size: 8.5pt; font-weight: 600; color: #000000; }
    .box {
      border: 0.8pt solid #000000;
      background: #ffffff;
      padding: 4pt 7pt;
      text-align: center;
      font-weight: 400;
      line-height: 1.25;
    }
    .box.ours {
      background: #1b76d2;
      color: #ffffff;
      border-color: #1b76d2;
    }
  </style>
</head>
<body>
  <div class="canvas">
    <div class="panel">
      <div class="panel-title">(a) Baseline routing</div>
      <div class="box">Monocular encoder</div>
      <div class="box">Unconditioned decoder</div>
    </div>
    <div class="panel">
      <div class="panel-title">(b) Proposed view-aware routing</div>
      <div class="box">Monocular encoder</div>
      <div class="box ours">View-routed decoder block</div>
    </div>
  </div>
</body>
</html>
```

Render and audit:
```bash
uv run --no-project --with pymupdf python <skill-dir>/scripts/printpage.py fig.html fig.pdf
uv run --no-project --with pymupdf python <skill-dir>/scripts/figcheck.py fig.pdf --width 486 --floor 6.5
```

## 5. Multi-Option Exploration Tip (Figure 1 / Overview)

Before polishing a major method diagram, sketch 2 to 3 distinct structural layouts (for example: left-to-right flow vs top-down stacked contrast vs macro-micro breakout) so Eric can pick the clearest visual metaphor in one glance before locking final typography and arrows.
