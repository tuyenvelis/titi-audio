"""Phần dùng chung của titi iq: cấu hình, đường dẫn data/iq, bỏ dấu, giờ VN, sổ hạn mức YouTube Data API theo ngày."""
from __future__ import annotations

import re
import statistics
from datetime import datetime, timedelta, timezone
from pathlib import Path

from ..config import Config
from ..seo import ascii_fold
from ..util import ROOT, nfc, read_json, write_json

VN_TZ = timezone(timedelta(hours=7))

DEFAULTS: dict = {
    # gợi ý tìm kiếm (miễn phí, không tốn hạn mức)
    "suggest_url": "https://suggestqueries.google.com/complete/search",
    "suggest_client": "youtube",            # youtube (JSONP, ~14 gợi ý) | firefox (JSON, ~9 gợi ý) — lỗi thì tự thử cái còn lại
    "suggest_delay_s": 0.35,                # giãn cách giữa 2 request
    "suggest_cache_days": 7,
    "alphabet_vi": "a ă â b c d đ e ê g h i k l m n o ô ơ p q r s t u ư v x y",
    "alphabet_ascii": "a b c d e g h i k l m n o p q r s t u v x y",
    "prefixes": [],
    "suffixes": ["full", "trọn bộ", "đêm khuya", "hay nhất", "mới nhất"],
    "depth2_top": 8,                        # độ sâu 2: tra tiếp N gợi ý xếp hạng cao nhất của tầng 1
    "rank_good": 6.0,                       # tổng điểm thứ hạng (Σ 1/(1+hạng)) đạt mức này = nhu cầu tối đa (ước lượng)
    "hits_good": 6,                         # xuất hiện trong ≥ N danh sách gợi ý = độ phủ tối đa
    "seed_breadth_good": 120,               # số gợi ý khác nhau quanh từ khóa gốc đạt mức này = nhu cầu tối đa
    "report_suggestions": 25,
    "trends": True,                         # Google Trends VN 90 ngày qua pytrends nếu đã cài (tùy chọn)
    # cạnh tranh (YouTube Data API)
    "yt_results": 20,
    "max_competition_per_day": 12,          # search.list = 100 đơn vị → tối đa N từ khóa chấm cạnh tranh mỗi ngày
    "competition_per_seed": 3,              # mỗi từ khóa gốc: chấm gốc + (N-1) cụm gợi ý hạng cao nhất
    "daily_quota_budget": 6000,             # iq không dùng quá chừng này đơn vị/ngày (chừa cho discover và tools/yt)
    "small_channel_subs": 50000,            # kênh < 50 nghìn đăng ký = cơ hội
    "vpd_good": 5000,                       # trung vị view/ngày của top 20 đạt mức này = nhu cầu tối đa (phần đo bằng API)
    "fresh_days": 30,                       # video < 30 ngày trong top 20 nhiều → thị trường đông người làm
    "w_demand": 0.55,
    "open_demand": 0.55,                    # "còn đất": nhu cầu ≥ 0.55 và cạnh tranh ≤ 0.45
    "open_competition": 0.45,
    "saturated_competition": 0.7,           # "bão hòa": cạnh tranh ≥ 0.7
    # đối thủ
    "rival_videos": 50,                     # số video gần nhất mỗi kênh (playlist uploads: 1 đơn vị / 50 video)
    # đối thủ tự phát hiện (kênh = channelId của video trong kết quả tìm kiếm; KHÔNG tìm kênh theo tên)
    "rival_top": 20,                        # giữ top N
    "rival_keep_days": 30,                  # kênh tụt khỏi top: giữ lịch sử N ngày rồi bỏ
    "rival_eval_max": 40,                   # tối đa N kênh được đọc video mỗi lần chạy (~2 đơn vị/kênh)
    "rival_search_per_day": 8,              # search mới (100 đơn vị) cho phần phát hiện mỗi ngày; ưu tiên cache của iq keywords
    "rival_new_keywords": 2,                # thêm N cụm "còn đất" điểm cao nhất của kho từ khóa làm nguồn
    "rival_extra_keywords": ["truyện audio full"],
    "rival_discover_days": 7,               # đọc cache YouTube VN của discover N ngày gần nhất
    "niche_min_sec": 1200,                  # video dài = > 20 phút
    "niche_days": 30,
    "niche_min_long": 4,                    # ≥ N video dài dạng truyện audio trong 30 ngày
    "niche_story_share": 0.5,               # ≥ 50 % video dài có dấu hiệu truyện audio
    "niche_direct_share": 0.3,              # ≥ 30 % video dài khớp motif kênh mình → đối thủ trực tiếp
    "niche_near_share": 0.3,                # motif trực tiếp + gần ≥ 30 % → đối thủ gần
    "niche_story": ["truyện", "audio", "kể chuyện", "full", "trọn bộ", "nghe truyện", "tiểu thuyết", "chương"],
    "niche_direct": ["mẹ chồng", "nàng dâu", "con dâu", "nhà chồng", "em chồng", "chị dâu", "hào môn", "tổng tài", "bá tổng",
                     "báo thù", "trả thù", "phản công", "phản đòn", "vả mặt", "nghìn tỷ", "thế gia", "gia tộc", "giả nghèo",
                     "sủng vợ", "ly hôn", "ngoại tình", "tiểu tam", "chồng cũ", "vợ cũ", "gia đình", "gia đấu", "thiên kim",
                     "con rể", "ở rể", "nhân quả", "bố chồng", "thông gia", "hôn nhân"],
    "niche_near": ["ngôn tình", "trọng sinh", "xuyên không", "cổ đại", "cung đấu", "đêm khuya", "tâm lý", "cảm động",
                   "đời thường", "công sở", "học đường", "hoa khôi", "tình cảm", "drama", "chữa lành", "linh dị", "tu tiên"],
    "formats": {"nền game": ["sortpuz", "chơi game", "nền game", "gameplay", "minecraft", "subway surfers", "parkour", "game"],
                "minh họa": ["minh họa", "minh hoạ", "hoạt hình", "animation", "truyện tranh", "anime", "ảnh ai"],
                "MC kể": ["mc", "người dẫn", "dẫn chuyện", "podcast"]},
    "rank_views_good": 150000,               # trung vị view 30 ngày đạt mức này = tối đa
    "rank_vpd_good": 15000,                 # trung vị view/ngày video 30 ngày đạt mức này = tối đa
    "outlier_x": 2.0,                       # vượt trội: view ≥ 2× trung vị kênh
    "outlier_days": 7,                      # … trong 7 ngày gần nhất
    "pattern_days": 30,                     # gom motif / mẫu tiêu đề từ video vượt trội trong N ngày
    "ngram": [2, 4],
    "hot_motifs_top": 15,
    "short_max_s": 180,
    # chấm tiêu đề
    "hook_zone": 45,
    "hook_len_good": [30, 72],
    "similar_max": 0.6,                     # giống tiêu đề cũ/đối thủ ≥ 0.6 (Jaccard từ đã bỏ dấu) → trừ điểm
    "secondary_max": 4,
    # giờ đăng
    "post_windows": 3,
    "own_weight": 2.0,                      # dữ liệu kênh mình nặng gấp N lần dữ liệu đối thủ
    # discover: motif đối thủ đang thắng
    "discover_bonus": 5.0,
    # theo dõi sau khi đăng
    "track_hours": 48,
    "ctr_low": 4.0,                         # CTR < 4 % → đổi thumbnail/tiêu đề (Test & Compare)
    "hold30_low": 70.0,                     # giữ ở 0:30 < 70 % → sửa hook
    "drop_big": 8.0,                        # một điểm rơi ≥ 8 % → chỉ ra câu thoại/nhịp
    "audit_max_videos": 200,
}

