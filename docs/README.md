# Documentation

## Areas

| Path | Purpose | Committed? |
| :--- | :--- | :--- |
| `structure.md` | Living architecture & structure reference | ✅ Yes |
| `adr/decisions.md` | Architecture Decision Records (single-file log) | ✅ Yes |
| `work/plans/` | Active feature plans (transient working docs) | ✅ Yes (deleted before the implementing PR is opened) |
| `work/reviews/` | Temporary branch review notes | ✅ Yes |
| `work/ideas/` | Raw ideas & scratchpad | ⚠️ Manual only (never auto-staged) |

*Legend:* ✅ Committed by default · ⚠️ Not gitignored, but committed only manually by the user.

---

## Lifecycle Rules & Conventions

- **Naming:** All Markdown files use `kebab-case` (e.g., `my-feature-plan.md`).
- **Plan lifecycle:** Feature plans in `work/plans/` are created via `/plan-feature` and executed via `/implement-plan`, which runs straight through to the PR. Plans are temporary: `/implement-plan` deletes the plan file before opening the PR (embedding the full plan in the PR body), so an approved PR can be squash-merged immediately. Promote lasting architectural decisions to `adr/decisions.md`.
- **Template drift reports:** `/sync-template` writes its Step 1 scan report to `work/reviews/template-drift-<YYYY-MM-DD>.md`; it is committed on the `chore/sync-template` branch together with the applied updates.
- **Ideas:** `work/ideas/` is a manual-only scratchpad — AI agents never stage or modify files there unless explicitly asked.
- **Single doc source:** Setup, stack, and layout are documented once in the root `README.md`; reference it instead of duplicating content here.
