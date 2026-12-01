"""Sửa theo id câu: chỉ câu trong danh sách lỗi được đổi; chèn câu mới không đổi câu cũ."""
import unittest

from titi.adapt.linefix import LineFixError, apply_fixes, insert_lines, verify_only_changed

L = ["[BEAT:1]", "[DẪN] Một.", "[DẪN] Hai.", "[DẪN] Ba.", "[DẪN] Bốn."]


class LineFix(unittest.TestCase):
    def test_only_listed_ids_change(self):
        out, where = apply_fixes(L, {3: "[DẪN] Hai sửa.\n[DẪN] Hai thêm vế."}, {3})
        self.assertEqual(out, ["[BEAT:1]", "[DẪN] Một.", "[DẪN] Hai sửa.", "[DẪN] Hai thêm vế.", "[DẪN] Ba.", "[DẪN] Bốn."])
        self.assertEqual(where[4], [5])

    def test_fix_outside_list_is_rejected(self):
        with self.assertRaises(LineFixError):
            apply_fixes(L, {3: "[DẪN] x.", 4: "[DẪN] y."}, {3})
        with self.assertRaises(LineFixError):
            apply_fixes(L, {3: "  "}, {3})

    def test_verify_detects_silent_change(self):
        after = list(L)
        after[1] = "[DẪN] Một khác."
        with self.assertRaises(LineFixError):
            verify_only_changed(L, after, {i: [i] for i in range(1, 6)}, {3})

    def test_insert_keeps_old_lines(self):
        out = insert_lines(L, {1: ["[DẪN] Hook."], 4: ["[DẪN] Treo.", "[AD_BREAK]"], 6: ["[DẪN] Hết."]})
        self.assertEqual(out[0], "[DẪN] Hook.")
        self.assertEqual(out[4:6], ["[DẪN] Treo.", "[AD_BREAK]"])
        self.assertEqual(out[-1], "[DẪN] Hết.")
        self.assertEqual([x for x in out if x not in ("[DẪN] Hook.", "[DẪN] Treo.", "[AD_BREAK]", "[DẪN] Hết.")], L)


if __name__ == "__main__":
    unittest.main()
