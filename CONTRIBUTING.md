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

## Pull requests

1. Link a reproducible issue or change request. Branch from the latest `main` and open a draft PR for one change. Include the expected result, the risk and a test that would catch a regression.
2. Run the tests above. The `scanner` check runs on pushes and pull requests. For scanner changes, exercise both the reported failure and a similar normal transition. For report changes, check playback and navigation. For exploration rules, try a representative user journey and record which paths remain untested.
3. Ask a separate reviewer or a fresh Codex review session to inspect the diff against `origin/main`. Keep private reports local. Resolve all review threads. Repeat the review after code changes.
4. After reading the independent review and checking the QA evidence, the repository owner records the decision in a **new PR conversation comment**. Get the full commit ID with `gh pr view NUMBER --json headRefOid --jq .headRefOid`.

```text
/review PASS <full 40-character head SHA>
Review: Reviewer, findings, fixes and remaining risks
QA: Tests and results, hands-on evidence or why it does not apply
```

Use `BLOCK` in place of `PASS` for unresolved issues. The default-branch workflow accepts only new comments from the owner for the current open PR revision and links the `review/evidence` commit status to the comment. It records the decision and does not perform the review. New commits need new evidence.

Branch policy requires a PR, zero approving reviews, passing checks, an up-to-date branch and resolved conversations. The maintainer makes the final merge decision. Use squash merge. Releases are separate.
