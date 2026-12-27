# Contributing to BlinkQA

A small, reproducible example helps us diagnose a missed transition, false alarm or workflow problem. Use synthetic data. Remove private reports, customer footage, personal paths, credentials and screen content from examples, logs and screenshots.

## Issues and pull requests

A PR can stand alone. If a related issue exists, reference it with `Refs #123`. To report a problem, describe what you expected, what happened, the action direction and relevant timestamps. Mention recording gaps and whether the problem occurs without recording.

Branch from the latest `main`. Keep each PR focused on one change. Open a draft while work is in progress, push follow-up commits to the same branch and update affected documentation. Explain the intended behavior, regression risk and how you checked it.

## Verification

Run the test suite from the repository root in an isolated Python 3.12 environment.

```sh
python -m pip install -r skills/software-testing/scripts/requirements.txt
python -m unittest discover -s tests -v
```

The tests use synthetic arrays and the committed slide, fade and rising player videos. The optional [fixture generator](examples/fixture.py) overwrites all three samples. Avoid unrelated changes to the encoded files.

| Change | What to check |
|---|---|
| Scanner | Add a regression in `tests/` and compare the failure with a similar normal transition. Preserve presentation timestamps. Keep dependency versions in the script header and requirements file aligned. |
| Reports | Test playback, seeking and navigation. |
| Exploration rules | Check a representative user journey and document coverage gaps. |

Report checks that were skipped, blocked or not applicable. Resolve review threads, fix regressions and repeat affected checks after each change.

## Maintainer checks

An independent reviewer checks the latest diff against `origin/main`. After verifying the review and test evidence, the repository owner records the decision in a **new PR conversation comment**. Get the full head SHA with `gh pr view NUMBER --json headRefOid --jq .headRefOid`.

```text
/review PASS <full 40-character head SHA>
Review: Reviewer, findings, fixes and remaining risks
QA: Tests and results, hands-on evidence or why it does not apply
```

Use `BLOCK` for unresolved findings. The [workflow](.github/workflows/review.yml) records the decision as `review/evidence`. It accepts a new owner comment for the current head of an open PR. A skipped review does not qualify for `PASS`. New commits need fresh review and evidence.

Before squash merging, verify the branch is up to date, discussions are resolved, and [scanner](.github/workflows/check.yml) and `review/evidence` pass on the latest commit. The maintainer makes the final merge decision. Close a related issue only when its full scope is complete. Releases are separate.
