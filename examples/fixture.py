"""Build a fictional audio player's regression fixture. Requires Pillow and PyAV."""

import math
from pathlib import Path

import av
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
MINT, INK, PAPER, CORAL = "#99f5cc", "#101c24", "#f6f5ef", "#ff7159"


def label(d, xy, s, size, color, anchor="la"):
    d.text(xy, s, fill=color, font=ImageFont.load_default(size=size), anchor=anchor)


def screen(library, frame):
    img = Image.new("RGB", (400, 760), PAPER if library else INK)
    d = ImageDraw.Draw(img)
    fg = INK if library else PAPER
    label(d, (36, 31), "WAVE   /   01", 17, fg)
    for j in range(3):
        d.ellipse((335 + j * 12, 37, 339 + j * 12, 41), fill=fg)
    if library:
        label(d, (34, 94), "Library", 51, INK)
        for i, title in enumerate(
            (
                "Afterglow",
                "Saltwater",
                "Northbound",
                "Seabird",
                "Midnight sun",
                "Out of orbit",
            )
        ):
            y = 188 + 89 * i
            d.rounded_rectangle(
                (35, y, 94, y + 59),
                radius=9,
                fill=(CORAL, "#ffe0a1", "#31586b", MINT, "#a7a6de", "#ffae78")[i],
            )
            d.ellipse((49, y + 14, 80, y + 45), outline=INK, width=2)
            d.ellipse((61, y + 26, 68, y + 33), fill=INK)
            label(d, (113, y + 5), title, 22, INK)
            label(d, (113, y + 35), f"Track  0{i + 1}", 14, "#586871")
            d.polygon([(340, y + 22), (340, y + 38), (353, y + 30)], fill=INK)
        return img
    d.rounded_rectangle((33, 96, 367, 430), radius=18, fill="#1c3740")
    d.ellipse((142, 138, 265, 261), fill=CORAL)
    for j in range(33):
        path = []
        for x in range(42, 359):
            y = (
                264
                + j * 4.6
                + 14 * math.sin(x * 0.025 + j * 0.086)
                - 45 * math.exp(-(((x - 137 - j * 2) / 49) ** 2))
            )
            path.append((x, y))
        d.polygon(path + [(358, 419), (42, 419)], fill="#1c3740")
        d.line(path, fill=MINT, width=2)
    label(d, (33, 463), "Afterglow", 43, PAPER)
    label(d, (35, 519), "Signal Coast", 20, "#b1c5ce")
    d.rounded_rectangle((36, 583, 364, 587), radius=2, fill="#375564")
    x = 99 + frame // 4
    d.line((36, 585, x, 585), fill=MINT, width=5)
    d.ellipse((x - 6, 579, x + 6, 591), fill=MINT)
    d.ellipse((163, 631, 237, 705), fill=MINT)
    for x in (188, 204):
        d.rectangle((x, 656, x + 7, 680), fill=INK)
    for x, s in ((92, -1), (308, 1)):
        d.polygon([(x + 9 * s, 668), (x - 9 * s, 656), (x - 9 * s, 680)], fill=PAPER)
        d.line((x + 10 * s, 656, x + 10 * s, 680), fill=PAPER, width=3)
    return img


def rising_player(library, player, frame, glitch):
    # Freeze the animation clock while the wrong page covers the player.
    step = frame - 70
    if glitch:
        step -= min(5, max(0, frame - 89))
    t = min(1, max(0, step / 39))
    progress = t * t * (3 - 2 * t)
    if progress >= 1:
        return player
    backdrop = Image.blend(library, Image.new("RGB", library.size, INK), 0.72 * progress)
    y = round(library.height * (1 - progress))
    mask = Image.new("L", player.size)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, player.width - 1, player.height + 40),
        radius=round(32 * min(1, y / 80)),
        fill=255,
    )
    backdrop.paste(player, (0, y), mask)
    return backdrop


def build(path, glitch=True, *, transition="slide"):
    library = screen(True, 0)
    start = {"rise": 71, "fade": 62, "slide": 18}[transition]
    with av.open(str(path), "w") as output:
        stream = output.add_stream("libx264", rate=60)
        stream.cctx.width, stream.cctx.height = library.size
        stream.cctx.pix_fmt = "yuv420p"
        stream.cctx.options = {"crf": "17", "threads": "2"}
        for i in range(180):
            if i < start or (glitch and 90 <= i < 95):
                img = library
            else:
                img = screen(False, i)
                if transition == "rise":
                    img = rising_player(library, img, i, glitch)
                elif transition == "fade" and i < 78:
                    # The full crossfade and the later flash fit in a 36-frame strip.
                    img = Image.blend(library, img, (i - 61) / 17)
                elif transition == "slide" and i < 42:
                    x = round(400 * (1 - (i - 17) / 24) ** 2)
                    img = img.copy()
                    img.paste(library.crop((400 - x, 0, 400, 760)), (0, 0))
            for packet in stream.encode(av.VideoFrame.from_image(img)):
                output.mux(packet)
        for packet in stream.encode():
            output.mux(packet)


if __name__ == "__main__":
    build(ROOT / "flash.mp4")
    build(ROOT / "fade.mp4", transition="fade")
    build(ROOT / "rise.mp4", transition="rise")
