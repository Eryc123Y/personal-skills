# personal-skills

Eric's personal, cross-client skills and agent harness. Vercel `skills` CLI manages runtime installation and updates; this repository is the versioned source of truth.

## Skills

### Research Harness & Tooling
| Skill | Purpose |
|---|---|
| `research-run` | Research harness launch rules, Colab T4/L4 retention, weight cache policy, reproducible numeric reporting, and `orx` workflow |
| `research-acceptance` | Independent read-only audit gate, reproducible numeric reporting (`scripts/report_numbers.py`), provenance bundle, and two-tier Obsidian sync |
| `research-status` | Read-only experiment status, Colab T4/L4 runtime separation, and comparable parent/child metrics via `orx` |

### Product Management
| Skill | Purpose |
|---|---|
| `pm-discovery-prd` | Discovery-led 1 to 2 page PRD, scope freeze, and black-box acceptance gates in the Obsidian Vault single source of truth |
| `pm-ui-ux-prototype` | Web/brand `DESIGN.md` curation, Google Stitch multi-screen clickable flows, and disposable single-file HTML state prototypes |
| `pm-uat-verify` | Post-delivery black-box UAT and intended-vs-implemented boundary verification against frozen PRDs |

### Software Engineering
| Skill | Purpose |
|---|---|
| `code-craftsmanship` | Modular function boundaries, intent-first comments, and linter-first hygiene complementing upstream `karpathy-guidelines` and `code-simplification` |
| `pr-review-checklist` | Independent read-only PR review harness with Trivial Fast-Track, Round 1 vs Round 2+ scope freeze, P0/P1/P2 severity, maintainability checks, and circuit breaker |

### Diagramming
| Skill | Purpose |
|---|---|
| `academic-figures` | Unified ML/CV/3D publication figures, vector diagrams (HTML/SVG -> Chrome PDF, Typst/CeTZ), Hybrid Banana insets, three-rule LaTeX tables, and deterministic print auditing (`figcheck.py`, `palette_audit.py`, `onpage.py`) |
| `d2-diagram` | Production-quality D2 diagrams: architecture, sequence, ER, flowcharts, and more |
| `paper-diagram` | Legacy predecessor folded into `academic-figures` (kept for backward compatibility) |
| `paper-figures` | Legacy predecessor folded into `academic-figures` (kept for backward compatibility) |

### Authoring
| Skill | Purpose |
|---|---|
| `academic-writing` | Human-led ML/CV academic writing, Princeton writing-guide rules, six-phase pre-submission audit protocol, deterministic `check_manuscript.py`, and Figure & Table Plan handoff |
| `typst-writer` | Eric's Typst workflow: Scholia notes, Monash Touying slides, native math, and editable diagrams |

### Video, Content Growth & Publishing
| Skill | Purpose |
|---|---|
| `manim-video` | Narrated, silent, and host-timed Manim CE or ManimGX animations with Chinese/LaTeX support, verified frames, and automated post-render QC |
| `video-scriptwriting` | Bilingual (English and Chinese) video scriptwriting and script auditing for long-form visual explainers, technical demos, Shorts, and talking-head videos, with separate language-native standards and TTS hygiene |
| `audience-packaging` | Platform-agnostic Packaging-First gate, multi-variant title/visual-cover briefs, zero-echo complementarity, and retention beat auditing with pluggable platform cards |
| `growth-eaar` | Platform-agnostic 4-stage funnel analytics, single-variable EAAR experimentation, channel pruning, and automated pipeline P&L / self-sufficiency tracking |
| `digital-offer-ops` | Platform-agnostic tutorial-to-offer asset harvesting, course/digital-product positioning, pricing/conversion copy, and IP/commercial-rights gates |
| `content-publisher` | Platform-agnostic multi-channel release verification (`bilibili`, `youtube`, `rednote`, extensible via `references/platforms/`), pre-upload dedupe, subtitles, chapters, and ledger sync |

### Course Operations
| Skill | Purpose |
|---|---|
| `weekly-attendance-check-in` | Discover current units and verify and submit weekly attendance records |

## Research workflow deployment

Codex and Antigravity research instructions describe how to choose a skill.
Project plans and OpenResearch runs record experiment decisions and evidence.
This repository maintains `deep-research` for multi-source investigations and
`paper-analyzer` for reading individual papers.

Vercel `skills` CLI installs unmodified third-party skills directly from their upstream repositories, such as
[Supervisor-Skills](https://github.com/HKUSTDial/Supervisor-Skills),
[Experimental Design](https://github.com/K-Dense-AI/scientific-agent-skills/tree/main/skills/experimental-design),
and [Best-Paper-Writing-Skill](https://github.com/gulucaptain/Best-Paper-Writing-Skill).

## Install via Vercel `skills` CLI

Each top-level folder is one skill. Install into Antigravity or project workspaces with:

```sh
skills add Eryc123Y/personal-skills -s <skill-name> -a antigravity --copy -y
```

Keep updates flowing through `skills update` rather than editing installed workspace copies directly.

## Maintained customizations

These directory names retain stable installation identities.
The name in `SKILL.md` is the user-facing invocation name.

| Directory | Skill name | Purpose |
|---|---|---|
| `pdf` | `pdf-operations` | Scoped PDF transformations and verification |
| `docx` | `docx-package-repair` | DOCX package and revision inspection |
| `pptx` | `pptx-package-repair` | PPTX package and relationship inspection |
| `skill-creator` | `skill-evaluation` | Bounded skill evaluation; ordinary authoring uses the host creator |
| `deep-research` | `deep-research` | Evidence-led research with task-dependent depth and output |
| `python-best-practices` | `python-best-practices` | Proportionate Python implementation and review guidance |
| `paper-analyzer` | `paper-analyzer` | Paper analysis scoped to the requested outcome |
| `paper-comic` | `paper-comic` | Paper method illustrations |
| `paper-deck` | `paper-deck` | Image-generated research presentations |
| `obsidian-second-brain` | `obsidian-second-brain` | Vault operations with explicit read/write scope |
| `weekly-attendance-check-in` | `weekly-attendance-check-in` | Current-unit discovery and verified weekly attendance submission |

`academic-writing-assistant` remains the narrow academic language-editing entry.
Project-specific research contracts and Typst artifact checks remain
authoritative. Historical research records are evidence to verify against
current experiments, not automatic instructions for a new route.

See [source provenance](docs/skill-provenance.md) for upstream attribution and
which components are original instructions rather than redistributed bundles.
Third-party upstream releases are reviewed and merged into this repository before
`skills update` refreshes these maintained customizations. Unmodified third-party skills
continue to track their own upstream repositories directly.
