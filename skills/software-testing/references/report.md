# Interactive test report

Run these commands from the installed `software-testing` directory. The report builder uses only Python 3.9+ and its standard library. A [recording scan](../scripts/guide.md) needs its own dependencies.

1. Initialize once outside the source tree after resolving Motion. For example, for a one-time opt-out use `python3 scripts/replay.py --init --mode full --target real --motion off RUN`. Replace RUN with the run directory. To read a saved choice, replace `--motion off` with `--project-root ROOT`. A one-time choice overrides a saved preference. With no choice, initialization stops so you can ask. For an existing recording alone use `python3 scripts/replay.py --init --mode recording RUN` without live settings.
2. Keep approved evidence in that directory. With Motion off, attach screenshots or step logs using `links` and skip all video steps. Otherwise put a clip in `RUN/phone/run.mp4` and run `uv run scripts/scan.py RUN/phone/run.mp4 RUN/phone/scan`. Use one new scan directory per clip.
3. Fill in `RUN/report.json` as tests proceed. Run `python3 scripts/replay.py RUN` to build or refresh the report. Run `python3 scripts/replay.py --check RUN` to verify the current data, template and linked assets.
4. Open `RUN/replay.html` locally and check the tree, per-device results, replay points, attachments and limitations. Keep the folder together. Deliver the report after independent reviews are complete. Keep private recordings and logs out of public repositories.

## Example input

This example assumes the clip and scan above exist. Replace each observation with evidence from this run.

```json
{
  "language": "en",
  "project": "Notebook",
  "platform": "Mobile",
  "version": "1.0 (8)",
  "mode": "full",
  "target": "real",
  "motion": "on",
  "coverage": "Incomplete",
  "date": "2026-01-02",
  "environment": "Isolated simulator",
  "summary": "A saved draft disappeared after restart.",
  "limits": "Physical devices were unavailable.",
  "videos": {
    "phone": {"device": "Simulator", "title": "Save and restart"}
  },
  "tests": [{
    "method": "UI operation",
    "group": "Editing",
    "title": "Draft persistence",
    "scope": "Save a draft, close the app and reopen it.",
    "results": {"Simulator": "Fail", "Physical device": "Untested"},
    "clips": ["phone"],
    "issues": [{
      "id": "QA-001",
      "title": "Draft missing after restart",
      "category": "Data persistence",
      "severity": "High",
      "history": "New",
      "steps": "Type a draft, save it and restart the app.",
      "expected": "The draft stays in the list.",
      "actual": "The list is empty after restart.",
      "stage": "After restart",
      "rate": "2 of 2 attempts on the simulator",
      "clips": [{"video": "phone", "at": 1.5, "quick": "Missing draft"}]
    }]
  }]
}
```

## Fields

- Use UTF-8 JSON. Set `language` to `en` (default) or `zh-CN`. Keep field names and controlled values in English in both modes. Write free text in the user's language. Use `lite`, `full`, `ultra` or `recording` for `mode`. Supply project, platform, version, date, summary and at least one test. Give environment and limits when applicable. In any live tier, use the optional `review` to summarize patterns or conflicts across roles.
- Live runs set `target` to `real` (default) or `simulated` and `motion` to `on` or `off`. Describe isolation, modeled behavior and gaps in `environment` and `limits`. Headless execution is an environment detail. With Motion off, omit recordings, clip references and recording reviews. This exclusion does not reduce coverage. Saved preferences never change archived settings.
- New reports set `coverage` to `Incomplete` or `Complete`. Label each test with `method` set to `UI operation`, `Code verification` or `Recording review`. Use separate entries for distinct methods. A UI pass or fail needs evidence on the test. Reports in recording mode use only `Recording review`. Complete coverage requires resolved per-device results, plus UI operations for live modes. Structural validation cannot verify the completeness of your inventory or prove input occurred. Legacy files without coverage, method or live settings still load. To regenerate an older completed live report, supply verified settings and meet the role minimum or mark it incomplete. Keep the original archive intact.
- A test requires group, title, scope and results keyed by device or environment. Results are `Pass`, `Fail`, `Partial`, `Review`, `Blocked` or `Untested`. Use Partial for missing operations or evidence. For Review or Partial without an issue ID, use `category` and `description` to explain the observation or gap. Use `note` for extra detail. When all devices pass, the detail pane shows the results and scope without a redundant heading or issue fields.
- List each distinct finding once in the relevant test's `issues`. Give it a unique id, title, severity (`High`, `Medium`, `Minor`, `Low`), history (`New`, `Persistent`, `Recurring`, `Not reproduced`, `Review`), steps, expected, actual, rate and at least one clip or evidence link. Include a category such as Functional behavior, Layout, Design inconsistency, Animation or Performance. Add stage for transitions and note for retest conditions. The detail pane pairs each description with its category and test case.
- Each video needs device and title. The video key defaults to a subdirectory containing `run.mp4` and `scan/`. Override with `file` and `scan` relative to RUN. Optionally provide a `poster`. If scanning failed, set `reason` and optionally `seconds` and link the error log. A successful scan with zero events is valid.
- Each test and issue can reference its own clips by video key or by objects as shown above. `at` is in seconds from the first displayed frame. Set `event` to the corresponding events.csv ID to override the nearest interval. With only an event ID and video key, replay starts just before that event. Use `label` for repeated actions and `quick` to name shortcuts.
- Add `links` on a report, test, issue or video as a map of labels to non-empty local files, for example `{"Before":"shots/reference.png","After":"shots/dialog.png"}`. Use forward slashes and paths inside RUN. Omit videos and clips for screenshot or log-only tests.

