# Source and changes

Newly authored on 2026-12-13. No upstream file is redistributed: the workflow instructions, curated Web/brand reference catalog, and Stitch/HTML playbook were written independently for this repository. Three public skill repositories were reviewed as design references only:

| Reviewed | Commit | License | What informed this skill |
|---|---|---|---|
| [google-labs-code/stitch-skills](https://github.com/google-labs-code/stitch-skills) (`generate-design`, `design-md`, `taste-design`, `extract-design-md`) | `953d8f86` | Apache-2.0 | Native Google Stitch + `DESIGN.md` semantic design system workflow and Stitch MCP integration model |
| [mattpocock/skills](https://github.com/mattpocock/skills) (`prototype`, `prototype/UI.md`) | `7dd7987c` | MIT | Split between throwaway single-file HTML logic prototypes and in-repo `?variant=` UI explorations, plus throwaway-from-day-one discipline |
| [emilkowalski/skills](https://github.com/emilkowalski/skills) (`prototype`) | `8660acef` | MIT | Naming 2 to 3 genuinely divergent directions along structural/interaction axes (never color-only variants) and realistic domain copy |

Local design differences:

- Adopts a Google-first prototyping ladder: `DESIGN.md` visual lock -> Google Stitch primary visual & clickable Play flow -> disposable single-file HTML demo only for deep client-side state validation.
- Embeds a curated Web & Brand UI design reference catalog (`getdesign.md`, `stringers.io/brands/`, `Refero`, `Mobbin (Web)`, `SaaSUI`, `Page Flows`, `Godly`, `21st.dev`, `shadcn/ui`) directly in `references/design-references.md`.
- Enforces a strict PM vs. Engineering frontend boundary so throwaway prototypes never leak into production repositories and no separate Frontend Engineer bot is required.
