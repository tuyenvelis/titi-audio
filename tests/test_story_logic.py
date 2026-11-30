"""Giới thiệu nhân vật, sổ tiền, xưng hô ngoài gia đình, âm thanh (ENV/SFX), lỗi chặn từ LLM — trên kịch bản thật của lần chạy
thử 10 phút (tests/fixtures/full10: chủ kênh chê "vô lý, không rõ ai là ai, tiền sai"). Không gọi LLM."""
import copy
import json
import unittest
from pathlib import Path

from titi import config as C
from titi.autofix import autofix
from titi.kinship import Family
from titi.lint import lint, logic_blocking_issues, qa_blocking_issues, sfx_allowed
from titi.money import check as money_check, find_amounts, words_to_amount
from titi.script import parse

FX = Path(__file__).parent / "fixtures" / "full10"
SCRIPT = (FX / "script.txt").read_text(encoding="utf-8")
OLD = json.loads((FX / "bible.json").read_text(encoding="utf-8"))
CFG = C.load()

INTRO = {
    "Vy": ("trưởng phòng thẩm định", "Tôi là Phạm Ngọc Vy, trưởng phòng thẩm định của Trịnh Gia Land."),
    "Khải_Minh": ("tổng giám đốc", "Trịnh Khải Minh là tổng giám đốc Trịnh Gia Land, sếp trực tiếp của tôi."),
    "Vũ_Bảo": ("trợ lý riêng", "Vũ Bảo là trợ lý riêng của Khải Minh."),
    "Hạnh": ("luật sư riêng", "Chị Đặng Thu Hạnh là luật sư riêng tôi thuê khi bị dọa kiện."),
    "Khang": ("kỹ thuật viên", "Khang là kỹ thuật viên phòng công nghệ thông tin, làm cùng tầng với tôi."),
    "ông_Tâm": ("ba tôi", "Ba tôi, ông Phạm Văn Tâm, sống một mình ở Cần Thơ."),
    "ông_Phúc": ("chủ tịch", "Ông Trịnh Văn Phúc là chủ tịch tập đoàn, ba của Khải Minh."),
    "Thanh_Hà": ("em gái", "Vũ Thanh Hà là em gái Vũ Bảo."),
}


def new_bible() -> dict:
    """Bible cũ + các trường mới (intro, role_short, money, family.ties) — như R1 bây giờ phải xuất."""
    b = copy.deepcopy(OLD)
    for c in b["characters"]:
        c["role_short"], c["intro"] = INTRO[c["key"]]
    b["money"] = {
        "people": [{"key": "Vy", "job": "trưởng phòng thẩm định", "monthly_income": 45000000, "savings_start": 1700000000}],
        "entries": [{"id": "M1", "beat": 4, "amount": 600000000, "from": "ngân hàng", "to": "Vy", "purpose": "vay mua đồng hồ"},
                    {"id": "M2", "beat": 4, "amount": 2300000000, "from": "Vy", "to": "cửa hàng", "purpose": "mua đồng hồ"}],
        "facts": [],
    }
    b["family"]["ties"] = [
        {"a": "Vy", "b": "Khang", "quan_he": ["đồng_nghiệp"]},
        {"a": "Vy", "b": "Hạnh", "quan_he": ["lạ"]},
        {"a": "Khải_Minh", "b": "Vy", "quan_he": ["cấp_trên", "người_yêu", "đối_đầu"]},
        {"a": "Vy", "b": "Vũ_Bảo", "quan_he": ["đối_đầu"], "b_goi_a": ["chị", "cô"], "b_xung": ["tôi", "em"]},
        {"a": "Vy", "b": "Thanh_Hà", "quan_he": ["lạ"]},
        {"a": "Vy", "b": "ông_Phúc", "quan_he": ["cấp_dưới"]},
        {"a": "Khang", "b": "ông_Phúc", "quan_he": ["cấp_dưới"]},
    ]
    return b


def errs(text: str, b: dict, rule: str | None = None):
    rep = lint(parse(text), CFG, b, index=1)
    return [i for i in rep.errors if rule is None or i.rule == rule]


