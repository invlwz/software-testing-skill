# Contributing to BlinkQA

Small, reproducible examples are especially useful. A transition that looks wrong and a similar one that should pass make a good pair.

1. Use fictional data. Do not post customer footage, tokens, personal paths or private reports in issues or pull requests.
2. Give the expected behavior, actual result, action direction and relevant timestamps. Mention capture gaps and whether you observed the problem without recording.
3. For a scanner change, add a regression test in `tests/` and explain which normal transitions could be affected. Preserve real presentation timestamps. Keep dependency versions in the script header and requirements file aligned.

Run from the repository root in an isolated Python 3.12 environment.

```sh
python -m pip install -r skills/software-testing/scripts/requirements.txt
python -m unittest discover -s tests -v
```

The tests use synthetic arrays and the committed slide, fade and rising player videos. The optional [fixture generator](examples/fixture.py) uses Pillow and PyAV. It replaces all three samples in your working copy when run directly. Do not commit unrelated changes to the encoded file.

## Issues and branches

Start a requested change without opening an issue. Reference an existing issue if relevant. Discuss new suggestions and unrelated findings in chat first. For deferred work, ask whether to open an issue and wait for confirmation unless the user already requested one. Include expected behavior, acceptance criteria and priority (P0–P3). No project board is required.

Branch from the latest `main`. Use `codex/<topic>` or optionally `codex/<number>-<topic>` with an issue. Use separate worktrees for parallel changes. Update the relevant tests and docs. Commit only files for this change.

## Checks and pull requests

1. Run the regular tests above. For scanner changes, check both the failure and a similar normal transition. For reports, check playback and navigation. For exploration rules, test a representative user journey with the necessary permissions and document coverage gaps.
2. Before invoking BlinkQA, explain the purpose, scope and recommended tier and obtain permission in chat. Routine unit tests and CI can run without this step.
3. Open one draft PR for the change. Include the intended result, risks, verification and optionally `Refs #123` for an existing issue. Keep follow-up commits on that PR.
4. Before requesting or launching an independent review, describe the scope and obtain separate permission in chat. Once authorized, have a separate reviewer check the latest diff against `origin/main`. Fix regressions, resolve review threads and repeat affected checks after changes.
5. Respect advance permission for either activity within its stated scope for this task. Ask again if that scope changes. Report skipped or blocked checks and residual risks. Never mark an unperformed check as passed.

## Review evidence and merge

After checking independent review and QA evidence, the repository owner records the decision in a **new PR conversation comment**. Get the full commit ID with `gh pr view NUMBER --json headRefOid --jq .headRefOid`.

```text
/review PASS <full 40-character head SHA>
Review: Reviewer, findings, fixes and remaining risks
QA: Tests and results, hands-on evidence or why it does not apply
```

Use `BLOCK` for unresolved findings. The workflow accepts new owner comments for the open PR's current head and records the result as `review/evidence`. It does not perform a review. New commits need fresh review and evidence. A skipped review cannot satisfy this check.

Report the PR link, results, gaps and risks. Verify that the branch is up to date, discussions are resolved and both `scanner` and `review/evidence` pass on the latest commit. No GitHub approving review is required. **Wait for explicit maintainer authorization before squash merging.** Clean up the merged branch and any clean temporary worktree for the task. Close a related issue only when its full scope is complete. Releases are separate.
