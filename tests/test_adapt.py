"""titi/adapt — phần code quyết (không gọi LLM thật): âm tiết Việt, tiền theo sức mua, bốc tên, chia lượt, dấu phủ ⟦n⟧,
cổng gắn mã băm, chữ số Trung, làm sạch."""
from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from unittest import mock
from pathlib import Path

from titi.adapt import gates
from titi.adapt.clean import build_sentences, prefilter, split_scenes
from titi.adapt.common import nice_round, quote_in
from titi.adapt.hard import foreign_words, is_vn_syllable
from titi.adapt.localize import banned_names, episodes, money_map, pick_name
from titi.adapt.common import zh_amount
from titi.adapt.translate import parse_marked, plan_passes
from titi.util import seeded


class Syllables(unittest.TestCase):
    def test_vietnamese_vs_foreign(self):
        for w in ("người", "nghiêng", "quyết", "khuya", "gì", "giữ", "anh", "oai", "Uyên", "đường"):
            self.assertTrue(is_vn_syllable(w), w)
        for w in ("email", "file", "Zalo", "wifi", "laptop", "router"):
            self.assertFalse(is_vn_syllable(w), w)
        self.assertEqual(foreign_words("Tôi gửi email và file cho chị."), ["email", "file"])


class Money(unittest.TestCase):
    def test_ancient_money_prop_follows_channel_units(self):
        """Bảng đạo cụ cổ trang đi vào mọi lượt dịch ("chỉ dùng đúng tương đương này"): mục tiền luôn theo luật đơn vị tiền của
        kênh, kể cả khi model ghi "lạng bạc, nén vàng" (p002 05/12/2026)."""
        from titi.adapt.era import ANCIENT, MODERN, era_block, with_vn
        props = [{"kind": "tiền", "src": "白银 / 黄金", "co_trang": "lạng bạc, nén vàng", "hien_dai": "tiền đồng"},
                 {"kind": "vũ_khí", "src": "长剑", "co_trang": "kiếm", "hien_dai": "không có"}]
        anc = with_vn(props, ANCIENT)
        self.assertNotIn("lạng", anc[0]["vn"])
        self.assertIn("chỉ / cây vàng", anc[0]["vn"])
        self.assertEqual(anc[1]["vn"], "kiếm")
        self.assertEqual(with_vn(props, MODERN)[0]["vn"], "tiền đồng")
        old = [{**props[0], "vn": "lạng bạc, nén vàng"}]               # bảng đã lưu trước khi sửa
        self.assertNotIn("lạng", era_block({"era": ANCIENT, "props": old}))

    def test_purchasing_power_keeps_ratios(self):
        smap = {"money": [{"cny": 660000, "zh": "66万", "what": "giá vòng", "kind": "giá", "line": 2},
                          {"cny": 200000, "zh": "20万", "what": "khoản vay", "kind": "vay", "line": 5},
                          {"cny": 5000000, "zh": "500万", "what": "bồi thường", "kind": "bồi_thường", "line": 9}]}
        rows, probs = money_map(smap)
        self.assertFalse(probs)
        v = {r["cny"]: r["vnd"] for r in rows}
        self.assertEqual(v[660000], 3_300_000_000)               # 1 tệ = 5.000 đồng
        for a in v:
            for b in v:
                self.assertAlmostEqual((v[a] / v[b]) / (a / b), 1, delta=0.12)
        self.assertTrue(all(r["words"] and "triệu" in r["words"] or "tỷ" in r["words"] for r in rows))

    def test_channel_rate_5000(self):
        """Quy ước kênh: 1 tệ = 5.000 đồng cho mọi khoản (chủ kênh 03/12/2026)."""
        rows, _ = money_map({"money": [{"cny": 1, "zh": "一块钱", "what": "tiền công", "kind": "công", "line": 3},
                                       {"cny": 9000, "zh": "9000", "what": "lương", "kind": "lương", "line": 8}]})
        v = {r["cny"]: r for r in rows}
        self.assertEqual((v[1]["vnd"], v[1]["words"]), (5000, "năm nghìn"))
        self.assertEqual(v[9000]["vnd"], 45_000_000)

    def test_nice_round(self):
        self.assertEqual(nice_round(825_000_000, 2), 820_000_000)
        self.assertEqual(nice_round(6_250_000_000, 2), 6_200_000_000)

    def test_zh_amount(self):
        self.assertEqual(zh_amount("66万"), 660000)
        self.assertEqual(zh_amount("还备了20万贷款"), 200000)
        self.assertEqual(zh_amount("1.5亿"), 150_000_000)
        self.assertEqual(zh_amount("八千块"), 8000)


