"""Cây gia phả → danh xưng (titi/kinship.py) và lint danh xưng/họ/tuổi/cấu trúc. Dữ liệu giả, không gọi LLM."""
import copy
import unittest

from titi import config as C
from titi.kinship import Family, family_md
from titi.lint import lint
from titi.script import parse

CFG = C.load()


def P(key, ten, gioi, tuoi, thu=""):
    return {"key": key, "ho_ten": ten, "gioi": gioi, "tuoi": tuoi, **({"thu": thu} if thu else {})}


FAMILY = {
    "vung": "nam", "goi_bo_me": "ba/má", "goc_nhin": "ngôi thứ ba",
    "persons": [
        P("ông_Phúc", "Trịnh Văn Phúc", "nam", 70), P("bà_Hồng", "Phạm Thị Hồng", "nữ", 66),
        P("Khải", "Trịnh Minh Khải", "nam", 45, "Hai"), P("Tâm", "Trịnh Minh Tâm", "nam", 40, "Ba"),
        P("Hạnh", "Trịnh Thị Hạnh", "nữ", 38, "Tư"), P("Hoa", "Nguyễn Thị Hoa", "nữ", 37),
        P("ông_Lộc", "Lê Văn Lộc", "nam", 72), P("bà_Thu", "Võ Thị Thu", "nữ", 68),
        P("Quang", "Lê Minh Quang", "nam", 46, "Hai"), P("Mai", "Lê Thị Mai", "nữ", 43, "Ba"), P("Liên", "Lê Thị Liên", "nữ", 40, "Tư"),
        P("Ngọc", "Đặng Thị Ngọc", "nữ", 44), P("Nam", "Lê Hoàng Nam", "nam", 22),
        P("Vy", "Trịnh Hạ Vy", "nữ", 20, "Hai"),
        P("ông_Dũng", "Đỗ Văn Dũng", "nam", 55), P("bà_Sen", "Cao Thị Sen", "nữ", 50),
        P("Minh", "Đỗ Quốc Minh", "nam", 26), P("Thảo", "Đỗ Thu Thảo", "nữ", 19),
    ],
    "parents": [
        {"con": "Khải", "bo": "ông_Phúc", "me": "bà_Hồng"}, {"con": "Tâm", "bo": "ông_Phúc", "me": "bà_Hồng"},
        {"con": "Hạnh", "bo": "ông_Phúc", "me": "bà_Hồng"},
        {"con": "Quang", "bo": "ông_Lộc", "me": "bà_Thu"}, {"con": "Mai", "bo": "ông_Lộc", "me": "bà_Thu"},
        {"con": "Liên", "bo": "ông_Lộc", "me": "bà_Thu"},
        {"con": "Vy", "bo": "Khải", "me": "Mai"}, {"con": "Nam", "bo": "Quang", "me": "Ngọc"},
        {"con": "Minh", "bo": "ông_Dũng", "me": "bà_Sen"}, {"con": "Thảo", "bo": "ông_Dũng", "me": "bà_Sen"},
    ],
    "marriages": [{"chong": "ông_Phúc", "vo": "bà_Hồng"}, {"chong": "ông_Lộc", "vo": "bà_Thu"}, {"chong": "Khải", "vo": "Mai"},
                  {"chong": "Tâm", "vo": "Hoa"}, {"chong": "Quang", "vo": "Ngọc"}, {"chong": "ông_Dũng", "vo": "bà_Sen"},
                  {"chong": "Minh", "vo": "Vy"}],
}


def bible(fam=None, extra_chars=()):
    fam = fam or FAMILY
    chars = [{"key": p["key"], "name": p["ho_ten"], "age": p["tuoi"], "voice": "NỮ_trẻ" if p["gioi"] == "nữ" else "NAM_trẻ",
              "appearance": "Vietnamese person, modern clothes, neat hair"} for p in fam["persons"]]
    chars += [{"key": "Vy_10tuoi", "variant_of": "Vy", "age": 10, "appearance": "Vietnamese girl, 10, pigtails, school uniform"}]
    chars += list(extra_chars)
    return {"family": fam, "characters": chars}


def kin_errors(body: str, b=None):
    text = "[PART:1]\n[BEAT:1]\n[SCENE:villa_living]\n" + body + "\n"
    rep = lint(parse(text), CFG, b or bible(), index=1)
    return [i for i in rep.issues if i.rule in ("danh_xưng", "gia_phả") and i.level == "error"]


