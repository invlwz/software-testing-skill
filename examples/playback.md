# Offline playback verification

With the scanner dependencies installed, run `python examples/playback.py /path/to/new-folder`. It generates an untested, synthetic role with three real local MP4 files and five event ranges. Generation and --check verify the files and timing references only.

Open replay.html from disk in an isolated browser profile. Record the OS, engine, browser version, codec support and actual media duration. Repeat on each target browser. Keep the original files unchanged.

1. Select 1×. Watch each complete three-second clip in Clips, including unflagged portions. Check the decoded picture against the source frames, especially frame 89, the change at frame 90 (1.500 s) and recovery at 95. Record unreviewed ranges and decoder failures.
2. Choose each event row. Check the lead-in, start, automatic stop and replay. Compare actual start and stop with events.csv. The player allows half a second of context, bounded by the next event and final frame.
3. In Timeline, select the midpoint and compare the displayed frame with the frame table. Repeat after zooming, dragging and switching clips. Record requested time, actual time and displayed image.
4. In Tests open each Reader finding and choose Frame 90. Check the correct clip and interval. Switch between 0.25×, 0.5×, 1× and 2×. Check playback rate and stop behavior after each change.
5. In a separate copy remove flash/run.mp4. Reload from disk. Check the unavailable-media message and the original link. Verify that another clip still works and that the missing clip cannot display stale footage.

Record results separately for full-speed decoding, seeking, navigation, rate changes, segment stops and unavailable media. Treat a missing codec or blocked local access as a documented limitation. Do not infer browser support from scanner output or a mocked player.