class Names(unittest.TestCase):
    def test_code_picks_non_banned_distinct(self):
        full_ban, given_ban, sur_ban = banned_names()
        rng = seeded("x", "names")
        tg, tf = set(), set()
        for g, age in (("nữ", 32), ("nam", 29), ("nam", 52), ("nữ", 25), ("nữ", 60)):
            full, sur, given = pick_name(g, age, "nam", rng, tg, tf, set())
            self.assertNotIn(full, full_ban)
            self.assertNotIn(given, given_ban)
            self.assertNotIn(sur, sur_ban)
            self.assertNotIn(given, tg)
            tg.add(given)
            tf.add(full)

    def test_forced_and_avoided_surname(self):
        """Con theo họ bố (surname bắt buộc); vợ không cùng họ chồng (avoid_surnames) — luật gia phả (p001 12/2026)."""
        for seed in range(30):
            rng = seeded(str(seed), "names")
            self.assertEqual(pick_name("nữ", 22, "nam", rng, set(), set(), set(), surname="Đỗ")[1], "Đỗ")
            self.assertNotEqual(pick_name("nữ", 48, "nam", rng, set(), set(), set(), avoid_surnames={"Nguyễn"})[1], "Nguyễn")

    def test_family_names_and_twin_order(self):
        """build(): bố bốc tên trước, con mang họ bố, vợ khác họ chồng; anh chị em ruột cùng tuổi nhận thứ theo birth_order → kinship
        không còn lỗi chặn họ / thứ bậc (lỗi G0 của p001: song sinh cùng 22 tuổi, họ con khác họ bố)."""
        from collections import Counter

        from titi.adapt.localize import build, sibling_thu
        from titi.kinship import Family
        ents = [{"id": "E1", "canon": "袁华", "variants": ["袁华"], "type": "người", "gender": "nữ", "count": 30},
                {"id": "E3", "canon": "魏白泽", "variants": ["魏白泽"], "type": "người", "gender": "nam", "count": 70},
                {"id": "E4", "canon": "魏白轩", "variants": ["魏白轩"], "type": "người", "gender": "nữ", "count": 190},
                {"id": "E5", "canon": "林夫人", "variants": ["林夫人"], "type": "người", "gender": "nữ", "count": 60},
                {"id": "E6", "canon": "魏大人", "variants": ["魏大人"], "type": "người", "gender": "nam", "count": 40}]
        d = {"region": "nam",
             "persons": [{"entity": "E1", "age": 24, "gender": "nữ", "role_short": "tôi"},
                         {"entity": "E3", "age": 22, "gender": "nam", "role_short": "anh", "birth_order": 1},
                         {"entity": "E4", "age": 22, "gender": "nữ", "role_short": "em", "birth_order": 2},
                         {"entity": "E5", "age": 47, "gender": "nữ", "role_short": "mẹ"},
                         {"entity": "E6", "age": 52, "gender": "nam", "role_short": "bố"}],
             "family": {"parents": [{"con": "E3", "bo": "E6", "me": "E5"}, {"con": "E4", "bo": "E6", "me": "E5"}],
                        "marriages": [{"chong": "E6", "vo": "E5", "ly_do": ""}]}}
        self.assertEqual(sibling_thu(d), {"E3": "Hai", "E4": "Ba"})
        st = mock.Mock(id="p-test")
        ctx = mock.Mock(st=st, practice=True, cfg=__import__("titi.config", fromlist=["load"]).load())
        for seed in ("a", "b", "c"):
            st.id = seed
            with mock.patch("titi.adapt.localize.estimate", return_value={"minutes": 30}),                     mock.patch("titi.adapt.localize.episodes", return_value=[]):
                loc = build(ctx, {"entities": ents, "narrator": {"entity": "E1", "gender": "nữ"}},
                            {"scenes": [], "acts": [], "money": []}, [], d, Counter(), [], [])
            P = {p["entity"]: p for p in loc["persons"]}
            self.assertEqual(P["E3"]["surname"], P["E6"]["surname"])
            self.assertEqual(P["E4"]["surname"], P["E6"]["surname"])
            self.assertNotEqual(P["E5"]["surname"], P["E6"]["surname"])
            errs = Family.from_bible({"family": loc["family"], "characters": []}).check({}, [p["key"] for p in loc["persons"]])
            self.assertFalse([e for e in errs if "họ bố" in e or "không rõ ai lớn hơn" in e or "cùng họ" in e], errs)

    def test_no_given_name_equal_to_pronoun(self):
        """Tên gọi "Anh"/"Em"… nghe lẫn với đại từ ("Anh này, …") → code không bốc."""
        for seed in range(40):
            rng = seeded(str(seed), "names")
            for g in ("nam", "nữ"):
                for age in (20, 29, 45):
                    given = pick_name(g, age, "nam", rng, set(), set(), set())[2]
                    self.assertNotIn(given.split()[-1].lower(), {"anh", "em", "chị", "cô", "bé", "con", "ông", "bà"}, given)


