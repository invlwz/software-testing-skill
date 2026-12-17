# BlinkQA · Software Testing Skill

[简体中文](docs/zh-CN.md) · [繁體中文](docs/languages.md#zh-tw) · [日本語](docs/languages.md#ja) · [한국어](docs/languages.md#ko) · [Español](docs/languages.md#es) · [Português](docs/languages.md#pt) · [Français](docs/languages.md#fr) · [Deutsch](docs/languages.md#de)

**Find UI bugs that disappear before the screenshot.** BlinkQA is a software testing skill for coding agents. It guides hands-on exploratory QA and analyzes screen recordings locally, frame by frame. Use it for web, iOS, Android and desktop apps.

软件测试 Skill · 功能测试、UI 测试、录屏逐帧分析与动效卡顿排查。支持用中文提问和生成报告。

[![Checks](https://github.com/invlwz/software-testing-skill/actions/workflows/check.yml/badge.svg)](https://github.com/invlwz/software-testing-skill/actions/workflows/check.yml)
[![MIT license](https://img.shields.io/badge/license-MIT-147a60)](LICENSE)
[![Release](https://img.shields.io/github/v/release/invlwz/software-testing-skill)](https://github.com/invlwz/software-testing-skill/releases/latest)

![A music player is visible at 1.483 seconds. The old library flashes back at 1.500 and the player is back by 1.583.](docs/flash.png)

The player opens correctly. A final-state test passes. In this [three-second synthetic recording](examples/flash.mp4), the old library still comes back for five frames. BlinkQA flags the exact interval, **1.500–1.583 s**, so a reviewer can check the original frames.

## Install the skill

With the [Skills CLI](https://github.com/vercel-labs/skills), select your agent, such as Codex or Claude Code.

```sh
npx skills add invlwz/software-testing-skill --skill software-testing
```

Or download **software-testing.zip** from [Releases](https://github.com/invlwz/software-testing-skill/releases/latest) and place the extracted `software-testing` folder in your agent's skills directory. The skill includes instructions and a Python scanner. Live interaction requires a UI driver and an authorized test environment.

Try one of these prompts.

> Use software-testing in Lite mode. Create an item, edit it, cancel, reopen it and verify the saved state. Check both directions of every transition. Report bugs with evidence. Leave the app code unchanged.

> Use software-testing to review recording.mp4 blind. Identify visible actions yourself. Give me exact timestamps, the affected UI region and a minimal reproduction. List any gaps.

## Run the demo without an agent

Clone this repo and run the local scanner with [uv](https://docs.astral.sh/uv/). No API key is required.

```sh
git clone https://github.com/invlwz/software-testing-skill.git
cd software-testing-skill
uv run skills/software-testing/scripts/scan.py examples/flash.mp4 out
```

Open **out/report.html** in a browser. The first interval shows the intentional page transition. The second carries the `return` cue. Compare the two before calling a change a defect. Use a fresh directory for each run.

To inspect the five suspect frames at their original resolution, run

```sh
uv run skills/software-testing/scripts/scan.py examples/flash.mp4 detail --window 1.50 1.57
```

Prefer pip? Use Python 3.12 in a virtual environment, install `skills/software-testing/scripts/requirements.txt` and replace `uv run` with `python`. See the [scanner guide](skills/software-testing/scripts/guide.md) for thresholds, CSV fields, memory use and limitations.

## What it checks

| Question | Evidence |
| --- | --- |
| Did the action work? | Expected and observed state, retries, cancellation, persistence and reproduction count |
| Did the right content appear throughout? | Timestamped frames showing overlaps, stale layers, flashes or abrupt cutovers |
| Did the parts move together? | Regional onset times, tracked motion, pauses and destination edge changes |
| Was it actually slow on the device? | Separate unrecorded measurements when available. A recording alone cannot establish dropped frames |

**Lite** covers frequent tasks and related branches. **Full** inventories reachable features, secondary controls, gestures and edge cases. **Ultra** adds a fresh first impression and extended exploration. All three check transitions and separate functional results, visual defects, timing suspicions and untested areas.

The scanner uses differences between frames, structural similarity, optical flow, brightness and presentation timestamps to prioritize review. It produces contact sheets, motion plots, CSV files and an offline HTML index. Each hint needs context. Intentional cuts, fades, moving backgrounds and capture gaps can all be misleading.

## Privacy and contributions

The Python scanner works locally after dependency setup. Your agent may send media or tool output to its provider. Only use trusted recordings you have permission to inspect. Keep generated reports private and remove personal information before sharing.

Have a transition that fooled the scanner? [Contribute a minimal synthetic case](CONTRIBUTING.md) or [open an issue](https://github.com/invlwz/software-testing-skill/issues/new/choose). [MIT](LICENSE).