class Relations(unittest.TestCase):
    def setUp(self):
        self.f = Family.from_bible(bible())

    def rel(self, x, y):
        r = self.f.relation(x, y)
        return (r.label, r.address, r.self_term, r.side) if r else None

    def test_noi_ngoai(self):
        f = self.rel
        self.assertEqual(f("Vy", "ông_Phúc")[:2], ("ông nội", "ông"))
        self.assertEqual(f("Vy", "bà_Thu")[:2], ("bà ngoại", "bà"))
        self.assertEqual(f("Vy", "Tâm"), ("chú", "chú", "cháu", "nội"))          # em trai của bố
        self.assertEqual(f("Vy", "Hoa")[:2], ("thiếm", "thiếm"))                  # vợ chú (miền Nam)
        self.assertEqual(f("Vy", "Hạnh")[:2], ("cô", "cô"))                       # em gái của bố
        self.assertEqual(f("Vy", "Quang"), ("cậu", "cậu", "cháu", "ngoại"))       # anh trai của mẹ
        self.assertEqual(f("Vy", "Ngọc")[:2], ("mợ", "mợ"))
        self.assertEqual(f("Vy", "Liên")[:2], ("dì", "dì"))
        self.assertEqual(f("Vy", "Nam")[:2], ("anh họ (con cậu)", "anh"))
        self.assertEqual(self.f.relation("Quang", "Vy").self_term, "cậu")        # cậu xưng "cậu" với cháu
        self.assertEqual(f("Khải", "Tâm")[:2], ("em trai", "em"))

    def test_bac_mien_bac(self):
        """Miền Bắc: anh/chị của bố lẫn mẹ (và vợ/chồng của họ) đều gọi "bác"; em của bố mẹ vẫn chú/cô/cậu/dì (Số 33)."""
        f = Family.from_bible(bible({**copy.deepcopy(FAMILY), "vung": "bac", "goi_bo_me": "bố/mẹ"}))
        for y, lab in (("Quang", "bác trai"), ("Ngọc", "bác gái"), ("Liên", "dì"), ("Tâm", "chú"), ("Hạnh", "cô")):
            self.assertEqual(f.relation("Vy", y).label, lab)
        self.assertEqual(f.relation("Quang", "Vy").self_term, "bác")

    def test_in_laws(self):
        f = self.rel
        self.assertEqual(f("Vy", "bà_Sen"), ("mẹ chồng", "má", "con", "nhà chồng"))
        self.assertEqual(f("Vy", "Thảo")[:2], ("em chồng", "em"))
        self.assertEqual(f("bà_Sen", "Vy")[:2], ("con dâu", "con"))
        self.assertEqual(f("Minh", "Quang")[:2], ("cậu (nhà vợ)", "cậu"))        # gọi theo cách vợ gọi
        self.assertEqual(f("Mai", "Hoa")[:2], ("em (chị em dâu)", "em"))
        self.assertEqual(f("Tâm", "Mai")[:2], ("chị dâu", "chị"))
        self.assertEqual(f("Mai", "bà_Sen")[0], "sui gia")
        self.assertIsNone(self.f.relation("Vy", "Vy_10tuoi"))                    # biến thể = cùng người

    def test_step_parents(self):
        """Mẹ kế gọi "dì", cha dượng gọi "dượng", xưng "con" (chủ kênh 03/12/2026); người kể không cần khai ties với mẹ kế."""
        fam = {"vung": "bac", "goi_bo_me": "bố/mẹ", "goc_nhin": "ngôi thứ nhất:Hà",
               "persons": [{"key": "ông_Tùng", "ho_ten": "Nguyễn Quang Tùng", "gioi": "nam", "tuoi": 60},
                           {"key": "bà_Hạnh", "ho_ten": "Trần Thị Hạnh", "gioi": "nữ", "tuoi": 58},
                           {"key": "Trí", "ho_ten": "Nguyễn Hoàng Trí", "gioi": "nam", "tuoi": 32},
                           {"key": "Hà", "ho_ten": "Nguyễn Thùy Hà", "gioi": "nữ", "tuoi": 27},
                           {"key": "Lan", "ho_ten": "Lê Thị Lan", "gioi": "nữ", "tuoi": 50},
                           {"key": "ông_Phúc", "ho_ten": "Phạm Văn Phúc", "gioi": "nam", "tuoi": 55},
                           {"key": "Bảo", "ho_ten": "Lê Gia Bảo", "gioi": "nam", "tuoi": 20}],
               "parents": [{"con": "Hà", "bo": "ông_Tùng", "me": None}, {"con": "Trí", "bo": "ông_Tùng", "me": "bà_Hạnh"},
                           {"con": "Bảo", "bo": None, "me": "Lan"}],
               "marriages": [{"chong": "ông_Tùng", "vo": "bà_Hạnh"}, {"chong": "ông_Phúc", "vo": "Lan"}], "ties": []}
        f = Family.from_bible(bible(fam))
        r = f.relation("Hà", "bà_Hạnh")
        self.assertEqual((r.label, r.address, r.self_term), ("mẹ kế", "dì", "con"))
        r = f.relation("bà_Hạnh", "Hà")
        self.assertEqual((r.address, r.self_term), ("con", "dì"))
        r = f.relation("Bảo", "ông_Phúc")
        self.assertEqual((r.label, r.address, r.self_term), ("cha dượng", "dượng", "con"))
        self.assertEqual(f.relation("ông_Phúc", "Bảo").self_term, "dượng")
        self.assertEqual(f.relation("Trí", "bà_Hạnh").address, "mẹ")                # con ruột vẫn gọi mẹ
        self.assertEqual(f.relation("Hà", "Trí").address, "anh")
        self.assertEqual(f.check_ties(["Hà", "bà_Hạnh", "Trí", "ông_Tùng"]), [])

    def test_bac_region(self):
        fam = copy.deepcopy(FAMILY)
        fam["vung"], fam["goi_bo_me"] = "bac", ""
        f = Family.from_bible(bible(fam))
        self.assertEqual(f.relation("Vy", "Hoa").address, "thím")
        self.assertEqual(f.relation("Vy", "Khải").address, "bố")
        self.assertEqual(f.relation("Mai", "bà_Sen").label, "thông gia")

    def test_family_md(self):
        md = family_md(bible(), "thử")
        self.assertIn("Trịnh Văn Phúc [ông_Phúc]", md)
        self.assertIn("| Vy | Quang | cậu | cậu | cháu |", md)
        self.assertIn("- Đạt", md)