class Address(unittest.TestCase):
    def test_code_picks_symmetric_pair_by_age(self):
        from itertools import product

        from titi.adapt.localize import PAIR_OK, _age_first, address_problems
        from titi.kinship import Family
        fam = {"vung": "nam", "persons": [{"key": "Quân", "ho_ten": "Phạm Minh Quân", "gioi": "nam", "tuoi": 30},
                                          {"key": "ông_Hải", "ho_ten": "Lê Văn Hải", "gioi": "nam", "tuoi": 54}],
               "ties": [{"a": "Quân", "b": "ông_Hải", "quan_he": ["cấp_dưới"]}]}
        F = Family.from_bible({"family": fam, "characters": []})
        cx = _age_first(F, "Quân", "ông_Hải", list(F.address("Quân", "ông_Hải")["calls"]))
        cy = _age_first(F, "ông_Hải", "Quân", list(F.address("ông_Hải", "Quân")["calls"]))
        pick = next(p for p in product(cx, cy) if p in PAIR_OK)
        self.assertEqual(pick, ("chú", "cháu"))
        bad = [{"a": "Quân", "b": "ông_Hải", "a_goi_b": "anh", "a_xung": "tôi"},
               {"a": "ông_Hải", "b": "Quân", "a_goi_b": "cháu", "a_xung": "tôi"}]
        self.assertTrue(address_problems(bad))

    def test_elder_vs_young_woman_ba_co_is_symmetric(self):
        from titi.adapt.localize import address_problems
        ok = [{"a": "Thúy", "b": "Huyền", "a_goi_b": "cô", "a_xung": "tôi"}, {"a": "Huyền", "b": "Thúy", "a_goi_b": "bà", "a_xung": "tôi"},
              {"a": "Chính", "b": "Huyền", "a_goi_b": "cô", "a_xung": "tôi"}, {"a": "Huyền", "b": "Chính", "a_goi_b": "ông", "a_xung": "tôi"}]
        self.assertEqual(address_problems(ok), [])

    def test_elder_vs_young_man_ong_anh_is_symmetric(self):
        """Như "ông/bà – cô" nhưng người trẻ là nam: thanh niên gọi "ông", ông gọi "anh", cùng xưng "tôi" (Số 2, 06/12/2026)."""
        from titi.adapt.localize import address_problems
        ok = [{"a": "Thành", "b": "ông_Thắng", "a_goi_b": "ông", "a_xung": "tôi"},
              {"a": "ông_Thắng", "b": "Thành", "a_goi_b": "anh", "a_xung": "tôi"},
              {"a": "Thành", "b": "bà_Thắm", "a_goi_b": "bà", "a_xung": "tôi"},
              {"a": "bà_Thắm", "b": "Thành", "a_goi_b": "anh", "a_xung": "tôi"}]
        self.assertEqual(address_problems(ok), [])

    def test_peer_women_mutual_co_toi(self):
        """Hai phụ nữ ngang hàng đối đầu gọi nhau "cô", xưng "tôi" — hợp lệ (Số 1, 05/12/2026: mẹ nuôi ↔ mẹ đứa bắt nạt)."""
        from titi.adapt.localize import address_problems
        ok = [{"a": "bà_Nhàn", "b": "bà_Tâm", "a_goi_b": "cô", "a_xung": "tôi"},
              {"a": "bà_Tâm", "b": "bà_Nhàn", "a_goi_b": "cô", "a_xung": "tôi"}]
        self.assertEqual(address_problems(ok), [])


