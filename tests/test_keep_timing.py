"""`titi voice --flagged`: câu đọc lại được nắn về đúng độ dài bản cũ (mốc thời gian không đổi → không dựng lại hình;
chủ kênh 05/12/2026). Lệch quá trần thì để nguyên."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import numpy as np

from titi import audio as A
from titi.tts import keep_timing

T = {"flagged_keep_timing": {"max_pad_s": 0.6, "max_speedup": 1.10}}


def tone(s: float) -> np.ndarray:
    t = np.arange(int(round(s * A.SR))) / A.SR
    return (0.3 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)


class KeepTiming(unittest.TestCase):
    def setUp(self):
        self.f = Path(tempfile.mkdtemp()) / "x.wav"

    def check(self, new_s, old_s, ok):
        A.save_wav(self.f, tone(new_s))
        self.assertEqual(keep_timing(self.f, old_s, T), ok)
        n = len(A.load(self.f))
        if ok:
            self.assertEqual(n, int(round(old_s * A.SR)))
        else:
            self.assertEqual(n, int(round(new_s * A.SR)))

    def test_shorter_padded(self):
        self.check(1.70, 2.00, True)

    def test_longer_sped_up(self):
        self.check(2.15, 2.00, True)

    def test_too_different_left_alone(self):
        self.check(2.60, 2.00, False)
        self.check(1.00, 2.00, False)


if __name__ == "__main__":
    unittest.main()
