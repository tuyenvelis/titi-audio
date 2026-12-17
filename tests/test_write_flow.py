"""Luồng sáng tác từ cốt chạy trọn với model giả (titi/write): đủ tệp ở write/, bảng tương thích ở adapt/, verdict G2 do code;
sai câu nào sửa câu đó (đổi câu ngoài danh sách → hủy lần sửa); câu nhãn sau câu móc; câu hỏi bình luận sau lời bình."""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
from test_write_check import outline  # noqa: E402

from titi.config import load  # noqa: E402

SCENE_TXT = {
    1: ["[SCENE:office_open]", "[DẪN] Chồng tôi chuyển đi bốn trăm năm mươi triệu mà không nói một lời.",
        "[DẪN] Đây là Ti Ti Audio, bài tập luyện chuyển thể.",
        "[NAM:{p2}|bình_thường] Em đừng hỏi nữa.", "[NỮ:{p1}|giận] Anh nói đi, tiền đi đâu?"],
    2: ["[SCENE:office_open]", "[DẪN] Sáng hôm sau tôi lên công ty.", "[NỮ:{p3}|lạnh_lùng] Cô tìm ai?",
        "[NỮ:{p1}|bình_thường] Tôi tìm giám đốc."],
    3: ["[SCENE:office_meeting]", "[DẪN] Trong phòng họp, tôi đặt tờ sao kê lên bàn.", "[NAM:{p2}|sợ_hãi] Em lấy cái này ở đâu?",
        "[DẪN] Tôi chỉ cười.", "[DẪN] Nếu là bạn, bạn có tha thứ cho anh ta không?"],
}


def fake_outline():
    O = outline()
    O.update(logline="Người vợ phát hiện chồng chuyển tiền cho trợ lý.", region="nam", setting_city="Thành phố Hồ Chí Minh",
             family={"marriages": [{"chong": "p2", "vo": "p1"}]},
             ties=[{"a": "p1", "b": "p3", "quan_he": ["đối_đầu"], "a_goi_b": "cô", "b_goi_a": "cô"},
                   {"a": "p2", "b": "p3", "quan_he": ["cấp_trên"]}])
    for s, code in zip(O["scenes"], ("office_open", "office_open", "office_meeting")):
        s.update(scene_code=code, place="công ty", summary="…")
    return O