class Passes(unittest.TestCase):
    def test_plan_covers_lines_and_marks_scene_starts(self):
        sents = [{"n": i, "zh": "字" * 120} for i in range(1, 41)]
        smap = {"scenes": [{"id": 1, "from": 1, "to": 12}, {"id": 2, "from": 13, "to": 30}, {"id": 3, "from": 31, "to": 40}]}
        ps = plan_passes(smap, sents)
        covered = [n for p in ps for n in range(p["lines"][0], p["lines"][1] + 1)]
        self.assertEqual(covered, list(range(1, 41)))
        self.assertEqual(sorted(s for p in ps for s in p["starts"]), [1, 2, 3])
        self.assertTrue(all(p["han"] <= 2200 + 120 for p in ps))
        ps = plan_passes(smap, sents, end_line=20)
        self.assertEqual(ps[-1]["lines"][1], 20)

    def test_parse_marked(self):
        raw = "[BEAT:1]\n[SCENE:office_open]\n[DẪN] Tôi đứng dậy. ⟦1⟧\n[NỮ:Vy|giận] Đi đi! ⟦2-3⟧\n[DẪN] Không dấu.\n=== GỘP ===\n4: lặp ý câu 3"
        p = parse_marked(raw)
        self.assertNotIn("⟦", p["text"])
        self.assertEqual(p["cover"][3], [1])
        self.assertEqual(p["cover"][4], [2, 3])
        self.assertEqual(p["merged"], {4: "lặp ý câu 3"})
        self.assertEqual(p["unmarked"], [5])


class Episodes(unittest.TestCase):
    def test_split_at_act_boundary(self):
        smap = {"scenes": [{"id": i, "from": i * 10 - 9, "to": i * 10} for i in range(1, 11)],
                "acts": [{"to_scene": 3}, {"to_scene": 5}, {"to_scene": 8}, {"to_scene": 10}]}
        eps = episodes(smap, {"minutes": 120})
        self.assertEqual(len(eps), 2)
        self.assertEqual(eps[0]["to_scene"], 5)
        self.assertEqual(episodes(smap, {"minutes": 60})[0]["to_scene"], 10)


