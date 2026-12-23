---
description: Implement an existing plan from docs/work/plans/ on a feature branch, running straight through to a PR (no mid-flight checkpoints)
agent: build
---

You are in **Implementation Mode**. Execute the plan `$ARGUMENTS` (a plan file in `docs/work/plans/`, a slug, or a feature description with a matching plan).

## Workflow

1. **Read Plan & Inline Comments:** Read the target plan file in `docs/work/plans/` completely. Pay close attention to any inline comments, questions, or adjustments added by the user. If any comment is ambiguous, clarify it before writing code.
2. **GitHub Issue Check:** Ask if a GitHub Issue already exists for this work. If not, offer to create one with a concise, complete description (follow the fail-fast rule in `AGENTS.md` if `gh` auth fails).
3. **Branch Check:**
   - Check the current git branch. **Never commit to `main`** — if you are on `main` (or an unrelated branch), run `git fetch origin main` and create a fresh branch from `origin/main`: `git checkout -b <type>/<nr>-<slug> origin/main`.
   - Push the new branch upstream to the remote.
4. **Direct-to-PR Execution:**
   - Implement **one feature on one branch** and open a draft Pull Request for that feature. Do not combine unrelated feature plans or changes into the branch.
   - Work through that feature's numbered plan steps in order, then run `uv run just check` and `uv run just test` and fix any failures — all in one run.
   - Preserve parent plans that cover multiple features. Do not delete or mark the whole parent plan complete when implementing only one feature. Add or update a focused child plan, checklist item, or status note for the completed feature instead.
   - **No mid-flight checkpoints by default:** do not pause between steps for intermediate reviews. Pause only on genuine blockers, ambiguous requirements, or failing checks. Review happens at the Pull Request level.
   - Commit logical milestones using **Conventional Commits** and explicit `git add <file>` (never `git add .`, never touch `docs/work/ideas/`). Push commits upstream.
5. **Cleanup & Draft Pull Request:** Once all steps and verification pass:
   - For a single-feature plan, preserve the plan file unless the repository-specific convention says to archive it; never delete a multi-feature parent plan. If the plan is complete and the repository convention allows removal, remove only the completed plan file with a dedicated docs commit.
   - Push the branch and open a **draft** Pull Request linked to the GitHub Issue (`Closes #<nr>`). Include the feature plan or relevant extracted section in the PR body inside a collapsible block:
     ```
     <details><summary>Implementation Plan</summary>

     ...full plan markdown...

     </details>
     ```
6. **User Verification Handover:** Tell the user clearly **how and where to test**: exact `pytest` / CLI commands to run and specific UI views, interactions, or edge cases to inspect.
