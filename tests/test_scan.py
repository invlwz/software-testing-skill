import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "skills/software-testing/scripts"))
import cv2 as cv
import numpy as np
import scan


class TestScan(unittest.TestCase):
    def setUp(self):
        self.x = np.full((240, 136), 20, np.uint8)
        self.x[70:150, 32:104] = np.random.default_rng(5).integers(
            30, 250, (80, 72), dtype=np.uint8
        )

    def measure(self, frames):
        rows = [
            scan.measure(frames[max(0, i - 1)], x, i * 0.02, 0.02 if i else 0)
            for i, x in enumerate(frames)
        ]
        return [scan.annotate(rows, frames, g) for g in scan.detect(rows)]

    def slide(self, d):
        return np.roll(self.x, d, axis=0)

    def test_no_motion(self):
        self.assertEqual(self.measure([self.x] * 15), [])

    def test_velocity(self):
        for dt, v in ((0.01, 400), (0.02, 200)):
            r = scan.measure(self.x, self.slide(4), 0.1, dt)
            self.assertAlmostEqual(r["speed"], v, delta=5)
            self.assertAlmostEqual(r["dy"], 4, delta=0.1)

    def test_return(self):
        events = self.measure([self.x] * 5 + [255 - self.x] * 3 + [self.x] * 4)
        self.assertTrue(any("return" in ev["signals"] for ev in events))

    def test_monotone(self):
        events = self.measure([np.full_like(self.x, i) for i in range(0, 255, 20)])
        self.assertFalse(any("return" in ev["signals"] for ev in events))

    def test_freeze(self):
        frames = [self.slide(d) for d in [0, 4, 8, 8, 8, 8, 8, 16, 20]]
        self.assertTrue(any("hold?" in e["signals"] for e in self.measure(frames)))

    def test_uniform(self):
        frames = [self.slide(d) for d in range(0, 40, 4)]
        events = self.measure(frames)
        self.assertTrue(events)
        for e in events:
            self.assertFalse(
                {"hold?", "reverse", "pace", "return"} & set(e["signals"].split())
            )


