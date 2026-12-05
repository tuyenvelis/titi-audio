"""Kiểm cuốn chiếu theo cảnh + 3 kiểm Việt hóa (họ, đơn vị tiền, cụm thời cổ) + cổng G2 sửa tại chỗ, không sinh lại (chủ kênh
02/12/2026 sau p001/p002). Model được giả; ghi vào thư mục tạm."""
from __future__ import annotations

import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from titi.adapt import gates, local, regate, twostep as TS, viet
from titi.adapt import translate as TR
from titi.adapt.common import ancient_amounts, ancient_cny
from tests.test_adapt_flow import LOC, SENTS, FakeCtx, bible

FAM = {**copy.deepcopy(LOC), "persons": [
    {"entity": "E1", "key": "Thảo", "name": "Nguyễn Thị Thảo", "surname": "Nguyễn", "given": "Thảo", "gender": "nữ", "age": 24,
     "role_vn": "bác sĩ", "role_short": "nữ bác sĩ", "variants": ["袁华"], "narrator": True},
    {"entity": "E2", "key": "ông_Chính", "name": "Lê Văn Chính", "surname": "Lê", "given": "Chính", "gender": "nam", "age": 52,
     "role_vn": "chủ tịch", "role_short": "ông chủ tịch", "variants": ["魏大人", "魏相"], "narrator": False},
    {"entity": "E3", "key": "Yến", "name": "Đoàn Thị Yến", "surname": "Đoàn", "given": "Yến", "gender": "nữ", "age": 46,
     "role_vn": "vợ chủ tịch", "role_short": "bà Ngụy", "variants": ["林夫人"], "narrator": False},
    {"entity": "E4", "key": "Nam", "name": "Lê Quốc Nam", "surname": "Lê", "given": "Nam", "gender": "nam", "age": 20,
     "role_vn": "con trai", "role_short": "cậu cả nhà họ Ngụy", "variants": ["魏白泽"], "narrator": False}],
    "family": {"persons": [{"key": "ông_Chính", "ho_khai_sinh": "Lê"}, {"key": "Yến", "ho_khai_sinh": "Đoàn"},
                           {"key": "Nam", "ho_khai_sinh": "Lê"}, {"key": "Thảo", "ho_khai_sinh": "Nguyễn"}],
               "parents": [{"con": "Nam", "bo": "ông_Chính", "me": "Yến"}]},
    "terms": [{"src": "相府/魏家", "vn": "nhà họ Ngụy, gia đình chủ tịch"}, {"src": "林夫人/夫人", "vn": "bà Ngụy / bà chủ"}],
    "money": [{"cny": 100000, "zh": ["百两白银"], "what": ["tiền"], "kinds": ["bạc"], "lines": [3], "vnd": 125000000,
               "words": "một trăm hai mươi lăm triệu"}]}


def L(*xs):
    return [(i, x) for i, x in enumerate(xs, 1)]


class House(unittest.TestCase):
    def test_g0_table_conflict_mapped_to_family_surname(self):
        loc = copy.deepcopy(FAM)
        self.assertTrue(viet.house_problems(loc))                        # bảng tự mâu thuẫn → G0 bắt
        done = viet.fix_house_names(loc)
        self.assertTrue(done)
        self.assertEqual(loc["terms"][0]["vn"], "nhà họ Lê, gia đình chủ tịch")
        self.assertEqual(loc["terms"][1]["vn"], "bà Yến / bà chủ")          # 林夫人 = Yến (dâu giữ họ riêng) → gọi bằng tên
        self.assertEqual(loc["persons"][2]["role_short"], "bà Yến")
        self.assertEqual(loc["persons"][3]["role_short"], "cậu cả nhà họ Lê")
        self.assertEqual(loc["house_map"], {"Ngụy": "Lê"})
        self.assertEqual(viet.house_problems(loc), [])

    def test_house_by_han_char_not_by_owner(self):
        """p002: "người quán xuyến cả nhà họ Ngụy" ở dòng của bà Yến (họ Đoàn) vẫn là nhà họ Lê; "chồng bà Ngụy" ở dòng của ông
        Chính = vợ ông ấy; "nhà họ Lâm" (林夫人) = nhà bà Yến → Đoàn."""
        loc = copy.deepcopy(FAM)
        loc["persons"][2]["role_vn"] = "vợ chủ tịch, người quán xuyến cả nhà họ Ngụy"
        loc["persons"][1]["role_vn"] = "chủ tịch, chồng bà Ngụy"
        loc["terms"].append({"src": "先帝墨宝", "vn": "bằng khen tặng nhà họ Lâm"})
        viet.fix_house_names(loc)
        self.assertEqual(loc["persons"][2]["role_vn"], "vợ chủ tịch, người quán xuyến cả nhà họ Lê")
        self.assertEqual(loc["persons"][1]["role_vn"], "chủ tịch, chồng bà Yến")
        self.assertEqual(loc["terms"][-1]["vn"], "bằng khen tặng nhà họ Đoàn")
        self.assertEqual(loc["house_map"], {"Ngụy": "Lê", "Lâm": "Đoàn"})

    def test_child_must_take_father_surname(self):
        loc = copy.deepcopy(FAM)
        loc["family"]["persons"][2]["ho_khai_sinh"] = "Phan"
        self.assertTrue(any("con theo họ bố" in m for m in viet.house_problems(loc)))

    def test_script_wrong_house(self):
        f = viet.house_issues(L("[DẪN] Tôi bước vào nhà họ Ngụy.", "[DẪN] Bà Ngụy nhìn tôi.", "[DẪN] Nhà họ Lê rộng lắm.",
                                "[NỮ:Thảo|bình_thường] Ông Chính ơi.", "[DẪN] Họ Thảo đâu rồi?"), FAM)
        self.assertEqual([x["line"] for x in f], [1, 2])
        self.assertTrue(all(x["severity"] == "chặn" for x in f))


