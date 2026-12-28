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
        s.update(scene_code=code, place="công ty", summary="…", muon="p1 muốn hỏi", can="p2 né", nuoc=["a", "b", "c"], lat="lộ", cau_chot="thôi")
    return O


class FakeLLM:
    def __init__(self, fix_reply=None, check_sevs=(), fixed_outline=None):
        self.steps = []
        self.fix_reply = fix_reply
        self.check_sevs = list(check_sevs)      # mức lỗi của lượt kiểm model thứ 1, 2, 3… (hết danh sách → S2)
        self.fixed_outline = fixed_outline      # dàn trả về khi SỬA (mặc định: dàn sạch); dựng lại luôn trả dàn sạch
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
            n = self.steps.count("check")
            sev = self.check_sevs[n] if n < len(self.check_sevs) else "S2"
            self.steps.append("check")
            return json.dumps({"findings": [{"type": "trùng_hợp", "severity": sev, "where": "steps.3", "msg": "m", "fix": "f"}]})
        if p.startswith("Bạn SỬA DÀN"):
            self.steps.append("fix_outline")
            O = self.fixed_outline or fake_outline()
            O["logline"] += " (đã sửa)"          # dàn sửa khác dàn gốc → lượt kiểm lại không trúng cache
            return json.dumps(O, ensure_ascii=False)
        if p.startswith("Bạn DỰNG LẠI"):
            self.steps.append("rebuild" + re.search(r"từ mắt xích số (\d+)", p)[1])
            O = fake_outline()
            O["logline"] += " (dựng lại)"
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

    def done(self, step):
        return (self.state["steps"].get(step) or {}).get("status") == "done"


def run_flow(fake):
    from titi import write
    from titi.adapt import common
    common._RUN_CALLS.clear()
    tmp = tempfile.TemporaryDirectory()
    st = St(tmp.name)
    st.mark("seo_plan")                      # bản cũ đã có tiêu đề → viết lại thì tiêu đề cũ thành cũ (stale)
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
            self.assertEqual(st.state["steps"]["seo_plan"]["status"], "stale")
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

    def test_s1_stuck_rebuilds_chain_then_passes(self):
        """RULES 2.8 bước 3: vòng 1 sửa, kiểm lại CẢ code lẫn model; S1 còn nguyên ở cùng chỗ → vòng 2 không vá nữa mà dựng lại
        chuỗi mưu từ mắt xích dính lỗi (steps.3 → bước 3), kiểm lại, hết S1 → G0 đạt và viết."""
        fake = FakeLLM(check_sevs=["S1", "S1"])
        tmp, st, v = run_flow(fake)
        with tmp:
            self.assertEqual(fake.steps[:7], ["cot", "outline", "check", "fix_outline", "check", "rebuild3", "check"])
            self.assertEqual(v["stage"], "G2")
            rep = json.loads(st.p("write", "outline_check.json").read_text(encoding="utf-8"))
            self.assertEqual([(r["kind"], r["from_step"], r["before"], r["after"]) for r in rep["rounds"]],
                             [("sửa", 0, 1, 1), ("dựng lại", 3, 1, 0)])
            self.assertTrue(rep["pass"])
            md = st.p("write", "outline_check.md").read_text(encoding="utf-8")
            self.assertIn("## Vòng 1 — sửa · lỗi chặn + S1: 1 → 1", md)
            self.assertIn("## Vòng 2 — dựng lại từ bước 3 · lỗi chặn + S1: 1 → 0", md)

    def test_code_error_persisting_triggers_rebuild(self):
        """Sửa dàn sinh lỗi chặn code (tiền bấm sai); vòng 2 vá vẫn y lỗi đó → vòng 3 dựng lại; chỉ đưa lỗi còn lại từ vòng 2."""
        bad = fake_outline()
        bad["money"][2]["value"] = 170000000
        fake = FakeLLM(fixed_outline=bad)
        tmp, st, v = run_flow(fake)
        with tmp:
            self.assertEqual(fake.steps[:9], ["cot", "outline", "check", "fix_outline", "check", "fix_outline", "check",
                                              "rebuild1", "check"])
            rep = json.loads(st.p("write", "outline_check.json").read_text(encoding="utf-8"))
            self.assertEqual([r["kind"] for r in rep["rounds"]], ["sửa", "sửa", "dựng lại"])
            self.assertEqual(rep["rebuilt"], ["vòng 3 từ bước 1"])
            self.assertEqual(v["stage"], "G2")

    def test_time_cap_stops_g0_without_dropping_story(self):
        """Chạm trần thời gian → dừng, G0 chưa đạt, báo lỗi còn lại; không viết, không bỏ truyện."""
        fake = FakeLLM(check_sevs=["S1"] * 9)
        with mock.patch("titi.write.outline.loop_cap_s", return_value=-1):
            tmp, st, v = run_flow(fake)
        with tmp:
            self.assertEqual((v["stage"], v["pass"]), ("G0", False))
            self.assertEqual(fake.steps, ["cot", "outline", "check"])
            self.assertFalse(st.p("script.txt").exists())
            self.assertIn("Dừng: chạm trần", st.p("write", "outline_check.md").read_text(encoding="utf-8"))

    def test_step_of_maps_where_to_chain_link(self):
        from titi.write.outline import step_of
        O = {"steps": [{"n": 1, "scene": 1}, {"n": 2, "scene": 2}, {"n": 3, "scene": 3}],
             "scenes": [{"n": 1, "date": "2026-12-01"}, {"n": 2, "date": "2026-12-05"}, {"n": 3, "date": "2026-12-09"}],
             "schemes": [{"scene": 2}], "knowledge": [{"id": "k4", "scene": 3}]}
        for w, n in (("steps.3", 3), ("scenes.2", 2), ("schemes.1", 2), ("truth.2026-12-04", 2), ("knowledge.k4", 3),
                     ("persons.p9", 1), ("", 1)):
            self.assertEqual(step_of(O, w), n, w)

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


