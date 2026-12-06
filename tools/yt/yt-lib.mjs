// Thư viện chung cho các script YouTube API. Mặc định chỉ ĐỌC; riêng yt-publish.mjs (titi publish) đăng video, cần login --upload.
// Hướng dẫn lấy key và OAuth: docs/YOUTUBE-API.md
//
// Bí mật nằm NGOÀI repo:
//   YOUTUBE_API_KEY            biến môi trường hoặc .env ở gốc repo (đã gitignore) — Data API v3, dữ liệu công khai
//   client_secret.json         OAuth "Desktop app" tải từ Google Cloud — mặc định ~/.config/titi/client_secret*.json
//                              (đổi chỗ bằng YT_CLIENT_SECRETS=/duong/dan.json)
//   token.json                 do yt-auth.mjs tạo — ~/.config/titi/token.json (đổi thư mục bằng YT_CONFIG_DIR)
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

export const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");

// .env ở gốc repo, giống scripts/tts/vis-tts.mjs
(() => {
  const p = path.join(ROOT, ".env");
  if (!fs.existsSync(p)) return;
  for (const line of fs.readFileSync(p, "utf8").split(/\r?\n/)) {
    const m = line.match(/^\s*([A-Z0-9_]+)\s*=\s*(.*)\s*$/);
    if (m && process.env[m[1]] === undefined) process.env[m[1]] = m[2].replace(/^["']|["']$/g, "");
  }
})();

const CONFIG_DIR = process.env.YT_CONFIG_DIR || path.join(os.homedir(), ".config", "titi");
// Nhận client_secret.json, hoặc nguyên tên tải về từ Google (client_secret_<id>.json)
const findClient = () => {
  const def = path.join(CONFIG_DIR, "client_secret.json");
  if (fs.existsSync(def)) return def;
  const hit = fs.existsSync(CONFIG_DIR) ? fs.readdirSync(CONFIG_DIR).filter((f) => /^client_secret.*\.json$/i.test(f)).sort() : [];
  return hit.length ? path.join(CONFIG_DIR, hit[hit.length - 1]) : def;
};
const CLIENT_SECRETS = process.env.YT_CLIENT_SECRETS || findClient();
export const TOKEN_PATH = path.join(CONFIG_DIR, "token.json");

// Chỉ xin quyền đọc. Doanh thu cần thêm yt-analytics-monetary.readonly (yt-auth.mjs login --revenue).
export const SCOPES = [
  "https://www.googleapis.com/auth/youtube.readonly",
  "https://www.googleapis.com/auth/yt-analytics.readonly",
];
export const SCOPE_REVENUE = "https://www.googleapis.com/auth/yt-analytics-monetary.readonly";
// Đăng video + thumbnail + phụ đề + playlist (titi publish). Xin bằng: yt-auth.mjs login --upload
export const SCOPES_UPLOAD = [
  "https://www.googleapis.com/auth/youtube.upload",
  "https://www.googleapis.com/auth/youtube.force-ssl",
];

export const args = (argv = process.argv.slice(2)) => {
  const flags = {}, pos = [];
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (!a.startsWith("--")) { pos.push(a); continue; }
    const k = a.slice(2), nx = argv[i + 1];
    if (nx !== undefined && !nx.startsWith("--")) { flags[k] = nx; i++; } else flags[k] = true;
  }
  return { flags, pos };
};

export const die = (msg) => { console.error(msg); process.exit(1); };
// Lỗi API in gọn một thông điệp, không in stack
for (const ev of ["uncaughtException", "unhandledRejection"]) process.on(ev, (e) => die(e?.message || String(e)));

// ---------- OAuth ----------
export const readClient = () => {
  if (!fs.existsSync(CLIENT_SECRETS)) die(`Chưa có OAuth client: ${CLIENT_SECRETS}\nTải JSON "Desktop app" từ Google Cloud Console (xem docs/YOUTUBE-API.md mục 3).`);
  const j = JSON.parse(fs.readFileSync(CLIENT_SECRETS, "utf8"));
  const c = j.installed || j.web;
  if (!c) die(`${CLIENT_SECRETS} không đúng dạng client_secret của Google.`);
  if (j.web) console.warn("Cảnh báo: client loại Web application — nên dùng Desktop app để chạy được loopback 127.0.0.1.");
  return c;
};

export const readToken = () => (fs.existsSync(TOKEN_PATH) ? JSON.parse(fs.readFileSync(TOKEN_PATH, "utf8")) : null);
export const saveToken = (t) => {
  fs.mkdirSync(CONFIG_DIR, { recursive: true, mode: 0o700 });
  fs.writeFileSync(TOKEN_PATH, JSON.stringify(t, null, 1), { mode: 0o600 });
};

export async function tokenRequest(body) {
  const r = await fetch("https://oauth2.googleapis.com/token", {
    method: "POST",
    headers: { "content-type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams(body),
  });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(`Đổi token lỗi ${r.status}: ${j.error || ""} ${j.error_description || ""}`.trim());
  return j;
}

export const hasScope = (s) => (readToken()?.scope || "").split(" ").includes(s);

export async function accessToken() {
  const t = readToken();
  if (!t) die("Chưa đăng nhập kênh. Chạy: node tools/yt/yt-auth.mjs login");
  if (t.access_token && t.expiry && Date.now() < t.expiry - 60_000) return t.access_token;
  if (!t.refresh_token) die("Token không có refresh_token. Chạy lại: node tools/yt/yt-auth.mjs login");
  const c = readClient();
  let j;
  try {
    j = await tokenRequest({ client_id: c.client_id, client_secret: c.client_secret, refresh_token: t.refresh_token, grant_type: "refresh_token" });
  } catch (e) {
    die(`${e.message}\nRefresh token hết hạn hoặc bị thu hồi (ứng dụng ở chế độ Testing thì Google xoá sau 7 ngày). Chạy lại: node tools/yt/yt-auth.mjs login`);
  }
  saveToken({ ...t, access_token: j.access_token, expiry: Date.now() + j.expires_in * 1000, scope: j.scope || t.scope });
  return j.access_token;
}

// ---------- Gọi API ----------
const apiKey = () => process.env.YOUTUBE_API_KEY || "";
const hasKey = () => !!apiKey();
const hasToken = () => !!readToken();

// Đếm hạn mức Data API (10.000 đơn vị / ngày / project, reset 0 giờ giờ Thái Bình Dương).
export const quota = { units: 0 };
const COST = { search: 100 }; // các lệnh list còn lại = 1 đơn vị mỗi lần gọi (không tính theo số video)

// Data API v3. auth: "key" (dữ liệu công khai), "oauth" (kênh của mình), "auto" (có key dùng key, không thì OAuth)
export async function data(resource, params, auth = "auto") {
  if (auth === "auto" && !hasKey() && !hasToken())
    die("Chưa có YOUTUBE_API_KEY (biến môi trường hoặc .env ở gốc repo) và chưa đăng nhập OAuth. Xem docs/YOUTUBE-API.md mục 2–3.");
  const useKey = auth === "key" || (auth === "auto" && hasKey());
  const u = new URL(`https://www.googleapis.com/youtube/v3/${resource}`);
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null && v !== "") u.searchParams.set(k, v);
  const headers = {};
  if (useKey) {
    if (!hasKey()) die("Chưa có YOUTUBE_API_KEY (biến môi trường hoặc .env ở gốc repo). Xem docs/YOUTUBE-API.md mục 2.");
    u.searchParams.set("key", apiKey());
  } else headers.authorization = `Bearer ${await accessToken()}`;
  quota.units += COST[resource] ?? 1;
  return getJson(u, headers);
}

// YouTube Analytics API v2 — chỉ kênh mình sở hữu / được quản lý, cần OAuth.
export async function analytics(params) {
  const u = new URL("https://youtubeanalytics.googleapis.com/v2/reports");
  for (const [k, v] of Object.entries({ ids: "channel==MINE", ...params })) if (v !== undefined && v !== "") u.searchParams.set(k, v);
  const j = await getJson(u, { authorization: `Bearer ${await accessToken()}` });
  const cols = (j.columnHeaders || []).map((h) => h.name);
  return (j.rows || []).map((r) => Object.fromEntries(r.map((v, i) => [cols[i], v])));
}

// YouTube Reporting API — báo cáo CSV hằng ngày (lượt hiển thị thumbnail + CTR nằm ở đây).
export async function reporting(pathname, { method = "GET", body, raw = false } = {}) {
  const u = pathname.startsWith("http") ? new URL(pathname) : new URL(`https://youtubereporting.googleapis.com/v1/${pathname}`);
  const headers = { authorization: `Bearer ${await accessToken()}` };
  if (body) headers["content-type"] = "application/json";
  const r = await fetch(u, { method, headers, body: body ? JSON.stringify(body) : undefined });
  if (!r.ok) throw new Error(apiErr(r.status, await r.text()));
  return raw ? r.text() : r.json();
}

async function getJson(u, headers) {
  const r = await fetch(u, { headers });
  const txt = await r.text();
  if (!r.ok) throw new Error(apiErr(r.status, txt));
  return JSON.parse(txt);
}

function apiErr(status, txt) {
  let reason = "", msg = txt.slice(0, 300);
  try { const e = JSON.parse(txt).error; msg = e.message; reason = e.details?.find((d) => d.reason)?.reason || e.errors?.[0]?.reason || e.status || ""; } catch {}
  const hint = {
    quotaExceeded: "Hết hạn mức ngày của project (reset 0 giờ giờ Thái Bình Dương ≈ 14–15 giờ Việt Nam).",
    keyInvalid: "API key sai hoặc đã bị xoá.",
    API_KEY_INVALID: "API key sai hoặc đã bị xoá.",
    accessNotConfigured: "Chưa bật API này trong Google Cloud Console (APIs & Services → Library).",
    SERVICE_DISABLED: "Chưa bật API này trong Google Cloud Console (APIs & Services → Library).",
    forbidden: "Tài khoản đăng nhập không sở hữu / quản lý kênh này, hoặc thiếu quyền.",
    insufficientPermissions: "Token thiếu quyền — chạy lại yt-auth.mjs login (thêm --revenue nếu cần doanh thu).",
    PERMISSION_DENIED: "Token thiếu quyền hoặc tài khoản không quản lý kênh này.",
  }[reason] || (status === 401 ? "Token hết hạn — chạy lại yt-auth.mjs login." : "");
  return `YouTube API ${status} ${reason}: ${msg}${hint ? `\n→ ${hint}` : ""}`;
}

// ---------- Kênh / video ----------
function parseChannel(raw) {
  raw = String(raw).trim();
  let m;
  if (/^UC[\w-]{22}$/.test(raw)) return { id: raw };
  if ((m = raw.match(/youtube\.com\/channel\/(UC[\w-]{22})/))) return { id: m[1] };
  if ((m = raw.match(/youtube\.com\/@([^/?#]+)/))) return { handle: decodeURIComponent(m[1]) };
  if (raw.startsWith("@")) return { handle: raw.slice(1) };
  if ((m = raw.match(/youtube\.com\/(?:c|user)\/([^/?#]+)/))) return { legacy: decodeURIComponent(m[1]) };
  return { handle: raw };
}

export async function getChannel(ref, auth) {
  const part = "snippet,statistics,contentDetails,brandingSettings,status";
  const p = ref === "mine" ? { mine: "true" } : parseChannel(ref);
  let q;
  if (p.mine) q = { part, mine: "true" };
  else if (p.id) q = { part, id: p.id };
  else if (p.handle) q = { part, forHandle: p.handle };
  else {
    // /c/ và /user/ cũ: thử forUsername (1 đơn vị) trước, rồi mới search (100 đơn vị)
    const byUser = await data("channels", { part, forUsername: p.legacy }, auth);
    if (byUser.items?.length) return byUser.items[0];
    const s = await data("search", { part: "snippet", q: p.legacy, type: "channel", maxResults: 1 }, auth);
    const id = s.items?.[0]?.snippet?.channelId;
    if (!id) return null;
    q = { part, id };
  }
  const j = await data("channels", q, ref === "mine" ? "oauth" : auth);
  return j.items?.[0] || null;
}

// Video mới nhất qua playlist "uploads" (rẻ hơn search: 1 đơn vị / 50 video).
export async function recentVideos(uploadsId, n = 20, auth) {
  const ids = [];
  let pageToken;
  while (ids.length < n) {
    const j = await data("playlistItems", { part: "contentDetails", playlistId: uploadsId, maxResults: Math.min(50, n - ids.length), pageToken }, auth);
    ids.push(...(j.items || []).map((i) => i.contentDetails.videoId));
    pageToken = j.nextPageToken;
    if (!pageToken) break;
  }
  return videosById(ids, auth);
}

export async function videosById(ids, auth) {
  const out = [];
  for (let i = 0; i < ids.length; i += 50) {
    const j = await data("videos", { part: "snippet,statistics,contentDetails,status", id: ids.slice(i, i + 50).join(",") }, auth);
    out.push(...(j.items || []));
  }
  return out;
}

// ---------- Định dạng ----------
export const isoDur = (s) => {
  const m = String(s || "").match(/P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?/);
  return m ? (+m[1] || 0) * 86400 + (+m[2] || 0) * 3600 + (+m[3] || 0) * 60 + (+m[4] || 0) : 0;
};
export const mmss = (sec) => {
  sec = Math.round(sec);
  const h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60), s = sec % 60;
  return (h ? `${h}:${String(m).padStart(2, "0")}` : `${m}`) + `:${String(s).padStart(2, "0")}`;
};
export const num = (n) => (n === undefined || n === null || Number.isNaN(+n) ? "—" : Math.round(+n).toLocaleString("vi-VN"));
export const pct = (x, d = 1) => (x === undefined || x === null || !Number.isFinite(+x) ? "—" : `${(+x).toFixed(d).replace(".", ",")} %`);
export const day = (d) => new Date(d).toISOString().slice(0, 10);
export const addDays = (d, n) => { const t = new Date(d); t.setUTCDate(t.getUTCDate() + n); return day(t); };
const cell = (s) => String(s ?? "—").replace(/\|/g, "/").replace(/\s+/g, " ").trim();
export const table = (head, rows) =>
  [`| ${head.join(" | ")} |`, `|${head.map(() => "---").join("|")}|`, ...rows.map((r) => `| ${r.map(cell).join(" | ")} |`)].join("\n");

// ---------- Lượt hiển thị + CTR (cache từ yt-reach.mjs) ----------
export const REACH_DB = path.join(ROOT, "work/yt/reach.json");
export function sumReach(byDay, from, to) {
  let impressions = 0, clicks = 0;
  for (const [d, [i, c]] of Object.entries(byDay || {})) if (d >= from && d <= to) { impressions += i; clicks += c; }
  return { impressions, ctr: impressions ? (clicks / impressions) * 100 : null };
}
export function reachFor(videoId, from, to) {
  if (!fs.existsSync(REACH_DB)) return null;
  const db = JSON.parse(fs.readFileSync(REACH_DB, "utf8"));
  if (!db.videos[videoId]) return null;
  return { ...sumReach(db.videos[videoId], from, to), lastDate: db.lastDate };
}