class Clean(unittest.TestCase):
    """Làm sạch rút ngắn: code lọc trước; model chỉ trả số dòng, code ghép chữ (chủ kênh 02/12/2026)."""
    LINES = ["我叫王芳", "今天发工资八千块", "我很开心妈说你别乱花"]

    def test_model_returns_line_numbers_code_builds_text(self):
        d = {"sentences": [{"raw": [1, 1], "end": "。", "kind": "dẫn"},
                           {"raw": [2, 3], "end": "。", "kind": "dẫn", "fixes": [{"from": "八千", "to": "八千", "why": ""}]},
                           {"raw": [3, 3], "at": "妈说", "end": "！", "kind": "thoại", "speaker": "E2"}]}
        r = build_sentences(d, self.LINES, 1, 3)
        self.assertTrue(r["ok"], r["problems"])
        self.assertEqual([x["zh"] for x in r["sentences"]], ["我叫王芳。", "今天发工资八千块，我很开心。", "妈说你别乱花！"])
        miss = {"sentences": [{"raw": [1, 2], "end": "。"}]}
        self.assertFalse(build_sentences(miss, self.LINES, 1, 3)["ok"])               # dòng 3 không thuộc câu nào
        dropped = {"sentences": [{"raw": [1, 2], "end": "。"}], "drop": [{"line": 3, "why": "ngoài truyện"}]}
        r = build_sentences(dropped, self.LINES, 1, 3)
        self.assertTrue(r["ok"])
        self.assertEqual(r["drop"], {3: "ngoài truyện"})
        bad_at = {"sentences": [{"raw": [1, 3], "end": "。"}, {"raw": [3, 3], "at": "không có", "end": "。"}]}
        self.assertFalse(build_sentences(bad_at, self.LINES, 1, 3)["ok"])

    def test_prefilter(self):
        lines, drop = prefilter(["00:01:02 我叫王芳", "00:03", "我叫王芳", "喜欢的话记得点赞关注", "本故事纯属虚构，我们开始", "今天发工资"])
        self.assertEqual(lines[0], "我叫王芳")
        self.assertEqual(set(drop), {2, 3, 4, 5})
        self.assertNotIn(6, drop)

    def test_scene_cut_from_model_marks(self):
        S = {"min_han": 4, "max_han": 1000, "markers": [], "marker_head": 4}
        sents = [{"n": i, "zh": "我叫王芳今天", "kind": "dẫn", **({"scene_start": True} if i in (1, 3) else {})} for i in range(1, 5)]
        self.assertEqual([(x["from"], x["to"]) for x in split_scenes(sents, S)], [(1, 2), (3, 4)])


class Quote(unittest.TestCase):
    def test_quote_in(self):
        self.assertTrue(quote_in("Đi đi!", "[NỮ:Vy|giận] Đi   đi!"))
        self.assertFalse(quote_in("Cút ngay", "[NỮ:Vy|giận] Đi đi!"))


class Gates(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "adapt").mkdir()

        class St:
            practice = True
            dir = self.tmp

            def p(s, *parts):
                return self.tmp.joinpath(*parts)
        self.st = St()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_hash_bound_verdict(self):
        self.assertFalse(gates.ok(self.st)[0])
        (self.tmp / "script.txt").write_text("[DẪN] a.\n", encoding="utf-8")
        gates.write_verdict(self.st, "G2", [{"check": "x", "severity": "S3", "msg": "nhỏ"}], [], practice=True)
        self.assertEqual(gates.ok(self.st), (True, ""))
        (self.tmp / "script.txt").write_text("[DẪN] sửa tay.\n", encoding="utf-8")
        ok, why = gates.ok(self.st)
        self.assertFalse(ok)
        self.assertIn("mã băm", why)
        gates.write_verdict(self.st, "G2", [{"check": "x", "severity": "S2", "msg": "cảnh báo"}], [], practice=True)
        self.assertTrue(gates.ok(self.st)[0])            # cổng rút gọn: S2 là cảnh báo
        gates.write_verdict(self.st, "G2", [{"check": "x", "severity": "S1", "msg": "lớn"}], [], practice=True)
        self.assertFalse(gates.ok(self.st)[0])
        gates.write_verdict(self.st, "G2", [], [], practice=True)
        self.assertTrue(gates.ok(self.st, "G2")[0])
        v = json.loads((self.tmp / "adapt" / "verdict.json").read_text(encoding="utf-8"))
        self.assertEqual(v["stage"], "G2")

    def test_stage_order(self):
        (self.tmp / "adapt" / "localization.json").write_text("{}", encoding="utf-8")
        gates.write_verdict(self.st, "G0", [], [], practice=True)
        self.assertTrue(gates.ok(self.st, "G0")[0])
        self.assertFalse(gates.ok(self.st, "G2")[0])


