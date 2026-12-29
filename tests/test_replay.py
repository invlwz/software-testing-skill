import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/software-testing"
sys.path.insert(0, str(SKILL / "scripts"))
import replay


class ReplayTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.run_dir = Path(tmp.name)
        self.source = self.run_dir / "report.json"
        self.page = self.run_dir / "replay.html"
        replay.build(self.run_dir, init=True)
        self.data = json.loads(self.source.read_text(encoding="utf-8"))
        self.data.update(
            project="Notes", platform="Web", version="1", summary="Checked"
        )
        self.test = self.data["tests"][0]
        self.assertEqual(self.data.pop("coverage"), "Incomplete")
        self.assertEqual(self.test.pop("method"), "")
        self.test.update(group="Editor", title="Open", scope="Open editor")

    def save(self):
        self.source.write_text(json.dumps(self.data), encoding="utf-8")

    def render(self):
        self.save()
        replay.build(self.run_dir)
        replay.build(self.run_dir, check=True)
        html = self.page.read_text(encoding="utf-8")
        raw = html.split('id="payload" type="application/json">')[1].split("</script>")[
            0
        ]
        return html, json.loads(raw)

    def test_offline_without_recordings(self):
        self.test.update(category="Design inconsistency", description="Compare dialogs")
        payload = "</script><script>void 0</script>"
        self.test["scope"] = payload
        self.test["results"] = {"Phone": "Pass", "Tablet": "Review"}
        for lang, status, label in (
            ("en", "Review", "Category"),
            ("zh-CN", "疑点", "问题分类"),
        ):
            self.data["language"] = lang
            html, data = self.render()
            self.assertIn(f'lang="{lang}"', html)
            self.assertIn(label, html)
            self.assertNotIn("%%", html)
            self.assertNotIn(payload, html)
            self.assertEqual(data["tests"][0]["scope"], payload)
            self.assertEqual(data["tests"][0]["state"], status)
            self.assertEqual(data["videos"], {})

    def test_safe_regeneration(self):
        with self.assertRaises(FileExistsError):
            replay.build(self.run_dir, init=True)
        self.render()
        self.test["scope"] = "Changed"
        self.save()
        with self.assertRaisesRegex(ValueError, "stale"):
            replay.build(self.run_dir, check=True)
        self.page.write_text("unrelated", encoding="utf-8")
        with self.assertRaises(ValueError):
            replay.build(self.run_dir)
        self.assertEqual(self.page.read_text(), "unrelated")

    def test_reject_invalid_links_and_evidence(self):
        for bad in (
            "../private.txt",
            "/private.txt",
            "https://example.org",
            "missing.png",
        ):
            self.test["links"] = {"Evidence": bad}
            with self.assertRaises(ValueError):
                self.render()
        self.test["links"] = {}
        self.test["issues"] = [
            {
                "id": "QA-1",
                "title": "Missing",
                "severity": "High",
                "history": "New",
                "steps": "Open",
                "expected": "Dialog",
                "actual": "Blank",
                "rate": "1/1",
            }
        ]
        with self.assertRaisesRegex(ValueError, "missing evidence"):
            self.render()

    def test_classified_coverage(self):
        self.data["coverage"] = "Complete"
        self.test.update(method="Code verification", results={"Simulator": "Pass"})
        with self.assertRaisesRegex(ValueError, "requires UI operations"):
            self.render()
        self.test["method"] = "UI operation"
        with self.assertRaisesRegex(ValueError, "UI result missing evidence"):
            self.render()
        (self.run_dir / "capture.txt").write_text("Isolated test evidence")
        self.test["links"] = {"Capture": "capture.txt"}
        self.data["tests"].append(
            dict(self.test, method="Code verification", results={"Local": "Untested"})
        )
        with self.assertRaisesRegex(ValueError, "unresolved"):
            self.render()
        self.data["coverage"] = "Incomplete"
        self.data["language"] = "zh-CN"
        _, data = self.render()
        self.assertEqual(data["coverage"], "未完成")
        self.assertEqual([t["method"] for t in data["tests"]], ["界面实操", "代码验证"])

    def test_flow_init_and_single_role_review(self):
        folder = self.run_dir / "flow"
        subprocess.run(
            [sys.executable, str(SKILL / "scripts/replay.py"), "--init", "--mode", "flow", str(folder)],
            check=True,
        )
        self.assertEqual(self.data["mode"], "full")
        self.data = json.loads((folder / "report.json").read_text(encoding="utf-8"))
        self.assertEqual(self.data["mode"], "flow")
        task = self.data["tests"][0]
        self.assertEqual(task["method"], "UI operation")
        self.data.update(project="Notes", platform="Web", version="1", coverage="Complete",
                         summary="Move succeeded", review="Make the destination visible")
        (self.run_dir / "steps.txt").write_text("Moved a note, reopened the folder and found it.")
        evidence = {"Steps": "steps.txt"}
        task.update(group="Folders", title="Move", scope="Select, move and reopen",
                    role="New user", goal="File a note", outcome="Found it in Research",
                    results={"Headless model": "Pass"}, links=evidence)
        idea = dict(area="Confirmation", priority="Medium", expected="See destination",
                    observed="Only says Moved", impact="Requires a second lookup",
                    proposal="Name the folder", verify="Confirmation names Research",
                    links=evidence)
        task["experience"].update(reflection="Unclear destination", suggestions=[idea])
        self.data["tests"].append(dict(method="Code verification", group="Folders",
                                      title="Check storage", scope="Destination ID",
                                      results={"Fixture": "Pass"}, links=evidence))
        for lang, label in (("en", "Flow review"), ("zh-CN", "流程评审")):
            self.data["language"] = lang
            html, data = self.render()
            self.assertIn(label, html)
            self.assertEqual(data["videos"], {})
            self.assertEqual(data["tests"][0]["experience"]["suggestions"][0]["links"], evidence)
        idea["links"] = {}
        with self.assertRaisesRegex(ValueError, "suggestions.*missing evidence"):
            self.render()
        task["experience"].update(suggestions=[], reason="Verified the folder name on return")
        self.render()
        del task["experience"]
        with self.assertRaisesRegex(ValueError, "experience review"):
            self.render()
        self.data["coverage"] = "Incomplete"
        task["results"] = {"Headless model": "Blocked"}
        self.render()

    def test_flow_rejects_recordings_and_unsupported_completion(self):
        self.data.update(mode="flow", coverage="Complete")
        self.test.update(method="Code verification", results={"Model": "Pass"})
        with self.assertRaisesRegex(ValueError, "requires UI operations"):
            self.render()
        self.test["method"] = "Recording review"
        with self.assertRaisesRegex(ValueError, "excludes recording"):
            self.render()
        self.test["method"] = "UI operation"
        with self.assertRaisesRegex(ValueError, "missing evidence"):
            self.render()
        (self.run_dir / "log.txt").write_text("Opened the editor")
        self.test["links"] = {"Steps": "log.txt"}
        with self.assertRaisesRegex(ValueError, "role"):
            self.render()
        self.data["videos"] = {"phone": {}}
        with self.assertRaisesRegex(ValueError, "static evidence"):
            self.render()
        del self.data["videos"], self.data["coverage"], self.test["method"]
        with self.assertRaisesRegex(ValueError, "Specify coverage"):
            self.render()

    def test_ultra_review_requires_distinct_goals_and_evidence(self):
        self.data.update(mode="ultra", coverage="Complete")
        (self.run_dir / "capture.txt").write_text("Isolated test evidence")
        (self.run_dir / "role.mp4").write_bytes(b"placeholder for validation")
        self.data["videos"] = {"role": {
            "file": "role.mp4", "title": "Preview", "device": "Simulator",
            "reason": "Scan unavailable", "seconds": 3,
        }}
        idea = dict(
            area="Preview", priority="High", expected="Tuesday", observed="Monday",
            impact="Extra steps", proposal="Show destination date", verify="Preview Tuesday",
            clips=[{"video": "role", "at": 2, "label": "Observe preview"}],
        )
        self.test.update(
            method="UI operation", role="Student", goal="Plan tomorrow", outcome="Dates checked",
            results={"Simulator": "Pass"}, links={"Capture": "capture.txt"},
            experience={"reflection": "Keep batch editing", "suggestions": [idea]},
        )
        other = dict(self.test, role="student", goal="Find next item")
        other.pop("experience")
        self.data["tests"].append(other)
        with self.assertRaisesRegex(ValueError, "two distinct roles"):
            self.render()
        other["role"] = "Coordinator"
        with self.assertRaisesRegex(ValueError, "requires an experience review"):
            self.render()
        other["experience"] = {
            "reflection": "Meeting remained fixed", "suggestions": [],
            "reason": "Verified the calendar after applying the schedule",
        }
        self.data["language"] = "zh-CN"
        html, data = self.render()
        self.assertIn("验收条件", html)
        self.assertEqual(data["tests"][0]["issues"], [])
        evidence = data["tests"][0]["experience"]["suggestions"][0]
        self.assertEqual(evidence["clips"][0]["at"], 2)
        self.assertEqual(evidence["priority"], "高")
        idea["verify"] = ""
        with self.assertRaisesRegex(ValueError, "verify"):
            self.render()
        idea.update(verify="Preview Tuesday", clips=[])
        with self.assertRaisesRegex(ValueError, "suggestions.*missing evidence"):
            self.render()

    def test_public_scan_and_interactive_report(self):
        example = (SKILL / "references/report.md").read_text(encoding="utf-8")
        self.data = json.loads(example.split("```json\n")[1].split("```")[0])
        folder = self.run_dir / "phone"
        folder.mkdir()
        clip = folder / "run.mp4"
        shutil.copyfile(ROOT / "examples/rise.mp4", clip)
        scan = folder / "scan"
        subprocess.run(
            [sys.executable, str(SKILL / "scripts/scan.py"), str(clip), str(scan)],
            check=True,
            timeout=90,
        )
        static = (scan / "report.html").read_bytes()
        for lang in ("en", "zh-CN"):
            self.data["language"] = lang
            html, data = self.render()
            video = data["videos"]["phone"]
            self.assertEqual(len(video["series"]), 180)
            self.assertEqual(video["frameTimes"][90], 1.5)
            event = video["events"][0]
            self.assertEqual(
                len(event["trace"]), event["ref_frame"] - event["first"] + 2
            )
            self.assertEqual(len(event["trace"][0]), 7)
            self.assertIn("return", event["signals"])
            self.assertIn("Data persistence", html)
            self.assertEqual(static, (scan / "report.html").read_bytes())
        point = self.data["tests"][0]["issues"][0]["clips"][0]
        point["event"] = 4000
        with self.assertRaisesRegex(ValueError, "no event"):
            self.render()
        point["event"] = 1
        point["at"] = 9
        with self.assertRaisesRegex(ValueError, "exceeds duration"):
            self.render()
