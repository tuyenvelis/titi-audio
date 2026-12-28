"""QA khoảng lặng: [NGẮT] trong kịch bản là chủ ý, lặng trong lòng câu đọc là lỗi (Số 13)."""
import unittest

from titi.qa import planned_silences

TL = {"silences": [], "pauses": [{"start": 1295.998, "dur": 2.0}, {"start": 1752.832, "dur": 3.0}],
      "lines": [{"start": a, "end": b} for a, b in ((1293.45, 1295.61), (1299.12, 1304.08), (1316.3, 1322.9), (1323.23, 1329.47),
                                                (1748.14, 1752.54), (1756.05, 1757.09))]}


def ok(a, b):
    return any(a >= p0 - 0.5 and b <= p1 + 0.5 for p0, p1 in planned_silences(TL))


class QaSilence(unittest.TestCase):
    def test_pause_tag_is_planned_even_with_scene_gap(self):
        self.assertTrue(ok(1295.47, 1299.17))
        self.assertTrue(ok(1752.39, 1756.11))

    def test_gap_inside_a_line_is_not(self):
        self.assertFalse(ok(1317.98, 1321.96))


if __name__ == "__main__":
    unittest.main()
