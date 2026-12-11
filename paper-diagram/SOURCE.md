# Source and changes

Methodology, aesthetic guidelines, and critic rubric are adapted from [dwzhu-pku/PaperBanana](https://github.com/dwzhu-pku/PaperBanana), reviewed at commit `b6291c9` (`b6291c999bd2318c02fd8ce63ed24b0ea36fa811`, 2026-12-10). The upstream repository is licensed Apache-2.0 (preserved in [LICENSE](LICENSE)); its `skill/SKILL.md` is MIT-0.

Adapted components:

- `references/neurips-diagram-style.md` is distilled from upstream `style_guides/neurips2025_diagram_style_guide.md`.
- `references/critic-checklist.md` adapts the evaluation and revision criteria from upstream `agents/critic_agent.py` (`DIAGRAM_CRITIC_AGENT_SYSTEM_PROMPT`).
- The Planner -> Stylist -> Generate -> Critic loop structure follows the upstream PaperVizAgent design.

Local work, 2026-12-11:

- Removed the upstream Python multi-agent orchestration framework, external OpenRouter/Gemini API routing (`utils/generation_utils.py`), Gradio UI, and HuggingFace `PaperBananaBench` dataset download wrapper (`skill/run.py`).
- Replaced external API orchestration with native Antigravity execution (`image-generator` plus direct visual inspection).
- Added a default **Hybrid mode**: generate pure-white, zero-text 3D/conceptual insets with `image-generator` and assemble all typography, formulas, arrows, and alignment ticks as vectors in Typst/CeTZ.
- Wrote `scripts/prep_inset.py` independently to purify near-white JPEG backgrounds, trim margins, and measure horizontal anchor fractions for deterministic Typst label alignment.
- Scoped triggers to avoid overlap with `paper-figures` (Matplotlib data plots), `d2-diagram`, `paper-comic`, and `paper-deck`.

Upstream paths to watch for substantive updates (no repo fork required):

- `style_guides/neurips2025_diagram_style_guide.md` (or newer conference style guides under `style_guides/`)
- `agents/planner_agent.py`, `agents/stylist_agent.py`, `agents/critic_agent.py`
