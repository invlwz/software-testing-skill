import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/software-testing/scripts"


class MotionTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.project = self.home / "A" / "Notes"
        self.other = self.home / "B" / "Notes"
        for root in (self.project, self.other):
            root.mkdir(parents=True)

    def cli(self, script, *args, success=True):
        result = subprocess.run(
            [sys.executable, SCRIPTS / script, *args], capture_output=True, text=True,
            env=dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home)),
        )
        self.assertEqual(result.returncode == 0, success, result.stderr)
        return result.stdout.strip() if success else result.stderr

    def test_project_opt_in_override_and_clear(self):
        def preference(*args):
            return self.cli("motion.py", self.project, *args)

        def init(name, *args):
            folder = self.home / name
            self.cli("replay.py", "--init", folder, "--project-root", self.project, *args)
            return json.loads((folder / "report.json").read_text())

        self.assertEqual(preference(), "ask")
        folder = self.home / "pending"
        message = self.cli("replay.py", "--init", folder, "--project-root", self.project,
                           success=False)
        self.assertIn("Ask about Motion", message)
        self.assertFalse(folder.exists())
        self.assertEqual(init("once", "--motion", "off")["motion"], "off")
        self.assertEqual(preference(), "ask")
        self.assertEqual(preference("--save", "off"), "off")
        self.assertEqual(self.cli("motion.py", self.other), "ask")
        self.assertEqual(init("ios", "--mode", "lite")["motion"], "off")
        run = init("desktop", "--motion", "on", "--target", "simulated")
        self.assertEqual((run["motion"], run["target"], run["mode"]), ("on", "simulated", "full"))
        self.assertEqual(init("web", "--mode", "ultra")["motion"], "off")
        self.assertEqual(preference("--save", "on"), "on")
        self.assertEqual(init("new")["motion"], "on")
        self.assertEqual(preference("--clear"), "ask")
        self.assertEqual(list(self.project.iterdir()), [])

    def test_preferences_follow_directory_identity(self):
        for name, spelling in (("Notes", "notes"), ("Café", "Cafe\u0301")):
            with self.subTest(spelling=spelling):
                root = self.project / name
                alias = self.project / spelling
                root.mkdir()
                alias.mkdir(exist_ok=True)
                shared = root.samefile(alias)
                self.assertEqual(self.cli("motion.py", alias, "--save", "on"), "on")
                self.assertEqual(self.cli("motion.py", root), "on" if shared else "ask")
                self.cli("motion.py", root, "--save", "off")
                run = self.home / name
                self.cli("replay.py", "--init", run, "--project-root", alias)
                data = json.loads((run / "report.json").read_text())
                self.assertEqual(data["motion"], "off" if shared else "on")
                self.cli("motion.py", alias, "--clear")
                self.assertEqual(self.cli("motion.py", root), "ask" if shared else "off")

    def test_choice_required_without_project_and_recording_exemption(self):
        folder = self.home / "recording"
        self.cli("replay.py", "--init", folder, success=False)
        self.cli("replay.py", "--init", folder, "--mode", "recording")
        data = json.loads((folder / "report.json").read_text())
        self.assertNotIn("motion", data)
        self.assertNotIn("target", data)
        self.cli("replay.py", "--check", folder, "--motion", "off", success=False)
        self.cli("motion.py", self.project, "--save", "on", "--clear", success=False)
