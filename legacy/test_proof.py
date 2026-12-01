"""Test của legacy/proof.py (cất theo audit mục 19, 12/2026; trước nằm trong tests/test_reup.py). unittest không tìm thấy file
này; proof.py dùng import tương đối nên muốn chạy phải chép proof.py về titi/ trước."""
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
            for name, body in (("bible.json", "{}"), ("script.txt", "[PART:1]\n"), ("timeline.json", "{}")):
                st.p(name).write_text(body, encoding="utf-8")
            (st.p("voice", "lines")).mkdir(parents=True)
            st.p("voice", "lines", "a.wav").write_bytes(b"RIFF1234")
            st.p("final.mp4").write_bytes(b"\x00\x01video")
            d = proof.build(cfg, st, commit=True)            # nằm ngoài stories/ của repo → không commit
            m = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
            got = {f["path"]: f["sha256"] for f in m["files"]}
            self.assertEqual(got["final.mp4"], hashlib.sha256(b"\x00\x01video").hexdigest())
            self.assertIn("voice/lines/a.wav", got)
            self.assertTrue((d / "script.txt").exists() and (d / "SHA256SUMS.txt").exists())
            self.assertFalse((d / "final.mp4").exists())       # không chép video nặng vào proof
            self.assertTrue(all("created" in f for f in m["files"]))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
