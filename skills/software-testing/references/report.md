# Interactive test report

Run these commands from the installed `software-testing` directory. The report builder uses only Python 3.9+ and its standard library. A [recording scan](../scripts/guide.md) needs its own dependencies.

1. Run `python3 scripts/replay.py --init RUN` once for a new run outside the source tree. Replace RUN with the run directory in every command.
2. Keep approved evidence in that directory. For example, put a clip in `RUN/phone/run.mp4` and run `uv run scripts/scan.py RUN/phone/run.mp4 RUN/phone/scan`. Use one new scan directory per clip.
3. Fill in `RUN/report.json` as tests proceed. Run `python3 scripts/replay.py RUN` to build or refresh the report. Run `python3 scripts/replay.py --check RUN` to verify the current data, template and linked assets.
4. Open `RUN/replay.html` locally and check the tree, per-device results, replay points, attachments and limitations. Keep the folder together. Deliver the report after independent reviews are complete. Keep private recordings and logs out of public repositories.

## Flow reports

Use `python3 scripts/replay.py --init --mode flow RUN` for a workflow-only run. Follow steps 3 and 4 above, skipping playback. Describe the model or build in `environment` and any unverified native behavior in `limits`. Enter each journey as a UI operation with a role, goal, steps in `scope` and observed `outcome`. Attach current screenshots or step logs via `links` on the test and each suggestion. Leave `videos` and `clips` empty. Recording review is excluded. Keep code checks separate.

One role is sufficient. Complete coverage requires resolved results, at least one UI operation and an assessment for each journey. For blocked journeys, record where progress stopped, omit unfinished `experience` objects and keep coverage incomplete. Only count the agreed paths and environment.

## Example input

This example assumes the clip and scan above exist. Replace each observation with evidence from this run.

```json
{
  "language": "en",
  "project": "Notebook",
  "platform": "Mobile",
  "version": "1.0 (8)",
  "mode": "full",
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

- Use UTF-8 JSON. Set `language` to `en` (default) or `zh-CN`. Keep field names and controlled values in English in both modes. Write free text in the user's language. Use `flow`, `lite`, `full`, `ultra` or `recording` for `mode`. Supply project, platform, version, date, summary and at least one test. Give environment and limits when applicable. In Flow or Ultra, use the optional `review` to summarize patterns or conflicts across roles.
- New reports set `coverage` to `Incomplete` or `Complete`. Label each test with `method` set to `UI operation`, `Code verification` or `Recording review`. Use separate entries for distinct methods. A UI pass or fail needs evidence on the test. Reports in recording mode use only `Recording review`. Complete coverage requires resolved per-device results, plus UI operations for live modes. Structural validation cannot verify the completeness of your inventory or prove input occurred. Legacy reports outside Flow still load without coverage or method fields.
- A test requires group, title, scope and results keyed by device or environment. Results are `Pass`, `Fail`, `Partial`, `Review`, `Blocked` or `Untested`. Use Partial for missing operations or evidence. For Review or Partial without an issue ID, use `category` and `description` to explain the observation or gap. Use `note` for extra detail. When all devices pass, the detail pane shows the results and scope without a redundant heading or issue fields.
- List each distinct finding once in the relevant test's `issues`. Give it a unique id, title, severity (`High`, `Medium`, `Minor`, `Low`), history (`New`, `Persistent`, `Recurring`, `Not reproduced`, `Review`), steps, expected, actual, rate and at least one clip or evidence link. Include a category such as Functional behavior, Layout, Design inconsistency, Animation or Performance. Add stage for transitions and note for retest conditions. The detail pane pairs each description with its category and test case.
- Each video needs device and title. The video key defaults to a subdirectory containing `run.mp4` and `scan/`. Override with `file` and `scan` relative to RUN. Optionally provide a `poster`. If scanning failed, set `reason` and optionally `seconds` and link the error log. A successful scan with zero events is valid.
- Each test and issue can reference its own clips by video key or by objects as shown above. `at` is in seconds from the first displayed frame. Set `event` to the corresponding events.csv ID to override the nearest interval. With only an event ID and video key, replay starts just before that event. Use `label` for repeated actions and `quick` to name shortcuts.
- Add `links` on a report, test, issue or video as a map of labels to non-empty local files, for example `{"Before":"shots/reference.png","After":"shots/dialog.png"}`. Use forward slashes and paths inside RUN. Omit videos and clips for screenshot or log-only tests.

## Flow and Ultra role experience

For each simulated role goal, use a UI test with `role`, `goal` and `outcome`. Add its assessment even when the function passed. Ultra reports marked complete require at least two distinct roles and an assessment for every recorded goal. Place the assessment in `experience`. For each suggestion use `High`, `Medium` or `Low` and include clips or links from this run. The report renders evidence links with the suggestion. If the design works well, use an empty `suggestions` array and a `reason` that explains what you tried and why you would keep it.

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

## Reading the replay

Select a test, issue or event to replay an interval. The initial speed is 0.25×. Speed changes persist when browser storage is available. Playback pauses after the marked action, usually with half a second of context and before the next event. Without a nearby event the default tail is two seconds. Replay repeats that interval. Press play to continue, or choose a full recording from Clips.

Motion shows the current event. Timeline covers the full recording. Select a point to pause at the nearest sample, or drag in either direction to scrub. Use Ctrl or Command plus the mouse wheel to zoom around the pointer, then pan or reset. Step with the frame buttons or left and right arrows on a focused plot. Frame numbers start at zero. Samples sharing a timestamp appear as a range. The builder reads frames.csv and tracks.csv to redraw the plots offline. The orange band marks the event and the green line follows playback.

Scan cues help find changes. Confirm visual findings against original frames and separate them from device performance measurements.