class FakeLLM:
    def __init__(self, fix_reply=None, recheck_sev="S2", fixed_outline=None):
        self.steps = []
        self.fix_reply = fix_reply
        self.recheck_sev = recheck_sev          # mức lỗi lượt kiểm model SAU khi sửa dàn
        self.fixed_outline = fixed_outline      # dàn trả về khi sửa (mặc định: dàn sạch)
        self.keys, self.names = {}, {}

    def __call__(self, cfg, prompt, system, model):
        p = prompt
        if p.startswith("Bạn đọc một truyện nguồn"):
            self.steps.append("cot")
            return json.dumps({"premise": "vợ phát hiện chồng", "core_conflict": "tiền", "source_twists": ["x"], "source_ending": "y"})
        if p.startswith("Bạn thiết kế DÀN"):
            self.steps.append("outline")
            return json.dumps(fake_outline(), ensure_ascii=False)
        if p.startswith("Bạn KIỂM LOGIC"):
            sev = self.recheck_sev if "fix_outline" in self.steps else "S2"
            self.steps.append("check")
            return json.dumps({"findings": [{"type": "trùng_hợp", "severity": sev, "where": "steps.3", "msg": "m", "fix": "f"}]})
        if p.startswith("Bạn SỬA DÀN"):
            self.steps.append("fix_outline")
            O = self.fixed_outline or fake_outline()
            O["logline"] += " (đã sửa)"          # dàn sửa khác dàn gốc → lượt kiểm lại không trúng cache
            return json.dumps(O, ensure_ascii=False)
        if p.startswith("Bạn VIẾT một đoạn"):
            ns = [int(x) for x in re.findall(r"^- Cảnh (\d+) ", p, re.M)]
            self.steps.append(f"scene{ns}")
            role = {"vợ": "p1", "chồng": "p2", "trợ lý": "p3"}
            for k, name, r in re.findall(r"^- (\S+): ([^,]+), [^,]+, \d+ tuổi, ([^,;\n]+)", p, re.M):
                self.keys[role[r.strip()]] = k
                self.names[role[r.strip()]] = name.split()[-1]
            return "\n".join(l.format(**self.keys) for n in ns for l in SCENE_TXT[n])
        if p.startswith("Bạn là NGƯỜI ĐỌC ĐỘC LẬP"):
            self.steps.append("read")
            assert "<outline>" not in p and "knowledge" not in p      # không đưa dàn
            m = re.search(r"^(\d+) · \[DẪN\] Tôi chỉ cười\.$", p, re.M)
            return json.dumps({"issues": [{"id": int(m[1]), "type": "nhạt", "severity": "S2", "quote": "Tôi chỉ cười",
                                           "problem": "nhạt", "fix": "thêm hành động"}]}, ensure_ascii=False)
        if p.startswith("Bạn SỬA ĐÚNG TỪNG CÂU"):
            self.steps.append("fixline")
            ids = re.findall(r"^ID (\d+):", p, re.M)
            return json.dumps({"lines": self.fix_reply(ids) if self.fix_reply else {i: "[DẪN] Tôi gõ ngón tay lên tờ sao kê." for i in ids}},
                              ensure_ascii=False)
        if "LÀM SẮC MỞ ĐẦU" in p:
            self.steps.append("open")
            return json.dumps({"has_hook": True, "sharpen": {}, "open": {"lines": []}, "cliffs": {}})
        if "LỜI BÌNH CUỐI TẬP" in p:
            self.steps.append("comment")
            return json.dumps({"lines": [f"{self.names['p1']} không khóc, chỉ đặt tờ sao kê xuống.",
                                         f"{self.names['p2']} im lặng vì biết mình sai."]}, ensure_ascii=False)
        if '"pastable"' in p:
            return json.dumps({"pastable": False, "why": ""})
        self.steps.append("other")
        return json.dumps({"title": "t", "description": "d", "tags": [], "chapters": []})


class St:
    practice, index, ref = True, 0, "p999"

    def __init__(self, d):
        self.dir = Path(d)
        self.id = "p999-thu"
        self.state = {"steps": {}}
        self.dir.joinpath("source.txt").write_text("一个女人发现丈夫转账给秘书。", encoding="utf-8")

    def p(self, *a):
        return self.dir.joinpath(*a)

    def mark(self, step, status="done", **info):
        self.state["steps"][step] = {"status": status, **info}


def run_flow(fake):
    from titi import write
    from titi.adapt import common
    common._RUN_CALLS.clear()
    tmp = tempfile.TemporaryDirectory()
    st = St(tmp.name)
    with mock.patch.object(common, "_complete", fake), mock.patch("titi.write.outline.recent_outlines", return_value=[]), \
            mock.patch("titi.write.outline.trends", return_value=[]):
        v = write.run(load(), st, practice=True)
    return tmp, st, v


