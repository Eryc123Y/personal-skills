---
name: video-scriptwriting
description: >-
  Write, adapt, or diagnose bilingual (English and Chinese) video scripts for long-form visual
  explainers, technical walkthroughs, YouTube Shorts, and short-form talking-head videos.
  Enforces language-native spoken cadence, hook and retention architecture, dual-channel
  audio-only and silent-viewer clarity, anti-AI-slop rules, and TTS-ready voiceover hygiene.
  Use when drafting a video script, turning notes or blog posts into spoken narration,
  sharpening hooks, cutting a Shorts script, or diagnosing retention drop-off in an existing
  script. Not for video rendering, editing, or platform publishing.
---

# Video Scriptwriting (Bilingual: English & Chinese)

Write shootable, speakable, and animation-ready video scripts where every beat pairs what fills the screen with the exact words spoken over it. Keep English and Chinese craft strictly native to their own language, platform, and format instead of translating one into the other.

This skill produces scripts, beat sheets, packaging hooks, cut plans, and script audits. It does not render video, edit footage, record audio, or publish.

## 1. Route by language and format first

Read only the reference files that match the current task:

- **English scripts** (YouTube explainers, STEM/AI essays, technical demos, vertical Shorts, English talking-head): read [English script craft](references/english-scripts.md).
- **Chinese scripts** (Bilibili academic/math long-form explainers, short-form talking-head, multi-platform domestic clips): read [Chinese script craft](references/chinese-scripts.md).
- **TTS prep, pronunciation mapping, or script review/rescue**: read [TTS & review checklist](references/tts-and-review-checklist.md).

If a project already has a local `SOP.md` or `STYLE_GUIDE.md` (for example, channel palette, target runtime, or voice rules), treat those project rules as authoritative and merge them with this skill.

## 2. Lock the brief before drafting

Reuse facts already provided in the prompt or project docs. Ask concisely only for missing decisions that materially change the script:

1. **Language & format shape**: `en` or `zh`, and shape:
   - Long-form visual explainer (7 to 40 min)
   - Technical walkthrough / demo (2 to 10 min)
   - Short-form talking-head / opinion / tutorial (1.5 to 6 min)
   - Vertical Short / Reel / Douyin clip (under 60 s)
2. **Audience & one-sentence promise**: Who is watching, what do they already know, and what single question or outcome does the video resolve? If the promise needs "and" to connect two unrelated goals, split or cut.
3. **Verified source material**: Code output, paper, notes, transcript, or benchmark. Never invent statistics, benchmark numbers, historical dates, or citations; mark any unverified detail `[VERIFY]` before voice lock.
4. **Delivery & constraints**: Human on-camera, human voiceover, or AI TTS (e.g., Gemini TTS), target runtime, and any platform CTA/compliance constraints.

## 3. Universal craft principles (both languages)

1. **Reality must beat expectations**: Packaging (title and thumbnail) opens a promise; the script must pay it off honestly. Bait-and-switch hooks cause mid-video cliffs.
2. **Zero-ceremony opening**: No greetings, channel bumpers, bios, or table-of-contents dumps in the opening window. Start directly on the anomaly, concrete stake, or working result.
3. **Dual-channel independence**:
   - The screen shows state changes; the narration explains *why*. Never read on-screen bullets or equations verbatim.
   - **Two-Second No-Text Test & Physical Consequence**: In the `Visual & On-Screen Action` column, describe concrete physical or geometric state changes (an object splitting, a wave racing, a column collapsing, a curve diverging) rather than generic stacked bullet boxes. If hiding all text for 2 seconds leaves only empty card frames, redesign the visual beat.
   - **Ban deictic narration** ("as you can see here", "click this", "你看这里"). The narration column must still make sense if listened to eyes-closed.
   - **Script deliberate holds**: Leave explicit silence (`[hold 1.5s]` or `‖`) after a key result, chart reveal, or equation so viewers can read before the voice moves on.