## Role experience in every live tier

For each simulated role goal, use a UI test with `role`, `goal` and `outcome`. Add its assessment even when the function passed. Complete coverage requires at least 2 distinct roles for Lite, 3 for Full and 5 for Ultra. Give each goal a final outcome, UI evidence and an assessment. Include constraints and decisions in `scope`. Role names must contain visible text. Counting ignores case, whitespace, zero-width spaces and byte order marks, and merges canonically equivalent Unicode spellings. The report preserves the original names. Check that the roles differ in substance before marking completion. Place the assessment in `experience`. For each suggestion use `High`, `Medium` or `Low` and include clips or links from this run. The report renders evidence links with the suggestion. If the design works well, use an empty `suggestions` array and a `reason` that explains what you tried and why you would keep it.

```json
{
  "role": "Student",
  "goal": "Move tomorrow's readings while keeping tonight's study block",
  "outcome": "Readings moved and both dates checked in the calendar",
  "experience": {
    "reflection": "Batch selection kept related readings together.",
    "suggestions": [{
      "area": "Schedule preview",
      "priority": "High",
      "expected": "The preview starts on the destination day.",
      "observed": "The preview used today's date.",
      "impact": "The student had to correct the date before applying the plan.",
      "proposal": "Show the destination date in the preview and allow an inline change.",
      "verify": "Move two readings to Tomorrow and confirm both preview rows use tomorrow's date.",
      "links": {"Preview after moving": "shots/preview.png"}
    }]
  }
}
```

### Grouping Ultra findings

Within each role goal, add `strengths` and `needs` beside `suggestions` in `experience`. Use strengths for a design worth retaining, suggestions for friction in an existing path and needs for a goal that lacks a path. Record broken behavior separately in `issues`. Each entry must link to a clip or local evidence. An unmet need uses the same fields as an improvement, including user cost, priority and an acceptance check.

Use empty lists where appropriate. If all three are empty, explain the result in `reason`. Older reports with suggestions alone retain the original layout. Regenerate the HTML to show new categories.

```json
{
  "reflection": "The reader recovered a draft but could not schedule its delivery.",
  "strengths": [{
    "area": "Recovery",
    "observed": "The reopened draft retained its attachments.",
    "benefit": "The reader could resume without searching for the files again.",
    "links": {"Reopened draft": "shots/recovered.png"}
  }],
  "suggestions": [],
  "needs": [{
    "area": "Delivery",
    "priority": "Medium",
    "expected": "Send tomorrow morning.",
    "observed": "The menu only offered immediate delivery.",
    "impact": "The reader must return at the delivery time.",
    "proposal": "Offer a delivery time in the send menu.",
    "verify": "Schedule a draft, reopen it and confirm one pending delivery.",
    "links": {"Send menu": "shots/send.png"}
  }]
}
```

## Role paths with Motion off

In each new role test, record key choices in order. The third tab groups steps by role and goal. Search for a choice, select its thumbnail to inspect the step, then enlarge the screen or move to an adjacent step. The tab count is the number of distinct roles. With Motion on or in a recording review, this tab remains Clips.

```json
{
  "links": {"Folder menu": "shots/menu.png", "Saved note": "shots/saved.png"},
  "decisions": [
    {"action": "Open Move", "reason": "The note is in Inbox and the toolbar shows a folder.", "result": "The folder menu opened.", "screen": "Folder menu"},
    {"action": "Choose Research", "reason": "Research matches the project.", "result": "The note appeared in Research.", "screen": "Saved note"}
  ]
}
```

Use the label of a PNG, JPEG, WebP or AVIF in this test’s `links` for `screen`. If capture is unavailable, replace `screen` with `missing` and a specific explanation. Link the log separately. For multiple devices, name the matching `results` key in each step’s `device`. Older goals without `decisions` keep their scope, outcome and attachments together. Never infer a step sequence from file order.

## Reading the replay

Select a test, issue or event to replay an interval. The initial speed is 0.25×. Speed changes persist when browser storage is available. Playback pauses after the marked action, usually with half a second of context and before the next event. Without a nearby event the default tail is two seconds. Replay repeats that interval. Press play to continue, or choose a full recording from Clips.

Motion shows the current event. Timeline covers the full recording. Select a point to pause at the nearest sample, or drag in either direction to scrub. Use Ctrl or Command plus the mouse wheel to zoom around the pointer, then pan or reset. Step with the frame buttons or left and right arrows on a focused plot. Frame numbers start at zero. Samples sharing a timestamp appear as a range. The builder reads frames.csv and tracks.csv to redraw the plots offline. The orange band marks the event and the green line follows playback.

Scan cues help find changes. Confirm visual findings against original frames and separate them from device performance measurements.