class GenreWords(unittest.TestCase):
    """Luật chủ kênh 02/12/2026: từ khóa thể loại / Hán-Việt phổ thông được dùng; cách nói dịch sát vẫn chặn."""
    def test_genre_words_allowed_calques_blocked(self):
        from titi.adapt.hard import cn_traces
        ok = [(1, "[DẪN] Tôi trọng sinh về đúng đêm tiệc, cô ta lấy cậu thiếu gia hào môn, đúng kiểu trà xanh. ⟦1⟧"),
              (2, "[DẪN] Tổng tài nhà họ Vũ cưới tiểu thư thiên kim. ⟦2⟧")]
        self.assertEqual(cn_traces(ok), [])
        bad = cn_traces([(3, "[DẪN] Tôi bị phong sát. ⟦3⟧"), (4, "[DẪN] Chị ấy là bạch nguyệt quang của tôi. ⟦4⟧")])
        self.assertEqual({f["line"] for f in bad if f["severity"] == "chặn"}, {3, 4})


class LoneVocative(unittest.TestCase):
    BIBLE = {"characters": [{"key": "Tú", "name": "Võ Đức Tú"}, {"key": "Giang", "name": "Vũ Phương Giang"}]}

    def test_lint_flags_lone_vocative(self):
        from titi.lint import lone_vocative
        for t in ("Tú,", "Võ Đức Tú, ⟦15⟧", "Anh Tú,", "Chị Giang ơi,"):
            self.assertTrue(lone_vocative(t, self.BIBLE), t)
        for t in ("Tú, dưới kia bao nhiêu người.", "Tan làm,", "Không phải, chị ạ.", "Tú"):
            self.assertFalse(lone_vocative(t, self.BIBLE), t)

    def test_fix_may_delete_merged_vocative(self):
        from titi.adapt.linefix import LineFixError, apply_fixes
        lines = ["[DẪN] a ⟦1⟧", "[NỮ:Giang|giận] Tú, ⟦2⟧", "[NỮ:Giang|giận] đừng làm loạn. ⟦3⟧"]
        out, where = apply_fixes(lines, {2: "", 3: "[NỮ:Giang|giận] Tú, đừng làm loạn. ⟦2-3⟧"}, {2, 3}, {2})
        self.assertEqual(out, ["[DẪN] a ⟦1⟧", "[NỮ:Giang|giận] Tú, đừng làm loạn. ⟦2-3⟧"])
        self.assertEqual(where[2], [])
        with self.assertRaises(LineFixError):                 # ngoài may_delete: vẫn cấm xóa câu
            apply_fixes(lines, {3: ""}, {2, 3}, {2})



class RunBudget(unittest.TestCase):
    def test_cap_per_run_and_step(self):
        """Trần lượt gọi theo LẦN CHẠY + theo BƯỚC (adapt.yaml → budget); dịch chuyển thể = base + per_pass × số lượt dịch."""
        from unittest import mock

        from titi.adapt import common as CM
        with mock.patch.object(CM, "acfg", return_value={"budget": {"adapt": {"base": 30, "per_pass": 5}, "hook": 8}}):
            CM._RUN_EXTRA.clear()
            self.assertEqual(CM.run_cap("adapt"), 30)
            CM._RUN_EXTRA["adapt"] = 5 * 5
            self.assertEqual(CM.run_cap("adapt"), 55)
            self.assertEqual(CM.run_cap("hook"), 8)
            self.assertEqual(CM.run_cap("seo"), 0)            # không khai = không trần
        CM._RUN_EXTRA.clear()

if __name__ == "__main__":
    unittest.main()
