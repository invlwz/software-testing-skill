# BlinkQA · Software Testing Skill for AI Agents

[简体中文](docs/zh-CN.md) · [繁體中文](docs/languages.md#zh-tw) · [日本語](docs/languages.md#ja) · [한국어](docs/languages.md#ko) · [Español](docs/languages.md#es) · [Português](docs/languages.md#pt) · [Français](docs/languages.md#fr) · [Deutsch](docs/languages.md#de)

[![Checks](https://github.com/invlwz/software-testing-skill/actions/workflows/check.yml/badge.svg)](https://github.com/invlwz/software-testing-skill/actions/workflows/check.yml)
[![MIT license](https://img.shields.io/badge/license-MIT-147a60)](LICENSE)
[![Release](https://img.shields.io/github/v/release/invlwz/software-testing-skill)](https://github.com/invlwz/software-testing-skill/releases/latest)

**Give your coding agent a goal. Let it explore your app, find bugs and show you how to reproduce them.** BlinkQA guides hands-on exploratory testing on web, iOS, Android and desktop. It checks what gets saved, what users see during each interaction and what happens when they go back.

[中文介绍](docs/zh-CN.md) · 软件测试 Skill，支持自主探索、功能测试、UI 测试、录屏逐帧分析和回归验证。

![The agent maps the app, exercises save and cancel paths, reviews transitions in both directions and retests the shortest reproduction.](docs/workflow.png)

## Run your first test

Install with the [Skills CLI](https://github.com/vercel-labs/skills) and select your agent, such as Codex or Claude Code.

```sh
npx skills add invlwz/software-testing-skill --skill software-testing
```

Then give it a task in your project.

> Use software-testing in Lite mode to test note editing on the current build. Try saving and canceling. Reopen the note and verify the contents. Check the transitions in both directions. Report bugs with evidence and leave the code unchanged.

For live testing, provide an isolated environment, test data and an authorized UI driver such as Playwright, XCUITest or ADB. The skill checks the build and a distinctive screen before expanding coverage. It uses your existing tools and permissions. **Already have a recording?** [Review it without running the app](#review-a-recording).

For manual installation, download `software-testing.zip` from [Releases](https://github.com/invlwz/software-testing-skill/releases/latest) and place the entire extracted `software-testing` folder in your agent’s skills directory.

## Choose how far to explore

![Lite saves, cancels and reopens a note. Full adds menus, filters and boundary inputs. Ultra starts with a first impression and adds interrupted sessions.](docs/modes.png)

| Mode | When to use it | Example request |
| --- | --- | --- |
| **Lite** | Check a frequent task and its immediate branches after a change. | “Try editing a note, cancel halfway through, then reopen it.” |
| **Full** · default | Map reachable features, including gestures, settings, conditional actions and failure paths. | “Test the notes app before release. Look for actions that only appear after selecting multiple notes.” |
| **Ultra** | Try a new user’s goal before reading project history, then run Full and explore longer sessions. | “Start with no instructions. Find a way to organize research notes, switch apps mid-edit and resume.” |

Every mode checks the outcome and the interaction itself. For a notes app, that means following an edit beyond the Save button.

- **Stored state** — Does a canceled edit leak into search results? Does a saved change survive a restart?
- **Layout and gestures** — Can you reach Save with the keyboard up and a long title? What happens if you reverse a swipe halfway through?
- **Motion** — Do the backdrop and editor move together? On return, does the list fade in smoothly or appear all at once after a blank screen?

## Review a recording

Watch the [three-second synthetic clip](examples/fade.mp4). The library fades out as the player fades in. The player is fully visible for 12 frames. **Then the library flashes back for 83 milliseconds.**

![36 consecutive frames at 60 fps. Frames 61–78 show the crossfade. Frames 78–89 show the player, then frames 90–94 show the library. The player returns at frame 95. The brightness chart follows the same sequence.](docs/flash.png)

Read each row from left to right. The brightness bars trace the smooth fade and the sudden spike. The scanner flags a `return` at **1.500–1.583 s**. The five highlighted frames show exactly which page came back.

For a blind review, give the agent only the original video. Keep your own bug list until the review is complete.

> Use software-testing to review recording.mp4 blind. Identify the actions yourself. Check the start, motion and landing of each transition in both directions. Give frame numbers, timestamps and any gaps in the evidence.

The local scanner uses frame differences, structural similarity, optical flow and brightness to identify moments worth inspecting. The reviewer also checks unflagged actions, compares repeated interactions and explains intentional fades or cuts. With authorization, independent reviewers can examine the same clip before comparing findings.

## What you get back

![Sample finding from the synthetic clip. The player opens successfully. The visual check fails on frames 90–94. Device performance remains unmeasured.](docs/report.png)

A live test produces a **bug report, coverage matrix and evidence index**. The example above shows how to read a finding from video alone. Confirming device stutter requires a separate run without recording and platform timing data.

| Deliverable | What you can verify |
| --- | --- |
| Bug report | Severity, build, shortest steps, expected and observed results, attempts and reproductions |
| Coverage by device | Which paths passed, failed, were blocked or remain untested |
| Evidence | Affected screen region, timestamps, frames and links to the supporting artifacts |
| Retest history | With previous reports available, which issues are new, persistent, recurring or no longer reproducible |

The agent checks its inventory against actual operations before reporting coverage. It saves progress outside the source tree so an interrupted run can resume.

## Try the scanner without an agent

With [uv](https://docs.astral.sh/uv/) installed, run the demo locally. No API key is required.

```sh
git clone https://github.com/invlwz/software-testing-skill.git
cd software-testing-skill
uv run skills/software-testing/scripts/scan.py examples/fade.mp4 out
```

Open **out/report.html** for the event index, contact sheets, motion plots and CSV data. To export the five suspect frames at their original resolution, run this command.

```sh
uv run skills/software-testing/scripts/scan.py examples/fade.mp4 detail --window 1.50 1.57
```

For comparison, the [original slide transition](examples/flash.mp4) has the same five-frame flashback. [Download its offline report](https://github.com/invlwz/software-testing-skill/releases/download/v1.0.0/blinkqa-demo.zip) to explore the scanner output without installing anything.

Use a fresh output directory for each run. For pip, install `skills/software-testing/scripts/requirements.txt` in a Python 3.12 virtual environment and replace `uv run` with `python`. See the [scanner guide](skills/software-testing/scripts/guide.md) for thresholds, data fields and limitations.

## Privacy and contributions

The scanner works locally after dependency setup. Your agent may send media or tool output to its provider. Use trusted recordings you have permission to inspect. Remove personal data from reports and screenshots before sharing.

Have a transition that fooled the scanner? [Contribute a minimal synthetic case](CONTRIBUTING.md) or [open an issue](https://github.com/invlwz/software-testing-skill/issues/new/choose). [MIT](LICENSE).
