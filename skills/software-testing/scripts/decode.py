"""Keep PyAV and OpenCV's FFmpeg libraries in separate processes on macOS."""

import struct
import sys

import av
import numpy as np


def decode(path, start, end):
    with av.open(path, options={"protocol_whitelist": "file"}) as f:
        if not f.streams.video:
            raise ValueError("No video stream")
        stream = f.streams.video[0]
        stream.codec_context.thread_count = 3
        zero = None
        for frame in f.decode(stream):
            if frame.pts is None:
                raise ValueError("Missing presentation timestamp")
            if zero is None:
                zero = frame.pts
            t = float((frame.pts - zero) * frame.time_base)
            if t < start:
                continue
            if end >= 0 and t > end:
                break
            scale = min(1, 384 / max(frame.width, frame.height)) if end < 0 else 1
            w, h = [max(1, round(scale * x)) for x in (frame.width, frame.height)]
            img = frame.reformat(width=w, height=h, format="bgr24").to_ndarray()
            sys.stdout.buffer.write(struct.pack("<dII", t, h, w))
            sys.stdout.buffer.write(np.ascontiguousarray(img).tobytes())


if __name__ == "__main__":
    decode(sys.argv[1], float(sys.argv[2]), float(sys.argv[3]))
