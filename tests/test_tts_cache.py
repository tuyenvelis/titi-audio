"""Cache câu giọng: mã băm theo NỘI DUNG clip giọng mẫu (clone lại cùng đường dẫn → đọc lại), không theo đường dẫn."""
import tempfile
import time
import unittest
from pathlib import Path

from titi.tts import ref_sig


class RefSig(unittest.TestCase):
    def test_content_not_path(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "narrator_ref.wav"
            f.write_bytes(b"giong-cu")
            a = ref_sig(str(f))
            time.sleep(0.01)
            f.write_bytes(b"giong-moi-khac")          # clone lại: cùng đường dẫn, nội dung khác
            self.assertNotEqual(ref_sig(str(f)), a)
            g = Path(d) / "khac" / "narrator_ref.wav"   # dời repo: đường dẫn khác, nội dung y hệt
            g.parent.mkdir()
            g.write_bytes(b"giong-moi-khac")
            self.assertEqual(ref_sig(str(g)), ref_sig(str(f)))
        self.assertEqual(ref_sig("preset:Mạnh Dũng"), "preset:Mạnh Dũng")


class Interjection(unittest.TestCase):
    """p001 05/12/2026: "A a a a!" (tiếng hét) bị gắn cờ CER 0,67 — không có chữ để Whisper so → không đo."""
    def test_interjection_only(self):
        from titi import config
        from titi.tts import interjection_only
        W = {w.lower() for w in config.load().pipeline["tts"]["asr_skip_interjections"]}
        self.assertTrue(interjection_only("A a a a!", W))
        self.assertTrue(interjection_only("Ối!", W))
        self.assertFalse(interjection_only("Dở chỗ nào?", W))
        self.assertFalse(interjection_only("A, anh đến rồi.", W))


if __name__ == "__main__":
    unittest.main()
