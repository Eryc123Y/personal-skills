---
name: academic-writing
description: >-
  Human-led empirical and theoretical paper writing, structural calibration, LaTeX style
  discipline, and pre-submission deterministic checking. Synthesizes Zhuang Liu
  Lab (Princeton) Writing Guide and AI Paper Checking protocol with
  bestpaper-writing positive Abstract/Introduction storytelling and strict
  Research Soul claim hygiene. Explicitly excludes plotting/diagram code (hands
  off a structured Figure and Table Plan to academic-figures /
  paper-illustrator).
---

# Academic Writing

Guide human-led research writing from outline through pre-submission audit. Writing is an act of scientific thinking: the author owns every claim and paragraph, while AI handles structure, claim-evidence alignment, minimal revision suggestions, and exhaustive deterministic checks.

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
| Pre-draft archetype selection (`A`/`B`/`C`/`D`), 3-year durability check & anti-module-stacking overrides | [references/high-durability-archetypes.md](references/high-durability-archetypes.md) | `research-run/scripts/check_prerun_gate.py` |
| Planning, outlining, drafting, passage critique, LaTeX formatting, BibTeX cleanup | [references/princeton-writing-guide.md](references/princeton-writing-guide.md) | `scripts/check_manuscript.py` |
| Live official CFP requirements check (with automatic search fallback) | [references/ai-paper-checking-protocol.md](references/ai-paper-checking-protocol.md) | `scripts/fetch_venue_rules.py` |
| Clean build, log summary, full-paper PDF layout, page budget & anonymity audit | [references/ai-paper-checking-protocol.md](references/ai-paper-checking-protocol.md) | `scripts/latex_pdf_preflight.py` |
| 3-layer mathematical proof verification (CAS/Z3 counterexamples + Lean 4 kernel + TeX SHA-256 binding) | [references/ai-paper-checking-protocol.md](references/ai-paper-checking-protocol.md) | `scripts/verify_proofs.py` |
| Checkpoint 4 exhaustive pre-submission audit (Python + `<= 5`-rule LLM batches + Ref check) | [references/ai-paper-checking-protocol.md](references/ai-paper-checking-protocol.md) | `check_manuscript.py` + `verify_proofs.py` + `latex_pdf_preflight.py` + `paper-search` / `litscout` |

## Standard Workflows

### Workflow 1: Outline & Claim-Evidence Alignment (Pre-Draft)
0. Select the paper's primary high-durability skeleton (`Archetype A / B / C / D`) per [references/high-durability-archetypes.md](references/high-durability-archetypes.md): verify the 3-year / 10x-compute replacement test, apply the Occam minimal-intervention check (`N surface challenges -> 1 unifying mechanism -> 1 minimal repair` overrides `tech-paper-template` module padding), and enforce the 4-part anti-circularity checklist on any diagnostic ruler.
1. Freeze the 1-sentence core conflict (`G.3`) and 2 to 3 sentence contribution statement (`G.2`).
2. **Lock the Zero-Body Skim Storyboard (`G.6`, mandatory before section drafting):** Lay out the end-to-end narrative relay across **`Abstract + Introduction + All Main Figures (1..K) + All Main Tables (1..M)`**. A broad-area reviewer reading *only* those four elements (skipping all body prose from Section 2/3 onward and never flipping to the Appendix) must reconstruct the paper's entire logic chain without a single undefined symbol or missing taxonomy bridge: *what problem breaks -> how our method/protocol works physically -> what structural/empirical laws emerge -> why it matters*. Every main figure and main table must be both **narrative** (answering the question raised by the preceding float and setting up the next) and **informative** (self-contained mechanism/taxonomy context, never empty abstract icons or bare number matrices).
3. Map every claim to exact experimental evidence (`G.4`): dataset, split, baseline, denominator, CI/error bar, and provenance artifact path.
4. Verify paragraph-level structure: one point per paragraph (`S.1`), 5 to 8 lines single-column / up to ~14 lines two-column (`S.2`), no method hyperparameters or Appendix-pointer clutter leaked into Introduction or Figure captions (`S.4`, `G.6`), Related Work placed adaptively per the **Venue x Archetype x Reader-Prerequisite** matrix in `S.8` (never hardcoded to one slot; compact 2 to 3 `\paragraph{}` blocks per `S.9` unless a journal like TPAMI warrants thematic subsections), Conclusion adding implications beyond the Abstract (`S.10`), and zero subsubsections or lone subsections (`S.12`).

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
  --rules-json /tmp/cfp_rules.json --archetype method --fact-ledger /tmp/fact_ledger.json \
  --protocol-spec protocol_spec.json --anon-bundle anonymous_release/ --json
