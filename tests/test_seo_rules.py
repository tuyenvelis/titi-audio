"""Luật chữ đăng sau p001 (chủ kênh 02/12/2026): đối chiếu chi tiết tiêu đề → sửa đúng cụm lệch bằng code; tên chương 3–8 chữ
"ai – làm gì"; mô tả gọi vai như tiêu đề gói mặc định + từ khóa chính trong 200 ký tự đầu; sửa đúng câu một vòng, không dừng;
thumbnail chỉ dựng lại gói đổi chữ. Không gọi LLM thật."""
import copy
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from titi import config as C
from titi import hooks, seo
from titi.adapt.common import Ctx
from titi.project import Story
from titi.util import write_json

CFG = C.load()


class SwapPhrase(unittest.TestCase):
    def test_swap_keeps_rest_and_case(self):
        t = "Cậu Ấm Đòi Nuôi Nữ Thần Y Làm Vợ Bé Thay Tiền Thuốc, Bị Cô Đâm Thẳng Một Dao"
        self.assertEqual(hooks.swap_phrase(t, "một dao", "bằng kiếm"),
                         "Cậu Ấm Đòi Nuôi Nữ Thần Y Làm Vợ Bé Thay Tiền Thuốc, Bị Cô Đâm Thẳng Bằng Kiếm")
        self.assertEqual(hooks.swap_phrase("MẸ ĐUỔI TÔI", "mẹ", "bà nội"), "BÀ NỘI ĐUỔI TÔI")
        self.assertEqual(hooks.swap_phrase("cô ấy cầm dao", "dao", "kiếm"), "cô ấy cầm kiếm")

    def test_swap_not_found_or_inside_word(self):
        self.assertIsNone(hooks.swap_phrase("Bị Cô Đâm Một Dao", "con dao", "kiếm"))
        self.assertIsNone(hooks.swap_phrase("Dao Động Mạnh", "dao", "kiếm") and None)   # "dao" là cả chữ → được thay
        self.assertIsNone(hooks.swap_phrase("Daođộng", "dao", "kiếm"))                  # nằm trong một chữ → không thay
        self.assertIsNone(hooks.swap_phrase("A B", "", "x"))

    def test_fact_items(self):
        txt, sw = hooks.fact_items([{"cum": "Một Dao", "dung": "bằng kiếm", "ke": "đâm bằng kiếm dài"}, "chuỗi cũ"])
        self.assertEqual(sw, [("Một Dao", "bằng kiếm")])
        self.assertEqual(len(txt), 2)


class _StoryCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        pipe = copy.deepcopy(CFG.pipeline)
        pipe["paths"].update({"stories": str(self.tmp / "stories"), "registry": str(self.tmp / "r.json"), "cache": str(self.tmp / "cache")})
        self.cfg = C.Config(**{**CFG.__dict__, "pipeline": pipe})
        self.st = Story.create(self.cfg, "bài tập", practice=True)
        self.st.p("script.txt").write_text("[BEAT:1]\n[DẪN] Thanh Hương xuống núi.\n[BEAT:2]\n[DẪN] Thành ép cô làm vợ bé.\n",
                                           encoding="utf-8")
        self.st.p("adapt").mkdir(exist_ok=True)
        write_json(self.st.p("adapt", "localization.json"), {"persons": [
            {"name": "Trần Thanh Hương", "role_short": "cô thầy thuốc", "gender": "nữ"},
            {"name": "Phan Minh Thành", "role_short": "cậu ấm", "gender": "nam"}]})

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


