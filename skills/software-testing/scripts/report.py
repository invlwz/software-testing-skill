"""Build an offline, script-free review index using scanner-generated relative paths."""

import csv
from html import escape
from pathlib import Path

STYLE = """
:root{color-scheme:light;--fg:#10282d;--muted:#50676d;--line:#d3e1e0;--pop:#006853}
*{box-sizing:border-box}body{background:#f5f7f5;color:var(--fg);font:16px/1.5 system-ui,sans-serif;margin:0}
main{max-width:1060px;padding:28px 20px 56px;margin:auto}header{display:flex;flex-wrap:wrap;align-items:baseline;justify-content:space-between}
h1{font-size:2em;letter-spacing:-.045em;margin:0}p{color:var(--muted)}b{color:var(--pop)}
a{color:var(--pop);text-underline-offset:3px}nav{display:flex;flex-wrap:wrap;gap:16px;font-size:.9em}
details{border:1px solid var(--line);padding:16px 20px;border-radius:12px;margin:14px 0;background:white}
summary{cursor:pointer;font-weight:600}summary:focus-visible{outline:2px solid var(--pop)}small{color:var(--muted)}
img{display:block;max-width:100%;height:auto;margin:14px auto}section{scroll-margin-top:1em}
time{font-variant-numeric:tabular-nums}code{font-size:.88em;color:#8b3923;background:#fff1ea;padding:4px 6px;border-radius:5px;display:inline-block;margin:4px 3px}
.stats{display:flex;flex-wrap:wrap;gap:8px 24px;border-top:1px solid var(--line);padding:12px 0;color:var(--muted)}
.mark{background:#153138;color:#eefdf9;padding:12px 18px;border-radius:10px;margin:20px 0}
.mark a{color:#9df3ce;white-space:nowrap;margin-right:14px}
"""


def image(file, label):
    return (
        f'<a href="{file}"><img loading="lazy" src="{file}" alt="{escape(label)}"></a>'
    )


def build(out: Path, result, events):
    parts = [
        f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self' file:; style-src 'unsafe-inline'">
<title>BlinkQA · Recording review</title><style>{STYLE}</style>
<main id="top"><header><h1>BlinkQA <b>/</b> Recording review</h1>
<strong>{result["frames"]:,} frames · {result["events"]} intervals</strong></header>
<p>These are visual changes to review. A recording alone cannot prove device frame drops.
Times start at the first displayed frame. An empty value means insufficient evidence.</p>
<nav>"""
    ]
    if gap := result.get("gap"):
        parts.append(f'<strong>Unscanned frames {gap["first"]}–{gap["last"]} '
                     f'({gap["cause"]} timestamp)</strong><a href="timestamps.csv">Source PTS</a>')
        if not result["frames"]:
            (out / "report.html").write_text("".join(parts) + "</nav></main>", encoding="utf-8")
            return
    with (out / "rhythm.csv").open(encoding="utf-8") as f:
        timing = {int(r["id"]): r for r in csv.DictReader(f)}
    for key in ("events", "rhythm", "tracks", "frames"):
        parts.append(f'<a href="{key}.csv">{key}.csv</a>')
    parts.append("</nav>")
    returns = [e for e in events if "return" in e["signals"].split()]
    if returns:
        parts.append('<div class="mark">Possible flashbacks &nbsp; ')
        for e in returns:
            parts.append(
                f'<a href="#event-{e["id"]}">#{e["id"]} · {e["start"]:.3f} s</a>'
            )
        parts.append("</div>")
    parts.append("<details><summary>Timeline &amp; recording overview</summary>")
    parts.append(
        "<p>Change score, tracked speed in pixels/s and sample interval in ms. The overview skips frames.</p>"
    )
    parts.append(image("timeline.png", "Three time series"))
    for file in sorted(out.glob("overview*.jpg"), key=lambda p: int(p.stem[8:])):
        parts.append(image(file.name, "Recording overview"))
    parts.append("</details>")
    if not events:
        parts.append(
            "<p>No changes crossed the thresholds. Inspect unflagged actions before drawing conclusions.</p>"
        )
    for e in events:
        index = e["id"]
        r = timing[index]
        flags = dict.fromkeys((r["cues"] + " " + e["signals"]).split())
        tags = " ".join(f"<code>{escape(x)}</code>" for x in flags)
        opened = " open" if "return" in flags or len(events) <= 3 else ""
        parts.append(
            f'<section id="event-{index}"><details{opened}><summary>#{index} &nbsp; <time>{e["start"]:.3f} – {e["end"]:.3f} s</time> &nbsp; {tags}</summary>'
        )
        parts.append(
            f"<p>Frames {e['first']}–{e['last']} · peak at frame {e['peak']} · selected samples below</p>"
        )
        parts.append(image(f"e{index:03}.jpg", "Frames around the largest changes"))
        parts.append('<div class="stats">')
        for label, key, unit in [
            ("Motion offset", "lag_ms", "ms"),
            ("Hold", "still_ms", "ms"),
            ("Target match", "target_s", "s"),
            ("Largest edge gain", "gain_pp", "pp"),
        ]:
            value = escape(r[key]) + " " + unit if r[key] else "—"
            parts.append(f"<span>{label} <b>{value}</b></span>")
        parts.append(
            "</div><details><summary>Timing frames and motion traces</summary>"
        )
        parts.append(image(f"k{index:03}.jpg", "Timing landmarks"))
        parts.append(
            image(
                f"r{index:03}.png",
                "Regional change, position, brightness and target edges",
            )
        )
        parts.append(
            '<small>Anchor coordinates use the analysis image. Gaps can indicate lost tracking. pp = percentage points.</small></details><a href="#top">Back to top</a></details></section>'
        )
    parts.append("</main></html>")
    (out / "report.html").write_text("\n".join(parts), encoding="utf-8")
