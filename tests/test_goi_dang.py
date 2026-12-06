"""Gói đăng goi_dang/ (chủ kênh 06/12/2026: Số 1 có, Số 2 thiếu) — tạo đủ tệp + GOI_DANG.txt đúng mẫu, bỏ Short cũ."""
from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from titi import config as C
from titi import goi_dang


class _St:
    practice = False
    id = "002-thu"
    num_text = "Số 2"

    def __init__(self, d):
        self.d = d

    def p(self, *a):
        q = self.d.joinpath(*a)
        q.parent.mkdir(parents=True, exist_ok=True)
        return q


class GoiDang(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        st = self.st = _St(self.d)
        for f in ("final.mp4", "upload/thumbnail.png", "upload/captions.srt", "upload/ab/goi_1/thumbnail.png",
                  "shorts/short_1.mp4", "shorts/cover_1.png"):
            st.p(*f.split("/")).write_bytes(b"x")
        st.p("upload", "metadata.json").write_text(json.dumps({
            "title": "Chăm vợ sống thực vật | Ti Ti Audio Số 2", "description": "Mô tả.", "tags": ["a", "b"],
            "hashtags": ["#TiTiAudio"], "ad_breaks": [524.8, 1415.2]}), encoding="utf-8")
        st.p("upload", "thumbnails.json").write_text(json.dumps([{"pack": 1, "file": "ab/goi_1/thumbnail.png",
            "title": "Chăm vợ sống thực vật | Ti Ti Audio Số 2", "kind": "linh vật", "check": {"pass": True}}]), encoding="utf-8")
        st.p("shorts", "shorts.json").write_text(json.dumps([{"k": 1, "file": "short_1.mp4", "duration": 84.8,
            "title": "Vợ thực vật bỗng ngồi dậy | Ti Ti Audio Số 2", "cover": {"file": "cover_1.png"}}]), encoding="utf-8")
        st.p("timeline.json").write_text(json.dumps({"duration": 2682}), encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_build(self):
        stale = self.st.p("goi_dang", "short_5.mp4")
        stale.write_bytes(b"cu")
        out = goi_dang.build(C.load(), self.st)
        names = {f.name for f in out.iterdir()}
        self.assertEqual(names, {"video_dai.mp4", "thumbnail.png", "phu_de.srt", "ab_goi_1_thumbnail.png", "short_1.mp4",
                                 "short_1_bia.png", "GOI_DANG.txt"})                       # short_5 cũ bị bỏ
        t = (out / "GOI_DANG.txt").read_text(encoding="utf-8")
        for s in ("GÓI ĐĂNG · Ti Ti Audio Số 2 · video dài 44:42", "1. TIÊU ĐỀ VIDEO DÀI", "8:45", "23:35", "a, b",
                  "Gói 1: Chăm vợ sống thực vật | Ti Ti Audio Số 2", "--- short_1.mp4 (85s) · bìa: short_1_bia.png",
                  "Vợ thực vật bỗng ngồi dậy. Nghe trọn truyện ở video dài: Chăm vợ sống thực vật | Ti Ti Audio Số 2",
                  "#TiTiAudio #Shorts", "Nghe trọn truyện tại đây"):
            self.assertIn(s, t)


if __name__ == "__main__":
    unittest.main()
