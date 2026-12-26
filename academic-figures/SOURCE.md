# Source and Attribution

`academic-figures` is a unified, self-maintained academic visualization skill consolidating Eric's earlier `paper-figures` and `paper-diagram` skills with vetted rules and deterministic audit scripts from four upstream open-source repositories.

## Upstream Sources and Licenses

| Upstream Project | Reviewed Commit | License | Components Adapted |
| :--- | :--- | :--- | :--- |
| [zlab-princeton-internal/figure-guide](https://github.com/zlab-princeton-internal/figure-guide) (Zhuang Liu Lab, Princeton) | `fe165c7f5743` (2026-12-22) | CC BY 4.0 | Default Arial/Helvetica typography policy, diagram styling rules (thin black borders, sharp arrows, unbolded box text, colored blocks over dividers), Matplotlib round Y-ticks / landscape aspect / faint dashed grid / sharp bars, Kaiming He / MAE three-rule LaTeX table macros (`\tablestyle`, `\shline`, `x{...}`), and layout/variety rules. |
| [xzx34/PaperDraw](https://github.com/xzx34/PaperDraw) | `a35dad39` (2026-12-23) | Apache-2.0 (`LICENSE-Apache-2.0`) | Adapted standalone `scripts/printpage.py`, `scripts/figcheck.py` (extended with `Decimal` scientific-notation `--data` numeric proofreading from commit `504cf1fc`), `scripts/onpage.py`, Figure-1-first palette locking, and anti-AI-slop rules in `references/`. |
| [K-Dense-AI/scientific-agent-skills](https://github.com/K-Dense-AI/scientific-agent-skills) | `e4e38c16181e` (2026-12-22) | MIT (`LICENSE-MIT`) | Adapted standalone zero-dependency `scripts/palette_audit.py` (WCAG 2.2 contrast + CIE L* grayscale separation screening). |
| [google-research/papervizagent](https://github.com/google-research/papervizagent) / [dwzhu-pku/PaperBanana](https://github.com/dwzhu-pku/PaperBanana) | `e088a8fff74c` (2026-12-26) | Apache-2.0 (`LICENSE-Apache-2.0`) | Hybrid AI-inset + vector overlay workflow (`references/hybrid-banana.md`), shape-by-role / connector-by-role visual grammar (`references/vector-diagrams.md`), and 4-axis Hard Veto Red Lines + toy-example validation + patch-only refinement rules (`references/critic-checklist.md`). |
| [Deepshare-Official/CCF-Figure](https://github.com/Deepshare-Official/CCF-Figure) | `37f46a77ba62` (2026-12-26) | MIT (`LICENSE-MIT`) | Step-0 topology-by-claim gate, word/block capacity budgets, `snake_case` jargon & tilted-text checks, negative buzzword bans for raster insets, and structural-vs-cosmetic revision triage. |
| [ChenLiu-1996/figures4papers](https://github.com/ChenLiu-1996/figures4papers) | `b709de1` (2026-10-19) | CC BY-NC 4.0 (`LICENSE-figures4papers`) | Base Matplotlib house style notes and `PALETTE` values in `scripts/paperfig.py` and `references/matplotlib-plots.md`. Do not redistribute the `figures4papers`-derived portions in commercial products. |

## Optional Remote References (Zero Vendored Code)

- [qwdwqfwq/topconf-paper-figure-gallery](https://github.com/qwdwqfwq/topconf-paper-figure-gallery) (`MIT` code; paper images retain original author/publisher copyright, mostly CC BY 4.0 with AAAI fair-use reference): queried on demand via `scripts/query_topconf.py` against `https://topconf-paper-figure-gallery.cn/data/figures.json` (`~/.cache/academic-figures/` local cache outside Git) for CS/AI venue Figure 1 and Method Overview skeleton inspiration. No gallery images or repo files are vendored here.
- [daydayup-xq/cns-paper-figure-gallery](https://github.com/daydayup-xq/cns-paper-figure-gallery) (`MIT` code; curated top-journal visual examples): referenced only via its public static JSON API (`https://daydayup-xq.github.io/cns-paper-figure-gallery/api/v1/`) for optional multi-panel layout and palette inspiration. No gallery images or repo files are vendored here.

## Local Engineering Adaptations (2026-12-22)

- Removed PaperDraw's coupling to `studio.json`, `artist.py`, and `figkit.py` so `printpage.py`, `figcheck.py`, and `onpage.py` run directly as clean standalone CLIs.
- Guarded missing `fonts/` directories and lazy-imported `fontTools` in `printpage.py` so system Arial/Helvetica renders cleanly without mandatory bundled font files.
- Inlined `_common.py` helpers and Eric's house palettes (`paperfig`, `okabe_ito`, `zlab`, `soft_pastel`) into `palette_audit.py` so it runs with bare stdlib `python3 -B`.
- Reconciled typography across upstream guides: Arial/Helvetica is the default CV/ML baseline, with `Lexend` / `Roboto Serif` preserved as an explicit optional override.
- Kept `scripts/prep_inset.py`, `scripts/tikz_preflight.py`, and `scripts/paperfig.py` locally authored, adding `SciFig` (`arXiv:2601.04390`) canvas-utilization/bold-ratio/heavy-stroke checks and `SciFlow-Bench` (`arXiv:2602.09809`) `--expect-terms` label coverage to `scripts/figcheck.py`.
