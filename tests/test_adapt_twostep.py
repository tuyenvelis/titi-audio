"""Chuyển thể HAI BƯỚC (chủ kênh 02/12/2026): dịch chuẩn → viết lại theo cảnh + "truyện đến đây"; kiểm (a) đủ sự kiện (b) không quá
giống bản dịch chuẩn; lời bình cuối tập (luật đã kiểm nguồn, riêng từng truyện). Model được giả; ghi vào thư mục tạm."""
from __future__ import annotations

import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from titi.adapt import commentary as CM
from titi.adapt import review as RV
from titi.adapt import twostep as TS
from titi.adapt.common import HAN
from titi.adapt.translate import loc_for_pass
from tests.test_adapt_flow import LOC, SENTS, FakeCtx, bible

SCENES = [{"id": 1, "from": 1, "to": 3}]
FAITHFUL = "[SCENE:office_open]\n[DẪN] Tôi bước vào văn phòng lúc chín giờ sáng. ⟦1⟧\n[DẪN] Quân ngẩng đầu lên nhìn tôi. ⟦2⟧\n" \
           "[NAM:Quân|lạnh_lùng] Cô đến muộn rồi. ⟦3⟧\n"
REWRITE = "[SCENE:office_open]\n[DẪN] Chín giờ sáng, tôi đẩy cửa văn phòng bước vào. ⟦1⟧\n" \
          "[DẪN] Anh Quân chậm rãi rời mắt khỏi màn hình, ngước lên. ⟦2⟧\n[NAM:Quân|lạnh_lùng] Cô đến muộn rồi. ⟦3⟧\n"
FL = [l for l in FAITHFUL.strip().splitlines()]


class Checks(unittest.TestCase):
    def test_events_missing_key_is_blocking(self):
        ev = [{"what": "tôi đến văn phòng lúc chín giờ", "src": [1], "keys": ["chín giờ"]}]
        self.assertEqual(TS.event_findings(ev, REWRITE.strip().splitlines()), [])
        bad = REWRITE.replace("Chín giờ sáng, tôi", "Tôi").strip().splitlines()
        f = TS.event_findings(ev, bad)
        self.assertEqual((f[0]["check"], f[0]["severity"], f[0]["line"]), ("thiếu_sự_kiện", "chặn", 2))
        none = [l for l in bad if "⟦1⟧" not in l]          # không dòng nào kể lại câu nguồn 1
        self.assertIn("không dòng nào", TS.event_findings(ev, none)[0]["msg"])

    def test_copy_share(self):
        f, share = TS.copy_findings(FL, FL)                       # chép nguyên bản dịch chuẩn
        self.assertEqual(share, 1.0)
        self.assertEqual({x["check"] for x in f}, {"chép_bản_dịch"})
        f, share = TS.copy_findings(REWRITE.strip().splitlines(), FL)   # viết lại: câu thoại giữ nguyên (ngắn, không tính)
        self.assertEqual(f, [])
        self.assertLessEqual(share, 0.35)

    def test_extract_events_code_filters(self):
        ctx = FakeCtx({"events": {"events": [{"what": "a", "src": [1, 99], "keys": ["chín giờ", "mười giờ"]},
                                             {"what": "b", "src": [77], "keys": ["bịa"]}]}}, Path(tempfile.mkdtemp()))
        try:
            ev = TS.extract_events(ctx, FL, "events g1")
            self.assertEqual(ev, [{"what": "a", "src": [1], "keys": ["chín giờ"]}])   # từ khóa / số câu không có thật → bỏ
        finally:
            shutil.rmtree(ctx.dir.parent, ignore_errors=True)

    def test_extract_events_only_hard_keys(self):
        """Từ khóa cứng chỉ là tên / số / đồ vật ngắn; cụm hành động, lời thoại bị bỏ dù có nguyên văn (chủ kênh, sau p002)."""
        ctx = FakeCtx({"events": {"events": [{"what": "a", "src": [1, 3], "keys": [
            {"k": "chín giờ", "kind": "so"}, {"k": "bước vào", "kind": "hanh_dong"}, {"k": "Quân", "kind": "ten"},
            {"k": "Quân ngẩng đầu lên nhìn", "kind": "vat"}]}]}}, Path(tempfile.mkdtemp()))
        try:
            ev = TS.extract_events(ctx, FL, "events g1")
            self.assertEqual(ev[0]["keys"], ["chín giờ", "Quân"])
            bad = REWRITE.replace("tôi đẩy cửa văn phòng bước vào", "tôi tới văn phòng").strip().splitlines()
            self.assertEqual(TS.event_findings(ev, bad), [])          # kể bằng chữ khác vẫn đủ sự kiện
        finally:
            shutil.rmtree(ctx.dir.parent, ignore_errors=True)

    def test_split_events(self):
        body, ev = TS.split_events(FAITHFUL + '=== SỰ KIỆN ===\n```json\n{"events": [{"what": "a", "src": [1]}]}\n```\n')
        self.assertEqual((body, ev), (FAITHFUL, [{"what": "a", "src": [1]}]))
        self.assertEqual(TS.split_events(FAITHFUL), (FAITHFUL, None))                 # thiếu phần sự kiện → lượt trích dự phòng
        self.assertIsNone(TS.split_events(FAITHFUL + "=== SỰ KIỆN ===\nhỏng")[1])
        self.assertEqual([e["what"] for e in TS.events_for([{"what": "a", "src": [1]}, {"what": "b", "src": [9]}, {"what": "c"}], 1, 3)],
                         ["a", "c"])

    def test_group_scenes_whole_scenes(self):
        scs = [{"id": i, "from": i * 10 + 1, "to": i * 10 + 10} for i in range(5)]
        han = {n: 50 for n in range(1, 61)}                       # 500 Hán / cảnh
        g = TS.group_scenes(scs, han)
        self.assertEqual([[s["id"] for s in x] for x in g], [[0, 1, 2], [3, 4]])

    def test_vi_only_table_has_no_han(self):
        p = {"lines": [1, 3], "scenes": [1]}
        self.assertTrue(HAN.search(loc_for_pass(LOC, SENTS, p)))
        self.assertFalse(HAN.search(loc_for_pass(LOC, SENTS, p, vi_only=True)))


