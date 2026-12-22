# English Video Script Craft

Use this reference for English YouTube visual explainers, STEM/AI essays, technical walkthroughs, vertical Shorts/Reels, and English talking-head videos.

## 1. Format, Speaking Rate & Runtime Matrix

Budget runtime from `spoken words / rate + explicit visual/demo dead time`. Never guess runtime from slide count alone.

| Format | Target Runtime | Speaking Rate | Word Budget (approx.) | Opening Window | Primary Goal |
|---|---|---|---|---|---|
| Visual / STEM Explainer (e.g. YouTube essay, 3Blue1Brown / Welch Labs tier) | 7 to 11 min (self-contained; avoid Pt.1/Pt.2) | 150 to 165 wpm | 1,100 to 1,650 words | First 5 s premise; 30 s full hook | Intuition -> visual proof -> real formalism |
| Technical Walkthrough / Demo | 2 to 8 min | 145 to 160 wpm | 300 to 1,200 words | Working outcome in <= 30 s | Reproducible steps, clear diffs, jumpable chapters |
| Vertical Short / Reel | 35 to 55 s (hard cap < 60 s) | 150 to 170 wpm | 90 to 150 words | First 1 to 3 s layered hook | Watch-through, replay loop, zero dead frames |
| English Talking-Head / Piece-to-Camera | 1.5 to 6 min | 145 to 165 wpm | 220 to 950 words | First 3 to 5 s direct stake | Conversational trust, one clear thesis |

## 2. Hook Architecture (0:00 to 0:30 Long-Form / 0:00 to 0:03 Shorts)

Never open with greetings ("Hey everyone, welcome back"), channel bumpers, self-introductions, or a table of contents ("Today we'll cover three things").

### Four High-Retention English Openers

1. **Misconception / Paradox Hook (Veritasium style)**: State what almost everyone assumes, break it immediately with a concrete demonstration or counterexample, and expose the deeper puzzle.
2. **Visual Anomaly Hook (3Blue1Brown style)**: Drop the viewer onto frame 1 with a strange visual or numeric artifact (a broken token count, a sliced grid, a surprising matrix behavior), ask one deceptively simple question, and refuse to spoil the mechanism until you build it.
3. **Working Result First (Technical Demo)**: Show the finished output or exact error message immediately, state who this is for and any prerequisite in one line, then unpack how it works.
4. **Target -> Transformation -> Stakes**:
   - **Target**: Name the exact situation in the viewer's own words (1 to 2 sentences).
   - **Transformation**: State the concrete mental model or outcome they walk away with (1 sentence).
   - **Stakes**: Explain why getting this wrong matters or why the naive intuition fails (1 sentence).

### Hook Verification (All Four Required)

- **Alignment**: Frame 0 visual, on-screen headline, and first spoken sentence reinforce the exact same curiosity gap as the title and thumbnail (no bait-and-switch).
- **Speed**: Core premise is unmistakable inside 5 seconds (under 3 seconds for Shorts).
- **Zero-jargon entry**: No undefined acronyms or formal notation before the concrete anchor lands.
- **Open loop**: Leaves one clear question the viewer wants closed.

## 3. Narrative Structure & Retention Mechanics

### Long-Form Explainers (7 to 11 min)

Treat the script like a **detective investigation**, never a textbook lecture:

1. **Explanation-Epiphany Cycle**:
   - **Problem**: Show where the intuitive model breaks on a real example.
   - **False Start**: Test the obvious fix and show *why* it fails.
   - **Perspective Shift**: Reframe the problem visually (geometry, dimensions, counting, or data transformation).
   - **Epiphany**: Let the core mechanism click into place visually, then pause (`[hold 1.5s]`).
   - **Formalism**: Only now write the real equation or algorithm; motivate every symbol aloud and highlight matching terms on screen as they are named.
2. **Open-Loop Escalation Ladder**: Every 60 to 90 s segment answers one question while opening a slightly deeper one (`Setup 10-15 s -> Tension 40-60 s -> Payoff 10-15 s -> Bridge`).
3. **Calm Pattern Shifts (every 25 to 45 s)**: Refresh viewer attention through *conceptual* changes (a new visual state, a counterexample, a concrete number, a question, or a deliberate beat of silence). Do **not** manufacture fake energy with continuous camera wobble, floating idle animations, or filler B-roll.
4. **Second-Best First**: When presenting multiple examples or failure modes, place a strong punchy one early (0:20 to 1:30) and build toward the sharpest reveal after the midpoint so the back half earns its own payoff.

### Technical Walkthroughs & Code-on-Screen Rules

- **Narrate before, not during**: Explain what a command, diff, or equation block does *before* revealing it, then hold briefly so the viewer can read.
- **Show the smallest diff**: Highlight the 1 to 3 lines carrying the claim; dim or omit boilerplate.
- **Segment as chapters**: Every chapter title is a viewer-searchable question or task (`00:00`, at least 3 chapters, each >= 10 s).
- **Re-shootable starting states**: Note the exact clean state (file, seed data, diagram state) for each beat.

