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

## Choose the app and Motion

All three tiers check bugs, static layout, saved state and workflow usability. Prefer the real app, including when external devices are simulated. A reconstructed interactive model can reveal usability problems but cannot verify the original implementation. Both targets can run headlessly where supported.

Motion adds recording, animation, transition and stutter checks. Without an explicit choice or a saved project preference, the agent asks before testing. Choose **on once**, **off once**, **always on for this project** or **always off for this project**. One-time overrides leave saved settings intact. Ask the agent to clear a preference at any time. Settings live under `~/.config/blinkqa/motion/`, keyed by the resolved project root across platforms. On macOS the directory’s on-disk spelling identifies the project. Moving a project or switching from a previously used alternate spelling may require a fresh choice. Recording and input still require permission.

> Run Full on the simulated app with Motion off this time. Check whether saving twice creates duplicate notes and whether a new user can recover from choosing the wrong folder.

## Choose how far to explore

![Lite covers frequent tasks, Full covers reachable workflows from a user’s perspective, and Ultra adds independent exploration and longer sessions.](docs/modes.png)

| Mode and minimum roles | When to use it | Example request |
| --- | --- | --- |
| **Lite** · 2 | Check a frequent task and its immediate branches after a change. | “Try editing a note, cancel halfway through, then reopen it.” |
| **Full** · default · 3 | Go page by page through reachable controls, gestures, states and failure paths. | “Test the notes app before release. Look for actions that only appear after selecting multiple notes.” |
| **Ultra** · 5 | Start from distinct user goals, run Full, then continue each role’s workflow across sessions. | “Start with no instructions. Find a way to organize research notes, switch apps mid-edit and resume.” |

### Follow a role from first action to saved result

![Three stages of an Ultra review. Page traversal exercises visible controls. Simulated roles return across sessions. Suggestions identify the impact, an acceptance check and replay evidence.](docs/role-review.png)

Use the visible interface to verify what a user can do. Record internal calls and assertions as code verification. Full works through each page’s controls, hidden gestures and conditions before moving on. Ultra gives simulated roles different goals and constraints, then checks the saved outcome and related screens after interruptions and later sessions.

The role review covers workflow, whether the app meets the goal and the information shown at each decision. Each suggestion records what the role expected, what happened, the cost to the user, a proposed change and an acceptance check. Ultra groups design strengths, usability improvements and unmet needs under each role goal. Each finding links to the relevant moment or screenshot.

### Which branches would the agent test?

Suppose the main task is editing a note. Follow a branch to an action and read across to see which modes cover it in this example. The exact paths depend on your goal and the app’s features.

<img src="docs/branches.png" width="920" alt="Nine example paths in a notes app. Lite covers save, cancel and retry. Full adds filtering, moving notes and undoing an archive. Ultra also explores app switches, role changes and repeated interruptions.">

Every mode checks the outcome and the interaction itself. For a notes app, that means following an edit beyond the Save button.

- **Stored state** — Does a canceled edit leak into search results? Does a saved change survive a restart?
- **Layout and gestures** — Can you reach Save with the keyboard up and a long title? What happens if you reverse a swipe halfway through?
- **With Motion on** — Do the backdrop and editor move together? On return, does the list fade in smoothly or appear all at once after a blank screen?

## Review a recording

Watch the top edge of the player in this slow-motion comparison. Both panels start rising together. **Halfway up, the panel on the right vanishes for 83 milliseconds.** It reappears and keeps sliding up. Both end on the same screen.

![Quarter-speed comparison. The left player rises smoothly. The right player vanishes for five frames mid-slide and resumes.](docs/comparison.gif)

The scanner flags the slide in the [synthetic clip on the right](examples/rise.mp4) with a `return` cue. The largest change is at frame **90**. Inspecting the frames on either side reveals the interruption from **1.500 to 1.583 s**. Follow the orange sun on the cover through the 20 frames before and 20 frames after the flash.

<img src="docs/flash.png" width="920" alt="45 consecutive frames, read left to right. The player rises in frames 70–89, disappears in frames 90–94, then continues rising to fill the screen in frames 95–114.">

### Why scan locally after recording?

**Would five screenshots per second catch this flash?** We sampled the three-second, 60 fps clip every 0.2 seconds starting at zero. That gave us 15 images. The player is visible in frame 84 (1.4 s) and frame 96 (1.6 s). The five frames where the player disappears (90–94) fell between those samples.

BlinkQA separates measurement from judgment.

- **Check every recorded frame.** The scanner reduces image size for analysis and compares all 180 frames in sequence. Original timestamps and frame numbers let you revisit the exact moment at full resolution.
- **Run the analysis after capture.** Video decoding and optical flow then run without competing with the animation being tested. Recording itself still adds overhead. Retest suspected device stutter with recording off.
- **Choose what to share.** Once dependencies are installed, you can generate a timeline, contact sheets and CSV files offline without a model API. You can inspect them locally and share selected excerpts with an AI reviewer, avoiding the cost of submitting every frame. A cloud agent may send the material you share to its provider.