class MoneyAndModern(unittest.TestCase):
    def test_ancient_source_amounts(self):
        self.assertEqual(ancient_amounts("百两白银衣裳首饰全都给您"), [("百两白银", 100, "bạc")])
        # phụ đề tự động chép "一万两黄金" thành "1万2黄金" (两 = lạng, đọc như "hai"); p002: cùng khoản với "黄金万两"
        self.assertEqual(ancient_amounts("赚到1万2黄金才能回去")[0][1:], (10000, "vàng"))
        # "一百两白银" → "120白银", "五百两" → "520", "六百两" → "620" (100 + 500 nhận trong ngày), "五十两" → "52"
        for s, n in (("120白银都看不起", 100), ("520白银", 500), ("620白银", 600), ("52银子", 50), ("给你三百两银子", 300)):
            self.assertEqual(ancient_amounts(s)[0][1], n, s)
        self.assertEqual(ancient_amounts("得短短两句话"), [])
        self.assertEqual(ancient_amounts("一两句就够"), [])
        self.assertGreater(ancient_cny("黄金万两"), ancient_cny("百两白银"))

    def test_mixed_units_is_error(self):
        f = viet.money_unit_issues(L("[DẪN] Cô ấy đưa tôi một trăm hai mươi lăm triệu.", "[NAM:Nam|mỉa_mai] Một trăm lượng bạc thì bõ bèn gì?",
                                     "[DẪN] Tôi phải kiếm đủ mười hai nghìn cây vàng.", "[DẪN] Một lượng lớn người kéo đến.",
                                     "[DẪN] Tiền bạc chẳng là gì."), FAM)
        self.assertEqual([x["line"] for x in f], [2, 3])
        self.assertEqual(viet.money_unit_issues(L("[DẪN] Mười hai nghìn cây vàng."), {**FAM, "money_units": ["đồng", "vàng"]}), [])

    def test_modern_story_old_phrases(self):
        f = viet.modern_traces(L("[DẪN] Xe dừng trước cổng thành.", "[DẪN] Xe dừng trước cổng khu đô thị."), FAM)
        self.assertEqual([x["line"] for x in f], [1])
        self.assertEqual(viet.modern_traces(L("[DẪN] Xe dừng trước cổng thành."), {**FAM, "era": "cổ_trang"}), [])

    def test_era_both_directions(self):
        """Luật thời đại (chủ kênh 03/12/2026 sau p004): hiện đại có đạo cụ cổ → lỗi; cổ trang có chi tiết hiện đại → lỗi."""
        f = viet.modern_traces(L("[DẪN] Giám đốc an ninh đặt tay lên chuôi kiếm.", "[DẪN] Chỉ trong một tháng, tôi hạ ba thành.",
                                 "[DẪN] Hai trăm nghìn quân trấn phía bắc.", "[DẪN] Cô ấy là thành viên mới.",
                                 "[DẪN] Tôi tìm kiếm khắp thành phố.", "[DẪN] Anh ấy hạ thành công đối thủ."), FAM)
        self.assertEqual([x["line"] for x in f], [1, 2, 3])
        self.assertTrue(all(x["check"] == "thời_đại" and x["severity"] == "chặn" for x in f))
        old = {**FAM, "era": "cổ_trang"}
        f = viet.modern_traces(L("[DẪN] Tập đoàn của hắn lớn nhất kinh thành.", "[DẪN] Hắn rút kiếm, thúc ngựa ra trận.",
                                 "[DẪN] Ta thưởng ngươi một trăm lạng bạc."), old)
        self.assertEqual([x["line"] for x in f], [1])
        # luật đơn vị tiền của kênh (chủ kênh 05/12/2026): cổ trang cũng không "lạng bạc" — nói chỉ / cây vàng
        old = {**old, "money_units": ["vàng", "đồng"]}
        self.assertEqual([x["line"] for x in viet.money_unit_issues(L("[DẪN] Ta thưởng ngươi một trăm lạng bạc.",
                                                                       "[DẪN] Ta thưởng ngươi mười cây vàng.",
                                                                       "[DẪN] Không có vàng bạc trong tay.",
                                                                       "[DẪN] Thêm năm trăm hai mươi lạng nữa thì em chịu.",
                                                                       "[DẪN] Một lượng lớn người kéo đến."), old)], [1, 4])

    def test_patch_phrases_removed(self):
        """Các cụm vá riêng sau p004 (mưu phản, rượu độc, nửa nén hương) đã gỡ khỏi danh sách code — lượt kiểm model theo cảnh
        (lệch_thời_đại) bắt."""
        f = viet.modern_traces(L("[DẪN] Phe bà Hai mưu phản.", "[DẪN] Ông ta bị ép uống rượu độc."), FAM)
        self.assertEqual(f, [])


