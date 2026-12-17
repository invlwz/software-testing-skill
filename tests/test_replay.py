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
