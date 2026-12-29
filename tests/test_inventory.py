import json
from pathlib import Path
import sys
import unittest

FIXTURE = Path(__file__).resolve().parents[1] / "examples/planner"
sys.path.insert(0, str(FIXTURE))
from coverage_check import audit


class InventoryTest(unittest.TestCase):
    def test_per_device_omissions(self):
        inventory = json.loads((FIXTURE / "inventory.json").read_text())
        tests = {key: dict(title=key, method="UI operation", links={"View": "view.png"},
                           results={"Phone": "Pass", "Tablet": "Fail"}) for key in inventory}
        report = dict(tests=list(tests.values()), coverage="Complete")
        self.assertEqual(audit(report, ["Phone", "Tablet"]), {})
        tests["board.swipe"]["method"] = "Code verification"
        tests["board.pin"]["results"]["Phone"] = "Blocked"
        tests["timer.rest"]["links"] = {}
        gaps = audit(report, ["Phone", "Tablet", "Other"])
        self.assertEqual(gaps["Phone"], ["board.pin", "board.swipe", "timer.rest"])
        self.assertEqual(gaps["Tablet"], ["board.swipe", "timer.rest"])
        self.assertEqual(gaps["Other"], sorted(inventory))