class _Ctx(FakeCtx):
    """Trả lời giả theo bước; giá trị là hàm thì gọi với prompt."""
    def llm(self, prompt, *, role, step, system="", as_json=False, validate=None, tries=2):
        self.prompts.append((step, role, prompt))
        r = self.replies[step.split(" ")[0]]
        d = r(prompt) if callable(r) else copy.deepcopy(r)
        if validate:
            validate(d)
        return d


class Rolling(unittest.TestCase):
    """Cảnh viết "nhà họ Ngụy" khi gia đình họ Lê → code bắt ngay trong cảnh (ghi scene_checks.json), KHÔNG sửa riêng ở cảnh: các cảnh
    viết song song từ bản dịch chuẩn, lỗi sửa một lần ở lượt kiểm nhóm (chủ kênh 04/12/2026); cảnh sau không thấy bản viết lại lỗi."""
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_scene_scanned_not_fixed(self):
        bad = "[SCENE:office_open]\n[DẪN] Tôi bước vào nhà họ Ngụy lúc chín giờ. ⟦1⟧\n[DẪN] Ông Chính ngẩng lên. ⟦2⟧\n"
        good2 = "[DẪN] Anh Nam đứng chờ ở cửa. ⟦3⟧\n"
        def rewrite(p):                       # cảnh chạy song song: trả theo số cảnh trong prompt, không theo thứ tự gọi
            return bad if "CẢNH 1 " in p else good2
        c = _Ctx({"rewrite": rewrite, "sofar": {"scenes": [{"scene": 1, "text": "Thảo đến nhà họ Lê."}, {"scene": 2, "text": "Nam chờ."}]}},
                 self.tmp)
        scs = [{"id": 1, "from": 1, "to": 2}, {"id": 2, "from": 3, "to": 3}]
        out, sofar = TS.step2(c, FAM, SENTS, scs, {1: [], 2: []}, bible(), {})
        self.assertTrue(any("Ngụy" in l for l in out[1]))               # chưa sửa ở bước cảnh
        self.assertNotIn("scenefix", [s.split(" ")[0] for s, _, _ in c.prompts])
        rw2 = [p for s, _, p in c.prompts if s == "rewrite s2"][0]
        self.assertNotIn("Ngụy", rw2)                                   # cảnh sau không thấy bản viết lại lỗi
        self.assertEqual(sofar, "Cảnh 1: Thảo đến nhà họ Lê.\nCảnh 2: Nam chờ.")
        rec = json.loads(c.p("scene_checks.json").read_text(encoding="utf-8"))
        self.assertEqual(rec[0]["scene"], 1)
        self.assertGreater(rec[0]["before"], 0)