class Flow(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def ctx(self):
        ev = '\n=== SỰ KIỆN ===\n{"events": [{"what": "đến lúc chín giờ", "src": [1], "keys": [{"k": "chín giờ", "kind": "so"}]}]}\n'
        c = FakeCtx({"faithful": FAITHFUL + ev, "rewrite": REWRITE, "sofar": {"scenes": [{"scene": 1, "text": "Vy đến muộn, Quân nhắc."}]},
                     "check": {"issues": []}}, self.tmp)
        c.write("localization.json", LOC)
        return c

    def test_enabled_only_for_new_stories(self):
        c = self.ctx()
        self.assertTrue(TS.enabled(c))
        c.p("passes").mkdir()
        c.write("passes/pass_01.json", {})                        # truyện đã dịch cách cũ → giữ cách cũ
        self.assertFalse(TS.enabled(c))
        c.p("faithful").mkdir()
        self.assertTrue(TS.enabled(c))

    def test_run_two_steps(self):
        c = self.ctx()
        with mock.patch.object(TS, "load_clean", return_value=SENTS), mock.patch.object(TS, "load_scenes", return_value=SCENES), \
                mock.patch("titi.adapt.localize.bible_view", return_value=bible()):
            r = TS.run(c, None, 1)
        self.assertEqual(c.st.p("script_faithful.txt").read_text(encoding="utf-8").splitlines()[0], "[BEAT:1]")
        lines = r["passes"][0]["lines"]
        self.assertEqual(lines[0], "[BEAT:1]")
        self.assertIn("Chín giờ sáng", lines[2])
        self.assertFalse([f for f in r["passes"][0]["code"] + r["passes"][0]["issues"] if f["severity"] == "chặn"])
        self.assertEqual(r["sofar"], "Cảnh 1: Vy đến muộn, Quân nhắc.")
        self.assertEqual(json.loads(c.p("sofar.json").read_text(encoding="utf-8")), [{"scene": 1, "text": "Cảnh 1: Vy đến muộn, Quân nhắc."}])
        steps = [s.split(" ")[0] for s, _, _ in c.prompts]
        # gộp lượt (chủ kênh 04/12/2026): dịch chuẩn trả kèm sự kiện, bước 1 không kiểm model, truyện đến đây MỘT lượt, cảnh không sửa riêng
        self.assertEqual(steps, ["faithful", "sofar", "rewrite", "check"])
        self.assertEqual(r["passes"][0]["events"], [{"what": "đến lúc chín giờ", "src": [1], "keys": ["chín giờ"]}])
        self.assertNotIn("SỰ KIỆN", c.st.p("script_faithful.txt").read_text(encoding="utf-8"))
        rw = next(p for s, _, p in c.prompts if s.startswith("rewrite"))
        self.assertFalse(HAN.search(rw), "bước viết lại không được thấy tiếng Trung")
        self.assertIn("Tôi bước vào văn phòng lúc chín giờ sáng. ⟦1⟧", rw)
        self.assertEqual(next(r for s, r, _ in c.prompts if s.startswith("faithful")), "faithful")


class Comment(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()) / "stories" / "000-thu"
        self.tmp.mkdir(parents=True)

    def tearDown(self):
        shutil.rmtree(self.tmp.parent.parent, ignore_errors=True)

    def make(self, lines, pastable=False):
        c = FakeCtx({"comment": {"lines": lines}, "comment_check": {"pastable": pastable, "why": "x"}}, self.tmp)
        return c, CM.make(c, LOC, "Vy đến muộn.", ["[DẪN] Hết chuyện."])

    def test_law_and_digits_dropped(self):
        """Lời bình KHÔNG nhắc điều luật (chủ kênh 02/12/2026): mọi câu nhắc luật / tội danh bị bỏ; câu có chữ số bị bỏ."""
        c, r = self.make(["Quân mắng Vy giữa phòng họp đông người.", "Theo Điều một trăm năm mươi lăm Bộ luật Hình sự, làm nhục là tội.",
                          "Luật cũng nói rõ chuyện này.", "Vy đã nhịn suốt 3 năm.", "Tội nghiệp Vy, cô nhịn mãi."])
        self.assertEqual(r["lines"], ["[DẪN] Quân mắng Vy giữa phòng họp đông người.", "[DẪN] Tội nghiệp Vy, cô nhịn mãi."])
        self.assertEqual(len(r["dropped"]), 3)
        self.assertNotIn("laws", r)
        self.assertTrue(c.p("commentary.json").exists())
        self.assertNotIn("LAWS", (Path(__file__).resolve().parents[1] / "prompts" / "adapt_comment.md").read_text(encoding="utf-8"))

    def test_generic_rejected(self):
        _, r = self.make(["Gia đình là nơi ta trở về.", "Đừng để lòng tham dẫn lối."])
        self.assertEqual(r["lines"], [])                     # không gọi tên nhân vật nào → loại
        _, r = self.make(["Quân mắng Vy giữa phòng họp."], pastable=True)
        self.assertEqual(r["lines"], [])                     # model: dán được cho truyện khác → loại

    def test_finalize_places_comment_before_label_and_skips_slogan_check(self):
        c = FakeCtx({"open": {"has_hook": True, "sharpen": {}, "cliffs": {}, "shorts": []}}, self.tmp)
        body = ["[BEAT:1]", "[SCENE:office_open]", "[DẪN] Tôi bước vào văn phòng.", "[NAM:Quân|lạnh_lùng] Cô đến muộn rồi."]
        com = ["[DẪN] Bài học là Quân đã sai khi mắng Vy."]
        out, rep = RV.finalize(c, LOC, body, comment=com)
        i = out.index(com[0])
        self.assertTrue(out[i + 1].startswith("[DẪN] Đây là"))
        self.assertEqual(out[i - 1], "[NGẮT:1.0]")
        self.assertEqual(rep["comment"], 1)
        text = "\n".join(out) + "\n"
        self.assertTrue(RV.slogan_ending(text))                                   # không bỏ qua → câu bình bị coi là kết khẩu hiệu
        self.assertFalse(RV.slogan_ending(text, {re.sub(r"^\[DẪN\]\s*", "", com[0])}))


class SceneCodeFix(unittest.TestCase):
    """p001 05/12/2026: model viết [SCENE:rừng] (ngoài config/scenes.yaml) → code thay bằng mã cảnh đó trong bảng Việt hóa."""
    def test_unknown_scene_code_replaced_from_table(self):
        from titi.adapt.translate import fix_scene_codes
        lines = ["[BEAT:0]", "[SCENE:rừng]", "[DẪN] a", "[BEAT:1]", "[SCENE:rừng]", "[DẪN] b", "[BEAT:2]", "[SCENE:villa_night]", "[DẪN] c"]
        out, ch = fix_scene_codes(lines, {"1": "countryside", "2": "villa_living"}, ["countryside", "villa_living", "villa_night"])
        self.assertEqual([l for l in out if l.startswith("[SCENE")], ["[SCENE:countryside]", "[SCENE:countryside]", "[SCENE:villa_night]"])
        self.assertEqual([c[0] for c in ch], [2, 5])                     # mã hợp lệ (dù khác bảng) giữ nguyên


if __name__ == "__main__":
    unittest.main()
