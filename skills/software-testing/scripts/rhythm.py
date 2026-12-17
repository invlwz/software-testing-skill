"""Frame-level observations for each automatically proposed transition. No issue labels."""

import csv

import cv2 as cv
import numpy as np


def anchor(images):
    """Track one initial high-contrast band. Retire lost points instead of resetting on a new layer."""
    base = images[0]
    h, w = base.shape
    band = max(6, round(0.08 * h))
    # Weight strong contours more than a large number of weak background features.
    gx = cv.Sobel(base, cv.CV_32F, 1, 0)
    gy = cv.Sobel(base, cv.CV_32F, 0, 1)
    edges = cv.magnitude(gx, gy)
    edges = np.minimum(edges, 850) ** 2
    edges[: int(0.075 * h)] = 0
    edges[int(0.81 * h) :] = 0
    mass = np.convolve(edges.sum(axis=1), np.ones(band), "valid")
    y = int(mass.argmax())
    mask = np.zeros_like(base)
    mask[y : y + band] = 255
    mask[: round(0.075 * h)] = 0
    pts = cv.goodFeaturesToTrack(base, 80, 0.02, 4, mask=mask)
    track = [None] * len(images)
    if pts is None or len(pts) < 5:
        return track
    origin = pts.copy()
    center = origin[:, 0].mean(axis=0)
    track[0] = (*map(float, center), len(pts))
    opts = dict(winSize=(17, 17), maxLevel=2, criteria=(3, 14, 0.025))
    for i, (a, b) in enumerate(zip(images, images[1:]), 1):
        q, ok, err = cv.calcOpticalFlowPyrLK(a, b, pts, None, **opts)
        back, ok2, _ = cv.calcOpticalFlowPyrLK(b, a, q, None, **opts)
        use = (
            (ok[:, 0] > 0)
            & (ok2[:, 0] > 0)
            & (err[:, 0] < 32)
            & (np.linalg.norm((back - pts)[:, 0], axis=1) < 1.25)
        )
        if use.sum() < 4:
            break
        # A fading object loses trackability even if LK guesses a displacement.
        pts, origin = q[use], origin[use]
        coords = np.rint(pts[:, 0]).astype(int)
        valid = (
            (coords[:, 0] >= 0)
            & (coords[:, 0] < w)
            & (coords[:, 1] >= 0)
            & (coords[:, 1] < h)
        )
        if valid.sum() < 4:
            break
        x, y = coords[valid].T
        contrast = cv.dilate(b, None, iterations=2) - cv.erode(b, None, iterations=2)
        valid[valid] = contrast[y, x] > 24
        if valid.sum() < 4:
            break
        pts, origin = pts[valid], origin[valid]
        shift = pts[:, 0] - origin[:, 0]
        xy = center + np.median(shift, axis=0)
        track[i] = (*map(float, xy), len(pts))
    return track


def target_match(images):
    """Fraction of new reference edges visible in the body. Ignore persistent chrome."""
    h, w = images[0].shape
    cuts = [a[int(0.08 * h) : int(0.87 * h)] for a in images]
    kernel = np.ones((3, 3), np.uint8)
    edges = [cv.Canny(a, 42, 110) for a in cuts]
    novel = (edges[-1] > 0) & (cv.dilate(edges[0], kernel) == 0)
    if novel.sum() < max(18, novel.size * 0.0015):
        return [None] * len(images)
    return [
        round(100 * float((cv.dilate(e, kernel)[novel] > 0).mean()), 1) for e in edges
    ]


def stalls(points, ts):
    """Look for visible motion, a stationary run, then motion again. Never bridge a recording gap."""
    best = None
    for i in range(1, len(points) - 2):
        if not points[i]:
            break

        def distance(k):
            return np.linalg.norm(np.subtract(points[k][:2], points[i][:2]))

        if distance(i - 1) < 1 or ts[i] - ts[i - 1] > 0.05:
            continue
        for j in range(i + 1, len(points)):
            if not points[j] or ts[j] - ts[j - 1] > 0.05:
                break
            if distance(j) > 0.85:
                dt = ts[j - 1] - ts[i]
                if j - i >= 3 and dt >= 0.03999 and (not best or dt > best[0]):
                    best = (dt, i, j)
                break
    return best


