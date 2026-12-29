"""Keep PyAV and OpenCV's FFmpeg libraries in separate processes on macOS."""

import csv
import struct
import sys

import av
import numpy as np


def decode(path, start, end, ledger=None):
    with av.open(path, options={"protocol_whitelist": "file"}) as f:
        if not f.streams.video:
            raise ValueError("No video stream")
        stream = f.streams.video[0]
        stream.codec_context.thread_count = 3
        zero = previous = None
        stamps = []
        gap = False
        for index, frame in enumerate(f.decode(stream)):
            pts, base = frame.pts, frame.time_base
            instant = None if pts is None or base is None else pts * base
            if instant is None or (previous is not None and instant < previous):
                if not ledger:
                    raise ValueError(f"Missing or backwards timestamp at frame {index}")
                gap = True
            if ledger:
                stamps.append((index, pts, str(base) if base else "", int(not gap)))
            # A reset makes subsequent player offsets ambiguous. Keep decoding
            # metadata in source order without creating new presentation times.
            if gap:
                continue
            if zero is None:
                zero = instant
            previous = instant
            t = float(instant - zero)
            if t < start or (end >= 0 and t > end):
                continue
            scale = min(1, 384 / max(frame.width, frame.height)) if end < 0 else 1
            w, h = [max(1, round(scale * x)) for x in (frame.width, frame.height)]
            img = frame.reformat(width=w, height=h, format="bgr24").to_ndarray()
            sys.stdout.buffer.write(struct.pack("<dII", t, h, w))
            sys.stdout.buffer.write(np.ascontiguousarray(img).tobytes())

        if gap:
            with open(ledger, "x", newline="") as output:
                writer = csv.writer(output)
                writer.writerow(("frame", "pts", "time_base", "scanned"))
                writer.writerows(stamps)


if __name__ == "__main__":
    decode(sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), *sys.argv[4:])