class KeepOldNames(unittest.TestCase):
    def test_old_name_same_surname_as_spouse_is_repicked(self):
        """Tên giữ từ bảng cũ trùng họ chồng → bốc lại (Số 2, 27/12: dàn kẹt 'vợ cùng họ với chồng', model không sửa được)."""
        from titi.write import WCtx
        from titi.write.outline import to_loc
        from titi.adapt.common import write_json
        with tempfile.TemporaryDirectory() as d:
            st = St(d)
            O = outline()
            O["family"] = {"marriages": [{"chong": "p2", "vo": "p1"}]}
            ctx = WCtx(load(), st, practice=True)
            loc, _ = to_loc(ctx, O)
            sur = {p["entity"]: p["surname"] for p in loc["persons"]}
            old = [{**p, "surname": sur["p2"], "name": sur["p2"] + " " + p["given"]} if p["entity"] == "p1" else p for p in loc["persons"]]
            st.p("adapt").mkdir(exist_ok=True)
            write_json(st.p("adapt", "localization.json"), {"persons": old})
            loc2, F = to_loc(ctx, O)
            s2 = {p["entity"]: p["surname"] for p in loc2["persons"]}
            self.assertNotEqual(s2["p1"], s2["p2"])
            self.assertFalse([f for f in F if "cùng họ" in f["msg"]])

    def test_wife_picked_first_avoids_husbands_father_surname(self):
        """Vợ là người kể (bốc trước chồng), tên cũ của vợ mang họ cha chồng → bốc lại họ vợ (chồng bị ép theo họ cha)."""
        from titi.write import WCtx
        from titi.write.outline import to_loc
        from titi.adapt.common import write_json
        with tempfile.TemporaryDirectory() as d:
            st = St(d)
            O = outline()
            O["persons"].append({"id": "p4", "gender": "nam", "age": 62, "role_vn": "ba chồng"})
            O["family"] = {"marriages": [{"chong": "p2", "vo": "p1"}], "parents": [{"con": "p2", "bo": "p4"}]}
            ctx = WCtx(load(), st, practice=True)
            loc, _ = to_loc(ctx, O)
            sur = {p["entity"]: p["surname"] for p in loc["persons"]}
            old = [{**p, "surname": sur["p4"], "name": sur["p4"] + " " + p["given"]} if p["entity"] == "p1" else p for p in loc["persons"]]
            st.p("adapt").mkdir(exist_ok=True)
            write_json(st.p("adapt", "localization.json"), {"persons": old})
            loc2, F = to_loc(ctx, O)
            s2 = {p["entity"]: p["surname"] for p in loc2["persons"]}
            self.assertEqual(s2["p2"], s2["p4"])
            self.assertNotEqual(s2["p1"], s2["p2"])
            self.assertFalse([f for f in F if "cùng họ" in f["msg"]])

    def test_father_in_law_never_gets_daughter_in_laws_surname(self):
        """Con dâu là người kể (bốc trước cha chồng): họ cha chồng phải tránh họ con dâu, vì chồng mang họ cha
        (Số 11, 28/12/2026: dàn dựng lại 5 vòng vì 'vợ cùng họ với chồng')."""
        from titi.write import WCtx
        from titi.write.outline import to_loc
        for k in range(40):
            with tempfile.TemporaryDirectory() as d:
                st = St(d)
                st.id = f"{k:03d}-ho"
                O = outline()
                O["persons"].append({"id": "p4", "gender": "nam", "age": 62, "role_vn": "ba chồng"})
                O["family"] = {"marriages": [{"chong": "p2", "vo": "p1"}], "parents": [{"con": "p2", "bo": "p4"}]}
                loc, F = to_loc(WCtx(load(), st, practice=True), O)
                sur = {p["entity"]: p["surname"] for p in loc["persons"]}
                self.assertEqual(sur["p2"], sur["p4"])
                self.assertNotEqual(sur["p1"], sur["p2"], k)

    def test_senior_terms_both_ways_means_both_say_toi(self):
        """Sếp nữ 34 gọi nhân viên nam 29 "anh", anh gọi lại "chị": cả hai xưng "tôi", không "anh" / "chị" (Số 13, 28/12/2026:
        "Lương này anh chưa làm ra" nói với sếp)."""
        from titi.write import WCtx
        from titi.write.outline import to_loc
        with tempfile.TemporaryDirectory() as d:
            st = St(d)
            st.id = "001-xung"
            O = outline()
            O["persons"] += [{"id": "p8", "gender": "nữ", "age": 34, "role_vn": "sếp"}, {"id": "p9", "gender": "nam", "age": 29, "role_vn": "nhân viên"}]
            O["ties"] = [{"a": "p8", "b": "p9", "quan_he": ["cấp_trên", "người_yêu"], "a_goi_b": "anh", "b_goi_a": "chị"}]
            loc, F = to_loc(WCtx(load(), st, practice=True), O)
            got = {(r["a_goi_b"], r["a_xung"]) for r in loc["address"]}
            self.assertEqual(got, {("anh", "tôi"), ("chị", "tôi")})
