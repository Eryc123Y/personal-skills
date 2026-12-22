# Personal skills maintenance

This repository is the versioned authority for Eric's personal skill customizations. Vercel `skills` CLI (`skills add` / `skills update`, `--copy -a antigravity`) manages installation, lockfiles, and daily sync.

- **Keep this repository clean by default (Eric, 2026-12-22):** Once edits or new skills in this repository are validated, commit and push them cleanly to `origin/main`, then register/refresh them in the target domain via `skills add` or `skills update` so the working tree never sits dirty.
- Do not treat edits to installed `.agents/skills/` copies as a completed change; always edit and verify here first, push, and sync to installed clients.
- Preserve registered directory identities when updating existing skills. A skill's display name may differ from its directory for compatibility; document that mapping.
- Keep third-party skills on their upstream source unless maintaining an explicitly attributed customization here. Never publish restricted upstream bundles or private runtime state. Preserve the licenses and notices of redistributed material.
- Keep skill discovery narrow. Put conditional procedures in references, retain evidence and artifact-validation requirements, and avoid mandatory workflow steps that exceed the user's request.
- Validate frontmatter and referenced resources. Test behavior in isolated examples when the change warrants it; distinguish static review from executed behavior and measured performance.
