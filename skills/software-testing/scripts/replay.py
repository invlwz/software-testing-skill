"""Build the offline BlinkQA replay. All evidence paths are batch-relative."""

import argparse
import csv
import json
import math
import os
import re
import tempfile
import unicodedata
from datetime import date
from pathlib import Path
from urllib.parse import quote

import motion

ROLE_MINIMUM = {"lite": 2, "full": 3, "ultra": 5}
RECORDING = "recording"
TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "report.html"
INPUT = "report.json"
OUTPUT = "replay.html"
MARKER = "<!-- BlinkQA:replay -->"
TOKEN = "%%REPORT_JSON%%"
STATES = ("Fail", "Review", "Blocked", "Partial", "Untested", "Pass")
SEVERITY = ("High", "Medium", "Minor", "Low")
METHODS = ("UI operation", "Code verification", "Recording review")
PRIORITIES = ("High", "Medium", "Low")
COVERAGE = ("Incomplete", "Complete")
HISTORY = ("New", "Persistent", "Recurring", "Not reproduced", "Review")
ZH = {
    "UI operation": "界面实操",
    "Code verification": "代码验证",
    "Recording review": "录像审查",
    "Incomplete": "未完成",
    "Complete": "已完成",
    "Fail": "失败",
    "Review": "疑点",
    "Blocked": "受阻",
    "Partial": "部分",
    "Untested": "未测",
    "Pass": "通过",
    "High": "高",
    "Medium": "中",
    "Minor": "中低",
    "Low": "低",
    "New": "新增",
    "Persistent": "仍在",
    "Recurring": "复发",
    "Not reproduced": "本轮未复现",
    "recording": "录像审查",
    "Regions": "分区",
    "Tracks": "锚点",
    "Events": "事件",
}


def localize(data):
    """Translate controlled vocabulary only. Leave all authored text unchanged."""
    language = data.get("language", "en")
    require(language in ("en", "zh-CN"), "language must be en or zh-CN")
    if language == "zh-CN":
        data["mode"] = ZH.get(data["mode"], data["mode"])
        if "coverage" in data:
            data["coverage"] = ZH[data["coverage"]]
        for test in data["tests"]:
            if "method" in test:
                test["method"] = ZH[test["method"]]
            for suggestion in test.get("experience", {}).get("suggestions", []):
                suggestion["priority"] = ZH[suggestion["priority"]]
            test["results"] = {
                device: ZH[value] for device, value in test["results"].items()
            }
            test["state"] = ZH[test["state"]]
            for issue in test["issues"]:
                for key in ("severity", "history"):
                    issue[key] = ZH[issue[key]]
        for video in data["videos"].values():
            video["tables"] = {ZH.get(k, k): v for k, v in video["tables"].items()}
    labels = json.loads(TEMPLATE.with_name("labels.json").read_text(encoding="utf-8"))

    def translate(match):
        key = match[1]
        return language if key == "language" else labels[key][language]

    return re.sub(r"%%([a-z0-9_]+)%%", translate, TEMPLATE.read_text(encoding="utf-8"))


