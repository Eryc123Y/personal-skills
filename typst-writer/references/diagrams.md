# Diagrams and plots

Choose the smallest remote Typst Universe package that matches the visual structure.

## Package Selection (Late-2026 Verified Versions)

- **Tiny static callouts or vector overlays over 3D insets:** native Typst `box`/`place` + `@preview/tiptoe:0.4.0` (configurable arrowheads on native `line()`, `curve()`, `arc()` with zero CeTZ dependency).
- **Scientific data plots & charts (primary):** `@preview/lilaq:0.7.0` (line, scatter, bar, error bars, boxplot, quiver, colormesh, contour, colorbars, and native Typst math ticks; supersedes `cetz-plot` for standalone data figures).
- **Coordinate geometry & custom mathematical drawings:** `@preview/cetz:0.5.3` (`@preview/cetz-plot:0.1.4` only when embedding a simple chart directly inside an existing `cetz.canvas`).
- **Node-edge architectures, DAGs, automata & commutative diagrams:** `@preview/fletcher:0.6.0` (built on `cetz:0.5.3`; note v0.6 rewrote node/edge styling APIs relative to `0.5.x`).
- **Dense physics / tensor derivative notation inside labels:** `@preview/physica:0.9.8`.

Prefer editable `.typ` source over raster screenshots whenever the figure is structural or data-driven.

## Lilaq Scientific Plot Pattern (`lilaq:0.7.0`)

```typst
#import "@preview/lilaq:0.7.0" as lq

#figure(
  lq.diagram(
    width: 7.5cm,
    height: 4.6cm,
    xlabel: [Layer depth],
    ylabel: [Routing score],
    lq.plot((0, 2, 4, 6, 8), (0.12, 0.28, 0.54, 0.72, 0.81), mark: "o", label: [Ours]),
    lq.plot((0, 2, 4, 6, 8), (0.11, 0.19, 0.31, 0.44, 0.52), mark: "s", label: [Baseline]),
  ),
  caption: [Routing score across layer depth.],
) <fig:routing>
```

## CeTZ Coordinate Drawing Pattern (`cetz:0.5.3`)

```typst
#import "@preview/cetz:0.5.3" as cetz

#let blue = rgb("#0072b2")
#let muted = rgb("#64748b")

#figure(
  cetz.canvas(length: 0.7cm, {
    import cetz.draw: *
    line((-3, 0), (3, 0), mark: (end: "stealth"), stroke: muted + 0.7pt)
    line((0, -2), (0, 2), mark: (end: "stealth"), stroke: muted + 0.7pt)
    line((-2.5, -1.2), (-1, 0.2), (0.5, 1.1), (2.4, 1.5), stroke: blue + 1.4pt)
    content((2.6, -0.3), text(size: 8pt)[$x$])
    content((0.35, 1.8), text(size: 8pt)[$f(x)$])
  }),
  caption: [Illustrative function geometry.],
) <fig:function>
```

## Fletcher Architecture / Graph Pattern (`fletcher:0.6.0`)

```typst
#import "@preview/fletcher:0.6.0" as fletcher: diagram, node, edge

#diagram(
  spacing: (18pt, 12pt),
  node-stroke: 0.75pt + rgb("#64748b"),
  node-corner-radius: 1.5pt,
  node((0, 0), [Frozen Backbone]),
  edge("->"),
  node((1, 0), [Routed Tap $F_3$], stroke: 0.9pt + rgb("#0072b2")),
  edge("->"),
  node((2, 0), [Readout]),
)
```

## Validation

- Compile standalone figures to exact venue slot width (`234pt` / `486pt`) when targeting LaTeX manuscripts, or validate directly inside the host Typst document/deck via `scripts/typst_deck_check.py`.
- Inspect label collisions, edge clipping, stroke weights (`>= 0.4pt`), and grayscale legibility at `1.0x` final print/slide scale.
