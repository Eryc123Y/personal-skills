---
name: academic-writing
description: >-
  Human-led ML/CV academic paper writing, structural calibration, LaTeX style
  discipline, and pre-submission deterministic checking. Synthesizes Zhuang Liu
  Lab (Princeton) Writing Guide and AI Paper Checking protocol with
  bestpaper-writing positive Abstract/Introduction storytelling and strict
  Research Soul claim hygiene. Explicitly excludes plotting/diagram code (hands
  off a structured Figure and Table Plan to academic-figures /
  paper-illustrator).
---

# Academic Writing

Guide human-led ML and CV paper writing from outline through pre-submission audit. Writing is an act of scientific thinking: the author owns every claim and paragraph, while AI handles structure, claim-evidence alignment, minimal revision suggestions, and exhaustive deterministic checks.

## Core Operating Boundaries

1. **Human-led prose (mandatory):** Follow `Research Soul` and Princeton `LLM.1`. Never silently rewrite whole manuscript sections. Propose outlines, claim-evidence tables, diagnostic critiques, or minimal passage-level suggestions unless Eric gives explicit passage-level drafting instructions.
2. **Positive Abstract & Introduction + Honest Limitations (reconciled house rule):**
   - Pair this skill with `bestpaper-writing` for persuasive storytelling in **Abstract** and **Introduction**: open with a real scientific conflict (`G.3`), state positive contributions and headline results clearly in 2 to 3 crisp sentences (`G.2`), and keep full **Limitations and Failure Cases** cleanly inside the **Experiments / Limitations** section (`S.6`, `S.7`).
   - Simultaneously enforce Princeton `G.5` and `Research Soul` everywhere: **zero overclaiming**, **zero self-praise adjectives** (`novel`, `critical`, `great`, `groundbreaking`), **zero AI clichés** (`delve`, `underscore`, `tapestry`, `testament`), **zero em-dashes**, and keep essential experimental scope conditions naturally attached to headline numbers (never conflate diagnostic image/geometry metrics with human stereo comfort).
3. **Strict separation from figure rendering:** This skill never writes Matplotlib, SVG, Typst, or image-generation code. During planning or drafting, emit a **Figure & Table Plan** block (below) and hand execution off to `academic-figures` or the `paper-illustrator` subagent.

## Companion Skills (No Duplication)

