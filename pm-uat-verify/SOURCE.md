# Source and changes

Newly authored on 2026-12-13. No upstream file is redistributed: the UAT procedure, boundary audit checklist, and report template were written independently for this repository. Two public skill repositories were reviewed as design references only:

| Reviewed | Commit | License | What informed this skill |
|---|---|---|---|
| [phuryn/product-engineering](https://github.com/phuryn/product-engineering) (`ai-shipping/skills/intended-vs-implemented`) | `434d0c2b` | MIT | Auditing documented intent against observed enforcement across permission, role, and data boundaries without fabricating undocumented intent |
| [product-on-purpose/pm-skills](https://github.com/product-on-purpose/pm-skills) (`agents/pm-critic.md`) | `3c3f17a1` | Apache-2.0 | Clear `P0/P1/P2` severity discipline separating release blockers from non-blocking iteration backlog |

Local design differences:

- Pairs black-box browser walkthroughs of frozen Vault PRD `Acceptance Gates` (`AG-*`) with an `intended-vs-implemented` boundary audit.
- Preserves strict separation from independent code review: PM never reviews code style or edits source repositories.
- Writes dated UAT verdicts back to the Vault single source of truth (`02 Work/Products/<Product>/UAT-Log.md`) while keeping out-of-scope polish strictly in `P2 Backlog`.