def line_of(text: str, n: int) -> str:
    return text.splitlines()[n - 1]


class Money(unittest.TestCase):
    def test_words(self):
        for w, v in {"hai tỷ ba": 2_300_000_000, "một tỷ bảy trăm triệu": 1_700_000_000, "sáu trăm triệu": 600_000_000,
                     "hai tỷ rưỡi": 2_500_000_000, "nửa tỷ": 500_000_000, "mười hai tỷ": 12_000_000_000,
                     "bốn mươi lăm triệu": 45_000_000, "ba trăm năm mươi nghìn": 350_000, "một triệu hai trăm": 1_200_000}.items():
            self.assertEqual(words_to_amount(w), v, w)

    def test_find(self):
        self.assertEqual(find_amounts("Chiếc đồng hồ hai tỷ ba đang nằm trên cổ tay anh ta."), [("hai tỷ ba", 2_300_000_000)])
        self.assertEqual(find_amounts("Mười hai tỷ đồng, con số in đậm."), [("mười hai tỷ", 12_000_000_000)])
        self.assertEqual(find_amounts("hai tỷ ba trăm triệu năm ngoái")[0][1], 2_300_000_000)
        self.assertEqual(find_amounts("Lương bốn mươi lăm triệu một tháng.")[0][1], 45_000_000)
        self.assertEqual(find_amounts("Ba trăm khách im bặt sau mười lăm năm. Hàng nghìn người."), [])

    def test_ledger_unrealistic_and_unlisted(self):
        b = new_bible()
        led = money_check(b, {"max_savings_months": 36})
        self.assertTrue(any("tiết kiệm ban đầu" in e for e in led), led)          # 1,7 tỷ tiết kiệm với lương 45 triệu
        e = errs(SCRIPT, b, "tiền")
        self.assertTrue(any("mười hai tỷ" in i.message for i in e), e)           # 12 tỷ bồi thường không có cơ sở trong sổ
        self.assertFalse(any(i.message.startswith('"hai tỷ ba"') for i in e))   # giá đồng hồ có trong sổ

    def test_negative_balance(self):
        b = new_bible()
        b["money"]["people"][0]["savings_start"] = 1_000_000_000
        led = money_check(b, {})
        self.assertTrue(any("số dư âm" in e for e in led), led)

    def test_words_mismatch(self):
        b = new_bible()
        b["money"]["entries"][0]["words"] = "năm trăm triệu"
        self.assertTrue(any("≠ amount" in e for e in money_check(b, {})))


class Intro(unittest.TestCase):
    def test_full10_unintroduced(self):
        b = new_bible()
        e = errs(SCRIPT, b, "giới_thiệu")
        who = {i.message.split("'")[1]: i.lineno for i in e}
        self.assertIn("Vũ_Bảo", who)                  # "Vũ Bảo đứng bên cạnh, cười khẩy." — không vai
        self.assertEqual(who["Vũ_Bảo"], 35)
        self.assertIn("ông_Tâm", who)                 # "bác Tâm" do Bảo nhắc trước khi người kể giới thiệu ba
        self.assertIn("Vy", who)                      # người kể chưa từng nói mình là ai trước khi bị gọi tên
        self.assertIn("Khang", who)                   # "Tôi gọi Khang bên phòng…" — không nói vai kỹ thuật viên
        self.assertIn("Khải_Minh", who)               # vai chỉ có trong thoại, lời dẫn không giới thiệu
        self.assertIn("Hạnh", who)                    # "văn phòng luật sư Hạnh" — không nói ai thuê
        self.assertNotIn("Thanh_Hà", who)             # không được nhắc → không bắt

    def test_autofix_inserts_intro(self):
        b = new_bible()
        new, done = autofix(CFG, b, SCRIPT, 1)
        self.assertFalse(errs(new, b, "giới_thiệu"), done)
        self.assertIn("[DẪN] Vũ Bảo là trợ lý riêng của Khải Minh.\n[DẪN] Vũ Bảo đứng bên cạnh, cười khẩy.", new)
        self.assertIn("[DẪN] Ba tôi, ông Phạm Văn Tâm, sống một mình ở Cần Thơ.", new)

    def test_intro_ok_when_narrated(self):
        b = new_bible()
        t = SCRIPT.replace("[DẪN] Vũ Bảo đứng bên cạnh, cười khẩy.",
                           "[DẪN] Vũ Bảo, trợ lý riêng của anh ta, đứng bên cạnh, cười khẩy.")
        self.assertNotIn("Vũ_Bảo", " ".join(i.message for i in errs(t, b, "giới_thiệu")))

    def test_old_bible_not_checked(self):
        self.assertFalse(errs(SCRIPT, OLD, "giới_thiệu"))
        self.assertFalse(errs(SCRIPT, OLD, "tiền"))
        self.assertFalse(errs(SCRIPT, OLD, "xưng_hô"))

    def test_compound_not_name(self):
        from titi.lint import mentions, name_index
        b = new_bible()
        self.assertEqual(mentions("Bảo vệ tòa nhà mở cửa.", name_index(b)), [])
        self.assertEqual([k for _, _, k in mentions("Bảo mở cửa.", name_index(b))], ["Vũ_Bảo"])