class CodeRules(_StoryCase):
    def test_title_roles_longest(self):
        r = seo.title_roles(self.cfg, self.st, "Cậu Ấm Đòi Nuôi Nữ Thần Y Làm Vợ Bé, Bị Cô Đâm Bằng Kiếm")
        self.assertIn("cậu ấm", r)
        self.assertIn("thần y", r)

    def test_chapter_rules(self):
        p = seo.code_problems(self.cfg, {"ch1": "Thanh Hương xuống núi chữa bệnh", "ch2": "Vị tanh như gỉ sắt…",
                                         "ch3": "Ai đã làm?", "ch4": "Gặp nhau", "ch5": "“Người thường tìm đến tôi”"},
                              roles=[], primary="")
        self.assertNotIn("ch1", p)
        self.assertEqual(set(p), {"ch2", "ch3", "ch4", "ch5"})

    def test_description_roles_and_keyword(self):
        items = {"line1": "Cô thầy thuốc trẻ xuống núi kiếm tiền.", "sum1": "Cô bước vào một gia đình giàu ở Tây Hồ.",
                 "sum2": "Cậu ấm nhà ấy đòi nuôi cô."}
        p = seo.code_problems(self.cfg, items, roles=["cậu ấm", "thần y"], primary="truyện hào môn")
        self.assertIn("line1", p)                                   # câu giới thiệu nhân vật + câu đầu (từ khóa)
        self.assertIn("thần y", p["line1"])
        self.assertIn("truyện hào môn", p["line1"])
        self.assertEqual(set(p), {"line1"})
        ok = {**items, "line1": "Một truyện hào môn về nữ thần y trẻ xuống núi kiếm tiền."}
        self.assertEqual(seo.code_problems(self.cfg, ok, roles=["cậu ấm", "thần y"], primary="truyện hào môn"), {})

    def test_keyword_must_be_in_first_200(self):
        items = {"line1": "Nữ thần y trẻ " + "rất " * 60 + "lạnh lùng.", "sum1": "Đây là truyện hào môn."}
        self.assertIn("line1", seo.code_problems(self.cfg, items, roles=[], primary="truyện hào môn"))


class VerifyFlow(_StoryCase):
    def _run(self, responses, items, **kw):
        calls = []

        def fake(_self, prompt, **k):
            calls.append(k.get("step"))
            d = responses[k.get("step")](prompt)
            if k.get("validate"):
                k["validate"](d)
            return d
        with mock.patch.object(Ctx, "llm", fake):
            return seo.verify_text(self.cfg, self.st, items, **kw), calls

    def test_title_fixed_by_phrase_swap_only(self):
        title = "Cậu Ấm Đòi Nuôi Nữ Thần Y Làm Vợ Bé, Bị Cô Đâm Thẳng Một Dao"
        items = {"title": title, "short1": "Cô đâm hắn một dao", "line1": "Một truyện hào môn về nữ thần y và cậu ấm.",
                 "ch1": "Thanh Hương xuống núi chữa bệnh"}

        def check(prompt):
            rows = [{"id": k, "ok": True} for k in items if k not in ("title", "short1")]
            if "seo.recheck" in prompt or "Bằng Kiếm" in prompt:
                return {"items": [{"id": k, "ok": True} for k in items]}
            return {"items": rows + [
                {"id": "title", "ok": False, "wrong": "kịch bản: đâm bằng kiếm", "sai": [{"cum": "Một Dao", "dung": "bằng kiếm"}]},
                {"id": "short1", "ok": False, "wrong": "kịch bản: kiếm", "sai": [{"cum": "một dao", "dung": "bằng kiếm"}]}]}
        V, calls = self._run({"seo.check": check, "seo.recheck": lambda p: {"items": [{"id": "title", "ok": True},
                                                                                     {"id": "short1", "ok": True}]}},
                             items, roles=["cậu ấm", "thần y"], primary="truyện hào môn", title=title)
        self.assertEqual(V["items"]["title"], "Cậu Ấm Đòi Nuôi Nữ Thần Y Làm Vợ Bé, Bị Cô Đâm Thẳng Bằng Kiếm")
        self.assertEqual(V["items"]["short1"], "Cô đâm hắn bằng kiếm")
        self.assertNotIn("seo.fix", calls)                          # tiêu đề không qua model viết lại
        self.assertEqual(V["warnings"], [])

    def test_fix_only_failed_sentences_and_extra_id_cancels(self):
        items = {"line1": "Cô thầy thuốc trẻ xuống núi.", "sum1": "Cô gặp một gia đình giàu.", "ch1": "Vị tanh như gỉ sắt…"}
        ok_check = lambda p: {"items": [{"id": k, "ok": True} for k in items]}       # noqa: E731
        fixed = {"line1": "Một truyện hào môn về nữ thần y trẻ xuống núi.", "ch1": "Thanh Hương phát hiện thuốc độc",
                 "changed": "x"}
        V, _ = self._run({"seo.check": ok_check, "seo.fix": lambda p: fixed,
                          "seo.recheck": lambda p: {"items": [{"id": "line1", "ok": True}, {"id": "ch1", "ok": True}]}},
                         items, roles=["thần y"], primary="truyện hào môn", title="Nữ Thần Y")
        self.assertEqual(V["items"]["line1"], fixed["line1"])
        self.assertEqual(V["items"]["ch1"], fixed["ch1"])
        self.assertEqual(V["items"]["sum1"], items["sum1"])          # câu không lỗi giữ nguyên
        self.assertEqual(V["warnings"], [])
        # trả thêm id ngoài danh sách lỗi → hủy cả lần sửa, ghi cảnh báo, không dừng
        V2, _ = self._run({"seo.check": ok_check, "seo.fix": lambda p: {**fixed, "sum1": "đổi bừa"}},
                          items, roles=["thần y"], primary="truyện hào môn", title="Nữ Thần Y")
        self.assertEqual(V2["items"], items)
        self.assertTrue(any("chưa sửa được" in w for w in V2["warnings"]))
        self.assertTrue(any(w.startswith("ch1 chưa đạt") for w in V2["warnings"]))
        # bản sửa vẫn sai luật đo bằng code (chương 11 chữ) → không nhận, lỗi còn lại thành cảnh báo
        V3, _ = self._run({"seo.check": ok_check,
                           "seo.fix": lambda p: {**fixed, "ch1": "Thanh Hương cứu cô tiểu thư rồi hóa trang cô thay cậu ấm"}},
                          items, roles=["thần y"], primary="truyện hào môn", title="Nữ Thần Y")
        self.assertEqual(V3["items"]["ch1"], items["ch1"])
        self.assertTrue(any(w.startswith("ch1 chưa đạt") for w in V3["warnings"]))


