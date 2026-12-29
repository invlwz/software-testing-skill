# Local recording scanner

Use Python 3.12. Run from this skill's directory. With uv, the entry point declares its dependencies. For pip, create an isolated Python 3.12 environment and install `scripts/requirements.txt` before using `python` in place of `uv run`. Installation may need network access. After installation the Python scanner processes the clip locally. An agent's handling of media or tool outputs depends on its own environment.

```sh
uv run scripts/scan.py input.mp4 scan
uv run scripts/scan.py input.mp4 detail --window 1.48 1.60
uv run scripts/scan.py input.mp4 crop --window 1.48 1.60 --crop 0 100 260 180
```

Use trusted local clips. Use a fresh output directory each time and keep it private. Window mode exports every available frame in the inclusive interval as a PNG. The crop is x, y, width, height in source pixels. Time is in seconds from the first displayed frame. Indexing starts at zero.

## Reading the output

| File | What it tells you |
| --- | --- |
| report.html | Offline review index. Keep adjacent files together. |
| overview*.jpg, timeline.png | Sparse navigation samples and all-frame plots of change score, speed and sample spacing. Display caps are 80, 650 analysis pixels/s and 120 ms. |
| events.csv, eNNN.jpg | Event range, peak and up to 12 selected frames including context. A score ranks changes. It has no probability interpretation. |
| rhythm.csv, kNNN.jpg, rNNN.png | Per-event phase timings, timing landmarks and motion plots. |
| frames.csv, tracks.csv | Per-frame signals and the local trace for each event. Empty fields mean insufficient evidence. |

In frames.csv, mad is the mean absolute luma change. top, mid and bottom measure equal thirds. ssim uses blocks, entropy uses 64 luma bins. dx and dy give the median shift of the largest moving direction group. speed uses actual timestamps. This group can change from frame to frame.

In tracks.csv, the baseline is the frame preceding the event. Ignore the top 6% and split the rest at 20% and 78% of full height. A region responds when at least 2% of its pixels change by more than 14 gray levels. origin_s is the first response or the event start. Regional offsets are relative to this time. A spread of at least 35 ms triggers stagger.

The anchor follows corners in a high-contrast band with forward/backward optical flow. Tracking stops below four surviving points. move_s is the first shift of at least 1.25 analysis pixels. lag_ms of 28 ms or more flags split-start, or start-gap if a sample gap exceeds 50 ms. hold-resume marks a roughly 40 ms stationary spell between movements. Inspect the subject before interpreting any cue.

The target reference is the last available frame within 85 ms after the event and before the next event. target_s estimates when at least 45% of the reference's novel body edges appear and coverage stays above 35%. jump_s marks the largest single increase. gain_pp is in percentage points. At 45 points the scanner flags content-step. After a large brightness swing ending near black or white it also flags fade-step. return suggests that the screen briefly changed and came back.

Static frames, normal cuts, subtitles, fades and multi-layer motion can all trigger cues. A capture gap cannot prove a rendering stall. Verify on the original frames and with an independent measurement where possible.

## Limits

Scans retain reduced frames in memory, typically around 160 MB per 1,000 portrait frames. Use short segments with overlapping context. The analysis image has a longest side of at most 384 pixels and needs a shorter side of at least 32. Split changes of resolution before scanning. Rotation metadata is not applied. On a missing or backwards presentation timestamp the full scan exits with status 2 after saving the reliable prefix. See summary.json for the analyzed frame count and the inclusive unscanned range through the last decoded frame. timestamps.csv preserves raw PTS and time bases in display order, including the skipped tail. A reset can make player offsets ambiguous. Keep the source and rescan independent original segments if available. Window extraction rejects discontinuities. Discard any partial window output. The scanner uses separate processes for PyAV and OpenCV to isolate their native libraries.
