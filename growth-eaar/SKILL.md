---
name: growth-eaar
description: >-
  Platform-agnostic creator analytics, single-variable growth experimentation (EAAR),
  cohort attribution, and automated content pipeline P&L tracking. Normalizes metrics
  across any video, social, or blog channel into a four-stage funnel and drives concrete
  next-iteration decisions instead of passive vanity-metric dumps. Use for 48h/7d/30d
  reviews, weekly ops diagnostics, experiment design/verdicts, channel pruning, or
  monthly revenue-vs-cost accounting. Not for content rendering or platform uploading.
---

# Growth Analytics & EAAR Experimentation (Platform-Agnostic Core)

Turn raw platform numbers into one clear, testable operational change. Never deliver a passive wall of metrics without diagnosing the bottleneck and proposing a bounded single-variable experiment.

## 1. Load only the active platform telemetry profile

Read the profile card(s) matching the platform(s) being reviewed:

- YouTube: [YouTube telemetry](references/platforms/youtube.md)
- Bilibili: [Bilibili telemetry](references/platforms/bilibili.md)
- Xiaohongshu / Rednote: [Rednote telemetry](references/platforms/rednote.md)
- Adding a new platform: copy [telemetry template](references/platforms/_template.md) without altering this core skill.

## 2. Four-Stage Universal Funnel Normalization

Map every channel's native numbers into four comparable stages so cross-platform bottlenecks stay legible:

1. **Discovery (Attention Won)**: Impressions, reach, click-through rate (CTR), or feed tap rate. Low Discovery with high Retention means a **packaging problem** (fix title/cover/angle first).
2. **Retention (Promise Kept)**: 30-second hold, average view duration (AVD), completion rate, or carousel swipe-through. High Discovery with low Retention means an **opening or pacing problem** (fix hook payoff or density drops).
3. **Trust & Demand (Audience Captured)**: Save/bookmark rate, net follows per 1,000 views, substantive viewer questions, or inbound inquiries. High Saves/Questions reveal **topic winners and future paid-offer demand**.
4. **Monetization & Unit Economics (Real Return)**: Settled platform ad share, digital offer net revenue, sponsorships, minus fixed subscriptions and marginal API/render costs. Track **self-sufficiency ratio** (`Monthly Net Revenue / Monthly Fixed AI Cost`) and return per human hour.

## 3. Data Integrity Rules

- **Compare within comparable cohorts**: Only compare the same platform, format (long-form vs Short vs graphic card), and observation window (`48h` early pulse, `7d` comparable baseline, `30d` long-tail). Run `python3 <skill-dir>/scripts/metrics_digest.py --releases <releases.csv> --json` (adding `--metrics-json` / `--revenue-json` when available) to compute trailing-5 cohort medians, 48h/7d active candidates, and monthly P&L self-sufficiency deterministically without mental math.
- **Separate public telemetry from studio telemetry**: Explicitly state which metrics came from public/read-only APIs versus authenticated studio dashboards. Mark unavailable fields as `unavailable` (never write `0` for missing data).
- **Never conflate revenue stages**: Keep estimated revenue, settled revenue, and actually received cash in separate columns. Tag currency and conversion date for cross-currency totals.
- **Visual clarity**: Include compact comparison charts or structured trend visuals when presenting multi-episode or multi-week comparisons.

## 4. The EAAR Single-Variable Loop

Every operational review must advance the **Experiment -> Action -> Attribution -> Rule** cycle recorded in the workspace experiment ledger (e.g., `EXPERIMENTS.md`):

1. **Experiment (Hypothesis + 1 Variable)**: Prioritize candidates with ICE (`Impact × Confidence × Ease`, 1 to 10 each). Lock **exactly one changed variable** (topic archetype, title syntax, cover layout, opening 15s structure, format length, or offer price) and define a clear pass/fail threshold up front.
2. **Action (Controlled Execution)**: Apply the single change to the next scheduled batch (typically 2 to 5 comparable pieces) while holding other variables steady.
3. **Attribution (Fixed Window Check)**: Evaluate at `48h` (anomaly check) and `7d` (decision gate) against the trailing 5-piece comparable median.
4. **Rule (Hard Verdict)**: Every completed experiment must end with one of three verdicts:
   - `PROMOTE`: Write the winning pattern into channel packaging/pipeline rules.
   - `EXTEND`: Sample noisy or confounded; specify exact additional pieces needed.
   - `PRUNE`: Revert the variable or reduce investment in an underperforming topic/channel.

## 5. Monthly P&L & Channel Pruning Gate

At month-end, summarize:
- Fixed subscription baseline vs marginal generation/API spend (e.g., TTS, compute).
- Actual settled income by channel and stream (ad share, courses/digital offers, sponsorships).
- Self-sufficiency progress toward the workspace's target monthly revenue.
- Explicit **Keep / Double-Down / Prune** call for every active channel and content pillar.

## 6. Standard Review Output Shape

```markdown
## Funnel Snapshot (<Window> · <Platform>)
- Comparable Cohort: ... (Telemetry source: public / studio; missing fields noted)
- Stage 1 Discovery: ...
- Stage 2 Retention: ...
- Stage 3 Trust & Demand Signals: ...
- Stage 4 Revenue / Cost Delta (if applicable): ...

## Diagnosis (Top 1 Bottleneck)
- What moved vs trailing median and why: ...
- Viewer questions / demand signals worth harvesting: ...

## Next EAAR Single-Variable Experiment
- Experiment ID & ICE Score: ...
- Single Variable Changed: ...
- Hold Constant: ...
- Sample & Observation Window: ...
- Pass / Prune Threshold: ...
```
