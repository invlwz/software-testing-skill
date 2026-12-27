# BlinkQA repository collaboration

These instructions apply to agents working on the repository. They do not change the distributed skill.

- Start explicit implementation requests directly. Discuss new suggestions and unrelated findings in chat. If work is deferred, ask whether to file an issue. Only file one on request or confirmation. Reuse existing issues when relevant. No project board is required.
- Clarify material ambiguities, scope changes and blockers. Use `codex/<topic>` or `codex/<number>-<topic>` with separate worktrees for parallel tasks. Fix regressions, run routine tests and commit only the task's changes and affected documentation. Keep private data and conversation history off GitHub.
- Obtain separate permission in chat before invoking BlinkQA (purpose, scope and tier) and before starting independent review (scope and target). Honor advance permission within the stated scope of this task. Ask again if that scope expands. Routine unit tests and CI do not require either permission.
- Follow [CONTRIBUTING.md](CONTRIBUTING.md) for PRs and checks. Report the PR link, results, risks and any missing checks. Never mark a skipped check as passed. Without independent review, leave the PR pending. Merge only when required checks pass and the maintainer explicitly authorizes the merge. Clean up the merged branch and its clean temporary worktree.