INTENT_WORDS = ["full", "trọn bộ", "đêm khuya", "mẹ chồng độc ác", "con dâu phản công", "giả nghèo", "sủng vợ", "gia đấu",
                "thế gia", "nghìn tỷ", "báo thù", "nhân quả"]   # docs/AUDIT-DOI-THU.md mục 6

STOP = set(ascii_fold("của và là thì mà cho với một những các có không được bị đã sẽ đang này đó khi rồi lại ra vào "
                      "trong ngoài lên xuống thế nào gì ai để từ tại vì nên như cũng chỉ còn vẫn đều rất quá nhưng hay "
                      "tôi anh em cô bà ông nó họ ta mình the a an of").split())


WATCH_DEFAULT = {"note": "Từ khóa gốc `titi iq daily` theo dõi mỗi ngày (sửa tay được). Cũng là nguồn tự phát hiện đối thủ.",
                 "keywords": ["truyện mẹ chồng", "truyện hào môn", "truyện tổng tài", "truyện đêm khuya", "truyện báo thù", "truyện giả nghèo"]}


def watch_list() -> list[str]:
    p = iq_dir() / "watch.json"
    d = read_json(p, default={}) or {}
    if not d.get("keywords"):
        d = WATCH_DEFAULT
        write_json(p, d)
    return list(d["keywords"])


