"""Run the installed helper against an isolated simctl double, never a host device."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

POOL = "11111111-1111-4111-8111-111111111111"
TEMP = "22222222-2222-4222-8222-222222222222"
MODEL = "com.apple.CoreSimulator.SimDeviceType.Example"
RUNTIME = "com.apple.CoreSimulator.SimRuntime.iOS-Example"
TYPE = ["--type", MODEL, "--runtime", RUNTIME]
DOUBLE = """
import sys, json
from pathlib import Path
path = Path.home() / 'inventory'
devices = json.loads(path.read_text())
_, tool, op, *args = sys.argv
assert tool == 'simctl'
if op == 'list':
    print(json.dumps({'devices': {RUNTIME: list(devices.values())}}))
    sys.exit()
if op == 'create':
    assert TEMP not in devices and args[1:] == [MODEL, RUNTIME]
    devices[TEMP] = dict(name=args[0], deviceTypeIdentifier=MODEL, udid=TEMP,
                         state='Shutdown', isAvailable=True)
    print(TEMP)
elif op == 'shutdown':
    devices[args[0]]['state'] = 'Shutdown'
elif op == 'delete':
    assert args == [TEMP] and devices[TEMP]['state'] == 'Shutdown'
    del devices[TEMP]
else:
    raise ValueError(op)
path.write_text(json.dumps(devices))
"""


@unittest.skipUnless(os.name == "posix", "macOS helper uses advisory locks")
class SimulatorTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.env = dict(os.environ, HOME=str(self.home), PATH=str(self.home))
        self.script = self.home / "simulator.py"
        source = Path(__file__).resolve().parents[1] / "skills/software-testing/scripts"
        shutil.copyfile(source / self.script.name, self.script)
        fake = self.home / "xcrun"
        fake.write_text(f"#!{sys.executable}\n{TEMP=}\n{MODEL=}\n{RUNTIME=}\n" + DOUBLE)
        fake.chmod(0o700)
        self.inv = self.home / "inventory"
        self.inv.write_text(json.dumps({POOL: dict(name="Dedicated", udid=POOL,
            isAvailable=True, state="Shutdown", deviceTypeIdentifier=MODEL)}))
        self.root = self.home / ".local/state/blinkqa/simulators"
        self.child = ["--", sys.executable, "-c", "import os; print(os.environ['BLINKQA_UDID'])"]

    def cli(self, *args, status=0):
        p = subprocess.run([sys.executable, self.script, *args], env=self.env,
                           text=True, capture_output=True, timeout=15)
        self.assertEqual(p.returncode, status, p.stderr)
        return p.stdout.strip()

    def test_clean_install_and_reuse(self):
        self.assertEqual(self.cli("list"), "")
        self.cli("run", *self.child, status=1)
        self.cli("register", POOL)
        self.assertEqual(self.cli("run", "--allow-temp", *TYPE, *self.child), POOL)
        self.cli("run", "--udid", POOL, "--", sys.executable, "-c", "exit(5)", status=5)
        self.assertEqual(list(json.loads(self.inv.read_text())), [POOL])
        self.assertIn(POOL, self.cli("list"))
        self.cli("recover", POOL, status=1)

    def test_disposable_on_failure(self):
        self.cli("run", "--fresh", *TYPE, "--", sys.executable, "-c", "exit(6)", status=6)
        self.assertNotIn(TEMP, self.inv.read_text())
        self.assertFalse(list(self.root.glob("temporary-*.json")))

    def lease(self, *args):
        ready = self.home / "ready"
        code = "import pathlib,time; pathlib.Path.home().joinpath('ready').touch(); time.sleep(20)"
        p = subprocess.Popen([sys.executable, self.script, "run", *args,
                              "--", sys.executable, "-c", code], env=self.env)
        self.addCleanup(self.stop, p)
        for _ in range(200):
            if ready.exists():
                return p
            self.assertIsNone(p.poll())
            time.sleep(.05)
        self.fail("Lease did not start")

    def stop(self, p):
        if p.poll() is None:
            p.terminate()
            self.assertEqual(p.wait(timeout=12), 143)

    def test_exclusive_lease_and_fallback(self):
        self.cli("register", POOL)
        p = self.lease("--udid", POOL)
        self.cli("run", "--udid", POOL, *self.child, status=1)
        self.assertEqual(self.cli("run", "--allow-temp", *TYPE, *self.child), TEMP)
        self.stop(p)
        self.assertEqual(self.cli("run", *self.child), POOL)

    def test_terminated_lease(self):
        p = self.lease("--fresh", *TYPE)
        self.cli("recover", TEMP, status=1)
        self.stop(p)
        self.assertNotIn(TEMP, self.inv.read_text())

    def test_hard_stop_keeps_child_lease_until_exit(self):
        # The foreground command inherits the lock even if its manager dies.
        ready = self.home / "child"
        done = self.home / "done"
        code = """import time, pathlib
root = pathlib.Path.home()
(root / 'child').touch()
for _ in range(200):
    if (root / 'done').exists():
        break
    time.sleep(.05)
"""
        p = subprocess.Popen([sys.executable, self.script, "run", "--fresh", *TYPE,
                              "--", sys.executable, "-c", code], env=self.env)
        try:
            for _ in range(100):
                if ready.exists():
                    break
                time.sleep(.05)
            self.assertTrue(ready.exists())
            p.kill()
            p.wait(timeout=5)
            self.cli("recover", TEMP, status=1)
        finally:
            done.touch()
            p.wait(timeout=5)
        for _ in range(100):
            if TEMP not in self.inv.read_text():
                break
            result = subprocess.run([sys.executable, self.script, "recover", TEMP],
                                    env=self.env, capture_output=True, timeout=10)
            if not result.returncode:
                break
            self.assertIn(b"Lease busy", result.stderr)
            time.sleep(.05)
        self.assertNotIn(TEMP, self.inv.read_text())

    def test_recover_only_matching_journal(self):
        self.cli("register", POOL)
        info = ["BlinkQA-temp-" + "a"*32, MODEL, RUNTIME]
        journal = self.root / f"temporary-{TEMP}.json"
        devices = json.loads(self.inv.read_text())
        devices[TEMP] = dict(devices[POOL], udid=TEMP, name=info[0], state="Booted")
        self.inv.write_text(json.dumps(devices))
        self.cli("recover", TEMP, status=1)
        journal.write_text(json.dumps(["BlinkQA-temp-other", MODEL, RUNTIME]))
        self.cli("recover", TEMP, status=1)
        self.assertEqual(json.loads(self.inv.read_text()), devices)
        journal.write_text(json.dumps(info))
        self.cli("recover", TEMP)
        self.assertFalse(journal.exists())
        self.assertEqual(list(json.loads(self.inv.read_text())), [POOL])