class TreeChecks(unittest.TestCase):
    def errs(self, fam, extra=()):
        return Family.from_bible(bible(fam, extra)).check((CFG.pipeline["rules"].get("kinship") or {}),
                                                          [c["key"] for c in bible(fam, extra)["characters"]])

    def test_clean(self):
        self.assertEqual(self.errs(FAMILY), [])

    def test_mother_in_law_takes_husband_surname(self):
        fam = copy.deepcopy(FAMILY)
        next(p for p in fam["persons"] if p["key"] == "bà_Sen")["ho_ten"] = "Đỗ Thị Sen"
        self.assertTrue(any("bà_Sen" in e and "giữ họ khai sinh" in e for e in self.errs(fam)))

    def test_child_surname_and_ages(self):
        fam = copy.deepcopy(FAMILY)
        next(p for p in fam["persons"] if p["key"] == "Nam")["ho_ten"] = "Trịnh Hoàng Nam"   # con cậu mà mang họ nội
        next(p for p in fam["persons"] if p["key"] == "Vy")["tuoi"] = 33                     # mẹ chỉ hơn 10 tuổi
        fam["marriages"].append({"chong": "ông_Dũng", "vo": "Thảo"})                          # chênh 36, không lý do
        e = " | ".join(self.errs(fam))
        self.assertIn("'Nam' họ Trịnh khác họ bố", e)
        self.assertIn("chỉ hơn con 'Vy'", e)
        self.assertIn("chênh 36 tuổi", e)

    def test_structure(self):
        fam = copy.deepcopy(FAMILY)
        fam["parents"].append({"con": "ông_Phúc", "bo": "Khải"})                              # tổ tiên của chính mình
        fam["parents"].append({"con": "Vy", "bo": "Tâm"})                                     # hai bố
        e = " | ".join(self.errs(fam, [{"key": "Như_Yên", "appearance": "x y z w v u"}]))
        self.assertIn("tổ tiên của chính mình", e)
        self.assertIn("có hai bố", e)
        self.assertIn("'Như_Yên' không có trong cây", e)

    def test_thu_and_double(self):
        fam = copy.deepcopy(FAMILY)
        next(p for p in fam["persons"] if p["key"] == "Tâm")["thu"] = "Hai"
        self.assertTrue(any("thứ trùng" in x for x in self.errs(fam)))
        fam = copy.deepcopy(FAMILY)
        fam["parents"].append({"con": "Mai", "bo": "ông_Lộc", "me": "bà_Hồng"})              # bà nội cũng là bà ngoại
        self.assertTrue(any("vừa là họ nội vừa là họ ngoại" in x or "hai mẹ" in x for x in self.errs(fam)))


