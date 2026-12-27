"""titi discover — chỉ dựa vào Bilibili. Dữ liệu giả, không gọi mạng (Bilibili / LLM / YouTube đều giả)."""
import copy
import random
import re
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from titi import config as C
from titi import discover as D
from titi import discover_heat as H
from titi import discover_llm as LL
from titi import discover_store as U
from titi.util import ROOT, TitiError, read_json

NOW = 1_800_000_000
HOUR = 3600
DAY = 86400


def zh_text(seed: int, n: int = 40) -> str:
    rnd = random.Random(seed)
    return "\n".join("".join(chr(0x4E00 + rnd.randrange(3000)) for _ in range(18)) for _ in range(n))


def S0():
    return D.settings(C.load())


# ---------------- hàm thuần ----------------
class Heat(unittest.TestCase):
    def setUp(self):
        self.S = S0()

    def test_velocity_floor_and_age(self):
        self.assertEqual(H.velocity(600, 2), 100)        # tuổi < 6 giờ → chia 6
        self.assertEqual(H.velocity(600, 12), 50)
        self.assertAlmostEqual(H.age_hours(NOW - 30 * HOUR, NOW), 30)

    def test_two_ages_compared_to_own_group(self):
        """Hai video khác tuổi được so với ĐÚNG nhóm tuổi của mình."""
        items = [{"age_h": 15 + i, "velocity": 1000.0} for i in range(6)]          # 12–24h: trung vị 1.000/giờ
        items += [{"age_h": 60 + i, "velocity": 100.0} for i in range(6)]          # 48–72h: trung vị 100/giờ
        young = {"age_h": 20, "velocity": 1500.0}
        old = {"age_h": 65, "velocity": 300.0}
        H.rel_by_age(items + [young, old], [12, 24, 48, 72], 5)
        self.assertEqual(young["age_group"], "12–24h")
        self.assertEqual(old["age_group"], "48–72h")
        self.assertAlmostEqual(young["rel_age"], 1.5)       # 1.500 / 1.000 — không phải so với video già
        self.assertAlmostEqual(old["rel_age"], 3.0)         # 300 / 100
        self.assertGreater(old["rel_age"], young["rel_age"])   # tốc độ tuyệt đối nhỏ hơn nhưng nổ hơn trong nhóm tuổi

    def test_small_groups_merge(self):
        self.assertEqual(H.merge_groups([6, 2, 7, 1], 5), [[0, 1], [2, 3]])   # nhóm nhỏ gộp láng giềng ít video hơn
        self.assertEqual(H.merge_groups([1, 1, 1, 1], 5), [[0, 1, 2, 3]])
        it = [{"age_h": 13, "velocity": 1.0}] * 2 + [{"age_h": 30, "velocity": 3.0}] * 6
        g = H.rel_by_age([dict(x) for x in it], [12, 24, 48, 72], 5)
        self.assertTrue(all(v["n"] >= 5 for v in g.values()))
        y = {"age_h": 3, "velocity": 9.0}
        self.assertEqual(H.rel_by_age([y], [12, 24, 48, 72]), {})
        self.assertIsNone(y["rel_age"])                                             # < 12 giờ: không chấm

    def test_shrinkage_and_confidence(self):
        base = {"favorite": 0.01, "like": 0.05}
        tiny = H.engagement({"views": 50, "favorite": 25, "like": 25}, base, 3000)      # 50 % lưu nhưng 50 view
        big = H.engagement({"views": 50000, "favorite": 2500, "like": 5000}, base, 3000)
        self.assertLess(tiny, big)
        self.assertLess(tiny, 2.0)
        self.assertEqual(H.confidence(8, 50000, self.S), "thấp")       # < 12 giờ
        self.assertEqual(H.confidence(40, 800, self.S), "thấp")        # < 1.000 view
        self.assertEqual(H.confidence(20, 3000, self.S), "vừa")
        self.assertEqual(H.confidence(40, 9000, self.S), "cao")
        self.assertLess(H.heat_score(4, None, 1, "thấp", self.S), H.heat_score(4, None, 1, "cao", self.S))
        self.assertLessEqual(H.heat_score(1e9, 1e9, 1e9, "cao", self.S), 100)        # có trần

    def test_key_status(self):
        S = self.S
        flat = [{"velocity": 100.0, "rel_age": 1.0, "mid": i, "followers": 1000} for i in range(20)]
        one = flat + [{"velocity": 5000.0, "rel_age": 50.0, "mid": 99, "followers": 1000}]
        k = H.key_stats(one, S)
        self.assertTrue(k["one_shot"])
        self.assertEqual(k["status"], "không đạt")
        few = H.key_stats(flat[:5], S)
        self.assertEqual(few["status"], "thiếu dữ liệu")
        good = H.key_stats(flat + [{"velocity": 300.0, "rel_age": 3.0, "mid": 50 + i, "followers": 10000} for i in range(4)], S)
        self.assertEqual(good["status"], "đạt")
        self.assertEqual(good["small_hot_share"], 1.0)


