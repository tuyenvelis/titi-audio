"""Giọng — cách kết hợp (chủ kênh 02/12/2026, docs/VOICE.md §Gom đoạn): gom câu khi an toàn, Whisper cả đoạn, lùi về đọc từng
câu khi lỗi, tách mốc từng câu bằng mốc từ, khoảng nghỉ tự nhiên. Không GPU / Whisper thật."""
import random
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from titi import audio as A
from titi import config as C
from titi import tts
from titi import voice_group as VG
from titi.script import parse
from titi.timeline import pause_after

CFG = C.load()
G = CFG.pipeline["voice_group"]


def groups(lines: list[str]) -> list[list[str]]:
    sc = parse("[BEAT:1]\n[SCENE:office_open]\n" + "\n".join(lines))
    ev = sc.events
    return [[ev[i].text for i in g] for g in VG.group_runs(ev, G, spm=230, max_syl=40)]


class Grouping(unittest.TestCase):
    def test_same_speaker_same_emotion_grouped_up_to_max(self):
        L = [f"[DẪN] Tôi bước vào văn phòng số {k} rồi ngồi xuống bàn làm việc." for k in range(5)]
        got = groups(L)
        self.assertEqual([len(g) for g in got], [3, 2])                  # tối đa max_lines câu / đoạn

    def test_speaker_emotion_tag_emphasis_break(self):
        got = groups(["[DẪN] Tôi bước vào văn phòng lúc sáng sớm.", "[NỮ:Vy|giận] Cô đến muộn rồi đấy nhé.",
                      "[NỮ:Vy|giận] Lần sau đừng như thế nữa.", "[NỮ:Vy|khóc] Tôi mệt mỏi lắm rồi.",
                      "[NGẮT:1]", "[NỮ:Vy|khóc] Anh có nghe tôi nói không.",
                      "[NỮ:Vy|khóc] Hóa ra anh đã biết từ trước.", "[NỮ:Vy|khóc] Thế mà anh vẫn im lặng."])
        self.assertEqual(got, [["Tôi bước vào văn phòng lúc sáng sớm."],                  # đổi người nói
                               ["Cô đến muộn rồi đấy nhé.", "Lần sau đừng như thế nữa."],  # cùng người, cùng cảm xúc
                               ["Tôi mệt mỏi lắm rồi."],                                   # đổi cảm xúc; [NGẮT] xen giữa
                               ["Anh có nghe tôi nói không."],                              # câu sau là cú lật → đọc riêng
                               ["Hóa ra anh đã biết từ trước."],
                               ["Thế mà anh vẫn im lặng."]])

    def test_exclamation_read_alone_but_short_line_joins_neighbour(self):
        got = groups(["[NAM:Quân|giận] Cô làm cái gì ở đây thế hả?", "[NAM:Quân|giận] Cút ngay ra khỏi nhà tôi!",
                      "[NAM:Quân|đau] Á á á á!", "[NAM:Quân|đau] Bỏng chết tôi rồi, ai cứu tôi với."])
        self.assertIn(["Cút ngay ra khỏi nhà tôi!"], got)                                           # nhấn mạnh → riêng
        self.assertIn(["Á á á á!", "Bỏng chết tôi rồi, ai cứu tôi với."], got)              # câu cụt gom vào câu bên cạnh

    def test_every_line_exactly_once_and_long_line_alone(self):
        long_ = "[DẪN] " + " ".join(["một"] * 45) + "."
        L = ["[DẪN] Câu một ngắn gọn thôi mà.", long_, "[DẪN] Câu ba ngắn gọn thôi mà."]
        got = groups(L)
        self.assertEqual(sum(len(g) for g in got), 3)
        self.assertTrue(any(len(g) == 1 and len(g[0].split()) >= 45 for g in got))


def fold(t: str) -> str:
    return tts.asr_fold(t)


class Align(unittest.TestCase):
    LINES = ["tôi bước vào", "anh ấy ngẩng lên", "rồi cười"]
    WORDS = [(0.0, 0.3, "tôi"), (0.3, 0.6, "bước"), (0.6, 0.9, "vào"), (1.3, 1.5, "anh"), (1.5, 1.7, "ấy"), (1.7, 2.0, "ngẩng"),
             (2.0, 2.3, "lên"), (2.9, 3.2, "rồi"), (3.2, 3.6, "cười")]

    def test_cuts_between_sentences(self):
        self.assertEqual(VG.align_cuts(self.LINES, self.WORDS, fold), [1.1, 2.6])
        self.assertTrue(VG.plausible([1.1, 2.6], 3.7, self.LINES))

    def test_none_when_boundary_unknown(self):
        bad = [(0.0, 1.0, "tôi bước vào anh"), (1.0, 2.0, "ấy ngẩng lên rồi"), (2.0, 3.0, "cười")]   # ranh giới nằm giữa từ
        self.assertIsNone(VG.align_cuts(self.LINES, bad, fold))
        self.assertIsNone(VG.align_cuts(self.LINES, [(0.0, 1.0, "xin chào các bạn")], fold))
        self.assertFalse(VG.plausible([0.05, 2.6], 3.7, self.LINES))                  # câu đầu dài 0,05 s → lệch


