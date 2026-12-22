# Telemetry Profile: YouTube

## Core 3 Decision Signals
1. **Impressions CTR & 48h/7d Views Velocity** (Discovery): Primary lever for view ceiling. Compare against channel trailing median.
2. **30-Second Hold & Average View Duration / Percentage Viewed** (Retention): Diagnoses whether the opening pays off the thumbnail and where mid-roll drop-offs occur.
3. **Watch Hours & Effective RPM** (Monetization): Tracks progress toward YPP threshold (including 8,000-hour long-form requirement) and revenue per 1,000 views once monetized.

## Telemetry Boundary
- **Public / read-only monitors**: Views, likes, comments, subscriber delta, publish timestamps.
- **YouTube Studio only** (mark `unavailable` if not supplied): Impressions, CTR, A/B thumbnail test winner, retention curve / 30s hold, watch hours, RPM/revenue.

## Action Triggers
- High 30s hold + low impressions/CTR -> run packaging experiment (swap title/thumbnail A/B challenger).
- High CTR + steep 0 to 30s cliff -> fix opening payoff gap in `audience-packaging` / `video-scriptwriting`.
- Outlier video (>= 3× trailing 7d median views) -> schedule a follow-up in the same topic archetype within 2 weeks.