class Fingerprint(unittest.TestCase):
    def test_norm_title(self):
        a = U.norm_title("【热门抢先版】这么不要脸，真把自己当少爷了？")
        b = U.norm_title("【精选完结版】这么不要脸，真把自己当少爷了？ 合集")
        self.assertEqual(a, b)
        self.assertEqual(U.norm_title("重生之豪门千金 第3集（上）"), "重生之豪门千金")
        self.assertEqual(U.norm_title("我的故事 - 小王讲故事", "小王讲故事"), "我的故事")

    def test_simhash(self):
        t = zh_text(1)
        lines = t.splitlines()
        near = "\n".join(["大家好欢迎收听今天的故事"] + lines[1:])
        self.assertLessEqual(U.hamming(U.simhash(t), U.simhash(near)), 12)
        self.assertGreater(U.hamming(U.simhash(t), U.simhash(zh_text(2))), 12)
        S = S0()
        a = {"title_norm": "婆婆把锁挂到我女儿脖子上", "simhash": "", "sig": {"names": ["林晚", "顾言"]}}
        b = {"title_norm": "婆婆把锁挂我女儿脖子", "simhash": "", "sig": {"names": ["顾言", "林晚"]}}
        c = {"title_norm": "总裁的契约娇妻", "simhash": "", "sig": {"names": ["林晚", "顾言"]}}
        self.assertTrue(U.same_story(a, b, S))
        self.assertFalse(U.same_story(a, c, S))        # chữ ký khớp nhưng tiêu đề khác → chưa đủ

    def test_gates(self):
        S = S0()
        self.assertIn("quá dài", D.duration_gate({"minutes": 150, "title": "某故事"}, S))
        self.assertEqual(D.duration_gate({"minutes": 150, "title": "【完结】某故事"}, S), "")
        self.assertIn("quá dài", D.duration_gate({"minutes": 200, "title": "【完结】某故事"}, S))
        self.assertIn("quá ngắn", D.duration_gate({"minutes": 9, "title": "x"}, S))
        ok = {"the_loai": "story_audio", "du_thong_tin": True, "da_ket": True, "thoi_dai": "đương_thời"}
        for era in ("cổ_trang", "dân_quốc", "niên_đại", "giả_tưởng", None):    # kênh chỉ làm truyện đương thời
            self.assertIn("kênh chỉ làm truyện đương thời", D.genre_gate(ok | {"thoi_dai": era}, S))
        self.assertEqual(D.genre_gate(ok, S), "")
        for g in ("short_drama", "clip_skit", "compilation", "series", "commentary"):
            self.assertIn(f"thể loại {g}", D.genre_gate(ok | {"the_loai": g}, S))
        self.assertEqual(D.genre_gate(ok | {"the_loai": "manga_video", "loi_ke_lien_mach": True}, S), "")
        self.assertIn("thể loại manga_video", D.genre_gate(ok | {"the_loai": "manga_video", "loi_ke_lien_mach": False}, S))
        self.assertIn("chưa kết", D.genre_gate(ok | {"da_ket": False}, S))
        self.assertIn("thông tin hạn chế", D.genre_gate(ok | {"du_thong_tin": False}, S))


# ---------------- cả luồng với Bilibili / LLM giả ----------------
def vid(bv, title, age_h, views, kw, minutes=40, mid=None, fav=None, like=None):
    return {"bvid": bv, "title": title, "author": f"up{mid or bv}", "mid": mid or (abs(hash(bv)) % 10**6), "play": views,
            "favorites": int(views * 0.01) if fav is None else fav, "like": int(views * 0.05) if like is None else like,
            "duration": f"{minutes}:00", "pubdate": int(NOW - age_h * HOUR), "description": "", "typename": "有声", "kw": kw}


