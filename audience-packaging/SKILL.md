---
name: audience-packaging
description: >-
  Platform-agnostic content packaging, click-through hook architecture, visual-title
  complementarity, and retention beat auditing across video and visual-card channels.
  Enforces a Packaging-First gate before rendering, TTS, or card export, loading thin
  per-platform profile cards only for the active target channel. Use when vetting topics,
  designing titles, covers, thumbnails, opening hooks, or auditing mid-piece retention.
  Not for video rendering, audio synthesis, or platform uploading.
---

# Audience Packaging (Platform-Agnostic Core)

Design and verify the packaging of a piece before expensive production starts. Packaging is not decoration added at the end; it defines the promise, the target viewer's reason to click, and the retention contract the body must fulfill.

This skill produces topic-angle evaluations, multi-variant title and visual-cover briefs, opening-hook checks, and retention-beat audits. It does not render media, run TTS, or upload to platforms.

## 1. Load only the active platform profile

Read the thin channel card matching the target distribution surface before writing candidates:

- YouTube (long-form & Shorts): [YouTube profile](references/platforms/youtube.md)
- Bilibili (tutorials & knowledge videos): [Bilibili profile](references/platforms/bilibili.md)
- Xiaohongshu / Rednote (graphic carousels & notes): [Rednote profile](references/platforms/rednote.md)
- Adding a new platform: copy [platform profile template](references/platforms/_template.md) and define its goal function, viewport limits, and compliance bounds without modifying this core file.

If the workspace or series already defines a visual style guide (for example `STYLE_GUIDE.md` or `DESIGN.md`), obey its visual constraints alongside this skill.

## 2. The Packaging-First Gate

Never approve a topic for rendering, paid TTS, or batch visual export until all four checks pass:

1. **Single unmistakable promise**: State in one sentence what anomaly, mechanism, problem, or outcome the audience gets. If the sentence needs "and" to weld two unrelated topics together, split or cut.
2. **Three distinct packaging candidates**: Generate 3 genuinely different angles (not minor wording tweaks) pairing `Title + Visual Cover Concept + Opening Hook`. Rank them against the active platform's primary goal function and recommend 1 winner plus 1 A/B test challenger when supported.
   - **Distinct concept vs layout study**: Candidates must differ in visual subject, contrast, or revealing moment. Reusing the same still with a different palette or typography is a layout study, not a distinct visual candidate; label it as such.
   - **Clean base plate + editable type**: When planning cover artwork, keep the base plate clean with deliberate negative space and put headline text in a separate editable SVG/vector layer so single-variable headline A/B tests never require regenerating imagery.
3. **Zero-echo complementarity**: Title and cover text must do separate jobs. Never paste the title verbatim onto the cover.
   - The **visual/cover** creates instant contrast, scale, or concrete proof (a striking chart, side-by-side comparison, or 2 to 5 word anchor).
   - The **title** frames the stakes, question, or mechanism that makes the visual impossible to ignore.
4. **Honest payoff alignment**: Every number, superlative, or tension promised in the title and cover must be paid off truthfully in the body using verified data. Bait-and-switch spikes early clicks and destroys long-term distribution.

## 3. Four Universal Hook Archetypes

Choose the archetype that genuinely fits the underlying material rather than forcing hype:

1. **Quantified Contrast**: Two concrete, verified numbers or regimes placed side by side (e.g., baseline vs failure mode, small change vs huge effect).
2. **Curiosity Gap / Anomaly**: A specific, counterintuitive result that breaks the viewer's default mental model and demands an explanation.
3. **Stakes + Concrete Fix**: A clear, relatable failure mode or bottleneck paired with a demonstrable mechanism or solution.
4. **Structured Mastery (Tutorial)**: Exact method or concept name up front, paired with the concrete problem it solves and what the viewer will be able to do after finishing.

## 4. Visual Readability & Retention Audit

Before locking the packaging and outline:

- **Small-viewport legibility check**: Verify that the cover focal element and primary text remain readable when scaled down to feed-list size (specified in the platform card). Limit cover text to one short focal phrase and at most one secondary stamp.
- **Opening window check**: Confirm the first frame and opening seconds immediately visually prove the title's promise with zero greetings, zero channel intros, and zero meta-explanations.
- **Retention beat check (video >= 3 min)**: Inspect the beat sheet for cognitive or visual resets roughly every 60 to 90 seconds (new visual state, concrete worked example, contrast shift, or escalation). Flag any flat stretch where narration explains without visual progression.
- **Copy hygiene & mandatory QC gate**: Zero em-dashes (`U+2014`, single or doubled) anywhere in titles, cover text, hooks, or captions. Never leak local paths or internal workflow artifacts into audience-facing text. Before returning **any complete platform title + body/description draft** to the user (not only at final export or publish), save it to a scratch `.md` file and run `python3 <skill-dir>/scripts/visual_asset_qc.py --copy <draft.md> --platform <rednote|bilibili|youtube> [--cover-text "..."] [--numerics-golden] --strict` until it passes with zero errors. Before exporting or publishing covers or cards, also run `python3 <skill-dir>/scripts/visual_asset_qc.py --image <cover_or_card> --kind <surface> --strict` to verify `10px` border safety, `168px` contrast, and badge safe zones.

### Platform Hard-Constraint Quick Reference

| Scope / Platform | Hard Constraints (enforced by `scripts/visual_asset_qc.py --strict`) |
| :--- | :--- |
| **All platforms** | Zero `U+2014` em-dashes (single or doubled); zero leaked local paths or internal filenames (`/Users/`, `file:///`, `v1_backup`, `slide_times.json`, `PROVENANCE.json`, `releases.csv`, raw `.mp4`/`.srt`/`.wav`/`.m4a`); zero verbatim title-cover echo (`similarity <= 0.72`, cover phrase not a substring of title). |
| **Rednote (`rednote`)** | Title `<= 20.0` weighted chars (CJK = `1`, ASCII = `0.5`); body + hashtags `<= 900` UTF-16 code units; `3` to `6` hashtags at the end. |
| **YouTube (`youtube`)** | Title `<= 70` chars (`<= 60` recommended to avoid feed truncation); **zero `<` or `>` angle brackets anywhere in description** (rejected by YouTube Studio; write inequalities in words or `≤` / `≥`). |
| **Bilibili (`bilibili`)** | Title `<= 80` chars, core algorithm/topic name up front, series marker in tail parentheses; **Numerics series (`--numerics-golden`)**: never end with `?`/`？` or start with `为什么`/`为何`/`怎么`/`如何`, lead with `一次讲清 [核心算法名]：[量化对比]`. |

## 5. Standard Output Shape

```markdown
## Packaging Gate Decision
- Target Platform & Goal Function: <platform> (<goal>)
- One-Sentence Promise: ...
- Gate Result: PASS / REVISE (reason)

## 3 Packaging Candidates
| # | Hook Archetype | Title | Cover Visual + Short Text (Zero-Echo) | Why It Wins / Risk |
|---|---|---|---|---|
| A | ... | ... | ... | ... |
| B | ... | ... | ... | ... |
| C | ... | ... | ... | ... |

## Locked Recommendation
- Primary: Option <X> (Challenger for A/B test: Option <Y>)
- Opening Frame / First-Window Contract: ...
- Retention Risks Flagged (if video): ...
```