A brightness spike could be an intentional transition. The scanner points to moments worth replaying. The reviewer checks them against the intended action and surrounding footage, then reviews unflagged interactions too.

### How the scanner finds the five-frame flash

These five signals come from the same recording, aligned by frame number. At frames 90 and 95, the difference between adjacent frames spikes and structural similarity drops. The screen stays bright for five frames between those changes. Checking the original frames confirms that the player vanished.

<img src="docs/analysis.png" width="920" alt="Frame differences, structural similarity, brightness, optical flow and target edge coverage for frames 70–114. The bright interval at 90–94 interrupts upward motion.">

The scanner uses presentation timestamps to measure intervals. It compares when the top, body and bottom of the screen respond, tracks feature points with optical flow and checks when the destination’s edges appear. Gaps in the motion trace indicate insufficient tracking data. [Read about the calculations and thresholds](skills/software-testing/scripts/guide.md)

### Review the evidence independently

For a blind review, give the agent only the original video. Keep your own bug list until the review is complete.

> Use software-testing to review recording.mp4 blind. Identify the actions yourself. Check the start, motion and landing of each transition in both directions. Give frame numbers, timestamps and any gaps in the evidence.

The reviewer compares repeated interactions and explains intentional fades or cuts. With authorization, independent reviewers can examine the same clip before comparing findings.

## What you get back

![Sample finding from the synthetic clip. The player opens successfully. The visual check fails on frames 90–94. Device performance remains unmeasured.](docs/report.png)

**[Download the offline interactive demo](https://github.com/invlwz/software-testing-skill/releases/latest/download/blinkqa-demo.zip)** and extract the folder. Open `replay.html` in English or `zh-CN.html` in Simplified Chinese. Select **Mid-slide flash** to see the player disappear for five frames.

The default [interactive report](skills/software-testing/references/report.md) connects the test tree, per-device results, issues, recordings and evidence. Playback starts at 0.25×, remembers your speed when storage is available and pauses after the selected action. Click or drag on Motion and Timeline to inspect frames. Hold Ctrl or Command and scroll to zoom the time axis.

With Motion off, **Role paths** replaces Clips. Filter by role or search for a step to see what prompted each choice, the action, the result and its screenshot. Select the image to enlarge it.

Each mode checks whether secondary screens and overlays match the product's design. For a mismatch, compare both screens side by side using the linked evidence. With Motion on, to confirm device stutter, repeat the action without recording and check platform timing data.

| Deliverable | What you can verify |
| --- | --- |
| Bug report | Severity, build, shortest steps, expected and observed results, attempts and reproductions |
| Coverage by device | Which paths passed, failed, were blocked or remain untested |
| Evidence | Affected screen region, timestamps, frames and links to the supporting artifacts |
| Role review in every tier | Goal, saved outcome, design worth preserving, and suggestions with evidence and acceptance checks |
| Retest history | With previous reports available, which issues are new, persistent, recurring or no longer reproducible |

The agent checks its inventory against actual operations before reporting coverage. It saves progress outside the source tree so an interrupted run can resume.

## Try the scanner without an agent

With [uv](https://docs.astral.sh/uv/) installed, run the demo locally. No API key is required.

```sh
git clone https://github.com/invlwz/software-testing-skill.git
cd software-testing-skill
uv run skills/software-testing/scripts/scan.py examples/rise.mp4 out
```

Open **out/report.html** for the event index, contact sheets, motion plots and CSV data. To export the five suspect frames at their original resolution, run this command.

```sh
uv run skills/software-testing/scripts/scan.py examples/rise.mp4 detail --window 1.50 1.57
```

Compare this with a flash **after** a [crossfade](examples/fade.mp4) or a [horizontal slide](examples/flash.mp4). The offline demo includes all three clips and their scan indexes.

Use a fresh output directory for each run. For pip, install `skills/software-testing/scripts/requirements.txt` in a Python 3.12 virtual environment and replace `uv run` with `python`. See the [scanner guide](skills/software-testing/scripts/guide.md) for thresholds, data fields and limitations.

## Privacy and contributions

The scanner works locally after dependency setup. Your agent may send media or tool output to its provider. Use trusted recordings you have permission to inspect. Remove personal data from reports and screenshots before sharing.

Have a transition that fooled the scanner? [Contribute a minimal synthetic case](CONTRIBUTING.md) or [open an issue](https://github.com/invlwz/software-testing-skill/issues/new/choose). [MIT](LICENSE).