```

- **Protocol checks.** Keep paper-specific definitions, model names, inequalities, thresholds and metric denominators in the optional `protocol_spec.json`. Use `scripts/extract_protocol_bindings.py` to generate Python `code_bindings` and add prose `checks`. For empirical comparisons, report every advertised condition, uncertainty and relevant confounder. For proofs, state assumptions and check the formalization separately.
- **Checkpoint 4.** Use `run_checkpoint4_preflight.py main.tex --mode submission --copy-pdf build/main.pdf --dual-engine --venue icml --page-limit 8 --anon-bundle release.zip --latex-archive manuscript.zip` with the actual venue and limit. Repeat `--latex-archive` for each standalone LaTeX ZIP. Keep the manuscript paths intact, including the main TeX file, local bibliography, styles, classes, BibTeX styles and referenced graphics. The runner checks each entry against the audited sources and rechecks each ZIP digest at sign-off.
- **Existing builds and waivers.** For a read-only submission check, provide `--skip-compile --pdf main.pdf --log main.log --latex-archive manuscript.zip --no-dual-engine` with a reason. This checks an existing build and records the log, without rebuilding. Use at most one core waiver. For example, a figureless proof with an anonymous Lean bundle may use `--no-protocol-spec --waiver-reason "Pure theory paper"` with a dual-engine build. Use `--no-anon-bundle` with a reason when the protocol is present and no code is shared. Typst manuscripts use Typst checks.
- **Byte-level & live-parity anonymous bundle audit (`--anon-bundle`):** Scans directories, `.zip`/`.tar*` bundles, and nested archives for `__pycache__`, `*.pyc`, `.DS_Store`, `.git`, and byte-level local home paths; cross-checks manuscript/README test-pass claims against AST `def test_*` counts (`ANON.TEST_COUNT_DRIFT`); and verifies every relative local path referenced in the bundle `README.md` (`ANON.README_PATH_MISSING`). Every FAIL and WARN item prints an exact **Ctrl+F searchable string** (`Search: "..."`).

### Workflow 4: Live CFP Requirements Fetch & Full-Paper PDF Preflight
Never rely on hardcoded yearly venue limits. Fetch the target year's live official CFP first, then run the isolated clean build and full-paper visual/anonymity/page-limit preflight:

```bash
# 1. Fetch live official CFP constraints + timeless venue x archetype Related Work conventions (exit 0=ok, 2=partial, 3=fallback_required)
python3 -B <skill-dir>/scripts/fetch_venue_rules.py --venue icml --year 2027 --archetype mechanism --out /tmp/cfp_rules.json

# 2. Clean out-of-tree build + compact log summary + PDF layout/font/anonymity/page-limit audit
uv run --no-project --with pymupdf --with pillow python -B \
  <skill-dir>/scripts/latex_pdf_preflight.py main.tex --rules-json /tmp/cfp_rules.json