- **Paper skeleton before drafting:** `tech-paper-template` or `benchmark-paper-template`.
- **Persuasive Abstract / Intro framing:** `bestpaper-writing` (applied under this skill's anti-overclaim and anti-cliché guardrails).
- **Visual execution:** `academic-figures` (and `paper-illustrator` subagent).
- **Pre-submission Checkpoint 4 review:** `research-critic` (`Gemini Carbon (High)`), mounting both this skill's `references/ai-paper-checking-protocol.md` and `pre-submission-reviewer`.

## Quick Reference Map

Read only the reference needed for the current phase:

| Phase | Read This | Deterministic Tool |
| :--- | :--- | :--- |
| Planning, outlining, drafting, passage critique, LaTeX formatting, BibTeX cleanup | [references/princeton-writing-guide.md](references/princeton-writing-guide.md) | `scripts/check_manuscript.py` |
| Live official CFP requirements check (with automatic search fallback) | [references/ai-paper-checking-protocol.md](references/ai-paper-checking-protocol.md) | `scripts/fetch_venue_rules.py` |
| Clean build, log summary, full-paper PDF layout, page budget & anonymity audit | [references/ai-paper-checking-protocol.md](references/ai-paper-checking-protocol.md) | `scripts/latex_pdf_preflight.py` |
| Checkpoint 4 exhaustive pre-submission audit (Python + `<= 5`-rule LLM batches + Ref check) | [references/ai-paper-checking-protocol.md](references/ai-paper-checking-protocol.md) | `check_manuscript.py` + `latex_pdf_preflight.py` + `paper-search` / `litscout` |

## Standard Workflows

### Workflow 1: Outline & Claim-Evidence Alignment (Pre-Draft)
1. Freeze the 1-sentence core conflict (`G.3`) and 2 to 3 sentence contribution statement (`G.2`).
2. Map every claim to exact experimental evidence (`G.4`): dataset, split, baseline, denominator, CI/error bar, and provenance artifact path.
3. Verify paragraph-level structure: one point per paragraph (`S.1`), 5 to 8 lines single-column / up to ~14 lines two-column (`S.2`), no method hyperparameters leaked into Introduction (`S.4`), Related Work placed before Conclusion by default in 2 to 3 crisp `\paragraph{}` blocks (`S.8`, `S.9`), Conclusion adding implications beyond the Abstract (`S.10`), and zero subsubsections or lone subsections (`S.12`).

### Workflow 2: Minimal Passage Revision Suggestions
When reviewing human-written text:
1. Cut filler words without losing meaning (`L.1`: `"is a method that does"` -> `"does"`, `"in order to"` -> `"to"`).
2. Remove contractions (`L.8`), self-praise (`L.2`), AI clichés (`L.6`), uncited `"widely believed"` claims (`L.5`), and em-dashes (`F.2`).
3. Verify `\citet` (sentence subject/component) vs `\citep` (parenthetical) (`C.5`), abbreviation first-use definitions (`L.9`), and consistent simple present tense (`L.7`).
4. Present edits as **minimal diff suggestions** with an exact Ctrl+F searchable quote so Eric stays in full control.

### Workflow 3: Deterministic Source, Protocol-Spec & Anonymous Bundle Scan (`check_manuscript.py`)
Run zero-dependency stdlib Python on the `.tex` (or `.md`) manuscript, `.bib` files, optional code-exported protocol spec, and any anonymous code/data directory or `.zip` archive before every collaborator share or submission pass:

```bash
python3 -B <skill-dir>/scripts/check_manuscript.py main.tex --bib refs.bib
python3 -B <skill-dir>/scripts/check_manuscript.py main.tex --bib refs.bib \
  --rules-json /tmp/cfp_rules.json --fact-ledger /tmp/fact_ledger.json \
  --protocol-spec protocol_spec.json --anon-bundle anonymous_release/ --json
```

- **Code-to-prose definition parity (`--protocol-spec`):** Never transcribe thresholds (`|T_k|>2`), inequalities (`>=` vs `>`), floors (`max(IQR, 1e-5)`), or metric denominators (`H*W` vs non-empty union; combined controls vs identity-only; anchors vs scenes) from memory. Export protocol constants from the executable scorer/metrics scripts and verify them programmatically.
- **Symmetry, non-null & causal discipline:** Report both forward and reverse intervention directions, all advertised datasets, and outlier bounds alongside medians. Express non-significant tests (`p > 0.05`) as `"no statistically detectable difference"` with effect estimates (never `"null"` or `"unchanged"`), and use associative language (`differ`, `stratify`, `alongside`) whenever architecture and training vary jointly.
- **Byte-level anonymous bundle audit (`--anon-bundle`):** Fails immediately if any `__pycache__`, `*.pyc`, `.DS_Store`, `.git`, or byte-level local home path leaks into an anonymous directory or `.zip`. Every FAIL and WARN item prints an exact **Ctrl+F searchable string** (`Search: "..."`).

### Workflow 4: Live CFP Requirements Fetch & Full-Paper PDF Preflight
Never rely on hardcoded yearly venue limits. Fetch the target year's live official CFP first, then run the isolated clean build and full-paper visual/anonymity/page-limit preflight:

```bash
# 1. Fetch live official CFP constraints (exit 0=ok, 2=partial, 3=fallback_required)
python3 -B <skill-dir>/scripts/fetch_venue_rules.py --venue icml --year 2027 --out /tmp/cfp_rules.json

# 2. Clean out-of-tree build + compact log summary + PDF layout/font/anonymity/page-limit audit
uv run --no-project --with pymupdf --with pillow python -B \
  <skill-dir>/scripts/latex_pdf_preflight.py main.tex --rules-json /tmp/cfp_rules.json
```

- **Mandatory search fallback (exit `2` or `3`):** If `fetch_venue_rules.py` cannot resolve page limits or anonymity (for example HTTP 403/404, JS-only site, or unpublished future Author Guide), do **not** guess stale numbers. Follow its `suggested_search_queries` via `search_web` or `jina` `read_url` (or check local official `.sty` / project notes) and pass the verified `--page-limit`, `--anonymous`, and `--require-section` flags explicitly.
- **Read-only audit & Contact Sheet:** Use `--skip-compile --pdf build/main.pdf --log build/main.log` during read-only reviews, and add `--contact-sheet <out_dir>` only when visual page-grid inspection is needed (renders one numbered `_grid.png` plus selective 220-DPI error zooms).

## Handoff Contract: Figure & Table Plan (to `academic-figures`)

Whenever a writing pass identifies or revises a figure or table, output this compact block so `paper-illustrator` / `academic-figures` can execute without guesswork. **Anti-slop brief rule:** for CV/3D/video Figure 1 or front-door teasers, always specify real input RGB photographs + real model output map/crop paths (`>= 55%` visual area); never prescribe web-style KPI progress bars, Notion callout stripes, or prose bullet lists inside figure canvases.

```markdown
### Figure / Table Plan Entry
- **ID & Slot:** `fig:overview` | ICML double-column (`486 pt`) or single-column (`234 pt`) | Route A / B (TikZ or Typst) / C / D
- **Single Takeaway Claim:** <one sentence a scanner must grasp without reading body text>
- **Data & Real Visual Assets:** <exact paths to JSON/CSV/NPZ and real RGB/depth/feature crops; never invent numbers>
- **Visual Contrast & Positive Primitives:** <real input vs output plates or frozen-gray vs delta-fill modules; pure black text labels>
- **Draft Caption:** <takeaway-first self-contained caption stating metric, error bars, n, and key finding>
```
