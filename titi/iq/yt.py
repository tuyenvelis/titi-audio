"""YouTube Data API v3 cho titi iq (API key trong .env, chỉ đọc). Đếm hạn mức theo cùng bảng giá với tools/yt/yt-lib.mjs
(search = 100 đơn vị, các lệnh list = 1) và ghi sổ theo ngày (data/iq/quota.json). Không in/ghi giá trị key."""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request

from ..util import TitiError, env_value
from .common import COST, QuotaLedger, quota_day


class NoKey(TitiError):
    pass


class QuotaBudget(TitiError):
    pass


def iso_dur(s: str) -> int:
    m = re.match(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", str(s or ""))
    if not m:
        return 0
    d, h, mi, se = (int(x or 0) for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + se


class YT:
    def __init__(self, budget: int | None = None, who: str = "iq", ledger: QuotaLedger | None = None):
        self.key = env_value("YOUTUBE_API_KEY")
        self.ledger = ledger or QuotaLedger()
        self.budget = budget
        self.who = who
        self.units = 0

    @property
    def ok(self) -> bool:
        return bool(self.key)

    def remaining(self) -> int | None:
        if self.budget is None:
            return None
        return self.budget - self.ledger.used(quota_day(), self.who)

    def get(self, resource: str, params: dict) -> dict:
        if not self.key:
            raise NoKey("Chưa có YOUTUBE_API_KEY trong .env (docs/YOUTUBE-API.md mục 2)")
        cost = COST.get(resource, 1)
        rem = self.remaining()
        if rem is not None and rem < cost:
            raise QuotaBudget(f"đã dùng hết ngân sách iq.daily_quota_budget hôm nay ({self.budget} đơn vị)")
        q = urllib.parse.urlencode({k: v for k, v in params.items() if v not in (None, "")} | {"key": self.key})
        self.units += cost
        self.ledger.add(cost, self.who)
        try:
            with urllib.request.urlopen(f"https://www.googleapis.com/youtube/v3/{resource}?{q}", timeout=30) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")
            if "quotaExceeded" in body:
                raise QuotaBudget("Hết hạn mức YouTube Data API hôm nay (10.000 đơn vị, reset 14–15 giờ VN)") from None
            msg = body
            try:
                msg = json.loads(body)["error"]["message"]
            except Exception:  # noqa: BLE001
                pass
            raise TitiError(f"YouTube API {resource} lỗi {e.code}: {str(msg)[:200]}") from None
        except urllib.error.URLError as e:
            raise TitiError(f"YouTube API {resource}: không kết nối được ({e.reason})") from None

    # ---- tiện ích ----
    def videos(self, ids: list[str], part: str = "snippet,statistics,contentDetails") -> list[dict]:
        out = []
        for i in range(0, len(ids), 50):
            out += self.get("videos", {"part": part, "id": ",".join(ids[i : i + 50])}).get("items", [])
        return out

    def channels(self, ids: list[str], part: str = "snippet,statistics,contentDetails") -> list[dict]:
        out = []
        for i in range(0, len(ids), 50):
            out += self.get("channels", {"part": part, "id": ",".join(ids[i : i + 50])}).get("items", [])
        return out

    def uploads(self, uploads_id: str, n: int) -> list[str]:
        ids: list[str] = []
        token = None
        while len(ids) < n:
            j = self.get("playlistItems", {"part": "contentDetails", "playlistId": uploads_id, "maxResults": min(50, n - len(ids)), "pageToken": token})
            ids += [it["contentDetails"]["videoId"] for it in j.get("items", [])]
            token = j.get("nextPageToken")
            if not token:
                break
        return ids
