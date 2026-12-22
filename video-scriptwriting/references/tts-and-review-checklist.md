# Dual-Channel Audit, TTS Hygiene & Script Rescue Checklist

Use this reference before locking any script for recording or AI voice synthesis, and whenever reviewing or rescuing an existing script.

---

## 1. Four Mandatory Pre-Lock Passes

Run these four passes in order on the completed draft before delivering it as lock-ready:

### Pass 1: Audio-Only Pass (Screen Off)
Read **only** the Spoken Narration column from top to bottom.
- Rewrite every **deictic** phrase that loses meaning without the screen:
  - Bad (EN): `"Now I'll change this to that."` -> Good: `"Change the timeout from 30 seconds to 5."`
  - Bad (EN): `"As you can see here, it fails."` -> Good: `"The request returns a 403 invalid-signature error."`
  - Bad (ZH): `“你看左边这个数一下子变大了。”` -> Good: `“步长加倍之后，误差直接从 0.01 跳到了 0.16。”`
- Verify every transition makes logical sense blind; no unexplained jump from Beat A to Beat C.

### Pass 2: Silent-Viewer Pass (Sound Off)
Read **only** the Visual & On-Screen Action column (plus on-screen text).
- Can a viewer on mute track every major state transition, equation highlight, or comparison?
- For vertical Shorts, confirm Frame 0 is visually legible (non-black, strong subject) and key text stays clear of platform top/bottom UI bands.
- Confirm the narration does **not** repeat on-screen bullets verbatim (screen shows state; voice explains why).

### Pass 3: Read-Aloud & Breath Pass
Read the narration aloud (or simulate exact spoken cadence).
- Flag any English sentence over ~20 words or Chinese sentence over ~25 characters that lacks a natural breath break.
- Check sentence-length variation: uniform 14-word English sentences or uniform 20-character Chinese clauses signal generated prose.
- Check the **universal-sentence test** on the ending: if a closing sentence could be pasted onto a different episode unchanged, delete or rewrite it with episode-specific substance.
- Confirm **zero em-dashes** (`U+2014`, single or doubled) anywhere in script, titles, chapters, or on-screen text.

### Pass 4: AI Voiceover / Gemini TTS Hygiene (When Using AI TTS)
Because an AI TTS engine speaks the narration column literally, a writing ambiguity becomes an audio defect:

1. **Strict channel separation**: Never embed stage directions (`[pause]`, `[smile]`, `(slowly)`, `画面切到图 2`) inside the raw text file sent to TTS. Keep visual cues in the Visual column and translate pause markers cleanly into the TTS pipeline's pause syntax (e.g., `‖` or chunk gaps).
2. **Natural chunk boundaries (anti-drift batch TTS)**: Structure scripts so chunks break cleanly at chapter or scene pauses every **60 to 110 seconds** (roughly 1,000 to 1,500 English characters or 250 to 400 Chinese characters per chunk), never mid-sentence or mid-thought.
3. **Isolate ultra-short title / agenda lines**: Keep standalone title cards and agenda lines as separate per-line utterances rather than tacking them onto the end of a long paragraph (prevents TTS models from hallucinating or repeating trailing headings).
4. **Spoken vs. Subtitle split (Pronunciation Safety)**:
   - **Subtitles (`.srt`)** always come from the clean display script, never raw ASR output.
   - **Dead / reconstructed historical forms & bare letters**: Never ask TTS to pronounce historical/IPA forms (`pitṛ́`, `patḗr`, `ḫant-`) or isolated bare letters (`p`, `th`, `R`) ambiguously. Describe the pattern naturally in speech and display the exact form or IPA on screen.
   - **Chinese + Western names / math**: Keep original spelling on screen and in `.srt` (`Lipschitz 条件`, `Picard 迭代`, `Runge-Kutta`, `f''(x)`), and provide a phonetic mapping for the TTS layer (`利普希茨`, `皮卡`, `龙格库塔`, `二阶导` and never `两撇`). Well-known localized names (`牛顿`, `欧拉`, `高斯`, `泰勒`, `拉格朗日`) stay Chinese everywhere.
   - **Numbers, signs & math in Chinese TTS**: Ensure decimals, negatives, fractions, and scientific notation have unambiguous spoken forms in the TTS text layer (`-0.05` -> `负零点零五`, `10^{-6}` -> `十的负六次方`).
   - **English technical identifiers**: Flag ambiguous pronunciations (`SQLite`, `kubectl`, `char`, `ReLU`, `BPE`, `LoRA`, `Eigen`) on first mention so human or TTS delivery stays consistent.
5. **No spoken prompt leakage**: Keep TTS input strictly to spoken prose; never prepend director instructions into the spoken text payload.

---

## 2. Three-Cause Script Audit & Rescue Protocol

When the user supplies an existing draft or a retention graph with a drop-off, follow this protocol instead of rewriting blindly:

1. **Confirm format and goal first**: Long-form explainer, technical walkthrough, talking-head, or Short? Human voice or AI TTS?
2. **Map retention dips to exact beats** (if a retention curve is provided).
3. **Classify every defect under one of three causes**:
   - **Logic break**: Missing causal bridge, undefined term used too early, or claim unsupported by the shown visual.
   - **Density drop**: Setup drags past the hook window, narration restates visible text, or multiple weak examples dilute one strong example.
   - **Unspeakable line**: Over-long clause, deictic wording, translationese, AI-slop cluster, or TTS pronunciation hazard.
4. **Grade severity**:
   - `High`: Likely viewer drop-off or factual/clarity failure.
   - `Medium`: Noticeable attention drift or clunky delivery.
   - `Low`: Optional polish.
5. **Present side-by-side table** (preserve the author's verified facts and argument; never invent new numbers):

```markdown
| Beat / Time | Severity | Cause | Original Line | Proposed Replacement | Why |
|---|---|---|---|---|---|
| Beat 3 (0:22) | High | Density drop | ... | ... | ... |
```

If a draft already flows cleanly, say so concisely instead of inventing nitpicks.

---

## 3. Final Pre-Lock Sign-Off Table

Verify every item before declaring a script ready for voice lock or shooting:

| # | Gate | Check |
|---|---|---|
| 1 | Promise | One clear sentence; opening proves or anchors it inside format hook window |
| 2 | Facts | Every number, formula, date, and benchmark verified or tagged `[VERIFY]` |
| 3 | Language native | Matches `english-scripts.md` or `chinese-scripts.md` cadence; zero translationese |
| 4 | Anti-AI-slop | Zero em-dashes (`U+2014`); no clustered AI vocabulary, fake self-interviews, or binary templates |
| 5 | Audio-only | Zero deictic phrases; narration stands on its own |
| 6 | Silent-viewer | Visual column carries clear state changes + scripted holds after key reveals |
| 7 | Budget | Word/char count / measured rate + dead time hits target; `cuttable` beats tagged |
| 8 | Ending | Opening callback or visible open question; passes universal-sentence anti-cliche test |
| 9 | Compliance | No internal source leaks; platform CTA rules respected (cold-start YouTube / domestic isolation) |
| 10 | TTS ready | Clean verbatim spoken text, pronunciation notes, and 60 to 110 s chunk breaks (if AI TTS) |