class ParallelAndDialogue(unittest.TestCase):
    """Rút ngắn chuyển thể (chủ kênh 02/12/2026): "truyện đến đây" + đoạn nối từ BẢN DỊCH CHUẨN; giữ thoại đo bằng code."""
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_sofar_and_tail_from_faithful(self):
        f1 = ["[DẪN] Thảo về nhà họ Lê. ⟦1⟧", "[NỮ:Thảo|bình_thường] Con về rồi. ⟦2⟧"]
        c = _Ctx({"rewrite": lambda p: "[DẪN] x ⟦3⟧\n",
                  "sofar": lambda p: {"scenes": [{"scene": 1, "text": "TÓM:" + ("Con về rồi" in p and "có" or "không")},
                                                 {"scene": 2, "text": "-"}]}}, self.tmp)
        scs = [{"id": 1, "from": 1, "to": 2}, {"id": 2, "from": 3, "to": 3}]
        TS.step2(c, FAM, SENTS, scs, {1: f1, 2: ["[DẪN] Anh Nam chờ. ⟦3⟧"]}, bible(), {})
        rw2 = [p for st, _, p in c.prompts if st == "rewrite s2"][0]
        self.assertIn("TÓM:có", rw2)                       # truyện đến đây dựng từ bản dịch chuẩn cảnh 1
        self.assertIn("Con về rồi.", rw2)                  # đoạn nối = câu cuối bản dịch chuẩn cảnh 1

    def test_dialogue_turned_narration_is_s2(self):
        sents = [{"n": 1, "kind": "dẫn"}, {"n": 2, "kind": "thoại"}, {"n": 3, "kind": "thoại"}, {"n": 4, "kind": "thoại"}]
        G = [{"id": 1, "from": 1, "to": 4}]
        keep = ["[DẪN] a ⟦1⟧", "[NỮ:Thảo|giận] b ⟦2⟧", "[NAM:Nam|giận] c ⟦3⟧", "[NỮ:Thảo|giận] d ⟦4⟧"]
        self.assertEqual(TS.dialogue_findings(sents, G, keep)[0], [])
        lost = ["[DẪN] a ⟦1⟧", "[DẪN] Thảo mắng anh, anh cãi lại, cô lại mắng. ⟦2-4⟧"]
        F, st = TS.dialogue_findings(sents, G, lost)
        self.assertEqual([f["src_lines"] for f in F], [[2], [3], [4]])
        self.assertTrue(all(f["severity"] == "S2" and f["line"] == 2 for f in F))
        self.assertEqual(st, [{"scene": 1, "src": 0.75, "rew": 0.0}])

    def test_timing_table_vs_baseline(self):
        from titi.adapt import timing_table
        cur = [{"step": "1a lọc nguồn bằng code", "s": 0.1, "sub": True}, {"step": "3c viết lại + kiểm + sửa cảnh 1", "s": 100, "sub": True},
               {"step": "3c viết lại + kiểm + sửa cảnh 2", "s": 120, "sub": True}, {"step": "3–5 dịch chuẩn + viết lại", "s": 400}]
        base = [{"step": "3–5 dịch chuẩn + viết lại theo cảnh + kiểm + sửa", "s": 1025.6}]
        L = "\n".join(timing_table(cur, base, "p002"))
        self.assertIn("3c (2 việc, cộng dồn) | 220 s", L)
        self.assertIn("| 400 s | 1026 s |", L)


class Events(unittest.TestCase):
    def test_missing_key_alone_is_s2_model_confirmed_blocks(self):
        E = [{"check": "thiếu_sự_kiện", "severity": "chặn", "line": 5, "src_lines": [10, 11], "msg": "x"},
             {"check": "thiếu_sự_kiện", "severity": "chặn", "line": 9, "src_lines": [20], "msg": "y"}]
        M = [{"check": "kiểm:thiếu_ý", "severity": "S2", "line": 2, "src_lines": [11]}]
        out = TS.confirm_events(E, M)
        self.assertEqual([(e["severity"], e["confirmed"]) for e in out], [("chặn", True), ("S2", False)])