class World:
    """Bilibili giả: dữ liệu tìm kiếm theo từ khóa, chi tiết video, phụ đề, kênh."""

    def __init__(self):
        self.rows: list[dict] = []
        self.heads: dict[str, str] = {}
        self.gate: dict[str, dict] = {}
        self.prior: dict[str, list[dict]] = {}
        self.calls: list[str] = []
        rnd = random.Random(7)
        n = 0
        for kw, key_n in (("豪门", 90), ("赘婿", 20), ("闪婚", 5)):
            for i in range(key_n):
                age = [14, 18, 22, 30, 36, 42, 55, 62, 68, 80, 90][i % 11] + rnd.random()
                n += 1
                self.rows.append(vid(f"BVbg{n:08d}", f"{kw}普通故事第{n}号{'甲乙丙丁戊己庚辛壬癸'[n % 10]}", age, int(age * 100 * rnd.uniform(0.85, 1.15)), kw))

    def add(self, row, head=None, gate=None):
        self.rows.append(row)
        if head is not None:
            self.heads[row["bvid"]] = head
        if gate is not None:
            self.gate[row["bvid"]] = gate


def ok_gate(names, core, **kw):
    return {"the_loai": "story_audio", "thoi_dai": "đương_thời", "loi_ke_lien_mach": True, "du_thong_tin": True, "da_ket": True,
            "bang_chung_ket": "全文完",
            "nhan_vat": names, "tien_de": "t", "tieu_de_loi": core, "viet_hoa": 4, "ghi_chu_viet_hoa": "", "tu_khoa_vn": "mẹ chồng"} | kw


