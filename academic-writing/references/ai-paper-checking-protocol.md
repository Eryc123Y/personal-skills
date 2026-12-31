# Pre-Submission Paper Checking Protocol (Checkpoint 4)

Adapted from [zlab-princeton-internal/ai-paper-checking](https://github.com/zlab-princeton-internal/ai-paper-checking) (MIT) for `research-critic` (`Gemini Carbon (High)`) and Antigravity's native MCP/subagent ecosystem.

## Core Rules of Conduct (Apply to Every Phase)

1. **Exhaustive audit, zero sampling:** Check every rule, every paragraph, every caption, every figure, every table, and every `.bib` entry. Never truncate to `"Top 3 issues"`.
2. **Mandatory Ctrl+F searchable quote on every finding:** Every FAIL or WARN item MUST include an exact verbatim quote (`Search: "..."`) so Eric can jump straight to it in Overleaf/TeX. Line numbers may supplement the quote but can never replace it.
   - Good: `Search: "substantially more than commonly assumed" (L.5: uncited assumption claim)`
   - Good: `Search: "\citep{tong2024mmvp}" (C.5: used as sentence subject; switch to \citet)`
   - Good: `Figure 4, p.6 | Search: "cross-layer routing" in caption (axis ticks < 6.5 pt)`
   - Bad: `Line 632 has a grammar issue`
3. **Never rely on cached text or stale PDFs:** Re-read the live `.tex`, `.bib`, original figure `.pdf`/`.png`, and compiled paper PDF during each audit pass.
4. **Preserve human-led boundary & code-grounded auditing:** `research-critic` is strictly read-only. Write findings to a structured report without silently rewriting manuscript prose. Always mount the executable scorer/metrics/worker Python scripts alongside `main.tex` during Checkpoint 4 (and pair with `Codex gpt-6.3-astra` before external share/submission) so mathematical definitions, thresholds, denominators, figure scripts, and algorithm pseudocode are audited line-by-line against primary code rather than checked in prose isolation.

## Six-Phase Audit Pipeline

### Phase 1: Live CFP Requirements & Clean Build Preparation
1. Locate the main `.tex` file containing `\begin{document}`, all `\input` / `\include` files, and all `.bib` files.
2. Confirm the current year's official venue requirements without trusting stale memory:
   - Run `python3 -B <academic-writing-dir>/scripts/fetch_venue_rules.py --venue <venue> --year <year> --archetype <method|theory|mechanism|benchmark|falsification> --out <work>/cfp_rules.json` (or `--url <official_cfp_url>`). It emits both live-fetched yearly hard rules (`extracted`) and non-mandated structural guidance (`venue_conventions`).
   - **Mandatory Fallback:** If the command exits `2` (`partial`) or `3` (`fallback_required`), immediately verify the missing constraints yourself via `search_web` / `jina` `read_url` (using the emitted `suggested_search_queries`) and local official `.sty` / project notes, then pass verified `--page-limit`, `--anonymous`, and `--require-section` flags explicitly.
3. Confirm an up-to-date compiled PDF and `.log` exist (the main session can produce them cleanly via `latex_pdf_preflight.py --copy-pdf ...`, or `latexmk -pdf -interaction=nonstopmode <main>.tex` before invoking read-only `research-critic`).

### Phase 2: Deterministic Three-Piece Full-Manuscript Scan (Mandatory First)
Run all three deterministic checks before spending LLM review tokens:
1. **Source, BibTeX, Anonymity & Fact Ledger (`check_manuscript.py`):**
   ```bash
   python3 -B <academic-writing-dir>/scripts/check_manuscript.py main.tex --bib refs.bib \
     --rules-json <work>/cfp_rules.json --archetype <archetype> --fact-ledger <work>/fact_ledger.json \
     --protocol-spec <work>/protocol_spec.json --anon-bundle <anon_dir_or_zip>
   ```
2. **Individual Vector Figure Print Audit (`figcheck.py`):** run on every included vector figure `.pdf` parsed from `\includegraphics` (passing `--scale <factor>` whenever `\includegraphics[width=0.92\textwidth]` scales a figure below `1.0x`):
   ```bash
   uv run --no-project --with pymupdf python -B <academic-figures-dir>/scripts/figcheck.py fig.pdf --width <slot_pt> --scale <factor> --floor 6.5
   ```
3. **Full-Paper Clean Build, Log Summary & PDF Visual/Anonymity Preflight (`latex_pdf_preflight.py`):**
   ```bash
   # Main session (clean out-of-tree compile + audit):
   uv run --no-project --with pymupdf --with pillow python -B \
     <academic-writing-dir>/scripts/latex_pdf_preflight.py main.tex --rules-json <work>/cfp_rules.json

   # Read-only research-critic (audit existing PDF + log without writing to repo):
   uv run --no-project --with pymupdf --with pillow python -B \
     <academic-writing-dir>/scripts/latex_pdf_preflight.py main.tex \
     --skip-compile --pdf main.pdf --log main.log --rules-json <work>/cfp_rules.json
   ```
   Pass `--contact-sheet <work>/grid` when visual layout balance inspection is needed (produces 1 numbered `_grid.png` + up to 3 error-page zooms instead of sequential per-page PNG reads).
Record all deterministic FAIL/WARN findings immediately (`phase2_results.md`).

### Phase 3: Focused Rule-Batch LLM Review (`<= 5` Rules per Batch)
Do NOT dump 40 rules into one single pass (attention degrades silently). Split semantic rules from `princeton-writing-guide.md` and `academic-figures` into focused batches of **at most 5 rules each** (run in parallel when invoking multiple review passes, or sequentially per discrete section):
- **Batch A (Claims & Story):** `G.1`, `G.2`, `G.3`, `G.4`, `G.5` (including numeric parity against `PROVENANCE.json` / tables and diagnostic-vs-comfort boundary).
- **Batch B (Structure):** `S.1`, `S.4`, `S.5`, `S.6`/`S.7`, `S.8`/`S.10` (check `S.8` dynamically against `cfp_rules.json`'s `venue_conventions` + reader prerequisite dependency; never penalize a valid venue-permitted slot, and flag `appendix_only` as CRITICAL/FAIL under ARR/ACL/EMNLP/NAACL).
- **Batch C (Language & Precision):** `L.1`, `L.3` (including every caption!), `L.4`, `L.7`, `L.9`.
- **Batch D (Citations & Format):** `C.1`, `C.4`, `C.5`, `C.9`, `F.1`/`F.6`.
- **Batch E (Zero-Body Cold-Skim Narrative, Visuals, Layout & Appendix):** First run a **Zero-Body Cold-Skim Test** by reading *only* `Abstract + Introduction + All Main Figures (and captions) + All Main Tables (and captions)` while masking Sections 2/3-7 prose: flag as `MAJOR` any broken story link between floats, over-abstracted low-information schematic, bare number-dump main table lacking structural/regime context, undefined symbol, or Appendix-citation clutter inside Intro/Related Work/figure captions (`G.6`). Then inspect original figure files, compiled PDF page balance (`LA.1`, `LA.3`, `LA.4`), and full Appendix parity (`AP.1`-`AP.7`).

### Phase 4: Section-by-Section Holistic Reviewer Pass
Review each section independently from the lens of an ICML/NeurIPS/CVPR area chair (Abstract, Introduction, Method, Experiments, Related Work, Conclusion, Appendix):
1. **Weaknesses (ranked by severity, critical first):** logical gaps, unaddressed confounders, missing ablations/baselines, unclear notation, unsupported leaps, each anchored with a verbatim `Search: "..."` quote.
2. **Strengths (ranked):** what already works well and should NOT be accidentally broken during editing.

### Phase 5: Live Reference & Claim-Entailment Verification (`lit-researcher` + `citation-checker`)
Never trust LLM memory for citation existence, venue status, or whether a cited paper actually supports an in-text claim:
1. **Metadata & Venue-Upgrade Audit (`lit-researcher` / `paper-search` MCP):** Dispatch `lit-researcher` (in parallel batches of `.bib` entries) using `paper-search` MCP (`sources="openalex,semantic,crossref,openreview"`) and `litscout` MCP. For each `.bib` entry verify:
   - Paper exists with exact title, authors, and year.
   - Whether any `@article` / arXiv preprint has since been accepted at a peer-reviewed venue (`CVPR`, `ICML`, `NeurIPS`, `ICLR`, `ECCV`, `ICCV`, etc.).
   - Return a clickable verification URL (DOI, OpenReview, proceedings, or Semantic Scholar) for every checked entry.
2. **Full-Text Claim-Entailment Audit (`citation-checker` + `citation-check-viewer`, when installed):** Run in the **main session** (never inside sandboxed `research-critic`, which lacks network/MCP access):
   - Follow `citation-checker` `SKILL.md` on the compiled manuscript PDF (or `.md` reference list) placed in `<artifact_dir>`, running its `uv run` scripts one at a time (`check_existence.py` -> `paper-finder` bulk download for claim-grounding references only -> `check_claims_against_fulltext_pdf.py`).
   - Finish by following `citation-check-viewer` `SKILL.md`: call `load_audit` on the `citations_viewer_mcp` server and surface the clickable Citations Viewer sidecar link so Eric can inspect verbatim claim-vs-source highlights side-by-side.

### Phase 6: Consolidated Report Format
Merge Phases 2 through 5 without redoing checks. Open with an explicit human-verification disclaimer (automated audits can have false positives and false negatives), then organize into:
1. **Summary Counts** (`FAIL` / `WARN` / `PASS` / `INFO`) + complete flat list of every `FAIL` and `WARN` with `Search: "..."`.
2. **Phase 2: Deterministic Python & `figcheck.py` Findings**
3. **Phase 3: Rule-Batch LLM Findings** (Content, Language, Citations, Layout/Figures, Appendix)
4. **Phase 4: Section-by-Section Holistic Review**
5. **Phase 5: Reference & Claim-Entailment Verification Table** (key, existence/venue status, claim-entailment verdict or Citations Viewer link, verification URL)
6. **Prioritized Action Items** (Must Fix / Should Fix / Optional Polish)
