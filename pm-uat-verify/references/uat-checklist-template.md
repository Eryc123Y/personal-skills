# UAT Verification Report & Intended-vs-Implemented Checklist

Append each verification run to `02 Work/Products/<Product>/UAT-Log.md` in the Obsidian Vault.

## 1. UAT Run Report Template

```markdown
## YYYY-MM-DD | <Milestone> UAT Run #<N>

- **PRD Source**: `[[PRD-<Milestone>]]` (frozen YYYY-MM-DD)
- **Build / Commit Verified**: `<repo>@<short-sha>`
- **Environment**: `<local URL / staging URL>` (isolated browser session)
- **Verdict**: `PASS` | `PASS (with P2 Backlog)` | `BLOCKED (P0/P1 findings)`

### Acceptance Gate Matrix
| Gate ID | Scenario | Evidence Level | Result | Notes / Observed Evidence |
|---|---|---|---|---|
| AG-01 | ... | `verified in browser` | PASS / FAIL / BLOCKED | Exact route, action, observed state |
| AG-02 | ... | `verified via API/log` | PASS / FAIL / BLOCKED | ... |

### Intended-vs-Implemented Boundary Audit
| Boundary / Rule (PRD Quote) | Tested Path | Observed Reality | Status |
|---|---|---|---|
| Guest cannot access owner approval console | Direct URL + API check | Returns 403 / hidden | ENFORCED |
| Missing metrics render as `--`, never `0` | Empty-history item | Renders `0` on chart | MISMATCH (P1) |

### Findings & Triage
- **[P0 / P1] <Short Title>** (`AG-XX`):
  - **Expected (PRD)**: ...
  - **Observed**: ...
  - **Repro Steps**: 1. ... 2. ...
  - **Action**: Returned to engineering coordinator.
- **[P2 Backlog] <Short Title>**:
  - **Observation**: ...
  - **Action**: Logged for future milestone; does not block release.

### Not Executed / Residual Risks
- List any gate skipped due to environment/auth constraints and why. Never omit unrun checks.
```

## 2. Boundary Audit Prompts (High-Signal Checks)

Run through these five questions on every user-facing milestone:

1. **Role Escalation**: If I switch from Owner to Collaborator/Guest (or unauthenticated), do direct URLs and underlying actions fail closed?
2. **Approval & Irreversible Gates**: Can any action marked "requires explicit owner approval" execute without the approval step, or execute twice on retry/refresh?
3. **Data Integrity & Null Semantics**: Do missing timestamps, null metrics, or empty arrays render cleanly without turning into `0`, `NaN`, `Invalid Date`, or fabricated negative deltas?
4. **Empty, Loading, and Failure States**: Does every core screen guide the user cleanly when data is empty, slow, or returns a 4xx/5xx error?
5. **Doc-vs-Reality Drift**: Did engineering ship an undocumented behavior or leave a PRD rule unenforced? Record clearly which side needs to move (code fix vs. PRD update).