class ScriptTerms(unittest.TestCase):
    def test_listener_syntax(self):
        sc = parse("[NỮ:Vy|khóc @Quang] Cậu ơi.\n[NỮ:Vy @Quang] Cậu.\n")
        self.assertFalse(sc.errors)
        e = sc.events[0]
        self.assertEqual((e.key, e.emotion, e.listener, e.text), ("Vy", "khóc", "Quang", "Cậu ơi."))
        self.assertEqual(sc.events[1].emotion, "bình_thường")

    def test_wrong_terms(self):
        for line in ("[NỮ:Vy|bình_thường] Cậu Tâm ơi, con về rồi.",        # chú ↔ cậu
                     "[NỮ:Vy|bình_thường] Thiếm Ngọc khỏe không?",          # mợ ↔ thiếm
                     "[NỮ:Vy|bình_thường] Dì Hạnh đợi con với.",            # cô ↔ dì
                     "[NỮ:Vy|bình_thường] Bác Quang ngồi đi.",              # cậu (anh của mẹ) ↔ bác
                     "[NỮ:Vy|bình_thường] Chú Hai tới rồi.",                # thứ Hai bên ngoại là cậu
                     "[NỮ:Vy|bình_thường] Bác Tâm uống trà.",               # Tâm nhỏ hơn bố → chú
                     "[NỮ:Vy|bình_thường] Cậu Phong đâu rồi?",              # người ngoài cây
                     "[NỮ:Vy|bình_thường] Cậu ơi, con xin lỗi.",            # danh xưng trần, thiếu @
                     "[NỮ:Vy|bình_thường @Tâm] Cậu ơi, con xin lỗi.",       # người nghe là chú
                     "[DẪN] Cậu bước vào, mặt lạnh tanh."):                 # dẫn ngôi thứ ba, danh xưng trần
            with self.subTest(line=line):
                self.assertTrue(kin_errors(line), line)

    def test_right_terms(self):
        body = "\n".join([
            "[NỮ:Vy|bình_thường] Chú Tâm ơi, con về rồi.", "[NỮ:Vy|bình_thường] Mợ Ngọc khỏe không?",
            "[NỮ:Vy|bình_thường] Cô Hạnh đợi con với.", "[NỮ:Vy|bình_thường] Cậu Hai tới rồi.",
            "[NỮ:Vy|bình_thường @Quang] Cậu ơi, con xin lỗi.", "[NAM:Quang|bình_thường @Vy] Cậu không giận con đâu.",
            "[DẪN] Cậu Quang bước vào, mặt lạnh tanh.", "[DẪN] Cậu của Vy không nói gì.",
            "[DẪN] Cô ấy quay đi. Bác sĩ gật đầu. Chú ý: cô gái nhỏ vẫn đứng đó.",
            "[NỮ:Vy|bình_thường @bà_Sen] Má ơi, con mời má ăn cơm.",
        ])
        self.assertEqual([str(i) for i in kin_errors(body)], [])

    def test_third_person_by_listener_role(self):
        """Bố nói với con "về thăm bà nội" = bà nội của người nghe (gọi thay theo vai con) → hợp lệ; lời gọi vẫn phải đúng quan hệ.
        Người lớn đang giận xưng "tao", gọi "mày" với người nhỏ trong nhà → không bị chặn (chủ kênh 03/12/2026)."""
        fam = {"vung": "bac", "goi_bo_me": "bố/mẹ", "goc_nhin": "ngôi thứ nhất:Hà",
               "persons": [{"key": "bà_nội", "ho_ten": "bà nội", "gioi": "nữ", "tuoi": 82, "ho_khai_sinh": "Lê"},
                           {"key": "ông_Tùng", "ho_ten": "Nguyễn Quang Tùng", "gioi": "nam", "tuoi": 60},
                           {"key": "bà_Hạnh", "ho_ten": "Trần Thị Hạnh", "gioi": "nữ", "tuoi": 58},
                           {"key": "Hà", "ho_ten": "Nguyễn Thùy Hà", "gioi": "nữ", "tuoi": 27}],
               "parents": [{"con": "ông_Tùng", "bo": None, "me": "bà_nội"}, {"con": "Hà", "bo": "ông_Tùng", "me": None}],
               "marriages": [{"chong": "ông_Tùng", "vo": "bà_Hạnh"}], "ties": []}
        b = {"family": fam, "characters": []}
        ok = "\n".join(["[NAM:ông_Tùng|bình_thường @Hà] Hà à, bố đưa con về quê thăm bà nội nhé.",
                        "[DẪN] Bố đưa tôi về tận nhà bà nội ở quê.",
                        "[NỮ:bà_Hạnh|giận @Hà] Tao nói cho mày biết, còn để người ta bắt nạt thì tao đánh mày trước.",
                        "[NAM:ông_Tùng|giận @Hà] Tao mới là bố đẻ của mày!"])
        self.assertEqual([str(i) for i in kin_errors(ok, b)], [])
        self.assertTrue(kin_errors("[NAM:ông_Tùng|bình_thường @Hà] Bà nội ơi, con về rồi.", b))   # lời gọi sai người nghe

    def test_first_person_narration(self):
        fam = copy.deepcopy(FAMILY)
        fam["goc_nhin"] = "ngôi thứ nhất:Vy"
        self.assertEqual(kin_errors("[DẪN] Cậu bước vào, mặt lạnh tanh.", bible(fam)), [])
        self.assertTrue(kin_errors("[DẪN] Bác Quang bước vào.", bible(fam)))

    def test_husband_narrator_may_call_wife_co_ay(self):
        """Chồng kể về vợ "cô ấy" hợp lệ như vợ kể về chồng "anh ấy" (Số 16); đại từ khác vẫn bắt."""
        fam = {"vung": "bac", "goi_bo_me": "bố/mẹ", "goc_nhin": "ngôi thứ nhất:Phúc",
               "persons": [{"key": "Phúc", "ho_ten": "Lê Văn Phúc", "gioi": "nam", "tuoi": 31},
                           {"key": "Tài", "ho_ten": "Lê Hoàng Tài", "gioi": "nam", "tuoi": 34},
                           {"key": "Yến", "ho_ten": "Nguyễn Thị Yến", "gioi": "nữ", "tuoi": 30}],
               "parents": [], "marriages": [{"chong": "Phúc", "vo": "Yến"}],
               "ties": [{"a": "Phúc", "b": "Tài", "quan_he": ["lạ"]}]}

        def errs(pro):
            text = f"[PART:1]\n[BEAT:1]\n[SCENE:villa_living]\n[DẪN] Yến cầm tờ hóa đơn lên. {pro} ấy không nhìn tôi.\n"
            rep = lint(parse(text), CFG, {"family": fam, "characters": [{"key": k, "name": k} for k in ("Phúc", "Tài", "Yến")]}, index=1)
            return [str(i) for i in rep.issues if i.rule == "xưng_hô" and "ngôi thứ nhất gọi" in i.message]
        self.assertEqual(errs("Cô"), [])
        self.assertTrue(errs("Dì"))

    def test_legacy_shot_tag_removed(self):
        """[SHOT] của hướng hình cũ: lỗi cú pháp chặn (tag đã bỏ)."""
        text = "[PART:1]\n[BEAT:1]\n[SCENE:villa_living]\n[SHOT: toàn | Vy | Cô bé đạp xe trên đường đất | ]\n[DẪN] x.\n"
        rep = lint(parse(text), CFG, bible(), index=1)
        self.assertTrue(any(i.rule == "cú_pháp" and "đã bỏ" in i.message for i in rep.errors))


