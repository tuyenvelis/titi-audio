"""Gói bằng chứng quy trình (titi/proof.py, khôi phục 02/12/2026): băm file nặng, chép bản dịch chuẩn / kịch bản / báo cáo, không
commit git, QA không bị chặn khi đóng gói lỗi."""
import unittest

from titi import config as C


class Proof(unittest.TestCase):
    def test_pack(self):
        import copy
        import hashlib
        import json
        import shutil
        import tempfile
        from pathlib import Path
        from titi import proof
        from titi.project import Story
        tmp = Path(tempfile.mkdtemp())
        try:
            base = C.load()
            pipe = copy.deepcopy(base.pipeline)
            pipe["paths"].update({"stories": str(tmp / "stories"), "registry": str(tmp / "r.json")})
            cfg = C.Config(**{**base.__dict__, "pipeline": pipe})
            st = Story.create(cfg, "bằng chứng")
            st.p("adapt").mkdir(exist_ok=True)
            for name, body in (("bible.json", "{}"), ("script.txt", "[PART:1]\n"), ("timeline.json", "{}"),
                               ("script_faithful.txt", "[DẪN] a ⟦1⟧\n"), ("adapt/report.md", "# r\n")):
                st.p(name).write_text(body, encoding="utf-8")
            (st.p("voice", "lines")).mkdir(parents=True)
            st.p("voice", "lines", "a.wav").write_bytes(b"RIFF1234")
            st.p("final.mp4").write_bytes(b"\x00\x01video")
            d = proof.build(cfg, st)
            m = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
            got = {f["path"]: f["sha256"] for f in m["files"]}
            self.assertEqual(got["final.mp4"], hashlib.sha256(b"\x00\x01video").hexdigest())
            self.assertIn("voice/lines/a.wav", got)
            self.assertTrue((d / "script.txt").exists() and (d / "SHA256SUMS.txt").exists())
            self.assertTrue((d / "script_faithful.txt").exists() and (d / "adapt" / "report.md").exists())
            self.assertFalse((d / "final.mp4").exists())       # không chép video nặng vào proof
            self.assertTrue(all("created" in f for f in m["files"]))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