```

- **Mandatory search fallback (exit `2` or `3`):** If `fetch_venue_rules.py` cannot resolve page limits or anonymity (for example HTTP 403/404, JS-only site, or unpublished future Author Guide), do **not** guess stale numbers. Follow its `suggested_search_queries` via `search_web` or `jina` `read_url` (or check local official `.sty` / project notes) and pass the verified `--page-limit` and `--anonymous` flags to `latex_pdf_preflight.py` (and `--require-section` to `check_manuscript.py`).
- **Read-only audit & Contact Sheet:** Use `--skip-compile --pdf build/main.pdf --log build/main.log` during read-only reviews, and add `--contact-sheet <out_dir>` only when visual page-grid inspection is needed (renders one numbered `_grid.png` plus selective 220-DPI error zooms).

### Workflow 5: 3-Layer Mathematical Proof Verification (`verify_proofs.py`)
Whenever a manuscript contains formal `\begin{theorem|proposition|lemma|corollary}` claims, bind and verify every claim across three layers (proof artifacts may live outside the submitted code repository under an external artifacts directory so empirical/benchmark code bundles stay clean):

```bash
# 1. Extract statement-SHA-256 stub from active TeX
python3 -B <skill-dir>/scripts/verify_proofs.py main.tex --extract-stub proof_spec.json

# 2. Run 3-layer verification (TeX SHA-256 parity + SymPy/Z3 counterexample script + Lean 4 kernel & axioms)
python3 -B <skill-dir>/scripts/verify_proofs.py main.tex --proof-spec proof_spec.json
```

- **Layer 1 (CAS + SMT assumption-drop counterexamples):** Pair exact `SymPy` symbolic checks with `Z3` / `Hypothesis` counterexample synthesis when dropping key hypotheses (verifying premise tightness and math-to-code equivalence).
- **Layer 2 (Lean 4 kernel + anti-cheat gate):** Require `set_option autoImplicit false` and `set_option relaxedAutoImplicit false`; ban `sorry`, `admit`, custom `axiom`, and `native_decide`; verify `#print axioms` uses only `propext`, `Classical.choice`, and `Quot.sound`; and include at least one non-vacuity `example` witness per claim so vacuous (`False -> P`) formalizations fail.
- **Layer 3 (Statement SHA-256 & cold statement-equivalence audit):** `proof_spec.json` (`proof-spec-v1`) locks each active LaTeX claim's normalized statement SHA-256 (`PROOF.STATEMENT_DRIFT` on any edit); `research-theorist` / `research-critic` audits 1:1 semantic equivalence between the LaTeX prose statement and the Lean type signature.

## Handoff Contract: Figure & Table Plan (to `academic-figures`)

Whenever a writing pass identifies or revises main-body figures or tables, first align the whole-paper **Skim Relay** (`Fig 1 / Tab 1 -> ... -> Fig K / Tab M`) so all main floats link into one continuous story, then output this compact block per float so `paper-illustrator` / `academic-figures` executes without guesswork. **Narrative, informative & anti-slop brief rule:** Figure 1 must establish a memorable empirical phenomenon, failure law, geometric invariant, or diagnostic ruler contrast rather than a generic box-and-arrow pipeline; for CV/3D/video teasers, specify real input RGB photographs + real model output maps (`~35%-55%` balanced visual area, `0.80 <= W/H <= 1.40`); schematics must show concrete, informative branch/operator topology rather than over-abstracted empty boxes; main tables must pair numbers with structural taxonomy or diagnostic regime columns rather than dumping bare scores; never prescribe web-style KPI progress bars, Notion callout stripes, or prose bullet lists inside figure canvases.

```markdown
### Figure / Table Plan Entry
- **ID, Slot & Skim Relay Role:** `fig:overview` | ICML double-column (`486 pt`) or single-column (`234 pt`) | Route A / B (TikZ or Typst) / C / D | Bridges `<prev float question>` -> `<next float claim>`
- **Single Takeaway Claim:** <one sentence a scanner must grasp without reading body text>
- **Informative Mechanism / Taxonomy Content:** <exact structural topology, physical setup, or table taxonomy/regime columns that make the float self-explanatory without body prose>
- **Data & Real Visual Assets:** <exact paths to JSON/CSV/NPZ and real RGB/depth/feature crops; never invent numbers>
- **Visual Contrast & Positive Primitives:** <real input vs output plates or frozen-gray vs delta-fill modules; pure black text labels>
- **Draft Caption:** <takeaway-first self-contained caption stating metric, error bars, n, and key finding; zero Appendix refs in main-figure captions>
```
