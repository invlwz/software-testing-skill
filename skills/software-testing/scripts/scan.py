# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["av==19.1.0", "numpy==2.5.5", "opencv-python-headless==5.1.0.95"]
# ///
"""Offline screen recording triage. Times are PTS seconds from the first displayed frame."""

import argparse
import csv
import json
import struct
import subprocess
import sys
import time
from pathlib import Path

import cv2 as cv
import numpy as np
import report
import rhythm

cv.setNumThreads(1)


def ssim(a, b):
    # Non-overlapping 8x8 windows, averaged over the image.
    def mean(x):
        return cv.resize(
            x,
            (max(1, x.shape[1] // 8), max(1, x.shape[0] // 8)),
            interpolation=cv.INTER_AREA,
        )

    x, y = a.astype("f"), b.astype("f")
    m, n = mean(x), mean(y)
    return float(
        np.mean(
            (2 * m * n + 6.5025)
            * (2 * (mean(x * y) - m * n) + 58.5225)
            / (
                (m * m + n * n + 6.5025)
                * (mean(x * x + y * y) - m * m - n * n + 58.5225)
            )
        )
    )


def flow(a, b):
    # Reject tracks that cannot be followed back. Report the dominant moving axis.
    pts = cv.goodFeaturesToTrack(a, 110, 0.006, 7, blockSize=5)
    if pts is None:
        return 0, 0.0, 0.0
    kw = dict(winSize=(17, 17), maxLevel=2, criteria=(3, 12, 0.03))
    end, ok, err = cv.calcOpticalFlowPyrLK(a, b, pts, None, **kw)
    rev, ok2, _ = cv.calcOpticalFlowPyrLK(b, a, end, None, **kw)
    mask = (
        (ok[:, 0] > 0)
        & (ok2[:, 0] > 0)
        & (err[:, 0] < 25)
        & (np.linalg.norm((rev - pts)[:, 0], axis=1) < 1)
    )
    d = (end - pts)[mask, 0]
    d = d[np.linalg.norm(d, axis=1) > 0.45]
    if len(d) < 3:
        return len(d), 0.0, 0.0
    # Find the largest group of similarly oriented tracks, ignoring stationary background.
    angle = np.arctan2(d[:, 1], d[:, 0])
    bins = np.rint(angle * (4 / np.pi)).astype(int) % 8
    group = d[bins == np.bincount(bins).argmax()]
    if len(group) < 3:
        return len(group), 0.0, 0.0
    return len(group), *map(float, np.median(group, axis=0))


def measure(prev, cur, t, dt):
    hist = cv.calcHist([cur], [0], None, [64], [0, 256]).ravel() / cur.size
    hist = hist[hist > 0]
    entropy = -float(hist @ np.log2(hist))
    diff = cv.absdiff(prev, cur)
    bands = [cv.mean(block)[0] for block in np.array_split(diff, 3)]
    tracks, dx, dy = flow(prev, cur) if diff.max() > 8 else (0, 0.0, 0.0)
    speed = np.hypot(dx, dy) / dt if dt > 0 and tracks >= 3 else None
    return dict(
        t=t,
        dt_ms=dt * 1000,
        mean=cv.mean(cur)[0],
        entropy=entropy,
        mad=cv.mean(diff)[0],
        ssim=ssim(prev, cur),
        top=bands[0],
        mid=bands[1],
        bottom=bands[2],
        tracks=tracks,
        dx=dx,
        dy=dy,
        speed=speed,
        score=0.0,
        flags="",
    )


def detect(rows):
    """Scores rank transitions for review. A gap or loss of tracks is never proof of jank."""
    changes = [r["dt_ms"] for r in rows if 0 < r["dt_ms"] < 150]
    gap = max(60, 3 * np.median(changes)) if changes else 60
    active = []
    for i, r in enumerate(rows):
        p = rows[max(i - 1, 0)]
        tags = []
        structural = 1 - r["ssim"]
        local = max(r[k] for k in ("top", "mid", "bottom"))
        speed = r["speed"]
        if structural > 0.075 or local > 12:
            tags.append("change")
        if abs(r["mean"] - p["mean"]) > 25:
            tags.append("luma")
        if abs(r["entropy"] - p["entropy"]) > 1:
            tags.append("detail")
        if r["dt_ms"] > gap:
            tags.append("gap")
        if speed is not None and speed > 150 and r["dt_ms"] >= 5:
            tags.append("move")
        if i and r["mad"] < 0.16:
            tags.append("still")
        if (
            i > 1
            and r["dt_ms"] >= 5
            and p["dt_ms"] >= 5
            and speed is not None
            and p["speed"] is not None
        ):
            if (
                speed > 50
                and p["speed"] > 50
                and p["dx"] * r["dx"] + p["dy"] * r["dy"] < 0
            ):
                tags.append("reverse")
            if max(speed, p["speed"]) > 180 and max(speed, p["speed"]) > 4 * min(
                speed, p["speed"]
            ):
                tags.append("pace")
        if i and (local > 6 or structural > 0.045 or speed is not None and speed > 60):
            active.append(i)
        r["score"] = max(
            0,
            structural * 100,
            local * 0.65,
            abs(r["entropy"] - p["entropy"]) * 11,
            15 if "reverse" in tags or "pace" in tags else 0,
        )
        r["flags"] = " ".join(tags)
    # Keep separate nearby peaks, even when the surrounding review windows overlap.
    groups = []
    for i in active:
        if not groups or (
            rows[i]["t"] - rows[groups[-1][-1]]["t"] > 0.17
            or rows[i]["t"] - rows[groups[-1][0]]["t"] > 0.85
        ):
            groups.append([])
        groups[-1].append(i)
    return [g for g in groups if max(rows[i]["score"] for i in g) >= 7 or len(g) >= 3]


def annotate(rows, images, group):
    a, b = group[0], group[-1]
    peak = max(group, key=lambda i: rows[i]["score"])
    flags = set(" ".join(rows[i]["flags"] for i in range(a, b + 1)).split())
    # Compare both sides with the most unusual interior. Only a retrieval cue.
    for i in group:
        if rows[i]["mad"] < 12:
            continue
        left = max(0, i - 1)
        for j in range(i + 1, min(len(rows), i + 50)):
            if rows[j]["t"] - rows[i]["t"] > 0.28:
                break
            if rows[j]["mad"] < 8:
                continue
            swung = abs(rows[left]["mean"] - rows[i]["mean"]) > 85
            similar = abs(rows[left]["mean"] - rows[j]["mean"]) < 18
            if (ssim(images[left], images[j]) > 0.78 or (swung and similar)) and ssim(
                images[left], images[i]
            ) < 0.61:
                flags.add("return")
    for i in range(max(1, a - 1), min(b + 2, len(rows))):
        r = rows[i]
        if (
            (r["mean"] > 223 or r["mean"] < 30)
            and r["entropy"] < 1.4
            and abs(r["entropy"] - rows[i - 1]["entropy"]) > 0.45
        ):
            flags.add("sparse")
        if i > a and i < b and r["mad"] < 0.16 and rows[i - 1]["mad"] > 2:
            j = i
            while j < b and rows[j]["mad"] < 0.16:
                j += 1
            if rows[j]["mad"] > 2 and rows[j - 1]["t"] - rows[i - 1]["t"] >= 0.04:
                flags.add("hold?")
    return dict(
        first=a,
        last=b,
        peak=peak,
        start=rows[a]["t"],
        end=rows[b]["t"],
        score=round(rows[peak]["score"], 2),
        signals=" ".join(sorted(flags)),
    )


def sheet(path, ids, thumbs, rows, cols):
    h, w = thumbs[0].shape[:2]
    page = np.full(
        (((len(ids) + cols - 1) // cols) * (h + 20), cols * (w + 2), 3), 237, np.uint8
    )
    for k, i in enumerate(ids):
        x = k % cols * (w + 2)
        y = k // cols * (h + 20)
        page[y : y + h, x : x + w] = thumbs[i]
        cv.putText(
            page,
            f"{rows[i]['t']:.3f}",
            (x + 2, y + h + 14),
            0,
            0.39,
            (20, 35, 45),
            1,
            cv.LINE_AA,
        )
    if not cv.imwrite(str(path), page):
        raise OSError(path)


def table(path, items, keys):
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for row in items:
            w.writerow(
                {k: round(x, 6) if isinstance(x, float) else x for k, x in row.items()}
            )


def decode(video, start=0, end=-1, ledger=None):
    cmd = [
        sys.executable,
        str(Path(__file__).with_name("decode.py")),
        str(video),
        str(start),
        str(end),
    ]
    if ledger is not None:
        cmd.append(str(ledger))
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as proc:
        try:
            prev = -1
            while header := proc.stdout.read(16):
                t, h, w = struct.unpack("<dII", header)
                if t < prev:
                    raise ValueError("Non-monotonic time")
                prev = t
                image = np.frombuffer(proc.stdout.read(w * h * 3), np.uint8).reshape(
                    h, w, 3
                )
                yield t, image
        finally:
            proc.stdout.close()
        if proc.wait():
            raise RuntimeError("Video decode failed")


def plot(out, rows):
    chart = np.full((345, 1260, 3), 250, np.uint8)
    duration = max(0.001, rows[-1]["t"])
    for j, (name, cap) in enumerate([("score", 80), ("speed", 650), ("dt_ms", 120)]):
        y = 98 + 105 * j
        cv.putText(chart, name, (4, y - 45), 0, 0.5, (30, 30, 30), 1, cv.LINE_AA)
        for r in rows:
            if r[name] is None:
                continue
            x = 90 + round(r["t"] * 1150 / duration)
            cv.line(
                chart,
                (x, y),
                (x, y - round(88 * min(r[name] / cap, 1))),
                (147, 91, 18),
                1,
            )
    for i in range(11):
        cv.putText(
            chart,
            f"{duration * i / 10:.1f}",
            (77 + i * 115, 332),
            0,
            0.4,
            (50, 50, 50),
            1,
            cv.LINE_AA,
        )
    if not cv.imwrite(str(out / "timeline.png"), chart):
        raise OSError("Timeline write failed")


def scan(video, out):
    t0 = time.monotonic()
    rows, gray, thumbs = [], [], []
    ledger = out / "timestamps.csv"
    for t, im in decode(video, ledger=ledger):
        cur = cv.cvtColor(im, cv.COLOR_BGR2GRAY)
        if min(cur.shape) < 32:
            raise ValueError("Analysis requires at least 32 pixels on the shorter side")
        if gray and gray[0].shape != cur.shape:
            raise ValueError("Split at resolution changes")
        rows.append(
            measure(gray[-1] if gray else cur, cur, t, t - rows[-1]["t"] if rows else 0)
        )
        gray.append(cur)
        thumbs.append(
            cv.resize(im, None, fx=0.69, fy=0.69, interpolation=cv.INTER_AREA)
        )
    gap = None
    if ledger.exists():
        with ledger.open(newline="") as source:
            stamps = list(csv.DictReader(source))
        first = stamps[len(rows)]
        cause = "missing" if not first["pts"] or not first["time_base"] else "backwards"
        gap = dict(first=len(rows), last=len(stamps) - 1, cause=cause)
        print(f"Partial scan: {cause} timestamp. Unscanned frames {len(rows)}–{len(stamps)-1}. "
              f"Source PTS: {ledger}", file=sys.stderr)
    if not rows:
        if gap:
            result = dict(frames=0, events=0, gap=gap)
            (out / "summary.json").write_text(json.dumps(result, indent=2))
            report.build(out, result, [])
            return 2
        raise ValueError("No frames")
    groups = detect(rows)
    events = []
    times = np.array([r["t"] for r in rows])
    for n, group in enumerate(groups, 1):
        ev = annotate(rows, gray, group)
        a, b, k = ev["first"], ev["last"], ev["peak"]
        # Include exact peaks, both sides and the largest local changes. No heavy full-res export by default.
        hot = sorted(group, key=lambda i: -rows[i]["score"])
        ids = {a - 1, a, b - 1, b, b + 1, k - 1, k, k + 1}
        ids.update(
            int(np.argmin(abs(times - x))) for x in (times[a] - 0.5, times[b] + 0.5)
        )
        for j in hot + list(range(a, b + 1)):
            if len(ids) >= 12:
                break
            ids.add(j)
        ids = sorted(i for i in ids if 0 <= i < len(rows))
        sheet(out / f"e{n:03}.jpg", ids, thumbs, rows, 6)
        events.append(dict(id=n, **ev))
    table(out / "frames.csv", rows, rows[0].keys())
    table(
        out / "events.csv", events, "id first last peak start end score signals".split()
    )
    overview = [0]
    for i, t in enumerate(times):
        if t - times[overview[-1]] >= 0.75:
            overview.append(i)
    if overview[-1] != len(times) - 1:
        overview.append(len(times) - 1)
    for i in range(0, len(overview), 60):
        sheet(
            out / f"overview{i // 60}.jpg",
            overview[i : i + 60],
            thumbs,
            rows,
            min(10, len(overview) - i),
        )
    rhythm.write(out, events, gray, thumbs, rows, sheet)
    plot(out, rows)
    result = dict(
        frames=len(rows),
        seconds=rows[-1]["t"],
        events=len(events),
        analysis_width=gray[0].shape[1],
        analysis_height=gray[0].shape[0],
        elapsed_s=round(time.monotonic() - t0, 2),
    )
    if gap:
        result["gap"] = gap
    (out / "summary.json").write_text(json.dumps(result, indent=2))
    report.build(out, result, events)
    print(
        f"{len(rows)} frames · {len(events)} review intervals · {out / 'report.html'}",
        flush=True,
    )
    return 2 if gap else 0


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("video", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--window", type=float, nargs=2, metavar=("START", "END"))
    p.add_argument("--crop", type=int, nargs=4, metavar=("X", "Y", "W", "H"))
    args = p.parse_args()
    if not args.video.is_file():
        p.error("Local recording required")
    if args.crop and not args.window:
        p.error("Cropping requires --window")
    if args.out.exists() and (not args.out.is_dir() or any(args.out.iterdir())):
        p.error("Use a fresh output directory")
    args.video = args.video.resolve()
    args.out.mkdir(parents=True, exist_ok=True)
    if not args.window:
        return scan(args.video, args.out)
    start, end = args.window
    if not 0 <= start <= end:
        p.error("Invalid window")
    count = 0
    for t, img in decode(args.video, start, end):
        if args.crop:
            x, y, w, h = args.crop
            if (
                min(x, y) < 0
                or min(w, h) <= 0
                or x + w > img.shape[1]
                or y + h > img.shape[0]
            ):
                p.error("Crop outside frame")
            img = img[y : y + h, x : x + w]
        if not cv.imwrite(str(args.out / f"{count:04}_{t:.6f}.png"), img):
            raise OSError("PNG write failed")
        count += 1
    if not count:
        p.error("No frames in window")
    print(count, "frames")


if __name__ == "__main__":
    sys.exit(main())