class TestRecording(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name) / "review"
        self.script = root / "skills/software-testing/scripts/scan.py"
        self.video = root / "examples/flash.mp4"

    def run_scan(self, *args):
        return subprocess.run(
            [sys.executable, str(self.script), str(self.video), str(self.out), *args],
            text=True,
            capture_output=True,
            timeout=90,
        )

    def test_timestamp_reset_preserves_prefix_in_cli_and_replay(self):
        # Concatenating identical transport streams resets the second segment's
        # clock. Keep PyAV in its own process as in the production decoder.
        self.video = self.out.parent / "run.ts"
        subprocess.run([sys.executable, "-c", """
import av, sys
with av.open(sys.argv[1]) as src, av.open(sys.argv[2], "w", format="mpegts") as out:
    stream = src.streams.video[0]
    target = out.add_stream_from_template(stream)
    for packet in src.demux(stream):
        if packet.dts is not None:
            packet.stream = target
            out.mux(packet)
""", str(root / "examples/flash.mp4"), str(self.video)], check=True)
        segment = self.video.read_bytes()
        self.video.write_bytes(segment * 2)
        result = self.run_scan()
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("Unscanned frames 180–359", result.stderr)
        self.assertIn("Unscanned frames 180–359", (self.out / "report.html").read_text())
        self.assertEqual(self.video.read_bytes(), segment * 2)
        with (self.out / "timestamps.csv").open() as f:
            stamps = list(csv.DictReader(f))
        self.assertEqual(len(stamps), 360)
        self.assertEqual(stamps[180]["pts"], stamps[0]["pts"])
        self.assertEqual(stamps[180]["scanned"], "0")
        self.assertEqual(stamps[179]["scanned"], "1")
        self.assertLess(int(stamps[180]["pts"]), int(stamps[179]["pts"]))

        import replay
        batch = self.out.parent
        data = dict(project="Demo", platform="Web", version="1", date="2026-01-01",
                    mode="recording", summary="Synthetic reset", coverage="Incomplete",
                    videos={"demo": dict(file="run.ts", scan="review", device="Web", title="Demo")},
                    tests=[dict(group="Review", title="Flash", scope="First segment",
                                method="Recording review", results={"Web": "Partial"},
                                clips=[dict(video="demo", event=1)])])
        source = batch / "report.json"
        source.write_text(json.dumps(data))
        replay.build(batch)
        replay.build(batch, check=True)
        clip = replay.Batch(batch).load()["videos"]["demo"]
        self.assertEqual(len(clip["frameTimes"]), 180)
        self.assertAlmostEqual(clip["frameTimes"][90], 1.5)
        self.assertEqual(clip["tables"]["PTS"], "review/timestamps.csv")
        self.assertIn("#180–#359", clip["reason"])
        data["coverage"] = "Complete"
        data["tests"][0]["results"]["Web"] = "Pass"
        source.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "Unscanned frames"):
            replay.build(batch)
        (self.out / "timestamps.csv").write_text("frame,pts,time_base,scanned\n")
        with self.assertRaisesRegex(ValueError, "ledger mismatch"):
            replay.build(batch)

    def test_demo(self):
        result = self.run_scan()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            json.loads((self.out / "summary.json").read_text())["frames"], 180
        )

        def records(name):
            with (self.out / (name + ".csv")).open() as f:
                return list(csv.DictReader(f))

        events = records("events")
        self.assertTrue(any(float(r["start"]) < 0.7 for r in events))
        flashes = [r for r in events if "return" in r["signals"].split()]
        self.assertEqual(len(flashes), 1)
        self.assertAlmostEqual(float(flashes[0]["start"]), 1.5, places=3)
        self.assertAlmostEqual(float(flashes[0]["end"]), 95 / 60, places=3)
        self.assertEqual(len(records("frames")), 180)
        timing = records("rhythm")
        self.assertEqual(len(events), len(timing))
        for event, mark in zip(events, timing):
            rows = [r for r in records("tracks") if r["id"] == event["id"]]
            self.assertEqual(int(rows[0]["frame"]), int(event["first"]) - 1)
            self.assertEqual(int(rows[-1]["frame"]), int(mark["ref_frame"]))
            for key in (
                "origin_s",
                "move_s",
                "target_s",
                "jump_s",
                "pause_s",
                "resume_s",
            ):
                if mark[key]:
                    self.assertIn(mark[key], [v["t"] for v in rows])
        import re

        html = (self.out / "report.html").read_text(encoding="utf-8")
        self.assertIn("Possible flashbacks", html)
        self.assertNotIn("https://", html)
        for name in re.findall(r'(?:href|src)="([^"]+)"', html):
            if not name.startswith("#"):
                self.assertTrue((self.out / name).is_file(), name)
        self.assertNotEqual(self.run_scan().returncode, 0)

    def test_fade_then_flash(self):
        self.video = root / "examples/fade.mp4"
        result = self.run_scan()
        self.assertEqual(result.returncode, 0, result.stderr)
        with (self.out / "events.csv").open() as f:
            fade, flash = csv.DictReader(f)
        self.assertNotIn("return", fade["signals"].split())
        self.assertIn("return", flash["signals"].split())
        self.assertEqual((int(flash["first"]), int(flash["last"])), (90, 95))
        with (self.out / "frames.csv").open() as f:
            means = [float(r["mean"]) for r in csv.DictReader(f)]
        self.assertTrue(all(means[i] > means[i + 1] for i in range(61, 78)))
        self.assertTrue(all(x < 80 for x in means[78:90] + means[95:97]))
        self.assertTrue(all(x > 200 for x in means[90:95]))

    def test_flash_during_rise(self):
        self.video = root / "examples/rise.mp4"
        result = self.run_scan()
        self.assertEqual(result.returncode, 0, result.stderr)
        with (self.out / "events.csv").open() as f:
            flash, = (r for r in csv.DictReader(f) if "return" in r["signals"].split())
        self.assertLess(int(flash["first"]), 89)
        self.assertEqual(int(flash["peak"]), 90)
        self.assertGreater(int(flash["last"]), 95)
        with (self.out / "frames.csv").open() as f:
            rows = list(csv.DictReader(f))
        # Upward motion on both sides of the five bright library frames.
        for i in (87, 88, 89, 96, 97, 98):
            self.assertLess(float(rows[i]["dy"]), -5)
        spikes = [i for i, row in enumerate(rows) if float(row["mad"]) > 80]
        self.assertEqual(spikes, [90, 95])
        self.assertTrue(all(float(r["mean"]) > 200 for r in rows[90:95]))

    def test_export(self):
        result = self.run_scan(
            "--window", "1.5", "1.57", "--crop", "30", "50", "110", "70"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        images = list(self.out.glob("*.png"))
        self.assertEqual(len(images), 5)
        self.assertTrue(all(cv.imread(str(p)).shape[:2] == (70, 110) for p in images))

    def test_missing(self):
        self.video = self.out / "missing.mp4"
        self.assertNotEqual(self.run_scan().returncode, 0)
        self.assertFalse(self.out.exists())

    def test_static(self):
        import report

        self.out.mkdir()
        (self.out / "rhythm.csv").write_text("id,ref_frame,cues\n")
        report.build(self.out, dict(frames=8, events=0), [])
        self.assertIn(
            "No changes crossed", (self.out / "report.html").read_text(encoding="utf-8")
        )