class FakeChecker:
    """Whisper giả: mốc từ chia đều theo độ dài file; `bad` = chữ nghe sai."""
    on = True

    def __init__(self, cfg, bad=False):
        self.bad = bad
        self.lex = {}
        self.aliases, self.fold_rules = {}, []

    def words(self, wav):
        n = len(A.load(wav, A.SR, 1)) / A.SR
        ws = self.text.split()
        step = n / len(ws)
        return [(k * step, (k + 0.8) * step, "sai" if self.bad else w) for k, w in enumerate(ws)]

    fold = tts.Checker.fold
    cer_words = tts.Checker.cer_words

    def close(self):
        pass


class Fallback(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        (self.d / "groups").mkdir()
        self.v = tts.Voice("narrator#0:bình_thường", "mau.wav")
        self.ms = [{"hash": f"m{k}", "norm": t, "say": t, "parts": [t], "voice": self.v, "group": "g1"}
                   for k, t in enumerate(["tôi bước vào", "anh ấy ngẩng lên", "rồi cười"])]
        self.g = {"hash": "groups/g1", "gh": "g1", "members": self.ms, "voice": self.v, "parts": ["x"],
                  "norm": "tôi bước vào anh ấy ngẩng lên rồi cười"}
        A.save_wav(self.d / "groups" / "g1.wav", (0.1 * np.sin(np.arange(int(3.6 * A.SR)) / 9)).astype(np.float32))

    def run_check(self, bad):
        chk = FakeChecker(CFG, bad)
        chk.text = self.g["norm"]
        return tts._cut_group(CFG, self.g, self.d, chk)

    def test_ok_group_cut_into_lines(self):
        self.assertTrue(self.run_check(False))
        durs = [len(A.load(self.d / f"m{k}.wav", A.SR, 1)) / A.SR for k in range(3)]
        self.assertAlmostEqual(sum(durs), 3.6, places=1)
        self.assertEqual([m["joined"] for m in self.ms], [True, True, False])
        self.assertEqual({m["mode"] for m in self.ms}, {"group"})

    def test_bad_group_falls_back_to_single_lines(self):
        self.assertFalse(self.run_check(True))
        self.assertFalse((self.d / "m0.wav").exists())
        chk = FakeChecker(CFG, True)
        chk.text = self.g["norm"]
        with mock.patch.object(tts, "_read_round"), mock.patch.object(tts, "Checker", return_value=chk):
            back = tts._group_rounds(CFG, [self.g], self.d)
        self.assertEqual([m["hash"] for m in back], ["m0", "m1", "m2"])                # đọc lại từng câu, không đọc lại cả đoạn
        self.assertEqual({m["mode"] for m in back}, {"group_fallback"})


class Pauses(unittest.TestCase):
    P = CFG.pipeline["timeline"]["pause"]
    TW = G["emphasis_words"]

    def p(self, text, nxt=None, dialogue=False, seed=1):
        return pause_after(text, dialogue=dialogue, next_text=nxt, P={**self.P, "jitter": 0}, twist_words=self.TW,
                           rng=random.Random(seed))

    def test_pause_varies_by_punctuation_dialogue_twist(self):
        self.assertGreater(self.p("Anh đi đâu?"), self.p("Anh đi rồi."))
        self.assertGreater(self.p("Anh đi…"), self.p("Anh đi!"))
        self.assertGreater(self.p("Anh đi.", dialogue=True), self.p("Anh đi."))
        self.assertGreater(self.p("Anh đi.", nxt="Hóa ra anh ấy đã biết."), self.p("Anh đi.", nxt="Tôi gật đầu."))

    def test_jitter_seeded(self):
        a = pause_after("Anh đi.", dialogue=False, next_text=None, P=self.P, twist_words=[], rng=random.Random(7))
        b = pause_after("Anh đi.", dialogue=False, next_text=None, P=self.P, twist_words=[], rng=random.Random(7))
        c = pause_after("Anh đi.", dialogue=False, next_text=None, P=self.P, twist_words=[], rng=random.Random(8))
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)
        self.assertLessEqual(abs(a), self.P["jitter"] + 1e-9)


