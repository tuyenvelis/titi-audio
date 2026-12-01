"""Thứ bậc anh chị em cùng tuổi (kinship) — phần còn dùng của bộ test remake cũ (autofix đã xóa)."""
import copy
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from titi import config as C
from titi import llm  # noqa: F401
from titi.kinship import Family
from titi.lint import lint
from titi.project import Story
from titi.script import parse

CFG = C.load()


def P(key, ten, gioi, tuoi, thu=""):
    return {"key": key, "ho_ten": ten, "gioi": gioi, "tuoi": tuoi, **({"thu": thu} if thu else {})}


FAM = {"vung": "nam", "goi_bo_me": "ba/má", "goc_nhin": "ngôi thứ nhất:Khang",
       "persons": [P("ông_Phúc", "Hoàng Phúc", "nam", 62), P("bà_Hồng", "Trần Thị Hồng", "nữ", 59),
                   P("Khang", "Hoàng Minh Khang", "nam", 24, "Hai"), P("Tín", "Hoàng Quốc Tín", "nam", 24, "Ba"),
                   P("Dũng", "Đoàn Văn Dũng", "nam", 52), P("Lộc", "Trần Văn Lộc", "nam", 55)],
       "siblings": [["bà_Hồng", "Lộc"]],
       "parents": [{"con": "Khang", "bo": "ông_Phúc", "me": "bà_Hồng"}, {"con": "Tín", "bo": "ông_Phúc", "me": "bà_Hồng"}],
       "marriages": [{"chong": "ông_Phúc", "vo": "bà_Hồng"}]}


def bible(fam=None):
    fam = copy.deepcopy(fam or FAM)
    chars = [{"key": p["key"], "name": p["ho_ten"], "age": p["tuoi"], "voice": "NAM_trẻ" if p["gioi"] == "nam" else "NỮ_trẻ",
              "appearance": "Vietnamese person, modern clothes, neat short hair"} for p in fam["persons"]]
    return {"family": fam, "characters": chars,
            "beats": [{"n": i, "scene": "villa_living", "event": f"e{i}"} for i in (1, 2, 3)],
            "parts": [{"part": 1, "beats": [1, 2, 3], "target_min": 1}],
            "loops": [{"id": "L0", "open_min": 0, "close_min": 1}, {"id": "L1", "open_min": 0.1, "close_min": 0.5}]}


HEAD = "[PART:1]\n[BEAT:1]\n[SCENE:villa_living]\n[NL:VỪA]\n"


def errs(text, b=None, rule=None):
    out = lint(parse(text), CFG, b or bible(), index=1).errors
    return [i for i in out if rule is None or i.rule == rule]


class BirthOrder(unittest.TestCase):
    def test_same_age_siblings_need_thu(self):
        fam = copy.deepcopy(FAM)
        for p in fam["persons"]:
            p.pop("thu", None)
        e = Family.from_bible({"family": fam}).check()
        self.assertTrue(any("'Khang' và 'Tín'" in x and "thu" in x for x in e))
        f = Family.from_bible({"family": FAM})
        self.assertEqual(f.check(), [])
        self.assertEqual(f.relation("Tín", "Khang").address, "anh")     # Khang thứ Hai: Tín gọi anh
        self.assertEqual(f.relation("Khang", "Tín").address, "em")

    def test_calls(self):
        f = Family.from_bible({"family": FAM})
        self.assertTrue(f.calls("Khang", "bà_Hồng", "Má"))
        self.assertFalse(f.calls("Khang", "Tín", "anh"))


if __name__ == "__main__":
    unittest.main()
