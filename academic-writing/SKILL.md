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
| Checkpoint 4 exhaustive pre-submission audit (Python + `<= 5`-rule LLM batches + Ref check) | [references/ai-paper-checking-protocol.md](references/ai-paper-checking-protocol.md) | `scripts/check_manuscript.py` + `paper-search` / `litscout` |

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

### Workflow 3: Deterministic Pre-Submission Scan (`check_manuscript.py`)
Run zero-dependency stdlib Python on the `.tex` (or `.md`) manuscript and `.bib` files before every Checkpoint 4 review or submission pass:

```bash
python3 -B <skill-dir>/scripts/check_manuscript.py main.tex --bib refs.bib
python3 -B <skill-dir>/scripts/check_manuscript.py main.tex --bib refs.bib --json > phase2_python.json
```

Every FAIL and WARN item prints an exact **Ctrl+F searchable string** (`Search: "..."`) alongside rule ID and line number so fixes take seconds.

## Handoff Contract: Figure & Table Plan (to `academic-figures`)

Whenever a writing pass identifies or revises a figure or table, output this compact block so `paper-illustrator` / `academic-figures` can execute without guesswork:

```markdown
### Figure / Table Plan Entry
- **ID & Slot:** `fig:overview` | ICML double-column (`486 pt`) | Route B (HTML/SVG) or Route C (Hybrid)
- **Single Takeaway Claim:** <one sentence a scanner must grasp without reading body text>
- **Data / Provenance Source:** <path to JSON/CSV/PROVENANCE.json, or "conceptual only (no data)">
- **Required Elements & Contrast:** <inputs, modules, baseline vs Ours, shared semantic color role>
- **Draft Caption:** <self-contained caption stating metric, error bars, n, and key finding>
```