class Address(unittest.TestCase):
    def test_table(self):
        fam = Family.from_bible(new_bible())
        a = fam.address("Vy", "Khang")
        self.assertEqual((a["calls"], a["self"]), (["em"], ["chị"]))
        self.assertIn("cậu", a["narr"])
        self.assertNotIn("anh", a["narr"])
        k = fam.address("Khang", "Vy")
        self.assertEqual((k["calls"], k["self"]), (["chị"], ["em"]))
        m = fam.address("Khải_Minh", "Vy")
        self.assertEqual(set(m["calls"]), {"em", "cô"})
        self.assertEqual(set(m["self"]), {"anh", "tôi"})
        self.assertIn("Vy ↔ Khang", fam.ties_text())

    def test_full10_errors(self):
        b = new_bible()
        e = errs(SCRIPT, b, "xưng_hô")
        msgs = {i.lineno: i.message for i in e}
        self.assertIn(225, msgs)                         # "Khang, gửi tôi bản ghi" — đồng nghiệp đang chị/em
        self.assertIn("tôi", msgs[225])
        self.assertIn(252, msgs)                         # lời dẫn "Anh xoay màn hình" — Khang nhỏ tuổi hơn người kể
        self.assertIn("đại từ trần", msgs[252])

    def test_autofix_address(self):
        b = new_bible()
        new, _ = autofix(CFG, b, SCRIPT, 1)
        self.assertIn("[NỮ:Vy|thì_thầm] Khang, gửi chị bản ghi cài đặt nhé.", new)
        self.assertIn("[DẪN] Khang xoay màn hình về phía tôi.", new)

    def test_narrator_wrong_pronoun(self):
        b = new_bible()
        t = SCRIPT.replace("[DẪN] Anh xoay màn hình về phía tôi.", "[DẪN] Anh ấy xoay màn hình về phía tôi.")
        e = [i for i in errs(t, b, "xưng_hô") if i.lineno == 252]
        self.assertTrue(e and "cậu ấy" in e[0].message, e)
        new, _ = autofix(CFG, b, t, 1)
        self.assertIn("[DẪN] Cậu ấy xoay màn hình về phía tôi.", new)

    def test_missing_pov_tie(self):
        b = new_bible()
        b["family"]["ties"] = [t for t in b["family"]["ties"] if t["b"] != "Hạnh"]
        self.assertTrue(any("Hạnh" in i.message and "thiếu quan hệ" in i.message for i in errs(SCRIPT, b, "xưng_hô")))


