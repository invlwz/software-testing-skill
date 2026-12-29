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
        replay.build(self.run_dir, init=True, choice="on")
        self.data = json.loads(self.source.read_text(encoding="utf-8"))
        self.data.update(
            project="Notes", platform="Web", version="1", summary="Checked"
        )
        # Keep the legacy fixtures without coverage or live settings.
        self.assertEqual(self.data.pop("motion"), "on")
        self.assertEqual(self.data.pop("target"), "real")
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
            replay.build(self.run_dir, init=True, choice="on")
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
        self.data.update(coverage="Complete", motion="off", target="real")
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

    def test_role_minimum_by_tier_and_motion(self):
        (self.run_dir / "steps.txt").write_text("Opened, edited and reopened")
        scenarios = [
            ("New user", "Find Save"), ("Editor", "Undo an edit"),
            ("Student", "Organize notes"), ("Writer", "Recover a draft"),
            ("Reviewer", "Check the saved revision"),
        ]
        roles = [
            dict(self.test, method="UI operation", role=name, goal=goal,
                 outcome="Verified on return", results={"Model": "Pass"},
                 links={"Steps": "steps.txt"},
                 experience=dict(reflection=goal, suggestions=[], reason="Clear feedback"))
            for name, goal in scenarios
        ]
        for mode, minimum in (("lite", 2), ("full", 3), ("ultra", 5)):
            for motion in ("on", "off"):
                with self.subTest(mode=mode, motion=motion):
                    self.data.update(mode=mode, coverage="Complete", motion=motion,
                                     target="simulated", review="Keep undo",
                                     tests=roles[:minimum - 1] + [dict(roles[0], role=" new   USER ")])
                    with self.assertRaisesRegex(ValueError, f"{minimum} distinct roles"):
                        self.render()
                    self.data["coverage"] = "Incomplete"
                    _, partial = self.render()
                    self.assertEqual(partial["roleCount"], minimum - 1)
                    self.data.update(coverage="Complete", tests=roles[:minimum])
                    _, data = self.render()
                    self.assertEqual(data["roleMinimum"], minimum)
                    self.assertEqual(data["roleCount"], minimum)
                    for key, error in (("experience", "experience review"),
                                       ("outcome", "outcome"), ("links", "missing evidence")):
                        first = dict(roles[0])
                        del first[key]
                        self.data["tests"][0] = first
                        with self.assertRaisesRegex(ValueError, error):
                            self.render()

    def test_equivalent_role_names_do_not_create_extra_roles(self):
        (self.run_dir / "log.txt").write_text("Save, then reopen")
        self.test.update(method="UI operation", role="新用户", goal="Save", outcome="Stored",
                         results={"Model": "Pass"}, links={"Log": "log.txt"},
                         experience=dict(reflection="Clear", suggestions=[], reason="Saved"))
        self.data.update(mode="lite", target="simulated", motion="off", coverage="Complete")
        for original, name in [
            ("新用户", "新 用户"), ("新用户", "新\u3000用\t户"),
            ("新用户", "新\u200b用户"), ("新用户", "\ufeff新用户"),
            ("Ingénieur", "INGE\u0301NIEUR"),
        ]:
            with self.subTest(name=name):
                self.data["tests"] = [dict(self.test, role=original),
                                      dict(self.test, role=name, goal="Reopen")]
                with self.assertRaisesRegex(ValueError, "2 distinct roles"):
                    self.render()
                self.data["coverage"] = "Incomplete"
                _, partial = self.render()
                self.assertEqual(partial["roleCount"], 1)
                self.assertEqual(partial["tests"][1]["role"], name)
                self.data["coverage"] = "Complete"

    def test_invisible_role_name_is_invalid(self):
        self.data.update(mode="lite", target="real", motion="off", coverage="Incomplete")
        self.test.update(method="UI operation", role="\u200b \ufeff", goal="Save", outcome="Pending")
        with self.assertRaisesRegex(ValueError, "role name"):
            self.render()

    @unittest.skipUnless(shutil.which("node"), "Node.js required to execute the report script")
    def test_role_paths_follow_local_screens_and_keep_goal_only_archives(self):
        self.data.update(mode="lite", coverage="Incomplete", motion="off", target="simulated")
        (self.run_dir / "menu 1.PNG").write_bytes(b"fixture")
        steps = [
            dict(action="Open menu", reason="Look for Save", result="Menu open", screen="Menu"),
            dict(action="Save", reason="Keep changes", result="Saved", missing="Private content"),
        ]
        self.test.update(method="UI operation", role="Reader", goal="Save", outcome="Saved",
                         results={"Web": "Pass"}, links={"Menu": "menu 1.PNG"}, decisions=steps)
        self.data["tests"].append(dict(self.test, role=" reader ", goal="Reopen"))
        del self.data["tests"][1]["decisions"]
        for language, label in (("en", "Role paths"), ("zh-CN", "角色流程")):
            self.data["language"] = language
            html, data = self.render()
            self.assertIn(label, html)
            self.assertNotIn("%%", html)
            self.assertEqual(data["roleCount"], 1)
            self.assertEqual(data["tests"][1]["roleGroup"], "Reader")
            self.assertEqual(data["tests"][0]["decisions"], steps)
            paths = html[html.index("const showPaths="):html.index("const groups=")]
            subprocess.run(["node", "-", json.dumps(data["tests"])], input="""
const assert = require('node:assert/strict')
const tests = JSON.parse(process.argv[2])
const movies = [], issues = [], unique = a => [...new Set(a)]
function view(report) {
 const motionOff = report.motion === 'off'
""" + paths + """
 return {rows: sets[2], roles}
}
const {rows, roles} = view({mode:'lite', motion:'off'})
assert.deepEqual(roles, ['Reader'])
assert.deepEqual(rows.map(r=>r.title), ['Open menu', 'Save', 'Open'])
assert.deepEqual(rows[0].links, {Menu:'menu%201.PNG'})
assert.deepEqual(rows[1].links, {})
assert.equal(rows[2].step, null)
assert.equal(rows[2].links, tests[1].links)
assert.equal(view({mode:'lite'}).rows.length, 3)
assert.equal(view({mode:'lite', motion:'on'}).rows, movies)
assert.equal(view({mode:'recording'}).rows, movies)
""", text=True, check=True, timeout=10)

    def test_decisions_require_a_role_and_unambiguous_evidence(self):
        self.data.update(coverage="Incomplete", motion="off", target="real")
        self.test.update(method="UI operation", results={"Web": "Pass", "Phone": "Pass"},
                         links={"Log": "steps.txt", "Menu": "menu.png"})
        for path in self.test["links"].values():
            (self.run_dir / path).write_bytes(b"fixture")
        step = dict(action="Open", reason="Find Save", result="Menu", screen="Menu", device="Web")
        self.test["decisions"] = [step]
        with self.assertRaisesRegex(ValueError, "role"):
            self.render()
        self.test.update(role="Editor", goal="Save", outcome="Saved")
        self.render()
        for invalid in ([], {}, [None], [dict(step, screen="Log")], [dict(step, screen="Other")],
                        [dict(step, missing="No capture")], [dict(step, reason=" ")],
                        [dict(step, device="Unknown")], [dict(step, device=None)],
                        [{k: v for k, v in step.items() if k != "screen"}],
                        [{k: v for k, v in step.items() if k != "device"}]):
            with self.subTest(invalid=invalid):
                self.test["decisions"] = invalid
                with self.assertRaisesRegex(ValueError, "decisions"):
                    self.render()

    def test_recording_badges_in_clips_view(self):
        html, _ = self.render()
        leaf = html[html.index("function leaf("):html.index("function groupTitle(")]
        # Execute the rendered navigation row with minimal DOM helpers.
        subprocess.run(["node", "-"], input=leaf + """
const assert = require('node:assert/strict')
const states = {}, current = {}
const button = () => ({setAttribute(){}})
let badge
function add(parent, tag, text) {
  if (tag === 'i') badge = text
  return {}
}
for (const n of [0, 1, 2]) {
  leaf({}, {record: {events: Array(n)}})
  assert.equal(badge, n === 1 ? '1 event' : n + ' events')
}
leaf({}, {record: {reason: 'Unavailable', events: []}})
assert.equal(badge, 'Unscanned')
""", text=True, check=True, timeout=10)

    def test_motion_off_keeps_ui_failures_and_excludes_recording_review(self):
        self.data.update(mode="lite", coverage="Incomplete", motion="off", target="real")
        self.test.update(method="UI operation", results={"Phone": "Fail"})
        (self.run_dir / "steps.txt").write_text("Repeated Save created two notes")
        self.test["links"] = {"Steps": "steps.txt"}
        self.test["issues"] = [dict(
            id="QA-1", title="Duplicate", severity="High", history="New", steps="Save twice",
            expected="One note", actual="Two notes", rate="1/1", links=self.test["links"]
        )]
        for lang, label in (("en", "Motion off"), ("zh-CN", "Motion 关闭")):
            self.data["language"] = lang
            html, data = self.render()
            self.assertIn(label, html)
            self.assertEqual(data["tests"][0]["issues"][0]["actual"], "Two notes")
        self.data["videos"] = {"phone": {}}
        with self.assertRaisesRegex(ValueError, "excludes recordings"):
            self.render()
        self.data["videos"] = {}
        self.test["method"] = "Recording review"
        with self.assertRaisesRegex(ValueError, "excludes recording review"):
            self.render()
        self.data["mode"] = "recording"
        with self.assertRaisesRegex(ValueError, "no live settings"):
            self.render()
        del self.data["target"], self.data["motion"]
        self.data["coverage"] = "Complete"
        self.render()

    def test_live_settings_are_paired(self):
        self.data["target"] = "real"
        with self.assertRaisesRegex(ValueError, "Specify Motion"):
            self.render()
        self.data.update(motion="on", target="headless")
        with self.assertRaisesRegex(ValueError, "target"):
            self.render()
        self.data.update(target="real", mode="flow")
        with self.assertRaisesRegex(ValueError, "Invalid mode"):
            self.render()

    def test_role_review_requires_distinct_goals_and_evidence(self):
        self.data.update(mode="lite", coverage="Complete", motion="on", target="real")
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
        with self.assertRaisesRegex(ValueError, "2 distinct roles"):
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

    @unittest.skipUnless(shutil.which("node"), "Node.js required for report navigation")
    def test_ultra_groups_findings_and_keeps_evidence_targets(self):
        self.data.update(mode="ultra", coverage="Incomplete", motion="on", target="simulated")
        (self.run_dir / "clip.mp4").write_bytes(b"validation fixture")
        (self.run_dir / "saved note.png").write_bytes(b"image fixture")
        self.data["videos"] = {"demo": dict(file="clip.mp4", title="Demo", device="Web",
                                            reason="Fixture", seconds=4)}
        idea = dict(area="Edit", priority="High", expected="Save", observed="Menu",
                    impact="Extra tap", proposal="Show save", verify="Save in one tap",
                    links={"Menu": "saved note.png"})
        strength = dict(area="Recovery", observed="Restored", benefit="No retyping",
                        clips=[dict(video="demo", at=1, label="Restore")])
        need = dict(idea, area="Schedule", clips=[dict(video="demo", at=3, label="Send")])
        review = dict(reflection="Draft", strengths=[strength], suggestions=[idea], needs=[need])
        self.test.update(role="Reader", goal="Send", outcome="Draft", method="UI operation",
                         results={"Web": "Partial"}, experience=review, clips=["demo"])
        for lang, labels in (("en", ["Design strengths", "Usability improvements", "Unmet needs"]),
                             ("zh-CN", ["优秀设计", "体验改进", "未满足的需求"])):
            self.data["language"] = lang
            html, data = self.render()
            self.assertNotIn("%%", html)
            setup = html[html.index("function attachShortcuts"):html.index("issues.sort(")]
            render = html[html.index("function roleReview("):html.index("function pathDetails(")]
            subprocess.run(["node", "-", json.dumps(data), json.dumps(labels)], text=True,
                           check=True, timeout=10, input="""
const assert=require('node:assert/strict')
const {tests,videos}=JSON.parse(process.argv[2]), labels=JSON.parse(process.argv[3])
const headings=[], jumps=[], files=[], issues=[], shortcuts=[]
const document={createTextNode:x=>x}
function add(el,tag,value){if(tag==='h3')headings.push(value);return {append(){}}}
function links(el,map){files.push(...Object.values(map))}
function button(el,title,fn){fn()}
function jumpTo(test,index){jumps.push(test.clips[index].at)}
""" + setup + render + """
roleReview({}, tests[0])
assert.deepEqual(headings.slice(1),labels)
assert.deepEqual(jumps,[1,3])
assert.ok(files.includes('saved%20note.png'))
""")
            payload = data["tests"][0]["experience"]
            self.assertEqual(payload["needs"][0]["priority"], "高" if lang == "zh-CN" else "High")
        review.update(strengths=[dict(strength, benefit="")])
        with self.assertRaisesRegex(ValueError, "benefit"):
            self.render()
        review.update(strengths=[dict(strength, clips=[])])
        with self.assertRaisesRegex(ValueError, "missing evidence"):
            self.render()
        review.update(strengths=[], suggestions=[], needs=[dict(need, verify="")])
        with self.assertRaisesRegex(ValueError, "verify"):
            self.render()
        review.update(needs=[], reason="No supported change")
        self.render()
        review.update(strengths=[strength])
        del review["reason"]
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
