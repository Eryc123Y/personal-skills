# Telemetry Profile: Xiaohongshu / Rednote

## Core 3 Decision Signals
1. **Save-to-Like Ratio (`saves / likes`)**: Distinguishes actionable reference/tool value from passive scrolling.
2. **Comment Intent Signals**: Counts explicit requests for templates, prompts, links, or follow-up tutorials.
3. **Topic Cluster Hit Rate**: Compares 7-day engagement across topic clusters (e.g., AI test benchmarks vs tool critiques vs math intuition) to prune low-signal themes.

## Telemetry Boundary
- **Read-only monitors**: Published note counts, public likes/saves/comments when available.
- **Creator backend only** (mark `unavailable` if not supplied): Exposure count, cover click-through rate, search traffic share, profile conversion.

## Action Triggers
- Two consecutive weeks of bottom-quartile engagement for a topic cluster -> prune cluster from automated radar triggers.
- Outlier save rate + comment requests -> promote the underlying topic into a long-form video or digital offer validation test.
