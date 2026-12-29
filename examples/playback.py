"""Build an offline browser test pack without launching a browser."""
import argparse
import csv
import json
from pathlib import Path
import shutil
import subprocess
import sys

EXAMPLES = Path(__file__).resolve().parent
SCRIPTS = EXAMPLES.parent / "skills/software-testing/scripts"


def build(folder):
    folder.mkdir(parents=True)
    report = dict(project="Playback fixture", platform="Web", version="1",
                  date="2026-01-01", mode="lite", motion="on", target="simulated",
                  coverage="Incomplete", summary="Synthetic inputs for decoder checks.",
                  limits="No live user run. Browser playback is unverified.",
                  videos={}, tests=[])
    for key in ("flash", "rise", "fade"):
        run = folder / key
        run.mkdir()
        clip = run / "run.mp4"
        shutil.copyfile(EXAMPLES / (key + ".mp4"), clip)
        subprocess.run([sys.executable, SCRIPTS / "scan.py", clip, run / "scan"], check=True)
        with (run / "scan/events.csv").open(newline="") as f:
            event, = [row for row in csv.DictReader(f) if "return" in row["signals"].split()]
        with (run / "scan/frames.csv").open(newline="") as f:
            frames = list(csv.DictReader(f))
        if len(frames) != 180 or float(frames[90]["t"]) != 1.5:
            raise ValueError(f"{key} no longer matches the fixture timeline")
        report["videos"][key] = dict(device="Fixture", title=key)
        idea = dict(area="Continuity", priority="Medium", expected="Stable image",
                    observed="Brief change at frame 90", impact="Interrupted reading",
                    proposal="Keep content visible", verify="Compare frames 89, 90 and 95",
                    clips=[dict(video=key, at=1.5, event=event["id"], label="Frame 90")])
        report["tests"].append(dict(group="Decoder", title=key, scope="Synthetic navigation",
            method="UI operation", role="Reader", goal="Follow the transition",
            outcome="Browser check pending", results={"Fixture": "Untested"}, clips=[key],
            experience=dict(reflection="Test the evidence path", suggestions=[idea])))
    (folder / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    for flags in ([], ["--check"]):
        subprocess.run([sys.executable, SCRIPTS / "replay.py", *flags, folder], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new folder outside the checkout")
    build(parser.parse_args().output.resolve())
