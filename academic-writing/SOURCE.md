# Source and Attribution

`academic-writing` is a self-maintained ML/CV academic writing and pre-submission checking skill synthesizing three vetted upstream resources with Eric's `Research Soul` and human-led prose standards.

## Upstream Sources and Licenses

| Upstream Project | Reviewed Commit | License | Components Adapted |
| :--- | :--- | :--- | :--- |
| [zlab-princeton-internal/writing-guide](https://github.com/zlab-princeton-internal/writing-guide) (Zhuang Liu Lab, Princeton) | `a5977531bead` (2026-12-22) | CC BY 4.0 | Complete ML/CV rule taxonomy (`G.1-G.5`, `S.1-S.12`, `L.1-L.10`, `F.1-F.7`, `LA.1-LA.4`, `C.1-C.10`, `AP.1-AP.8`, `P.1-P.5`, `LLM.1-LLM.4`, `SUB.1-SUB.4`) and standard LaTeX macros in `references/princeton-writing-guide.md`. |
| [zlab-princeton-internal/ai-paper-checking](https://github.com/zlab-princeton-internal/ai-paper-checking) (Zhuang Liu Lab, Princeton) | `df002c96aae0` (2026-12-22) | MIT (`LICENSE-MIT`) | Six-phase exhaustive pre-submission audit workflow (Python full-manuscript scan + parallel `<= 5`-rule LLM batches + section-by-section holistic review + live reference verification + mandatory Ctrl+F searchable strings) in `references/ai-paper-checking-protocol.md`. |
| [K-Dense-AI/scientific-agent-skills](https://github.com/K-Dense-AI/scientific-agent-skills) (`scientific-writing`) | `e4e38c16181e` (2026-12-22) | MIT (`LICENSE-MIT`) | Placeholder, overstatement, and duplicate-reference lint patterns integrated into standalone `scripts/check_manuscript.py`. |

## Local Engineering Adaptations (2026-12-22)

- Reconciled Abstract/Introduction storytelling with `bestpaper-writing`: focus Abstract and Introduction on positive scientific conflict, contributions, and headline results (with essential scope conditions attached), while placing detailed Limitations and Failure Cases in Experiments / Limitations (`S.6`, `S.7`).
- Adapted `ai-paper-checking` Phase 5 reference verification to use Antigravity's native `lit-researcher` / `paper-search` MCP (`openalex,semantic,crossref,openreview`) and `litscout` instead of raw ad-hoc web scraping.
- Authored standalone stdlib `scripts/check_manuscript.py` covering deterministic TeX/Markdown/BibTeX checks with exact Ctrl+F searchable quotes and zero third-party Python dependencies.
- Enforced strict separation of concerns: plotting and diagram code belong exclusively in `academic-figures`.
