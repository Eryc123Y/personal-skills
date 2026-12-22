# Telemetry Profile: Bilibili

## Core 3 Decision Signals
1. **Save Rate (`favorites / views`)** (Trust & Tutorial Value): Primary signal of evergreen learning value. High save rates identify top candidates for paid exercise/note bundles.
2. **Follows per 1,000 Views** (Audience Growth): Tracks speed toward follower-gated monetization milestones (e.g., 1,000 followers for courses/showcase).
3. **Recurring Viewer Questions in Comments** (Demand Mining): Logs where learners get stuck or ask for exercises, derivations, or code; feeds directly into `digital-offer-ops`.

## Telemetry Boundary
- **Public / read-only interfaces**: Views, likes, coins, favorites, shares, comments, follower count, series position.
- **Creator Center Studio only** (mark `unavailable` if not supplied): Feed CTR, average watch duration, completion rate, search keyword breakdown, incentive revenue.

## Action Triggers
- 0-view or flatline anomaly after release -> verify public visibility state and release method immediately (never ignore sudden flatlines).
- High save rate (>= 4 to 5%) + low views -> packaging/title search-keyword bottleneck, not content quality failure.
- Repeated "求讲义 / 求习题 / 求代码" comments -> log topic in the `digital-offer-ops` bundle backlog.
