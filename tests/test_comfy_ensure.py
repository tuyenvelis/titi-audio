"""ComfyUI chưa chạy thì bước thumbnail tự bật (chủ kênh 05/12/2026) — không lùi về linh vật dự phòng chỉ vì chưa bật máy."""
from __future__ import annotations

import unittest
from unittest import mock

from titi import comfy
from titi.config import load
from titi.util import TitiError

CFG = load()


class Ensure(unittest.TestCase):
    def test_running_does_not_start(self):
        with mock.patch.object(comfy, "comfy_alive", return_value=True), mock.patch("subprocess.Popen") as po:
            comfy.comfy_ensure(CFG)
        po.assert_not_called()

    def test_starts_and_waits(self):
        alive = iter([False, False, True])
        with mock.patch.object(comfy, "comfy_alive", side_effect=lambda c: next(alive)), \
             mock.patch("subprocess.Popen") as po, mock.patch.object(comfy.time, "sleep"):
            comfy.comfy_ensure(CFG)
        po.assert_called_once()
        self.assertIn("start_comfy.bat", po.call_args[0][0][-1])

    def test_never_up_raises(self):
        clock = iter(range(0, 10_000, 50))
        with mock.patch.object(comfy, "comfy_alive", return_value=False), mock.patch("subprocess.Popen"), \
             mock.patch.object(comfy.time, "sleep"), mock.patch.object(comfy.time, "time", side_effect=lambda: next(clock)):
            with self.assertRaises(TitiError):
                comfy.comfy_ensure(CFG)


if __name__ == "__main__":
    unittest.main()