def inspect(images, ts):
    # First frame is the baseline just before the event.
    h, w = images[0].shape
    ranges = [(0.06, 0.20), (0.20, 0.78), (0.78, 1)]
    change = []
    for image in images:
        diff = cv.absdiff(image, images[0])
        change.append(
            [
                round(100 * float((diff[int(lo * h) : int(hi * h)] > 14).mean()), 2)
                for lo, hi in ranges
            ]
        )

    def first(test):
        return next((j for j in range(1, len(images)) if test(j)), None)

    onset = [first(lambda j: change[j][k] >= 2) for k in range(3)]
    start = min((j for j in onset if j is not None), default=1)
    pts = anchor(images)
    move = first(
        lambda j: pts[j] and np.linalg.norm(np.subtract(pts[j][:2], pts[0][:2])) >= 1.25
    )
    stall = stalls(pts, ts)
    hits = target_match(images)
    arrival = first(
        lambda j: hits[j] is not None and hits[j] >= 45 and min(hits[j:]) >= 35
    )
    levels = [round(cv.mean(g[int(0.08 * h) : int(0.87 * h)])[0], 2) for g in images]
    jump = (
        max(range(1, len(images)), key=lambda j: hits[j] - hits[j - 1])
        if arrival
        else None
    )
    gain = round(hits[jump] - hits[jump - 1], 1) if jump else None

    def ms(j):
        return round(1000 * (ts[j] - ts[start]), 1) if j is not None else None

    def sec(j):
        return round(ts[j], 5) if j is not None else None

    lag = ms(move)
    flags = []
    if lag is not None and lag >= 28:
        flags.append(
            "split-start" if max(np.diff(ts[start : move + 1])) <= 0.05 else "start-gap"
        )
    if stall:
        flags.append("hold-resume")
    span = [j for j in onset if j is not None]
    if len(span) > 1 and ms(max(span)) >= 35:
        flags.append("stagger")
    if gain is not None and gain >= 45:
        flags.append("content-step")
        if max(levels[:jump]) - min(levels[:jump]) >= 55 and (
            levels[jump - 1] > 220 or levels[jump - 1] < 35
        ):
            flags.append("fade-step")
    if max(np.diff(ts)) > 0.06:
        flags.append("gap")
    peak = int(np.argmax(levels))
    summary = dict(
        origin_s=sec(start),
        top_ms=ms(onset[0]),
        body_ms=ms(onset[1]),
        bottom_ms=ms(onset[2]),
        move_s=sec(move),
        lag_ms=lag,
        pause_s=sec(stall[1]) if stall else None,
        still_ms=round(stall[0] * 1000, 1) if stall else None,
        resume_s=sec(stall[2]) if stall else None,
        brightest_s=sec(peak),
        target_s=sec(arrival),
        jump_s=sec(jump),
        gain_pp=gain,
        before_luma=levels[jump - 1] if jump else None,
        step_dt_ms=round(1000 * (ts[jump] - ts[jump - 1]), 1) if jump else None,
        cues=" ".join(flags),
    )
    trace = []
    for i, t in enumerate(ts):
        x, y, n = pts[i] or (None, None, 0)
        trace.append(
            [
                sec(i),
                ms(i),
                *change[i],
                round(x, 2) if n else None,
                round(y, 2) if n else None,
                n,
                levels[i],
                hits[i],
            ]
        )
    key = [
        0,
        start,
        move,
        arrival,
        jump - 1 if jump else None,
        jump,
        peak,
        len(images) - 1,
    ]
    if stall:
        key.extend([stall[1], stall[2]])
    if move:
        key.extend([move - 1, min(len(images) - 1, move + 1)])
    return summary, trace, sorted(set(x for x in key if x is not None))


def plot(file, trace, key):
    """Use PTS on the horizontal axis. A missing track never becomes a zero."""
    canvas = np.full((380, 850, 3), 250, np.uint8)
    lo, hi = trace[0][0], trace[-1][0]

    def x(t):
        return 122 + int((t - lo) * 705 / max(0.00001, hi - lo))

    for k in key:
        xx = x(trace[k][0])
        cv.line(canvas, (xx, 12), (xx, 334), (219, 226, 231), 1)
    for row, (label, col, limit) in enumerate(
        [
            ("top %", 2, 100),
            ("body %", 3, 100),
            ("bottom %", 4, 100),
            ("anchor x", 5, 0),
            ("anchor y", 6, 0),
            ("luma", 8, 255),
            ("target %", 9, 100),
        ]
    ):
        y = 48 + 47 * row
        vals = [r[col] for r in trace if r[col] is not None]
        cv.putText(canvas, label, (8, y - 12), 0, 0.44, (64, 65, 58), 1, cv.LINE_AA)
        if not vals:
            continue
        low = 0 if limit else min(vals)
        high = limit or max(low + 4, max(vals))
        prev = None
        for r in trace:
            if r[col] is None:
                prev = None
                continue
            point = (x(r[0]), y - int(34 * (r[col] - low) / (high - low)))
            color = (
                (112, 102, 5)
                if col < 5
                else (49, 84, 188)
                if col < 8
                else (141, 67, 76)
            )
            if prev and r[0] - prev[0] <= 0.06:
                cv.line(canvas, prev[1], point, color, 1, cv.LINE_AA)
            cv.circle(canvas, point, 2, color, -1)
            prev = (r[0], point)
    for j in range(6):
        t = lo + (hi - lo) * j / 5
        cv.putText(
            canvas, f"{t:.3f}", (99 + j * 141, 363), 0, 0.4, (52, 55, 62), 1, cv.LINE_AA
        )
    if not cv.imwrite(str(file), canvas):
        raise OSError(file)


def write(out, events, gray, thumbs, rows, sheet):
    with (
        (out / "tracks.csv").open("w", newline="") as tf,
        (out / "rhythm.csv").open("w", newline="") as rf,
    ):
        tw = csv.writer(tf)
        tw.writerow(
            "id frame t offset_ms top_pct body_pct bottom_pct anchor_x anchor_y points luma target_pct".split()
        )
        writer = None
        for i, ev in enumerate(events):
            a = ev["first"] - 1
            b = ev["last"]
            limit = events[i + 1]["first"] if i + 1 < len(events) else len(rows)
            while b + 1 < limit and rows[b + 1]["t"] - ev["end"] <= 0.085:
                b += 1
            sm, trace, key = inspect(gray[a : b + 1], [r["t"] for r in rows[a : b + 1]])
            record = dict(id=ev["id"], ref_frame=b, **sm)
            if writer is None:
                writer = csv.DictWriter(rf, fieldnames=record.keys())
                writer.writeheader()
            writer.writerow(record)
            for j, r in enumerate(trace):
                tw.writerow([i + 1, a + j, *r])
            plot(out / f"r{i + 1:03}.png", trace, key)
            sheet(
                out / f"k{i + 1:03}.jpg",
                [a + j for j in key],
                thumbs,
                rows,
                min(6, len(key)),
            )
        if writer is None:
            rf.write("id,ref_frame,cues\n")