4. **Intuition -> Picture -> Formalism**: Make the audience feel the puzzle or need before introducing notation, definitions, or jargon. Motivate every symbol shown on screen.
5. **Runtime budget & cut list up front**: Budget runtime from `spoken length / measured rate + explicit dead time (pauses, demos, reveals)`. Tag every beat `core` or `cuttable` so trimming happens before voice lock, not during panic editing.
6. **Earned ending (Reincorporation, never a template)**: Return to the opening puzzle or example with real numbers or a sharper consequence. End on a visible open question or clean next-video bridge. Delete any closing line that would still work if pasted onto a completely different episode.
7. **Hard hygiene**:
   - **Zero em-dashes** (`U+2014` in English, doubled `U+2014` in Chinese) anywhere in scripts, titles, captions, or on-screen text. Restructure with commas, periods, colons, or parentheses.
   - **No internal source leaks**: Never refer to "my blog", "the course notes", "the textbook", or local filenames inside the video unless the brief explicitly calls for a course-linked supplement.

## 4. Standard deliverable shape

Unless the user asks for pure teleprompter prose or a diagnosis-only review, deliver the script in this structure:

```markdown
## Packaging & Brief
- Language / Shape / Target Runtime: ...
- Audience: ...
- One-Sentence Promise: ...
- Hook Variants (2 to 3 options, aligned with title/thumbnail): ...

## Beat Sheet
| # | Visual & On-Screen Action | Spoken Narration (Verbatim) | Est. s | Core / Cut |
|---|---|---|---|---|
| 1 | [Frame 0 visual + change] | [Exact spoken line] | 6s | core |

## Chapters (for videos >= 3 min with >= 3 sections)
00:00 <outcome- or question-shaped title>

## Cut Plan & Runtime Budget
- Spoken budget: <words/chars> / <rate> = <time> + <holds/dead time> = <total> vs target
- Cuttable beats (drop in order if over budget): #...

## TTS / Production Notes
- Pronunciation / pause / chunk-split flags (if applicable)
```

For pure human on-camera talking-head shoots, offer clean breath-grouped prose (marking `[0-4s opening visual]`, `[breath]`, and platform-isolated CTA blocks) alongside or instead of a full beat table when requested.

## 5. Reviewing or rescuing an existing script

When the user brings an existing draft or a retention-curve drop instead of asking for a fresh script, **diagnose first, do not silently rewrite**:

1. Confirm format, language, and delivery mode.
2. Map each section/dip to the **three-cause model**:
   - **Logic break**: Beat A jumps to Beat C with a missing causal bridge.
   - **Density drop**: Narration repeats the screen, circles a settled point, or stalls on setup.
   - **Unspeakable line**: Written syntax, deictic reference, breath-killing clause, or AI-slop cluster.
3. Grade findings `High` (drop-off risk), `Medium` (attention drift), or `Low` (polish) and show `Original | Proposed Replacement | Reason` side by side. Preserve the author's verified facts and argument.

## 6. Pre-lock pass threshold

Do not present a final script as lock-ready until all seven gates pass:

1. One-sentence promise is unmistakable, and the opening delivers or proves its stakes inside the format's hook window (3s Shorts / 5s talking-head / 30s long-form).
2. Language-specific spoken cadence and anti-AI-slop rules from the loaded `references/` file pass with zero em-dashes.
3. Audio-only pass contains zero deictic lines; silent-viewer pass still tracks the visual progression.
4. Every number, formula, date, or technical claim is verified or explicitly marked `[VERIFY]`.
5. Runtime estimate includes explicit hold/dead time and lands inside the target window; cutting all `cuttable` beats still delivers the promise.
6. Ending resolves the opening callback or poses a visible open question with zero generic filler ("welcome back", "in summary", "don't forget to like and subscribe").
7. If AI TTS is used, narration text is clean verbatim speech with pronunciation mappings and clean 60 to 110 s chunk boundaries (see [TTS & review checklist](references/tts-and-review-checklist.md)).