class Flow(unittest.TestCase):
    def test_full_flow(self):
        fake = FakeLLM()
        tmp, st, v = run_flow(fake)
        with tmp:
            for f in ("cot.json", "outline_v1.json", "outline.json", "outline_check.json", "dan.md", "outline_check.md",
                      "script_draft.txt", "report.md", "verdict.json"):
                self.assertTrue(st.p("write", f).exists(), f)
            for f in ("adapt/localization.json", "adapt/report.md", "adapt/verdict.json", "bible.json", "script.txt"):
                self.assertTrue(st.p(f).exists(), f)
            self.assertEqual(v["stage"], "G2")
            self.assertEqual(fake.steps[:5], ["cot", "outline", "check", "fix_outline", "check"])   # sửa dàn → kiểm lại model
            self.assertIn("read", fake.steps)
            self.assertIn("fixline", fake.steps)
            lines = st.p("script.txt").read_text(encoding="utf-8").splitlines()
            sp = [l for l in lines if l.startswith(("[DẪN]", "[NAM", "[NỮ"))]
            # câu nhãn ngay sau câu móc
            self.assertEqual(sp[1], "[DẪN] Đây là Ti Ti Audio, bài tập luyện chuyển thể.")
            # câu sửa theo id đã vào kịch bản, câu cũ không còn
            self.assertIn("[DẪN] Tôi gõ ngón tay lên tờ sao kê.", lines)
            self.assertNotIn("[DẪN] Tôi chỉ cười.", lines)
            # câu hỏi bình luận sau lời bình, trước câu nhãn cuối
            q = lines.index("[DẪN] Nếu là bạn, bạn có tha thứ cho anh ta không?")
            c = next(i for i, l in enumerate(lines) if "không khóc, chỉ đặt" in l)
            self.assertLess(c, q)
            self.assertTrue(any("bài tập luyện chuyển thể" in l for l in lines[q + 1:]))
            self.assertFalse([l for l in lines if l.startswith("[BEAT") and not re.match(r"^\[BEAT:\d+\]$", l)])
            loc = json.loads(st.p("adapt", "localization.json").read_text(encoding="utf-8"))
            self.assertEqual(loc["flow"], "sáng_tác")
            self.assertEqual({p["entity"] for p in loc["persons"]}, {"p1", "p2", "p3"})

    def test_s1_after_outline_fix_blocks_writing(self):
        """RULES 2.8 bước 3: sửa dàn một vòng rồi kiểm lại; model còn S1 logic → G0 chưa đạt, không viết cảnh nào."""
        fake = FakeLLM(recheck_sev="S1")
        tmp, st, v = run_flow(fake)
        with tmp:
            self.assertEqual((v["stage"], v["pass"]), ("G0", False))
            self.assertEqual(fake.steps, ["cot", "outline", "check", "fix_outline", "check"])
            self.assertFalse(st.p("script.txt").exists())
            rep = json.loads(st.p("write", "outline_check.json").read_text(encoding="utf-8"))
            self.assertEqual([f["severity"] for f in rep["model_after"]], ["S1"])
            self.assertFalse(rep["pass"])
            self.assertIn("Model — logic, sau khi sửa dàn: 1 lỗi", st.p("write", "outline_check.md").read_text(encoding="utf-8"))

    def test_code_error_after_outline_fix_blocks_writing(self):
        """Dàn đã sửa còn lỗi chặn đo bằng code (phép tính tiền sai) → G0 chưa đạt dù model không còn S1."""
        bad = fake_outline()
        bad["money"][2]["value"] = 170000000
        fake = FakeLLM(fixed_outline=bad)
        tmp, st, v = run_flow(fake)
        with tmp:
            self.assertEqual((v["stage"], v["pass"]), ("G0", False))
            self.assertNotIn("scene", " ".join(fake.steps))
            self.assertTrue(any(f["check"] == "tiền" for f in v["failures"]))

    def test_fix_outside_list_is_rejected(self):
        def reply(ids):
            return {i: "[DẪN] câu mới" for i in ids} | {"1": "[DẪN] đổi dòng ngoài danh sách"}
        tmp, st, v = run_flow(FakeLLM(fix_reply=reply))
        with tmp:
            lines = st.p("script.txt").read_text(encoding="utf-8").splitlines()
            self.assertIn("[DẪN] Tôi chỉ cười.", lines)          # cả lần sửa bị bỏ, câu cũ giữ nguyên
            rep = st.p("write", "report.md").read_text(encoding="utf-8")
            self.assertIn("Sửa theo câu (một vòng): 0 câu", rep)


if __name__ == "__main__":
    unittest.main()
