# Platform Profile: Xiaohongshu / Rednote

## Primary Goal Function
Maximize **Stop-Scroll Cover Rate × Save Rate × Comment Signals** (fast topic validation and high-signal knowledge sharing).

## Packaging Constraints
- **Aspect ratio**: `3:4` (`1080×1440`) carousel cards (typical deck: 5 to 9 cards, one sharp point per card).
- **Title budget**: Keep within **20 weighted characters** (CJK counts as 1, ASCII/spaces count as 0.5) so nothing is clipped or rejected.
- **Body + hashtags budget**: Keep within **900 UTF-16 code units** total. Put the core takeaway in the first 2 lines; use 3 to 6 relevant topic tags at the end.
- **Cover card**: Big, unmistakable headline with clear contrast or quantified takeaway; zero clutter, zero tiny body paragraphs, zero watermarks or local paths.

## Opening & Engagement Priorities
- **Card 1 -> Card 2 handoff**: Card 1 creates an information gap or sharp claim; Card 2 immediately pays off with the core evidence, chart, or comparison so swipe-through rate stays high.
- **Fact discipline**: Clearly label verified primary-source metrics vs estimates; avoid sensationalized claims that invite disbelief in comments.
- **Comment prompts**: End the caption or final card with one genuine, specific technical or practical question rather than generic "你怎么看".