class NearDup(unittest.TestCase):
    def test_dup_allowed_when_source_repeats(self):
        L2 = L("[NAM:Nam|mỉa_mai] Một trăm lượng bạc thì bõ bèn gì?", "[DẪN] Chuyện khác hẳn.",
               "[NAM:Nam|mỉa_mai] Một trăm lượng bạc thì bõ bèn gì?")
        self.assertEqual(len(TR.near_dups(L2, 0.88, 6)), 1)
        self.assertEqual(TR.near_dups(L2, 0.88, 6, src_same=lambda a, b: True), [])


class Cache(unittest.TestCase):
    def test_pass_key_has_no_code_hash(self):
        import inspect
        for fn in (TS.step1, TR.run_translate):
            self.assertNotIn("csha", inspect.getsource(fn))


class GateInPlace(unittest.TestCase):
    """Trượt G2 → sửa tại chỗ đúng câu lỗi, ≤ 2 vòng, không gọi lại dịch / viết lại; bài tập còn lỗi cũng dừng như truyện thật (chủ kênh 05/12/2026)."""
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _run(self, fixreply, practice=True):
        c = _Ctx({"g2fix": fixreply}, self.tmp)
        c.practice = practice
        c.st.practice = practice
        marked = ["[BEAT:1]", "[SCENE:office_open]", "[DẪN] Tôi bước vào nhà họ Ngụy. ⟦1⟧", "[DẪN] Ông Chính ngẩng lên. ⟦2⟧",
                  "[NAM:Nam|bình_thường] Chị đến rồi. ⟦3⟧"]
        script = [TR.MARK.sub("", l) for l in marked]
        (self.tmp / "script.txt").write_text("\n".join(script) + "\n", encoding="utf-8")
        whole = {"lines": [1, 3], "starts": [1], "han": 17}
        with mock.patch.object(regate, "failures", side_effect=lambda ctx, loc, bible, m, s, *a, **k: [
                {"check": "họ", "severity": "chặn", "line": i, "msg": "họ sai", "where": "script.txt"}
                for i, l in enumerate(s, 1) if "Ngụy" in l]):
            v = regate.gate(c, FAM, bible(), SENTS, {}, marked, script, whole, {}, [], False, {"start_line": 1, "end_line": 3}, {})
        return c, v

    def test_fixed_in_place(self):
        c, v = self._run({"lines": {"3": "[DẪN] Tôi bước vào nhà họ Lê. ⟦1⟧"}})
        self.assertTrue(v["pass"])
        self.assertEqual([s for s, _, _ in c.prompts], ["g2fix r1"])                # chỉ một lượt sửa theo câu, không dịch / viết lại
        s = (self.tmp / "script.txt").read_text(encoding="utf-8")
        self.assertIn("nhà họ Lê", s)
        self.assertIn("[DẪN] Tôi bước vào nhà họ Lê. ⟦1⟧", (self.tmp / "adapt" / "script_marked.txt").read_text(encoding="utf-8"))

    def test_practice_blocked_like_real_after_two_rounds(self):
        """Chủ kênh 05/12/2026 "làm như bản thương mại": bài tập còn lỗi chặn cũng dừng (không còn "đạt có cảnh báo")."""
        c, v = self._run({"lines": {}})
        self.assertFalse(v["pass"])
        self.assertEqual(v["practice_warn"], [])
        self.assertLessEqual(len([s for s, _, _ in c.prompts if s.startswith("g2fix")]), 2)

    def test_g2_verdict_survives_g0_rerun(self):
        """Chạy lại remake: G0 ghi đè verdict.json — vẫn phải thấy verdict G2 cũ để đi đường sửa tại chỗ, không dịch lại (p002)."""
        class St:
            def p(s, *a):
                q = self.tmp.joinpath(*a)
                q.parent.mkdir(parents=True, exist_ok=True)
                return q
        st = St()
        (self.tmp / "script.txt").write_text("x\n", encoding="utf-8")
        (self.tmp / "adapt").mkdir(exist_ok=True)
        (self.tmp / "adapt" / "localization.json").write_text("{}", encoding="utf-8")
        gates.write_verdict(st, "G2", [], [], practice=True, inputs={"start_line": 1, "end_line": 9})
        gates.write_verdict(st, "G0", [], [], practice=True)
        self.assertEqual(gates.last_g2(st)["inputs"]["end_line"], 9)

    def test_real_story_stays_blocked(self):
        _, v = self._run({"lines": {}}, practice=False)
        self.assertFalse(v["pass"])
        self.assertEqual(v["practice_warn"], [])


if __name__ == "__main__":
    unittest.main()