class Sound(unittest.TestCase):
    def test_env_and_nondiegetic(self):
        b = new_bible()
        env = errs(SCRIPT, b, "mã_env")
        self.assertEqual(len(env), sum(1 for l in SCRIPT.splitlines() if l.startswith("[ENV:")))
        bad = {i.message.split("'")[1] for i in errs(SCRIPT, b, "mã_sfx")}
        self.assertTrue({"heartbeat", "sting", "reveal_boom"} <= bad, bad)
        self.assertFalse(bad & set(sfx_allowed(CFG)))
        self.assertNotIn("sting", sfx_allowed(CFG))
        self.assertIn("door_open", sfx_allowed(CFG))

    def test_meaningless_sfx(self):
        t = "[PART:1]\n[BEAT:1]\n[SCENE:office_open]\n[DẪN] Tôi ngồi xuống bàn.\n[SFX:door_open]\n[DẪN] Không ai nói gì.\n"
        self.assertTrue(errs(t, {}, "sfx_nghĩa"))
        ok = t.replace("Tôi ngồi xuống bàn.", "Cửa phòng bật mở.")
        self.assertFalse(errs(ok, {}, "sfx_nghĩa"))

    def test_autofix_removes(self):
        b = new_bible()
        new, _ = autofix(CFG, b, SCRIPT, 1)
        self.assertNotIn("[ENV:", new)
        for code in ("heartbeat", "sting", "reveal_boom"):
            self.assertNotIn(f"[SFX:{code}]", new)
        self.assertFalse(errs(new, b, "mã_env") + errs(new, b, "mã_sfx") + errs(new, b, "sfx_nghĩa"))


class LlmBlocking(unittest.TestCase):
    def test_qa_and_logic(self):
        qa = {"pass": False, "issues": [{"check": "causality", "beat": 3, "severity": "high", "problem": "x"},
                                        {"check": "pacing", "beat": 4, "severity": "high", "problem": "y"},
                                        {"check": "characters", "beat": 5, "severity": "medium", "problem": "z"}]}
        self.assertEqual([i["beat"] for i in qa_blocking_issues(CFG, qa)], [3])
        self.assertEqual(qa_blocking_issues(CFG, {**qa, "pass": True}), [])
        lg = {"issues": [{"severity": "high", "beat": 9}, {"severity": "low", "beat": 2}]}
        self.assertEqual(len(logic_blocking_issues(lg)), 1)

    def test_gate_reads_only_current_script(self):
        import tempfile
        from titi.lint import llm_blocking
        from titi.util import sha1, write_json

        class St:
            def __init__(self, d):
                self.d = Path(d)

            def p(self, *a):
                return self.d.joinpath(*a)

        with tempfile.TemporaryDirectory() as d:
            st = St(d)
            write_json(st.p("logic_llm.json"), {"script_sha": sha1(SCRIPT), "issues": [{"severity": "high", "beat": 7, "problem": "p"}]})
            write_json(st.p("qa_llm.json"), {"script_sha": "khác", "pass": False,
                                             "issues": [{"check": "causality", "severity": "high", "beat": 1, "problem": "q"}]})
            got = llm_blocking(CFG, st, SCRIPT)
            self.assertEqual([i.rule for i in got], ["logic"])
            self.assertEqual(llm_blocking(CFG, st, SCRIPT + "\n[DẪN] sửa tay.\n"), [])


class BibleProblems(unittest.TestCase):
    def test_codes(self):
        from titi.remake import bible_problems
        b = new_bible()
        p = bible_problems(CFG, b)
        self.assertTrue(any("tiết kiệm" in x for x in p))
        b["characters"][2]["intro"] = "Anh ta lo việc vặt."
        p = bible_problems(CFG, b)
        self.assertTrue(any("Vũ_Bảo" in x and "role_short" in x for x in p), p)
        self.assertTrue(any("Vũ_Bảo" in x and "tên" in x for x in p), p)

    def test_prompt_tables(self):
        from titi.remake import intro_table, money_table, sfx_codes_text
        b = new_bible()
        t = intro_table(b, "[DẪN] Vũ Bảo là trợ lý riêng của Khải Minh.\n[NAM:Khang|bình_thường] Chị Vy.\n")
        self.assertNotIn("Vũ_Bảo (", t)
        self.assertNotIn("- Khang (", t)
        self.assertIn("ông_Tâm", t)
        self.assertIn("hai tỷ ba trăm triệu", money_table({**b, "money": {**b["money"], "entries": [
            {**b["money"]["entries"][1], "words": "hai tỷ ba trăm triệu"}]}}))
        self.assertNotIn("sting", sfx_codes_text(CFG))


if __name__ == "__main__":
    unittest.main()