START = {
    "language": "en",
    "project": "",
    "platform": "",
    "version": "",
    "date": date.today().isoformat(),
    "mode": "full",
    "coverage": "Incomplete",
    "summary": "",
    "limits": "",
    "links": {},
    "videos": {},
    "tests": [
        {
            "method": "",
            "group": "",
            "title": "",
            "scope": "",
            "results": {"Device": "Untested"},
            "note": "",
            "clips": [],
            "links": {},
            "issues": [],
        }
    ],
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def pairs(entries):
    obj = {}
    for key, val in entries:
        require(key not in obj, f"Duplicate JSON key {key}")
        obj[key] = val
    return obj


def text(val, field):
    require(isinstance(val, str) and val.strip(), f"{field} must be non-empty text")
    return val


def role_key(name):
    # Preserve the supplied display name while comparing equivalent spellings.
    compact = "".join(name.split()).replace("\u200b", "").replace("\ufeff", "")
    require(any(c.isprintable() for c in compact), "A role name needs visible text")
    return unicodedata.normalize("NFC", compact.casefold())


def number(val, field):
    require(
        type(val) in (int, float) and math.isfinite(val) and val >= 0,
        f"{field} must be a finite non-negative number",
    )
    return val


def fields(obj, loc, required, optional="", structured=""):
    require(isinstance(obj, dict), f"{loc} must be an object")
    unknown = set(obj).difference(
        (required + " " + optional + " " + structured).split()
    )
    require(not unknown, f"{loc} unknown field {', '.join(sorted(unknown))}")
    for key in required.split():
        text(obj.get(key), f"{loc}.{key}")
    for key in optional.split():
        if key in obj:
            require(isinstance(obj[key], str), f"{loc}.{key} must be text")


class Batch:
    def __init__(self, root):
        self.root = root.resolve(strict=True)

    def path(self, name):
        name = text(name, "asset path")
        require(
            not any(ch in name for ch in ("\\", ":", "\0"))
            and not name.startswith("/")
            and ".." not in name.split("/"),
            f"Expected a relative path within the run {name}",
        )
        p = self.root / name
        require(self.root in p.resolve().parents, f"Path leaves the run folder {name}")
        return p

    def url(self, name):
        p = self.path(name)
        require(p.is_file() and p.stat().st_size, f"Missing or empty attachment {name}")
        return quote(p.relative_to(self.root).as_posix(), safe="/")

    def links(self, item):
        links = item.get("links", {})
        require(isinstance(links, dict), "links must map labels to files")
        item["links"] = {
            text(k, "evidence label"): self.url(v) for k, v in links.items()
        }

    def scan(self, name, video):
        folder = self.path(name)

        def asset(file):
            return self.url(str((folder / file).relative_to(self.root).as_posix()))

        def read(file):
            asset(file)
            with (folder / file).open(encoding="utf-8-sig", newline="") as f:
                return list(csv.DictReader(f))

        asset("summary.json")
        summary = json.loads((folder / "summary.json").read_text(encoding="utf-8"))
        if "gap" in summary:
            gap = summary["gap"]
            first, last = gap["first"], gap["last"]
            require(type(first) is int and type(last) is int and
                    0 <= first <= last and first == summary["frames"] and
                    gap["cause"] in ("missing", "backwards"), f"{name} invalid scan gap")
            stamps = read("timestamps.csv")
            require(len(stamps) == last + 1 and all(
                row["frame"] == str(i) and row["scanned"] == str(int(i < first))
                for i, row in enumerate(stamps)), f"{name} timestamp ledger mismatch")
            video["gap"] = gap
            video["reason"] = f'{gap["cause"]} PTS · #{first}–#{last}'
            video["tables"]["PTS"] = asset("timestamps.csv")
            if not first:
                video.pop("seconds", None)
                return
        video["seconds"] = number(summary["seconds"], name)
        rows, rhythm = read("events.csv"), read("rhythm.csv")
        times = {r["id"]: r for r in rhythm}
        require(
            len(rows) == len(times) == len(rhythm) == summary["events"],
            f"{name} event, rhythm and summary counts disagree",
        )
        if rows:
            # Keep the plotted values offline so horizontal zoom can redraw true samples.
            def values(row, keys):
                result = [None if row[k] == "" else float(row[k]) for k in keys]
                require(
                    all(x is None or math.isfinite(x) for x in result),
                    f"{name} invalid plot value",
                )
                return result

            traces = {i: [] for i in times}
            asset("tracks.csv")
            with (folder / "tracks.csv").open(encoding="utf-8-sig", newline="") as f:
                for point in csv.DictReader(f):
                    i = point["id"]
                    require(i in traces, f"{name} unknown track {i}")
                    columns = (
                        "top_pct",
                        "body_pct",
                        "bottom_pct",
                        "anchor_x",
                        "anchor_y",
                        "luma",
                        "target_pct",
                    )
                    traces[i].append((int(point["frame"]), values(point, columns)))
            asset("frames.csv")
            with (folder / "frames.csv").open(encoding="utf-8-sig", newline="") as f:
                ts, series = [], []
                for sample in csv.DictReader(f):
                    ts.append(number(float(sample["t"]), name))
                    series.append(values(sample, ("score", "speed", "dt_ms")))
            video["series"] = series
            require(
                ts
                and ts[0] == 0
                and len(ts) == summary["frames"]
                and all(ts[i - 1] <= ts[i] for i in range(1, len(ts)))
                and abs(ts[-1] - video["seconds"]) <= 0.001,
                f"{name} incomplete or non-monotonic frame timestamps",
            )
            video["frameTimes"] = ts
        seen = set()
        for row in rows:
            i = row["id"]
            require(
                i.isascii()
                and i.isdigit()
                and int(i) > 0
                and i in times
                and i not in seen,
                f"{name} inconsistent event ID {i}",
            )
            seen.add(i)
            start, end = (number(float(row[k]), name) for k in ("start", "end"))
            require(
                start <= end <= video["seconds"] + 0.001,
                f"{name} event {i} invalid time",
            )
            event = {
                k: times[i][k]
                for k in ("top_ms", "body_ms", "bottom_ms", "lag_ms", "cues")
            }
            for field in ("still_ms", "jump_s", "gain_pp", "before_luma"):
                event[field] = times[i].get(field, "")
            first, ref = int(row["first"]), int(times[i]["ref_frame"])
            require(
                1 <= first <= ref < len(ts)
                and abs(ts[first] - start) <= 0.001
                and end <= ts[ref] + 0.001,
                f"{name} event {i} invalid track bounds",
            )
            require(
                [n for n, _ in traces[i]] == list(range(first - 1, ref + 1)),
                f"{name} event {i} track and frame numbers disagree",
            )
            event["trace"] = [point for _, point in traces[i]]
            event["marks"] = [
                number(float(times[i][key]), name)
                for key in (
                    "origin_s",
                    "move_s",
                    "pause_s",
                    "resume_s",
                    "brightest_s",
                    "target_s",
                    "jump_s",
                )
                if times[i].get(key)
            ]
            event.update(
                id=i,
                start=start,
                end=end,
                first=first,
                ref_frame=ref,
                signals=row["signals"],
            )
            n = i.zfill(3)
            event["images"] = [
                asset(f"k{n}.jpg"),
                asset(f"e{n}.jpg"),
                asset(f"r{n}.png"),
            ]
            video["events"].append(event)
        video["timeline"] = asset("timeline.png")
        video["tables"] = {
            **video["tables"],
            "Regions": asset("rhythm.csv"),
            "Tracks": asset("tracks.csv"),
            "Events": asset("events.csv"),
        }
        video["overview"] = [asset("overview0.jpg")]
        for i in range(1, len(list(folder.glob("overview*.jpg")))):
            video["overview"].append(asset(f"overview{i}.jpg"))

    def load(self):
        data = json.loads(
            self.path(INPUT).read_text(encoding="utf-8-sig"), object_pairs_hook=pairs
        )
        fields(
            data,
            INPUT,
            "project platform version date mode summary",
            "language limits environment review coverage motion target",
            "videos links tests",
        )
        mode = data["mode"]
        require(mode in (*ROLE_MINIMUM, RECORDING), "Invalid mode")
        require(not data.get("review") or mode in ROLE_MINIMUM,
                "Role assessments require a live tier")
        # Older archives lack both settings. Require them for new completion claims.
        configured = "motion" in data or "target" in data
        if mode == RECORDING:
            require(not configured, "Recording-only reviews have no live settings")
        elif configured or data.get("coverage") == "Complete":
            require(data.get("motion") in ("on", "off"), "Specify Motion on or off")
            require(data.get("target") in ("real", "simulated"), "Specify a real or simulated target")
        motion_off = data.get("motion") == "off"
        self.links(data)
        videos = data.setdefault("videos", {})
        require(isinstance(videos, dict), "videos must be an object")
        require(not motion_off or not videos, "Motion off excludes recordings")
        for key, v in videos.items():
            text(key, "clip key")
            fields(v, key, "title device", "file scan reason poster", "links seconds")
            self.links(v)
            file = v.get("file", f"{key}/run.mp4")
            v["file"] = self.url(file)
            if v.get("poster"):
                v["poster"] = self.url(v["poster"])
            v["events"], v["tables"], v["overview"] = [], {}, []
            if "seconds" in v:
                number(v["seconds"], key)
            if not v.get("reason"):
                self.scan(v.get("scan", (Path(file).parent / "scan").as_posix()), v)
            else:
                text(v["reason"], key + ".reason")
        tests = data.get("tests")
        require(isinstance(tests, list) and tests, "Provide at least one test")
        role_fields = {"role", "goal", "outcome", "experience", "decisions"}
        classified = configured or "coverage" in data or any(
            isinstance(test, dict) and (role_fields | {"method"}).intersection(test)
            for test in tests
        )
        if classified:
            require(data.get("coverage") in COVERAGE, "Specify coverage as Incomplete or Complete")
        ids = set()
        for i, test in enumerate(tests, 1):
            loc = f"tests[{i}]"
            fields(
                test,
                loc,
                "group title scope",
                "method role goal outcome note category description",
                "results clips links issues experience decisions",
            )
            states = test.get("results")
            require(
                isinstance(states, dict) and states, f"{loc} missing per-device results"
            )
            for device, state in states.items():
                text(device, loc + ".device")
                require(state in STATES, f"{loc} unknown result {state}")
            test["state"] = next(s for s in STATES if s in states.values())
            self.evidence(test, videos, loc)
            if classified:
                method = test.get("method")
                require(not motion_off or method != "Recording review",
                        f"{loc} Motion off excludes recording review")
                require(method in METHODS, f"{loc} missing or invalid verification method")
                require(mode != RECORDING or method == "Recording review",
                        f"{loc} recording-only reports require Recording review")
                if method == "UI operation" and {"Pass", "Fail"}.intersection(states.values()):
                    require(test["clips"] or test["links"], f"{loc} UI result missing evidence")
                if role_fields.intersection(test):
                    require(mode in ROLE_MINIMUM and method == "UI operation",
                            f"{loc} role goals require a UI operation")
                    for key in ("role", "goal", "outcome"):
                        text(test.get(key), f"{loc}.{key}")
                    if "decisions" in test:
                        self.decisions(test, loc)
                    if "experience" in test:
                        self.role_review(test["experience"], videos, loc + ".experience")
            issues = test.setdefault("issues", [])
            require(isinstance(issues, list), f"{loc}.issues must be a list")
            for issue in issues:
                fields(
                    issue,
                    loc,
                    "id title severity history steps expected actual rate",
                    "stage note category",
                    "links clips",
                )
                code = issue["id"]
                require(code not in ids, f"Duplicate issue ID {code}")
                ids.add(code)
                require(
                    issue["severity"] in SEVERITY and issue["history"] in HISTORY,
                    f"{code} invalid severity or history",
                )
                self.evidence(issue, videos, code)
                require(
                    issue["clips"] or issue["links"],
                    f"{code} missing evidence from this run",
                )
        roles = [test for test in tests if "role" in test]
        if mode in ROLE_MINIMUM and classified:
            groups = {}
            for test in roles:
                name = test["role"]
                test["roleGroup"] = groups.setdefault(role_key(name), name)
            data["roleCount"] = len(groups)
            data["roleMinimum"] = ROLE_MINIMUM[mode]
        if data.get("coverage") == "Complete":
            require(not any("gap" in v for v in videos.values()),
                    "Unscanned frames require Incomplete coverage")
            require(all(set(test["results"].values()) <= {"Pass", "Fail"} for test in tests),
                    "Coverage is incomplete while tests have unresolved results")
            if mode != RECORDING:
                require(any(test["method"] == "UI operation" for test in tests),
                        "Live testing requires UI operations to claim complete coverage")
                minimum = ROLE_MINIMUM[mode]
                require(data["roleCount"] >= minimum,
                        f"{mode} requires at least {minimum} distinct roles")
                require(all("experience" in t for t in roles),
                        "Every role goal requires an experience review")
        return data

    @staticmethod
    def decisions(test, loc):
        steps = test["decisions"]
        require(isinstance(steps, list) and steps, f"{loc}.decisions must be a non-empty list")
        for i, step in enumerate(steps, 1):
            at = f"{loc}.decisions[{i}]"
            fields(step, at, "action reason result", "screen missing device")
            if "device" in step or len(test["results"]) > 1:
                require(step.get("device") in test["results"], f"{at} specify a tested device")
            require(("screen" in step) != ("missing" in step),
                    f"{at} provide either screen or missing")
            if "screen" in step:
                url = test["links"].get(step["screen"], "")
                require(url.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".avif")),
                        f"{at}.screen must name a still image in this test’s links")
            else:
                text(step["missing"], at + ".missing")

    def role_review(self, review, videos, loc):
        fields(review, loc, "reflection", "reason", "suggestions")
        suggestions = review.get("suggestions")
        require(isinstance(suggestions, list), f"{loc}.suggestions must be a list")
        require(suggestions or review.get("reason", "").strip(),
                f"{loc} missing reason for keeping the current design")
        for i, suggestion in enumerate(suggestions, 1):
            where = f"{loc}.suggestions[{i}]"
            fields(suggestion, where, "area priority expected observed impact proposal verify",
                   structured="links clips")
            require(suggestion["priority"] in PRIORITIES, f"{where} invalid priority")
            self.evidence(suggestion, videos, where)
            require(suggestion["clips"] or suggestion["links"], f"{where} missing evidence")

    def evidence(self, item, videos, loc):
        self.links(item)
        clips = item.setdefault("clips", [])
        require(isinstance(clips, list), f"{loc}.clips must be a list")
        for i, clip in enumerate(clips):
            if isinstance(clip, str):
                clip = clips[i] = {"video": clip}
            fields(clip, loc, "video", "quick label", "at event")
            key = clip["video"]
            require(key in videos, f"{loc} unknown video {key}")
            v = videos[key]
            if "event" in clip:
                event = next(
                    (e for e in v["events"] if e["id"] == str(clip["event"])), None
                )
                require(event, f"{loc} {key} has no event {clip['event']}")
                clip.setdefault("at", event["start"])
            t = number(clip.setdefault("at", 0), loc + ".at")
            require(
                "seconds" not in v or t <= v["seconds"] + 0.001,
                f"{loc} timestamp exceeds duration of {key}",
            )


