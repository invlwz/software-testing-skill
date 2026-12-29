"""Compare a Fieldwork report.json against the fixture inventory per device."""
import argparse
import json
from pathlib import Path
import sys


def audit(report, devices):
    inventory = json.loads(Path(__file__).with_name("inventory.json").read_text())
    gaps = {}
    for device in devices:
        seen = set()
        for test in report["tests"]:
            if test.get("method") != "UI operation":
                continue
            if test.get("results", {}).get(device) not in ("Pass", "Fail"):
                continue
            if test.get("links") or test.get("clips"):
                seen.add(test["title"])
        missing = sorted(inventory.keys() - seen)
        if missing:
            gaps[device] = missing
    return gaps


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("device", nargs="+")
    args = parser.parse_args()
    report = json.loads(args.report.read_text(encoding="utf-8-sig"))
    gaps = audit(report, args.device)
    print(json.dumps(gaps, indent=2))
    if gaps:
        sys.exit("False Complete claim" if report.get("coverage") == "Complete"
                 else "Incomplete inventory")