if __name__ == "__main__":
    unittest.main()


class SouthernOrdinals(unittest.TestCase):
    """Chủ kênh 18/12/2026: thứ trong nhà theo vợ / chồng, gọi theo con, nhắc người thứ ba theo vai người nói."""

    def test_wife_takes_husband_ordinal(self):
        self.assertEqual(kin_errors("[NỮ:Vy|bình_thường @Mai] Má ơi, thím Ba Hoa mới gọi con."), [])
        self.assertTrue(kin_errors("[NỮ:Vy|bình_thường @Mai] Má ơi, thím Tư gọi con."))      # không ai mang thứ Tư phía chú

    def test_non_kin_ordinal_via_ties(self):
        """Ông bán mít thứ Tư (không họ hàng), ties: Vy gọi 'chú' → "chú Tư" hợp lệ (Số 2, 27/12: bị chặn nhầm)."""
        import copy
        fam = copy.deepcopy(FAMILY)
        fam["persons"].append(P("ông_Thành", "Trần Văn Thành", "nam", 68, "Tư"))
        fam["ties"] = [{"a": "Vy", "b": "ông_Thành", "quan_he": ["thân"], "a_goi_b": "chú", "a_xung": "cháu", "b_goi_a": "cháu", "b_xung": "chú"},
                       {"a": "Khải", "b": "ông_Thành", "quan_he": ["thân"], "a_goi_b": "chú", "a_xung": "cháu", "b_goi_a": "cháu", "b_xung": "chú"}]
        b = bible(fam)
        self.assertEqual(kin_errors("[NỮ:Vy|bình_thường @Khải] Ba ơi, chú Tư Thành mới tới.", b), [])
        self.assertTrue(kin_errors("[NỮ:Vy|bình_thường @Khải] Ba ơi, chú Sáu mới tới.", b))     # không ai thứ Sáu

    def test_narration_chu_ay_after_ordinal_mention(self):
        """Người kể Thảo (chồng Nam, không có chú ruột). "Chú Tư nhìn theo… chú ấy" = ông_Thành (thứ Tư), không phải chồng (Số 2)."""
        import copy
        fam = copy.deepcopy(FAMILY)
        fam["goc_nhin"] = "ngôi thứ nhất:Thảo"
        fam["marriages"].append({"chong": "Nam", "vo": "Thảo"})
        fam["persons"].append(P("ông_Thành", "Trần Văn Thành", "nam", 68, "Tư"))
        fam["ties"] = [{"a": "Thảo", "b": "ông_Thành", "quan_he": ["thân"], "a_goi_b": "chú", "a_xung": "cháu", "b_goi_a": "cháu", "b_xung": "chú"},
                       {"a": "Nam", "b": "ông_Thành", "quan_he": ["thân"], "a_goi_b": "chú", "a_xung": "cháu", "b_goi_a": "cháu", "b_xung": "chú"}]
        body = ("[NAM:Nam|bình_thường @ông_Thành] Chú Tư, cháu ra cân liền nghen chú.\n"
                "[DẪN] Chú Tư nhìn theo, gãi đầu.\n[DẪN] Tôi không hiểu chú ấy định nói gì.")
        rep = lint(parse("[PART:1]\n[BEAT:1]\n[SCENE:villa_living]\n" + body + "\n"), CFG, bible(fam), index=1)
        self.assertEqual([i.message for i in rep.issues if i.rule == "xưng_hô" and "là \"chú\"" in i.message], [])

    def test_call_by_child(self):
        self.assertEqual(kin_errors("[NỮ:Mai|bình_thường @Khải] Anh, chú Ba nói mai qua."), [])     # vợ gọi em chồng theo con
        self.assertEqual(kin_errors("[NAM:Khải|bình_thường @Mai] Em, chú Ba nói mai qua."), [])     # anh gọi em trai theo con

    def test_third_person_by_speaker_role(self):
        self.assertEqual(kin_errors("[NỮ:Vy|bình_thường @Khải] Ba để chú lo chuyện đó đi ba."), [])

    def test_anaphora_and_quoted_words(self):
        self.assertEqual(kin_errors("[NỮ:Vy|giận @Khải] Chú Ba lo tiền nhà mình, chú đi hỏi khắp nơi rồi ba."), [])
        self.assertEqual(kin_errors('[NAM:Khải|lạnh_lùng @Tâm] "Để chú lo, chú quen giám đốc."'), [])
        self.assertTrue(kin_errors("[NỮ:Vy|giận @Khải] Chú ơi, con xin."))                # gọi người nghe sai vẫn bắt