def build(path, init=False, check=False, *, mode=None, target=None, choice=None, project=None):
    if init:
        mode = mode or "full"
        start = dict(START, mode=mode)
        if mode == RECORDING:
            require(target is None and choice is None and project is None,
                    "Recording-only reviews have no live settings")
        else:
            selected = motion.resolve(project, choice)
            require(selected != "ask",
                    "Ask about Motion before testing. Choose on or off once, or save on or off for this project.")
            start.update(target=target or "real", motion=selected)
        path.mkdir(parents=True, exist_ok=True)
        with (path / INPUT).open("x", encoding="utf-8") as f:
            json.dump(start, f, ensure_ascii=False, indent=2)
            f.write("\n")
        print(path / INPUT)
        return
    data = Batch(path).load()
    template = localize(data)
    raw = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    require(
        template.count(TOKEN) == 1 and MARKER in template, "Incomplete report template"
    )
    content = template.replace(TOKEN, raw.replace("<", "\\u003c")).encode()
    target = path / OUTPUT
    require(not target.is_symlink(), "Output cannot be a symlink")
    if check:
        require(
            target.read_bytes() == content, "Report is stale. Regenerate replay.html"
        )
    else:
        if target.exists():
            with target.open("rb") as f:
                require(
                    MARKER.encode() in f.read(120),
                    "Refusing to overwrite another HTML file",
                )
        with tempfile.NamedTemporaryFile(dir=path, delete=False) as tmp:
            tmp.write(content)
        try:
            os.replace(tmp.name, target)
        finally:
            Path(tmp.name).unlink(missing_ok=True)
    tests, videos = data["tests"], data["videos"].values()
    if data.get("motion") == "off":
        print(f"{target}  {data['mode']}  {data['target']}  Motion off  "
              f"roles={data['roleCount']}/{data['roleMinimum']}  "
              f"tests={len(tests)}  issues={sum(len(t['issues']) for t in tests)}")
        return
    print(
        f"{target}  tests={len(tests)}  issues={sum(len(t['issues']) for t in tests)}  "
        f"clips={len(videos)}  events={sum(len(v['events']) for v in videos)}  "
        f"unscanned={sum(bool(v.get('reason')) for v in videos)}"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", type=Path, help="run directory")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--init", action="store_true", help="create report.json without overwriting"
    )
    mode.add_argument(
        "--check",
        action="store_true",
        help="verify the generated report and attachments without writing",
    )
    parser.add_argument("--mode", choices=(*ROLE_MINIMUM, RECORDING))
    parser.add_argument("--target", choices=("real", "simulated"))
    parser.add_argument("--motion", choices=("on", "off"), help="override for this run only")
    parser.add_argument("--project-root", type=Path, help="use the saved project choice")
    args = parser.parse_args()
    if not args.init and any((args.mode, args.target, args.motion, args.project_root)):
        parser.error("Run settings require --init")
    try:
        build(args.batch.expanduser(), args.init, args.check, mode=args.mode,
              target=args.target, choice=args.motion, project=args.project_root)
    except (
        ValueError,
        OSError,
        KeyError,
        TypeError,
        csv.Error,
        OverflowError,
    ) as error:
        parser.error(str(error))