def settings(cfg: Config) -> dict:
    d = dict(DEFAULTS)
    d.update(cfg.pipeline.get("iq") or {})
    d["intent_words"] = list(d.get("intent_words") or INTENT_WORDS)
    return d


def iq_dir() -> Path:
    return ROOT / "data" / "iq"


def cache_dir() -> Path:
    return iq_dir() / "cache"


def fold(s: str) -> str:
    """Bỏ dấu + chữ thường + gộp khoảng trắng (gom 'mẹ chồng' và 'me chong')."""
    return re.sub(r"\s+", " ", ascii_fold(nfc(str(s))).lower()).strip()


def fold_words(s: str) -> list[str]:
    return re.findall(r"[0-9a-z]+", fold(s))


def contains_phrase(text: str, phrase: str) -> bool:
    """Cụm có trong chuỗi (bỏ dấu, theo ranh giới từ)."""
    p = fold_words(phrase)
    t = fold_words(text)
    if not p:
        return False
    return any(t[i : i + len(p)] == p for i in range(len(t) - len(p) + 1))


LABEL_PART = re.compile(r"(audio\s*(so\s*|#\s*)?\d+|\b(so|tap|phan)\s*\d+\s*$|^\s*#)", re.I)


def strip_label(title: str) -> str:
    """Bỏ nhãn số + hashtag, ở đầu hoặc cuối tiêu đề: '… | Trạm Audio Số 12', 'KHOAI TÂY AUDIO SỐ 637 / …',
    'Trạm Audio #695 | …', '… #truyenaudio #audio' → phần móc."""
    t = re.sub(r"(?:^|\s)#(?!\d)[^\s#]+", " ", nfc(title)).strip()   # giữ '#695' (nhãn số) để nhận ra phần nhãn
    parts = [p.strip() for p in re.split(r"\s+[|｜/]\s+|\s*[|｜]\s*", t) if p.strip()]
    keep = [p for p in parts if not LABEL_PART.search(fold(p))]
    if not keep:
        return parts[0] if parts else t
    return max(keep, key=len) if len(keep) > 1 and len(parts) > 2 else keep[0]


def median(xs) -> float:
    xs = [x for x in xs if x is not None]
    return float(statistics.median(xs)) if xs else 0.0


def now_vn() -> datetime:
    return datetime.now(VN_TZ)


def today_vn() -> str:
    return now_vn().date().isoformat()


def parse_time(s: str) -> datetime:
    return datetime.fromisoformat(str(s).replace("Z", "+00:00"))


def quota_day(now: datetime | None = None) -> str:
    """Hạn mức Data API reset 0 giờ giờ Thái Bình Dương."""
    now = now or datetime.now(timezone.utc)
    try:
        from zoneinfo import ZoneInfo
        return now.astimezone(ZoneInfo("America/Los_Angeles")).date().isoformat()
    except Exception:  # noqa: BLE001 — không có tzdata: lấy UTC-8
        return (now.astimezone(timezone.utc) - timedelta(hours=8)).date().isoformat()


# ---------------- sổ hạn mức ----------------
COST = {"search": 100}   # các lệnh list còn lại = 1 đơn vị / lần gọi (giống tools/yt/yt-lib.mjs)


class QuotaLedger:
    """data/iq/quota.json: {ngày PT: {"total": n, "by": {"iq": n, "discover": n, …}}}. Chỉ đếm lệnh Python gọi."""

    def __init__(self, path: Path | None = None):
        self.path = path or (iq_dir() / "quota.json")

    def load(self) -> dict:
        return read_json(self.path, default={}) or {}

    def used(self, day: str | None = None, who: str | None = None) -> int:
        d = self.load().get(day or quota_day(), {})
        return int(d.get("by", {}).get(who, 0) if who else d.get("total", 0))

    def add(self, units: int, who: str = "iq", day: str | None = None) -> None:
        if not units:
            return
        data = self.load()
        k = day or quota_day()
        d = data.setdefault(k, {"total": 0, "by": {}})
        d["total"] = int(d.get("total", 0)) + int(units)
        d["by"][who] = int(d["by"].get(who, 0)) + int(units)
        for old in sorted(data)[:-30]:   # giữ 30 ngày
            data.pop(old, None)
        write_json(self.path, data)
