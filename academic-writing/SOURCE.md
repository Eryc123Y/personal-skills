# Source and Attribution

`academic-writing` is a self-maintained ML/CV academic writing and pre-submission checking skill synthesizing three vetted upstream resources with Eric's `Research Soul` and human-led prose standards.

## Upstream Sources and Licenses

| Upstream Project | Reviewed Commit | License | Components Adapted |
| :--- | :--- | :--- | :--- |
| [zlab-princeton-internal/writing-guide](https://github.com/zlab-princeton-internal/writing-guide) (Zhuang Liu Lab, Princeton) | `a5977531bead` (2026-12-22) | CC BY 4.0 | Complete ML/CV rule taxonomy (`G.1-G.5`, `S.1-S.12`, `L.1-L.10`, `F.1-F.7`, `LA.1-LA.4`, `C.1-C.10`, `AP.1-AP.8`, `P.1-P.5`, `LLM.1-LLM.4`, `SUB.1-SUB.4`) and standard LaTeX macros in `references/princeton-writing-guide.md`. |
| [zlab-princeton-internal/ai-paper-checking](https://github.com/zlab-princeton-internal/ai-paper-checking) (Zhuang Liu Lab, Princeton) | `df002c96aae0` (2026-12-22) | MIT (`LICENSE-MIT`) | Six-phase exhaustive pre-submission audit workflow (Python full-manuscript scan + parallel `<= 5`-rule LLM batches + section-by-section holistic review + live reference verification + mandatory Ctrl+F searchable strings) in `references/ai-paper-checking-protocol.md`. |
| [K-Dense-AI/scientific-agent-skills](https://github.com/K-Dense-AI/scientific-agent-skills) (`scientific-writing`) | `e4e38c16181e` (2026-12-22) | MIT (`LICENSE-MIT`) | Placeholder, overstatement, and duplicate-reference lint patterns integrated into standalone `scripts/check_manuscript.py`. |
| [xrh917/Texagent-aaai](https://github.com/xrh917/Texagent-aaai) (`TexAgentBench`) | `71670e9fb46f` (2026-12-23) | MIT (`LICENSE-MIT`) | Engineering design patterns for out-of-tree isolated LaTeX builds (`run_checked_build`), compact log summarization (`summarize_latex_log`), full-paper PDF margin/whitespace/two-column visual preflight thresholds (`tf_visual_preflight`), double-blind anonymity checks, and cross-file quantitative fact-ledger extraction (`extract_fact_ledger`). Rewritten cleanly from scratch without hardcoded yearly venue YAML packs. |

## Local Engineering Adaptations (2026-12-22)

- Reconciled Abstract/Introduction storytelling with `bestpaper-writing`: focus Abstract and Introduction on positive scientific conflict, contributions, and headline results (with essential scope conditions attached), while placing detailed Limitations and Failure Cases in Experiments / Limitations (`S.6`, `S.7`).
- Adapted `ai-paper-checking` Phase 5 reference verification to use Antigravity's native `lit-researcher` / `paper-search` MCP (`openalex,semantic,crossref,openreview`) and `litscout` instead of raw ad-hoc web scraping.
- Authored standalone stdlib `scripts/check_manuscript.py` covering deterministic TeX/Markdown/BibTeX checks with exact Ctrl+F searchable quotes and zero third-party Python dependencies.
- Enforced strict separation of concerns: plotting and diagram code belong exclusively in `academic-figures`.
- Added zero-hardcoded-year CFP live auto-fetcher (`scripts/fetch_venue_rules.py`, stdlib-only) with verbatim evidence extraction and structured agent search fallback (exit `2`/`3`) whenever an official CFP returns 403/404, JS-only shells, or partial details.
- Added standalone full-paper LaTeX preflight (`scripts/latex_pdf_preflight.py`, `pymupdf` + `pillow`) combining out-of-tree clean compilation, compact `.log` diagnosis, page-budget estimation, font embedding checks, PDF anonymity checks, margin/whitespace/column-balance visual checks, and optional single-image Contact Sheet rendering.
- Extended `scripts/check_manuscript.py` with runtime `--anonymous`, `--require-section`, `--rules-json`, and read-only `--fact-ledger` extraction.
- Upgraded `S.8` Related Work placement (`2026-12-31`) from a hardcoded pre-Conclusion default to an adaptive **Venue x Archetype x Reader-Prerequisite** decision matrix across `references/princeton-writing-guide.md`, `references/high-durability-archetypes.md` (overriding third-party defaults in `pre-submission-reviewer`, `tech-paper-template`, `benchmark-paper-template`, and `bestpaper-writing` without modifying auto-updated upstream copies), `SKILL.md`, and `references/ai-paper-checking-protocol.md`; added non-mandated `venue_conventions` metadata to `scripts/fetch_venue_rules.py` and false-positive-free `S.8` / `S.8.APPENDIX_ONLY` checking (true `\input` reading order) to `scripts/check_manuscript.py`.