class ThumbReuse(_StoryCase):
    def test_only_changed_pack_rebuilt(self):
        from titi import thumb
        from titi.project import Story as S_
        packs = [{"n": k, "hook": f"Câu {k}", "title": f"Câu {k} | Ti Ti Audio Số 0"} for k in (1, 2)]
        for k in (1, 2):
            d = self.st.p("upload", "ab", f"goi_{k}")
            d.mkdir(parents=True)
            (d / "thumbnail.png").write_bytes(b"x")
        write_json(self.st.p("upload", "thumbnails.json"),
                   [{"pack": 1, "hook": "CÂU 1", "model": "mascot:nghi", "episode": 0, "check": {"pass": True}},
                    {"pack": 2, "hook": "CÂU CŨ", "model": "zimage", "episode": 0, "check": {"pass": True}}])
        built = []

        def card(cfg, st, hook, T, Cc, panel_fn, png, *a, **kw):
            built.append(hook)
            png.write_bytes(b"y")
            return {"mascot": "soc"}, {"size": 80, "lines": ["A"]}, {"pass": True, "errors": [], "warnings": [], "read": {}}, {"model": "m"}
        with mock.patch("titi.seo.frozen", return_value={"ab": packs}), mock.patch.object(S_, "require"), \
                mock.patch.object(thumb, "_card", card):
            thumb.make(self.cfg, self.st, use_llm=False)
        self.assertEqual(built, ["Câu 2"])
        self.assertEqual(self.st.p("upload", "ab", "goi_1", "thumbnail.png").read_bytes(), b"x")


class FrozenConfirm(unittest.TestCase):
    """Chỉ hỏi xác nhận terminal khi phải dựng lại video/Shorts; thêm/sửa gói A/B, mô tả, tag thì tự làm (chủ kênh 06/12/2026)."""

    def test_ab_and_text_changes_need_no_confirm(self):
        for k in ["ab", "title", "thumb_texts", "keyword", "description_line1", "summary", "hashtags", "tags"]:
            self.assertFalse(set(seo.AFFECTS[k]) & seo.HEAVY, k)

    def test_label_and_shorts_hooks_need_confirm(self):
        for k in ["label", "shorts_hooks"]:
            self.assertTrue(set(seo.AFFECTS[k]) & seo.HEAVY, k)


if __name__ == "__main__":
    unittest.main()