class JoinedTimeline(unittest.TestCase):
    def test_joined_lines_no_gap(self):
        from titi import timeline
        from titi.project import Story
        import copy, shutil
        tmp = Path(tempfile.mkdtemp())
        try:
            pipe = copy.deepcopy(CFG.pipeline)
            pipe["paths"].update({"stories": str(tmp / "s"), "registry": str(tmp / "r.json"), "cache": str(tmp / "c")})
            cfg = C.Config(**{**CFG.__dict__, "pipeline": pipe})
            st = Story.create(cfg, "x", practice=True)
            st.p("script.txt").write_text("[BEAT:1]\n[SCENE:office_open]\n[DẪN] Câu một.\n[DẪN] Câu hai.\n[DẪN] Câu ba.\n",
                                          encoding="utf-8")
            st.p("voice").mkdir(exist_ok=True)
            from titi.util import write_json
            write_json(st.p("voice", "lines.json"), {"mode": "group", "lines": [
                {"i": 2, "file": "a.wav", "duration": 1.0, "joined": True}, {"i": 3, "file": "b.wav", "duration": 1.0, "joined": False},
                {"i": 4, "file": "c.wav", "duration": 1.0}]})
            L = timeline.build(cfg, st)["lines"]
            self.assertEqual(L[1]["start"], L[0]["end"])                     # câu nối trong đoạn: không cộng nghỉ
            self.assertGreater(L[2]["start"], L[1]["end"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class SynthGroups(unittest.TestCase):
    """synth(): dựng đoạn + băm theo đoạn; truyện đã đọc từng câu (lines.json không có mode group) giữ nguyên, không đọc lại."""

    def setUp(self):
        import copy
        from titi.project import Story
        self.tmp = Path(tempfile.mkdtemp())
        pipe = copy.deepcopy(CFG.pipeline)
        pipe["paths"].update({"stories": str(self.tmp / "s"), "registry": str(self.tmp / "r.json"), "cache": str(self.tmp / "c")})
        pipe["tts"].update(engine="omnivoice", asr_check=True, raw=False)   # gom đoạn chỉ có khi tắt đọc thô
        self.cfg = C.Config(**{**CFG.__dict__, "pipeline": pipe})
        self.st = Story.create(self.cfg, "x", practice=True)
        self.st.p("script.txt").write_text("\n".join([
            "[BEAT:1]", "[SCENE:office_open]", "[DẪN] Tôi bước vào văn phòng lúc sáng.", "[DẪN] Anh ấy ngẩng lên nhìn tôi.",
            "[NỮ:Vy|giận] Cô đến muộn rồi đấy nhé.", ""]), encoding="utf-8")
        self.calls = []

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def fake(self, cfg, todo, d, groups=None, lex=None, no_overlap=""):
        self.calls.append(([j["hash"] for j in todo], [g["gh"] for g in groups or []]))
        out = {}
        for j in todo:
            A.save_wav(d / f"{j['hash']}.wav", np.zeros(4800, np.float32))
            out[j["hash"]] = {"cer": 0.0, "mode": j.get("mode")}
        for g in groups or []:
            for k, m in enumerate(g["members"]):
                A.save_wav(d / f"{m['hash']}.wav", np.zeros(4800, np.float32))
                out[m["hash"]] = {"cer": 0.0, "mode": "group", "joined": k < len(g["members"]) - 1}
        return out

    def run_synth(self):
        from contextlib import nullcontext
        from titi.project import Story
        st = Story(self.cfg, str(self.st.dir))
        with mock.patch.object(tts, "_gpu_rounds", self.fake), mock.patch("titi.comfy.comfy_free", return_value=False),                 mock.patch("titi.util.gpu_lock", return_value=nullcontext()), mock.patch.object(st, "require"):
            tts.synth(self.cfg, st)
        from titi.util import read_json
        return read_json(st.p("voice", "lines.json"))

    def test_groups_built_and_cached(self):
        doc = self.run_synth()
        self.assertEqual(doc["mode"], "group")
        self.assertEqual([l["mode"] for l in doc["lines"]], ["group", "group", "single"])
        self.assertEqual([l["joined"] for l in doc["lines"]], [True, False, False])
        self.assertEqual(len(self.calls[-1][1]), 1)
        self.run_synth()                                                     # chạy lại: không đọc gì
        self.assertEqual(self.calls[-1], ([], []))

    def test_old_single_story_not_reread(self):
        from titi.util import write_json
        self.st.p("voice").mkdir(exist_ok=True)
        write_json(self.st.p("voice", "lines.json"), {"lines": [{"hash": "x"}]})       # truyện cũ: đọc từng câu
        doc = self.run_synth()
        self.assertEqual(doc["mode"], "single")
        self.assertEqual(self.calls[0][1], [])


if __name__ == "__main__":
    unittest.main()
