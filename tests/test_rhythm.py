import sys
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "skills/software-testing/scripts")
)
import unittest
from pathlib import Path

import numpy as np
from rhythm import inspect, stalls


class TestRhythm(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(77)
        self.patch = rng.integers(80, 255, (21, 105), dtype=np.uint8)

    def screen(self, y=64, bottom=0):
        img = np.zeros((288, 160), np.uint8)
        img[y : y + 21, 24:129] = self.patch
        img[248:264, 20:140] = bottom
        return img

    def test_delayed_motion(self):
        imgs = [
            self.screen(),
            self.screen(64, 110),
            self.screen(64, 110),
            self.screen(64, 110),
            self.screen(67, 110),
            self.screen(72, 110),
        ]
        r, tr, keys = inspect(imgs, [0, 0.012, 0.029, 0.062, 0.072, 0.097])
        self.assertEqual(r["bottom_ms"], 0)
        self.assertEqual(r["lag_ms"], 60)
        self.assertEqual(r["body_ms"], 60)
        self.assertIn("split-start", r["cues"])
        self.assertAlmostEqual(tr[-1][6] - tr[0][6], 8, delta=0.4)

    def test_synchronized(self):
        r, _, _ = inspect(
            [self.screen(), self.screen(68, 110), self.screen(72, 110)], [0, 0.02, 0.04]
        )
        self.assertEqual(r["lag_ms"], 0)
        self.assertNotIn("split-start", r["cues"])

    def test_gap(self):
        r, _, _ = inspect(
            [self.screen(), self.screen(64, 110), self.screen(72, 110)], [0, 0.02, 0.25]
        )
        self.assertIn("start-gap", r["cues"])
        self.assertNotIn("split-start", r["cues"])

    def test_stop_resume(self):
        pts = [(45, y, 12) for y in [10, 14, 14, 14, 14, 21, 28]]
        self.assertAlmostEqual(
            stalls(pts, [0, 0.01, 0.03, 0.05, 0.07, 0.09, 0.1])[0], 0.06
        )
        self.assertIsNone(stalls(pts, [0, 0.01, 0.03, 0.05, 0.21, 0.23, 0.25]))

    def test_constant(self):
        r, _, _ = inspect([self.screen()] * 8, np.arange(8) * 0.02)
        self.assertIsNone(r["move_s"])
        self.assertIsNone(r["target_s"])
        self.assertFalse(r["cues"])

    def test_lost_anchor(self):
        r, tr, _ = inspect(
            [self.screen(), np.zeros_like(self.screen()), self.screen(78)],
            [0, 0.01, 0.02],
        )
        self.assertEqual(tr[-1][7], 0)
        self.assertIsNone(r["move_s"])

    def test_fade_and_replace(self):
        images = [np.full((288, 160), v, np.uint8) for v in (25, 100, 180, 239, 250)]
        page = images[-1].copy()
        page[50:195:14, 30:96] = 10
        r, _, _ = inspect(images + [page, page], [0, 0.02, 0.04, 0.06, 0.08, 0.1, 0.12])
        self.assertEqual(r["jump_s"], 0.1)
        self.assertEqual(r["target_s"], 0.1)
        self.assertEqual(r["before_luma"], 250)
        self.assertIn("fade-step", r["cues"])
