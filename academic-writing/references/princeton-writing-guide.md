# Princeton ML/CV Writing Guide (Adapted Rulebook)

Distilled from Zhuang Liu Lab @ Princeton University ([zlab-princeton-internal/writing-guide](https://github.com/zlab-princeton-internal/writing-guide), CC BY 4.0) with Eric's reconciled house conventions.

## General Principles (G)

- **G.1 Write for readers, not yourself:** Minimize cognitive load. Do not invent new terminology unless strictly necessary (most landmark papers introduce at most one new name).
- **G.2 Make core contributions unmistakably clear:** State them explicitly in 2 to 3 crisp sentences in Abstract and Introduction, and reinforce them consistently across Method, Experiments, and Conclusion.
- **G.3 Tell a story with a real conflict:** Open Abstract and Introduction with an undeniable tension (an existing paradigm's failure mode, two conflicting objectives, or evidence contradicting a common assumption), then introduce your work as the clean resolution. Focus Abstract and Introduction on positive contributions and headline results (consistent with `bestpaper-writing`); reserve full Limitations and Failure Cases for Experiments / Limitations (`S.6`, `S.7`).
- **G.4 Align the majority of experiments with core claims:** Solid datasets, matched controls, and essential baselines supporting core claims always outweigh cute side analyses.
- **G.5 Never overclaim:** Prefer rigorous, well-scoped contributions over inflated rhetoric. Attach essential operating conditions naturally to headline numbers, and never equate automatic reconstruction/geometry metrics with human perceptual preference.
- **G.6 Zero-body skim closure & main-vs.-appendix hierarchy:** Design `Abstract + Introduction + All Main Figures (with captions) + All Main Tables (with captions)` as a complete, self-sufficient narrative arc. A broad-area reviewer who skips Sections 2/3-7 entirely must still grasp the problem, physical/method setup, core taxonomy, empirical findings, and field implications without hitting undefined symbols or over-abstracted diagrams/tables. Keep Abstract, Introduction, Contributions, Related Work, and Main-Figure captions free of Appendix cross-references (cite main-body sections/floats first; place at most one clean Appendix pointer at the end of each detailed empirical or protocol subsection).

## Structure (S)

- **S.1 One point per paragraph:** Every paragraph should summarize into one short sentence; split multi-point paragraphs.
- **S.2 Balanced paragraph length:** Target 5 to 8 lines in single-column (or at most ~14 lines in two-column), excluding citations. Merge `< 3`-line stub paragraphs.
- **S.3 Concise Abstract:** Keep under 18 lines in single-column (shorter is often stronger, e.g., 10 to 14 lines).
- **S.4 Zero method-level plumbing in Introduction:** Move dataset version numbers, implementation tools, and hyperparameters out of Introduction into Method or Experiments.
- **S.5 Proportional core section depth:** Give your core contribution (method, analysis, or benchmark) clear, substantive space unless simplicity itself is the central claim.
- **S.6 Show failure cases:** Especially critical for vision, 3D/stereo, VLM, and generation work (place in Experiments or Appendix).
- **S.7 Explicitly discuss limitations:** State honest scope boundaries and open failure regimes in the Limitations / Discussion section.
- **S.8 Related Work placement (adaptive Venue x Archetype x Reader-Prerequisite rule):** None of ICML, NeurIPS, ICLR, CVPR, ICCV, ECCV, ACM MM, ACL/EMNLP/ARR, IEEE TPAMI, JMLR, or TMLR mandates a fixed section number for Related Work. Do **not** hardcode one slot for every paper; choose case-by-case using three checks:
  1. **Hard policy check first:** In **ACL/EMNLP/NAACL/ARR**, a standalone Related Work heading is optional, but placing Related Work *exclusively in the appendix* triggers desk rejection (`S.8.APPENDIX_ONLY`), concurrent overlapping-author submissions must be contrasted in Related Work, and mandatory `Limitations` belongs after Conclusion. In **IEEE TPAMI**, references and Related Work count strictly within the final page budget.
  2. **Venue x Archetype convention matrix** (advisory, never a rigid mandate; machine-readable via `fetch_venue_rules.py --venue <v> --archetype <a>` and checked as `INFO`-only by `check_manuscript.py`):

     | Venue family | Method / System (`L1/L2/L8`) | Theory (`Archetype C` / `L6`) | Mechanism / Diagnostic / Falsification (`Archetype A/D` / `L3-L5`) | Benchmark / Ruler (`Archetype B` / `L7`) |
     | :--- | :--- | :--- | :--- | :--- |
     | **ICML / NeurIPS / ICLR / AAAI / JMLR / TMLR** | Either: `Section 2` when contrasting a known objective/pipeline (e.g., DPO), or before Conclusion when Intro-to-Method is self-contained | Before Conclusion if definitions live in Preliminaries; `Section 2` if prior bounds frame the theorem delta | **Before Conclusion** so phenomenon, probes, and repair land first (e.g., Superposition Scaling) | Either (keep compact Table 1 early); `Section 2` for gap taxonomy (e.g., LAION-5B), or late when findings lead |
     | **CVPR / ICCV / ECCV** | **`Section 2` norm** (e.g., Mip-Splatting, DreamBooth); before Conclusion valid for self-contained roadmaps (e.g., ConvNeXt) | Either (`Section 2` only if prior taxonomy precedes theorems) | **Before Conclusion** (short `Preliminaries` in `Section 2` if needed, e.g., DyT) | Either (keep compact Table 1 early) |
     | **ACM MM** | **`Section 2` common** (double-blind: third-person self-citations); before Conclusion allowed | Either (`Section 2` standard) | Before Conclusion or `Section 2` | **`Section 2`** common (Table 1 early) |
     | **ACL / EMNLP / ARR** | **`Section 2` common** (short papers may integrate into Intro; never appendix-only) | Either (`Section 2` standard) | Before Conclusion or `Section 2` | **`Section 2`** common (Table 1 early) |
     | **IEEE TPAMI** | **`Section 2` dominant** (or `Section 3` after Preliminaries), subsection-grouped with explicit technical delta & conference-extension delta | `Section 2` or `Section 3` after Preliminaries | Either (`Section 2` standard) | **`Section 2`** dominant (Table 1 early) |

  3. **Reader prerequisite dependency (final tie-breaker):** Place Related Work early (`Section 2`, or split a concise `Preliminaries` section early + late `Related Work`) when reviewers genuinely cannot parse the core formulation, taxonomy, or theorem delta without prior-art terminology first. Otherwise prefer **before Conclusion** to keep motivation flowing directly from Introduction into Method/Analysis and let Related Work cite your actual experimental findings. (Note: no authoritative proceedings-wide census establishes exact Section 2 vs pre-Conclusion percentages; rely on primary venue guides and archetype exemplars rather than fabricated ratios.)
- **S.9 Compact Related Work:** Usually 2 to 3 substantive paragraphs (at most 4), each starting with `\paragraph{}` rather than subsections.
- **S.10 Conclusion goes beyond Abstract:** Add implications, mechanistic takeaways, or forward-looking discussion rather than paraphrasing the Abstract (consider titling it `Conclusion and Discussion`).
- **S.11 Informative Method/Analysis section titles:** Consider short descriptive or question-form titles for Method and Analysis sections rather than generic labels.
- **S.12 Structural hygiene:** Never use `\subsubsection`, and never create a section containing only one lone `\subsection`.

## Language (L)

- **L.1 Cut filler relentlessly:** `"X is a method that does ..."` -> `"X does ..."`; `"in order to"` -> `"to"`.
- **L.2 Ban self-praise adjectives:** Never describe your own contribution as `novel`, `critical`, `great`, `groundbreaking`, or `superior`. Use concrete facts (or neutral words like `new`, `comprehensive` when literally warranted).
- **L.3 Zero grammar/spelling errors, including captions:** Re-check every caption after last-minute edits.
- **L.4 Vary sentence length:** Avoid chaining `"which"`, `"that"`, `"and"`, and dangling `"-ing"` clauses (`highlighting...`, `demonstrating...`); start a crisp new sentence instead.
- **L.5 Cite `"widely believed"` / `"commonly assumed"` claims:** Never assert what the field assumes without citing sources that establish it.
- **L.6 Ban AI clichés:** Avoid `delve`, `underscore`, `tapestry`, `testament`, `pivotal`, `realm`, `intricate`, `foster`, `seamlessly`, `unlock`. Use plain, concrete verbs.
- **L.7 Consistent tense:** Use simple present tense across sections (past tense is acceptable inside Related Work, though simple present works there too).
- **L.8 Zero contractions:** Write `is not`, `do not`, `cannot` instead of `isn't`, `don't`, `can't`.
- **L.9 Define abbreviations at first use:** Spell out every acronym on first mention unless it is a cited proper method name.
- **L.10 Exact `i.e.` and `e.g.` usage:** `i.e.,` = that is; `e.g.,` = for example. Always include both periods and a trailing comma.

## Formatting & Layout (F, LA)

- **F.1 Mechanical consistency:** Pick one form globally (`e.g.` italic vs roman; `pre-training` vs `pretraining`; `GPT-6` vs `GPT 6`).
- **F.2 Zero em-dashes:** Strictly zero `U+2014` em-dashes and avoid `---` / `--` prose interjections; use commas, parentheses, colons, or shorter sentences.
- **F.3 Restrained bolding:** Never bold entire sentences or multiple phrases per paragraph.
- **F.4 Sentence-case capitalization:** Capitalize only sentence starts, titles, and proper nouns. Do not capitalize after colons or in routine table headers/figure labels.
- **F.5 Clean `\paragraph{}` spacing:** Use `\renewcommand{\paragraph}[1]{\vspace{1.25mm}\noindent\textbf{#1}}` with sentence-case headings.
- **F.6 Honest numeric precision:** One decimal place (`81.2%`) is usually sufficient; avoid false precision (`81.234%`) unless the metric scale demands it.
- **F.7 Consistent number math mode:** Either `$82.8$` or `82.8` consistently across text (and consistently across tables).
- **LA.1 Eliminate widow lines & widow paragraphs:** Fix 1 to 3 word trailing lines and lone lines spilling onto a new column/page (`\usepackage{microtype}` helps).
- **LA.2 Do not squeeze early:** Keep drafts spacious and readable; handle exact page limits only in the final 24 hours.
- **LA.3 Float proximity:** Keep figures and tables within half a page of first reference (usually right below the introducing setting).
- **LA.4 Audit float/caption spacing:** Check compiled PDF pages at 100% zoom for awkward vertical gaps around captions and page bottoms.

## Citations (C)

- **C.1 Precision:** Cite the most directly relevant papers for each claim.
- **C.2 Verify every reference:** Never trust LLM memory for title, authors, year, or venue; verify via `paper-search` / `litscout` / official proceedings.
- **C.3-C.4 Healthy citation breadth and balance:** Typical main-track papers carry 60+ references distributed evenly rather than clumped in one sentence.
- **C.5 Exact `\citet` vs `\citep`:** Remove the citation mentally: if the sentence stays grammatical, use `\citep{...}`; if removing it breaks grammar (subject/object), use `\citet{...}`.
- **C.6 Clean `.bib` hygiene:** Use 4-letter conference abbreviations (`CVPR`, `ICML`, `NeurIPS`, `ICLR`), strip noisy page/volume/editor bloat, use `@inproceedings` for conferences and `@article` for arXiv, and upgrade arXiv preprints to published conference versions whenever published.
- **C.7 Zero duplicate `.bib` entries.**
- **C.8 Space before citations:** Always keep a space (or `~`) between preceding word and `\cite*`.
- **C.9 Chronological multi-citations:** Order multi-key citations chronologically when natural (`\citep{old2022,new2025}`).
- **C.10 Soft citation link colors:** Use muted blue (`#0071BC`) for citations rather than harsh neon green/red.

## Appendix, Project Setup, LLM & Submission (AP, P, LLM, SUB)

- **AP.1-AP.8 Appendix parity:** Apply identical writing, figure, and layout standards to the Appendix. Avoid sparse pages with one tiny table; add descriptive prose to every appendix section (no bare plots, no all-1-line paragraphs); check every main-text `"see Appendix X"` pointer; add a mini-TOC if `> 5` pages; open with `\section*{\Large Appendix}`.
- **P.1-P.4 Clean project layout:** Prefer one `main.tex` (or minimal clean includes), macro-wrap method names (`\newcommand{\method}{Name\xspace}`), remove stale `old_v2.tex` / unused figure files before submission.
- **LLM.1-LLM.4 Human ownership & multi-pass checking:** Keep prose human-led; verify venue LLM disclosure rules; run multi-model pre-submission audits (`Gemini Carbon (High)` + `GPT-6.3-Astra` while active) in fresh sessions because independent passes surface distinct bugs.
- **SUB.1-SUB.4 Submission polish:** Fill the exact conference page limit cleanly; sync OpenReview/arXiv abstracts with final PDF (stripping LaTeX macros); disable author comments (`\commentsfalse`) and scrub private LaTeX `%` comments before public arXiv upload.

## Useful Standard LaTeX Macros (MAE / Princeton)

```latex
\usepackage{microtype}
\usepackage{xspace}
\newcommand{\method}{MethodName\xspace}

\usepackage{xcolor}
\usepackage[pagebackref=false, breaklinks=true, colorlinks,
            citecolor=citecolor, linkcolor=linkcolor, bookmarks=false]{hyperref}
\definecolor{citecolor}{HTML}{0071BC}
\definecolor{linkcolor}{HTML}{ED1C24}

\renewcommand{\paragraph}[1]{\vspace{1.25mm}\noindent\textbf{#1}}

\newif\ifcomments \commentsfalse
\newcommand{\eric}[1]{\ifcomments{\color{orange}[Eric: #1]}\fi}
```