class FakeApi:
    def __init__(self, world: World):
        self.w = world
        self.n = 0
        self.channel_off = ""
        self.cli = None

    def get(self, url, params, *, wbi=False, retry=True):
        self.n += 1
        self.w.calls.append(url)
        if "googleapis" in url:
            raise AssertionError("discover gọi YouTube")
        if url == D.SEARCH_URL:
            if "pubtime_begin_s" not in params:          # tìm lại theo chữ ký, không giới hạn thời gian
                return {"data": {"result": self.w.prior.get(params["keyword"], []), "numPages": 1}}
            rows = [r for r in self.w.rows if r["kw"] == params["keyword"] and params.get("duration", 3) == 3]
            if params["order"] == "click":
                rows = sorted(rows, key=lambda r: -r["play"])
            ps = params["page_size"]
            page = rows[(params["page"] - 1) * ps: params["page"] * ps]
            return {"data": {"result": page, "numPages": max(1, -(-len(rows) // ps))}}
        if url.endswith("/x/relation/stat"):
            return {"data": {"follower": 8000}}
        if url.endswith("/arc/search"):
            return {"data": {"list": {"vlist": [{"play": 1000}] * 12}}}
        if url.endswith("/x/web-interface/view"):
            bv = params["bvid"]
            r = next((x for x in self.w.rows if x["bvid"] == bv), None) or next(x for xs in self.w.prior.values() for x in xs if x["bvid"] == bv)
            return {"data": {"bvid": bv, "aid": 1, "title": r["title"], "owner": {"name": r["author"], "mid": r["mid"]}, "pubdate": r["pubdate"],
                             "duration": int(D.parse_minutes(r["duration"]) * 60), "pages": [{"page": 1, "cid": 1, "duration": 60}],
                             "stat": {"view": r["play"], "favorite": r["favorites"], "like": r["like"], "coin": int(r["play"] * 0.005)},
                             "desc": "", "tname": "有声"}}
        raise AssertionError(f"URL lạ {url}")


class Run(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        base = C.load()
        pipe = copy.deepcopy(base.pipeline)
        pipe["paths"].update({"stories": str(self.tmp / "stories"), "registry": str(self.tmp / "registry.json")})
        # KEY bằng code: khớp từ Hán trong tiêu đề (thứ tự = ưu tiên)
        terms = {"hào môn thân phận ẩn": ["豪门", "婆婆", "离婚", "继承", "上司短剧", "家门", "千金"],
                 "ở rể phản công": ["赘婿"], "hôn nhân chớp nhoáng": ["闪婚"]}
        pipe["discover"] = {**pipe.get("discover", {}), "durations": [3], "gate_top": 30, "key_min_videos": 15,
                            "motif_terms": terms, "motifs": list(terms)}
        pipe["llm"] = {**pipe["llm"], "provider": "claude_code"}
        self.cfg = C.Config(**{**base.__dict__, "pipeline": pipe})
        self.w = World()
        w = self.w
        T = zh_text
        # truyện tốt: 20 giờ tuổi, tốc độ cao (3×), tổng view nhỏ
        w.add(vid("BVhot20aaaaa", "婆婆把锁挂到我女儿脖子上那晚", 20, 6000, "豪门"), T(101), ok_gate(["林晚", "顾言"], "婆婆把锁挂到我女儿脖子上"))
        # video 8 triệu view đăng 6 tháng trước (API giả trả về dù có lọc thời gian)
        w.add(vid("BVold8mbbbbb", "豪门真千金回归全家跪求原谅", 180 * 24, 8_000_000, "豪门"), T(102), ok_gate(["苏晴"], "豪门真千金回归"))
        # đăng hôm nay (30 giờ) nhưng là bản đăng lại của truyện cũ
        w.add(vid("BVreupccccccc"[:12], "离婚后前夫跪在雨里求我回头", 30, 9000, "豪门"), T(103), ok_gate(["沈念"], "离婚后前夫跪在雨里"))
        w.prior["离婚后前夫跪在雨里"] = [vid("BVorigdddddd", "离婚后前夫跪在雨里求我回头【完结】", 200 * 24, 50000, "x")]
        w.heads["BVorigdddddd"] = T(103)
        # chưa kết / clip / phim ngắn / hợp tập / series nhiều mùa
        w.add(vid("BVunfineeeee", "继承千亿家产后我隐藏身份去上班", 36, 12000, "豪门"), T(104),
              ok_gate(["陈默"], "继承千亿家产隐藏身份", da_ket=False, bang_chung_ket="下期更精彩"))
        for bv, title, g, seed in (("BVclipfffff1", "豪门名场面爆笑剪辑来了", "clip_skit", 105), ("BVdramaggggg", "闪婚总裁竟是我上司短剧", "short_drama", 106),
                                   ("BVcompilhhhh", "十个豪门打脸故事一次看完", "compilation", 107), ("BVseriesiiii", "豪门风云第二季第五集", "series", 108)):
            w.add(vid(bv, title, 40, 15000, "豪门"), T(seed), ok_gate(["某"], title[:6], the_loai=g))
        # truyện đã dùng: bản gốc trong sổ, nay có bản đăng lại + bản hợp tập (bvid khác, phụ đề giống)
        w.add(vid("BVusedrejjjj", "被赶出家门后我成了首富千金", 26, 9000, "豪门"), T(109), ok_gate(["许念", "傅寒"], "被赶出家门后我成了首富千金"))
        w.add(vid("BVusedhjkkkk", "【合集】被赶出家门后，首富爸爸来接我回家", 44, 20000, "豪门", minutes=110), T(109) + "\n多出一行", ok_gate(["许念", "傅寒"], "被赶出家门后首富千金"))
        # hai bản cùng truyện trong lần chạy (tiêu đề khác, phụ đề giống)
        w.add(vid("BVdupAlllll1", "保姆的女儿竟是真千金", 50, 14000, "豪门"), T(110), ok_gate(["小月"], "保姆的女儿真千金"))
        w.add(vid("BVdupBmmmmm1", "【完结】真千金被保姆调包二十年", 52, 13000, "豪门"), T(110), ok_gate(["小月"], "真千金被保姆调包"))
        # dưới 12 giờ → theo dõi
        w.add(vid("BVyoungnnnnn", "新婚夜婆婆闯进门", 5, 3000, "豪门"), T(111), ok_gate(["阿芳"], "新婚夜婆婆闯进门"))
        # key một cú nổ (赘婿) và key thiếu mẫu (闪婚)
        w.add(vid("BVoneshotooo", "赘婿归来岳母跪地求饶", 40, 200000, "赘婿"), T(112), ok_gate(["叶凡"], "赘婿归来"))
        w.add(vid("BVsparsepppp", "闪婚老公是隐藏大佬", 40, 30000, "闪婚"), T(113), ok_gate(["林夏"], "闪婚老公隐藏大佬"))
        # truyện có bản Việt (dữ liệu giả cho --vn)
        w.add(vid("BVvnversionq", "婆婆偏心小叔子我反手断了全家供养", 46, 16000, "豪门"), T(114), ok_gate(["王丽"], "婆婆偏心小叔子"))

        self.p = [mock.patch.object(U, "store_dir", lambda: self.tmp / "discover"),
                  mock.patch.object(D, "Api", lambda cfg: FakeApi(self.w)),
                  mock.patch.object(D, "fetch_subs", self.fake_subs),
                  mock.patch.object(LL, "gate", self.fake_gate),
                  mock.patch("titi.iq.yt.YT", side_effect=AssertionError("discover mặc định không được gọi YouTube API"))]
        for x in self.p:
            x.start()
        U.record_used(story="001-truyen-cu", bvid="BVusedorig01", title="被赶出家门后我成了首富千金", text=T(109), source="stories")

    def tearDown(self):
        for x in self.p:
            x.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def fake_subs(self, cfg, api, d, cache):
        h = self.w.heads.get(d["bvid"], "")
        cache[d["bvid"]] = {"head": U.head_text(h), "tail": "全文完", "missing": []}
        return cache[d["bvid"]]

    def fake_gate(self, cfg, items, batch=6, model="", motifs=None):
        LL.CALLS["n"] += 1
        self.gated = getattr(self, "gated", []) + [it["bvid"] for it in items]
        return {it["bvid"]: dict(self.w.gate[it["bvid"]], bvid=it["bvid"], motif="hào môn thân phận ẩn") for it in items if it["bvid"] in self.w.gate}

    def run_once(self, minute=0, **kw):
        return D.run(self.cfg, keywords=["豪门", "赘婿", "闪婚"], now=NOW + minute * 60, stamp=f"2026-11-30_07{minute:02d}", **kw)

    def reasons(self, res):
        return {v["bvid"]: v["reason"] for v in res["rejected"]}

    def test_full_run(self):
        res = self.run_once()
        top = [v["bvid"] for v in res["top"]]
        why = self.reasons(res)
        # truyện tốt 20 giờ tuổi qua cổng dù tổng view nhỏ; có bản Việt vẫn xếp hạng bình thường
        self.assertIn("BVhot20aaaaa", top)
        self.assertIn("BVvnversionq", top)
        # 8 triệu view, 6 tháng → không bao giờ xuất hiện trong top/theo dõi
        self.assertNotIn("BVold8mbbbbb", top + [v["bvid"] for v in res["watch"]])
        self.assertIn("quá cũ", why["BVold8mbbbbb"])
        # bản đăng lại của truyện cũ
        self.assertIn("truyện cũ đăng lại", why["BVreupcccccc"])
        self.assertIn("BVorigdddddd", why["BVreupcccccc"])
        # chưa kết; clip / phim ngắn / hợp tập / series nhiều mùa
        self.assertIn("chưa kết", why["BVunfineeeee"])
        for bv, g in (("BVclipfffff1", "clip_skit"), ("BVdramaggggg", "short_drama"), ("BVcompilhhhh", "compilation"), ("BVseriesiiii", "series")):
            self.assertIn(f"thể loại {g}", why[bv])
        # truyện đã dùng: bản đăng lại + bản hợp tập
        self.assertIn("đã dùng", why["BVusedrejjjj"])
        self.assertIn("đã dùng", why["BVusedhjkkkk"])
        self.assertIn("BVusedrejjjj", U.load_used()["stories"]["001-truyen-cu"]["bvids"])    # cụm truyện mở rộng
        # cùng truyện trong lần chạy: giữ 1 bản (ưu tiên 完结)
        self.assertIn("BVdupBmmmmm1", top)
        self.assertIn("cùng truyện với BVdupBmmmmm1", why["BVdupAlllll1"])
        # < 12 giờ → theo dõi, không vào top
        self.assertIn("BVyoungnnnnn", [v["bvid"] for v in res["watch"]])
        self.assertNotIn("BVyoungnnnnn", top)
        # key một cú nổ / key thiếu mẫu
        keys = {k["key"]: k for k in res["keys"]}
        self.assertTrue(keys["ở rể phản công"]["one_shot"])
        self.assertEqual(keys["ở rể phản công"]["status"], "không đạt")
        self.assertIn("một cú nổ", why["BVoneshotooo"])
        self.assertEqual(keys["hôn nhân chớp nhoáng"]["status"], "thiếu dữ liệu")
        self.assertIn("thiếu mẫu", why["BVsparsepppp"])
        self.assertEqual(keys["hào môn thân phận ẩn"]["status"], "đạt")
        # không có lý do nào về thị trường Việt Nam; không gọi YouTube
        self.assertFalse([r for r in why.values() if re.search(r"VN|Việt Nam|YouTube|bản Việt|thị trường", r)])
        self.assertEqual(res["youtube_units"], 0)
        self.assertFalse([u for u in self.w.calls if "googleapis" in u])
        # tổng view không cộng điểm: điểm chỉ từ độ nóng + thưởng (có trần), kẹp 0–100
        S = D.settings(self.cfg)
        for v in res["top"]:
            b = min(v["bonus"]["complete"] + v["bonus"]["young"], float(S["bonus_cap"]))
            self.assertAlmostEqual(v["score"], min(100.0, v["heat"] + b), places=1)
            self.assertLessEqual(v["score"], 100)
        # model chỉ gọi cho video vào kiểm sâu (top K), không cho cả mẫu; motif chính xác của model có trong báo cáo
        self.assertLess(len(set(self.gated)), res["sample"])
        self.assertLessEqual(len([b for b in set(self.gated) if not b.startswith("used:")]), 30)
        self.assertEqual(res["top"][0]["gate"]["motif"], "hào môn thân phận ẩn")
        self.assertNotIn("motif", res["llm_by"])
        # thời gian từng chặng + số còn lại
        names = [x["stage"] for x in res["stages"]]
        self.assertTrue(names[0].startswith("thu thập") and names[-1] == "xếp hạng", names)
        self.assertTrue(all("s" in x and "left" in x for x in res["stages"]))
        # báo cáo có giờ trong tên, không ghi đè
        self.assertTrue((self.tmp / "discover" / "2026-11-30_0700.md").exists())
        md = (self.tmp / "discover" / "2026-11-30_0700.md").read_text(encoding="utf-8")
        for s in ("Bảng KEY", "Bảng TRUYỆN", "Danh sách theo dõi", "Bị loại", "Thời gian từng chặng",
                  "titi go https://www.bilibili.com/video/BVhot20aaaaa"):
            self.assertIn(s, md)

        # lần chạy liền sau: video đã hiện không lặp lại; truyện đã dùng vẫn bị loại; không chấm lại video đã chấm (cache theo BV)
        self.gated = []
        res2 = self.run_once(minute=30)
        self.assertFalse([b for b in self.gated if not b.startswith("used:")], self.gated)
        top2 = [v["bvid"] for v in res2["top"]]
        self.assertFalse(set(top) & set(top2))
        why2 = self.reasons(res2)
        self.assertIn("đã hiện", why2["BVhot20aaaaa"])
        self.assertIn("đã dùng", why2["BVusedrejjjj"])
        self.assertTrue((self.tmp / "discover" / "2026-11-30_0700.md").exists())

    def test_vn_reference_does_not_change_ranking(self):
        """Truyện có bản Việt vẫn xếp hạng như thường; --vn chỉ thêm cột, chạy sau xếp hạng."""
        base = [v["bvid"] for v in self.run_once()["top"]]
        shutil.rmtree(self.tmp / "discover")
        U.record_used(story="001-truyen-cu", bvid="BVusedorig01", title="被赶出家门后我成了首富千金", text=zh_text(109), source="stories")

        class FakeYT:
            def __init__(self, **kw):
                self.units, self.ok = 0, True

            def get(self, res, params):
                self.units += 100
                return {"items": [{"id": {"videoId": "vnvid000001"}, "snippet": {"title": "Mẹ chồng thiên vị em chồng — bản Việt"}}]}

            def videos(self, ids, part=""):
                self.units += 1
                return [{"id": "vnvid000001", "statistics": {"viewCount": "999999"}}]
        with mock.patch("titi.iq.yt.YT", FakeYT):
            res = self.run_once(vn=True)
        self.assertEqual([v["bvid"] for v in res["top"]], base)
        vn = next(v for v in res["top"] if v["bvid"] == "BVvnversionq")["vn"]
        self.assertTrue(vn["found"])
        self.assertEqual(vn["views"], 999999)
        self.assertTrue(all(not v.get("vn") for v in res["top"][5:]))                  # chỉ top 5
        self.assertEqual(res["youtube_units"], sum(v["vn"].get("units", 0) for v in res["top"][:5]))

    def test_no_llm_marks_unchecked(self):
        res = self.run_once(use_llm=False)
        top = {v["bvid"]: v for v in res["top"]}
        self.assertTrue(res["key_mode"].startswith("motif"))       # KEY không cần model
        self.assertTrue(top)
        self.assertTrue(all(v["gate"]["the_loai"] == "chưa kiểm" for v in top.values()))
        self.assertIn("BVclipfffff1", top)                       # không có LLM: cổng cần LLM ghi "chưa kiểm", không loại
        self.assertIn("đã dùng", self.reasons(res)["BVusedrejjjj"])   # chống trùng theo phụ đề vẫn chạy


class KeyAndCache(unittest.TestCase):
    def test_motif_of_first_match_wins(self):
        t = {"thật giả thiên kim": ["真千金"], "hào môn thân phận ẩn": ["豪门"]}
        self.assertEqual(D.motif_of("豪门真千金回归", t), "thật giả thiên kim")
        self.assertEqual(D.motif_of("豪门风云", t), "hào môn thân phận ẩn")
        self.assertEqual(D.motif_of("普通故事", t), "khác")

    def test_config_terms_cover_every_motif(self):
        S = S0()
        self.assertEqual(set(S["motif_terms"]), set(S["motifs"]))
        self.assertEqual(S["gate_top"], 25)
        self.assertTrue(S["bonus_cap"] > 0)

    def test_gate_cache_expires_with_window(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            f = tmp / "gate.json"
            f.write_text('{"BVa": {"_at": %d}, "BVb": {"_at": %d}, "BVc": {}}' % (NOW - 5 * DAY, NOW - DAY), encoding="utf-8")
            c = D.load_gate_cache(f, NOW, 4 * DAY)
            self.assertEqual(sorted(c), ["BVb", "BVc"])            # BVa quá cửa sổ; BVc cũ chưa dấu giờ → đóng dấu bây giờ
            self.assertEqual(c["BVc"]["_at"], NOW)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class GoFromLatest(unittest.TestCase):
    """`titi go` không link: lấy truyện điểm cao nhất chưa dùng từ báo cáo discover mới nhất; báo cáo cũ thì cảnh báo."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.p = mock.patch.object(U, "store_dir", lambda: self.tmp)
        self.p.start()
        base = C.load()
        pipe = copy.deepcopy(base.pipeline)
        pipe["paths"].update({"stories": str(self.tmp / "stories")})
        self.cfg = C.Config(**{**base.__dict__, "pipeline": pipe})

    def tearDown(self):
        self.p.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def rep(self, stamp, now, top):
        import json
        (self.tmp / f"{stamp}.json").write_text(json.dumps({"stamp": stamp, "now": now, "top": top}), encoding="utf-8")

    def test_pick_latest_skips_used(self):
        mk = lambda bv, sc: {"bvid": bv, "score": sc, "title": "某", "link": D.link(bv)}  # noqa: E731
        self.rep("2026-11-01_0700", NOW - 40 * DAY, [mk("BVoldtop0001", 99)])
        self.rep("2026-11-30_0700", NOW - HOUR, [mk("BVusedone001", 90), mk("BVfresh00001", 80)])
        U.record_used(story="001-x", bvid="BVusedone001", title="某", text=zh_text(1), source="stories")
        c, rep, warn = D.pick_latest(self.cfg, now=NOW)
        self.assertEqual(c["bvid"], "BVfresh00001")
        self.assertEqual(warn, "")
        _, _, warn = D.pick_latest(self.cfg, now=NOW + 3 * DAY)
        self.assertIn("giờ", warn)
        U.record_used(story="002-y", bvid="BVfresh00001", title="某", text=zh_text(2), source="stories")
        with self.assertRaises(TitiError):
            D.pick_latest(self.cfg, now=NOW)


    def test_pick_pools_reports_in_window(self):
        """Hạng 2 của báo cáo hôm qua (đã bị ẩn khỏi báo cáo mới qua shown.json) vẫn được chọn nếu điểm cao hơn."""
        mk = lambda bv, sc: {"bvid": bv, "score": sc, "title": "某", "link": D.link(bv)}  # noqa: E731
        self.rep("2026-11-20_0700", NOW - 10 * DAY, [mk("BVtoooold001", 99)])            # ngoài cửa sổ → bỏ
        self.rep("2026-11-29_0700", NOW - DAY, [mk("BVusedone001", 100), mk("BVsecond0001", 96)])
        self.rep("2026-11-30_0700", NOW - HOUR, [mk("BVnewtop0001", 90)])
        U.record_used(story="001-x", bvid="BVusedone001", title="某", text=zh_text(1), source="stories")
        c, rep, _ = D.pick_latest(self.cfg, now=NOW)
        self.assertEqual(c["bvid"], "BVsecond0001")
        self.assertEqual(rep["stamp"], "2026-11-29_0700")
        U.record_used(story="002-y", bvid="BVsecond0001", title="某", text=zh_text(2), source="stories")
        self.assertEqual(D.pick_latest(self.cfg, now=NOW)[0]["bvid"], "BVnewtop0001")

class UsedLedger(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.p = mock.patch.object(U, "store_dir", lambda: self.tmp)
        self.p.start()

    def tearDown(self):
        self.p.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_ingest_records_immediately(self):
        """titi go / new --source / ingest: ghi sổ NGAY, kể cả khi bước sau hỏng (truyện bỏ dở)."""
        from titi import ingest as I
        st = mock.Mock(id="007-thu", state={})
        st.p = lambda *a: self.tmp / "st" / "/".join(a)
        with mock.patch("titi.bilibili.Client"), mock.patch("titi.bilibili.parse_ref", return_value={"bvid": "BV1abcdefghi", "p": None}), \
                mock.patch("titi.bilibili.fetch_info", side_effect=TitiError("mạng hỏng")):
            with self.assertRaises(TitiError):
                I.ingest(C.load(), st, "https://www.bilibili.com/video/BV1abcdefghi")
        d = U.load_used()
        self.assertEqual(d["stories"]["007-thu"]["bvids"], ["BV1abcdefghi"])
        self.assertTrue(d["stories"]["007-thu"]["date"])

    def test_used_unuse_and_preload(self):
        stories = self.tmp / "stories"
        (stories / "003-abc").mkdir(parents=True)
        (stories / "003-abc" / "state.json").write_text('{"source": {"ref": "https://www.bilibili.com/video/BV1xxxxxxxxx", "title_zh": "某某故事"}}',
                                                         encoding="utf-8")
        (stories / "003-abc" / "source.txt").write_text(zh_text(5), encoding="utf-8")
        self.assertEqual(U.preload_stories(stories), 1)
        rows = D.list_used()
        self.assertEqual(rows[0]["bvids"], ["BV1xxxxxxxxx"])
        self.assertEqual(rows[0]["fingerprint"], "phụ đề")
        self.assertIn("đã gỡ", D.do_unuse("BV1xxxxxxxxx"))
        self.assertEqual(D.list_used(), [])
        U.preload_stories(stories)                   # gỡ rồi thì lần nạp sau không thêm lại
        self.assertEqual(D.list_used(), [])
        self.assertIn("không có", D.do_unuse("BV1nothere00"))


class NoChannelSearchNoYouTube(unittest.TestCase):
    def test_no_channel_name_resolution_anywhere(self):
        """Không còn nguồn theo kênh / resolve kênh theo tên; discover không phụ thuộc YouTube."""
        bad = [r"sources\.json", r"add_source", r"def channel_videos", r"name_match", r"migrate_legacy", r"channel_from_ref",
               r"\"q\":\s*name", r"forUsername", r"search.*type.*channel"]
        files = list((ROOT / "titi").glob("discover*.py")) + list((ROOT / "titi" / "iq").glob("*.py"))
        for f in files:
            src = f.read_text(encoding="utf-8")
            for pat in bad:
                self.assertFalse(re.search(pat, src), f"{f.name}: {pat}")
        self.assertFalse((ROOT / "data" / "discover" / "sources.json").exists())
        src = (ROOT / "titi" / "discover.py").read_text(encoding="utf-8")
        self.assertNotIn("googleapis", src)
        for name in ("vn_market", "combine_vn", "YouTube", "iq_hot", "load_hot_motifs", "total_score"):
            self.assertFalse(hasattr(D, name), name)

    def test_default_settings(self):
        S = S0()
        self.assertEqual(S["window_days"], 4)
        self.assertEqual(S["max_prior_days"], 7)
        base = C.load()
        pipe = copy.deepcopy(base.pipeline)
        pipe["discover"] = {**pipe["discover"], "window_days": 9}
        self.assertEqual(D.settings(C.Config(**{**base.__dict__, "pipeline": pipe}))["window_days"], 5)


if __name__ == "__main__":
    unittest.main()