### Vertical Shorts (< 60 s): The WATCH Framework

- **W (Win seconds 0 to 3)**: Start mid-action on the most striking visual frame (non-black Frame 0). Layer visual anomaly + short on-screen text (<= 6 words) + crisp spoken hook.
- **A (Arc with one loop)**: One idea only. `Hook (0-3s) -> Concrete Proof / Mechanism (3-35s) -> Payoff (35-50s) -> Loop or Hard Landing (50-55s)`. Cut every background setup line.
- **T (Two tracks, muted-first)**: Draft so a viewer on mute still understands the story from visuals and crisp captions alone. Keep text inside 9:16 safe zones (clear of top header and bottom UI/caption band).
- **C (Cash the exact promise)**: Deliver the exact answer the hook teased. Over-promising wrecks average view duration.
- **H (Hold the loop / hard landing)**: End on the payoff or a line that naturally loops back into Frame 1. Avoid slow fade-outs or "don't forget to subscribe".
- **Cold-start link rule**: Never script "linked right below" or point to clickable descriptions/related videos if the channel lacks those UI features; point cleanly to the channel handle (e.g., `on @channelname`) or let the payoff stand alone.

### Human On-Camera Delivery (Talking-Head)

- Write the **first line and last line verbatim**, and structure the middle as speakable beat cards if the speaker prefers riffing naturally over reading a teleprompter.
- **Three-strike retake rule**: If a human speaker stumbles over a line three times, it is a writing defect, not a performance defect. Shorten and simplify the sentence.

## 4. Spoken-English Cadence & Anti-AI-Slop Audit

Written English is built for the eye (balanced clauses, formal transitions, synonym variety). Spoken English is built for the ear and breath.

### What Natural Spoken English Sounds Like

- **Uneven sentence rhythm**: Average under 15 words per sentence, and deliberately alternate short 3 to 6 word punches ("It fails completely." / "Every single time.") with longer explanatory lines. If every breath falls at the same interval, it sounds generated.
- **Contractions by default**: Always use `it's`, `you're`, `doesn't`, `won't`, `here's`, `that's` unless stressing a word for deliberate emphasis ("It does *not* converge.").
- **Active, concrete verbs and plain copulas**: Prefer `is` / `are` / `turns into` / `breaks` over inflated stand-ins (`serves as`, `stands as`, `represents`, `boasts`).
- **Repeat the clear noun**: Avoid "elegant variation" (cycling `the model -> the system -> the architecture -> the framework`). Repeating the exact technical noun keeps audio listeners oriented.
- **Real analytical voice**: Include genuine curiosity, honest caveats, and exact measured numbers. Clean-but-sterile prose is still dull.

### Spoken-English AI-Slop Blacklist (Audit by Clustering)

Judge density and clustering rather than panicking over a single isolated word, **except** hard bans (em-dashes and fake self-interviews).

1. **Zero em-dashes (`U+2014`)**: Replace with periods (preferred for spoken breath), commas, colons, or parentheses.
2. **Throat-clearing & meta-openers**: *"In today's video"*, *"Welcome back to the channel"*, *"Let's dive in"*, *"In today's fast-paced world"*, *"When it comes to..."*, *"Have you ever wondered..."*.
3. **Fake rhetorical self-interviews**: *"But here's the thing."*, *"The best part?"*, *"The result?"*, *"Crazy, right?"*, *"Sound familiar?"*, *"Can I be honest with you?"*, *"Real talk."*. Connect the thought directly instead of interviewing yourself.
4. **Negative parallelisms**: *"It's not just X, it's Y"*, *"This isn't about A; it's about B."* State the positive claim directly.
5. **Promotional brochure vocabulary**: `delve`, `tapestry`, `realm`, `game-changer`, `unlock`, `revolutionize`, `skyrocket`, `streamline`, `pivotal`, `testament`, `landscape` (abstract), `underscore`, `foster`, `intricacies`, `synergy`, `cutting-edge`.
6. **Superficial `-ing` participial tack-ons**: *"...highlighting its vital role, paving the way for a deeper understanding."* Split into a concrete cause-and-effect sentence or cut it.
7. **Generic wrap-up cliches**: *"In conclusion"*, *"To sum up"*, *"And that's why X matters so much"*, *"Make sure to like, comment, and subscribe"*.

## 5. Earned Endings (Long-Form)

1. **Reincorporation (Callback)**: Return to the opening anomaly, number, or puzzle and solve or reframe it using the new mental model.
2. **One causal thread, no checklist recap**: Never read back "First we learned A, second B, third C."
3. **Binge loop (optional, 1 to 2 sentences)**: Point naturally to the next unanswered question the new mechanism exposes, then land cleanly with 1.5 to 3 s of calm visual/music hold.
