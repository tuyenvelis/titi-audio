#!/usr/bin/env node
// Đăng gói lên kênh qua YouTube Data API v3 (gọi từ `titi publish`, titi/publish.py — không chạy tay).
//   node tools/yt/yt-publish.mjs run <job.json> <state.json>   làm từng việc trong job, ghi state sau MỖI bước (chạy lại = làm tiếp chỗ dở)
//   node tools/yt/yt-publish.mjs thumbs <job.json> <state.json> đặt bìa Short — chỉ sau khi YouTube xử lý xong (API: đặt sớm
//                                                             thì YouTube trả OK nhưng Short không nhận bìa)
//   node tools/yt/yt-publish.mjs status <id,id,…>             trạng thái xử lý / công khai của video (JSON ra stdout)
// Cần token có quyền đăng: node tools/yt/yt-auth.mjs login --upload
// Hạn mức (06/12/2026): videos.insert bucket riêng 1 đơn vị/lần, 100 video/ngày; còn lại chung 10.000/ngày
// (thumbnails.set 50, captions.insert 400, playlists/playlistItems.insert 50, list 1).
import fs from "node:fs";
import path from "node:path";
import { args, accessToken, hasScope, readToken, SCOPES_UPLOAD, die } from "./yt-lib.mjs";

const { pos } = args();
const API = "https://www.googleapis.com/youtube/v3";
const UP = "https://www.googleapis.com/upload/youtube/v3";
const CHUNK = 8 * 1024 * 1024;                       // bội số 256 KiB
const say = (s) => console.log(s);


function needUpload() {
  if (!readToken()) die("Chưa đăng nhập kênh. Chạy: node tools/yt/yt-auth.mjs login --upload");
  const miss = SCOPES_UPLOAD.filter((s) => !hasScope(s));
  if (miss.length) die(`Token chưa có quyền đăng (${miss.map((s) => s.split("/").pop()).join(", ")}). Chạy: node tools/yt/yt-auth.mjs login --upload`);
}

async function call(url, { method = "GET", body, headers = {}, raw = false } = {}) {
  for (let i = 0; ; i++) {
    const r = await fetch(url, { method, body, headers: { authorization: `Bearer ${await accessToken()}`, ...headers } });
    if (r.status >= 500 && i < 4) { await sleep(2000 * 2 ** i); continue; }
    const txt = await r.text();
    if (!r.ok) throw new Error(errMsg(r.status, txt));
    return raw ? { r, txt } : (txt ? JSON.parse(txt) : {});
  }
}

function errMsg(status, txt) {
  let reason = "", msg = txt.slice(0, 300);
  try { const e = JSON.parse(txt).error; msg = e.message; reason = e.errors?.[0]?.reason || e.status || ""; } catch {}
  const hint = {
    quotaExceeded: "Hết hạn mức ngày (reset 0 giờ giờ Thái Bình Dương ≈ 14–15 giờ Việt Nam). Chạy lại titi publish sau giờ đó, làm tiếp chỗ dở.",
    uploadLimitExceeded: "Kênh chạm giới hạn số video đăng trong ngày của YouTube. Chạy lại sau.",
    insufficientPermissions: "Token thiếu quyền — chạy node tools/yt/yt-auth.mjs login --upload.",
    uploadRateLimitExceeded: "YouTube tạm chặn vì đặt quá nhiều ảnh bìa trong thời gian ngắn. Các bước khác vẫn làm tiếp, ảnh bìa làm bù sau.",
    forbidden: "Tài khoản không có quyền với kênh/video này, hoặc kênh chưa xác minh số điện thoại (thumbnail tùy chỉnh).",
  }[reason] || (status === 401 ? "Token hết hạn — chạy node tools/yt/yt-auth.mjs login --upload." : "");
  return `YouTube API ${status} ${reason}: ${msg}${hint ? `\n→ ${hint}` : ""}`;
}

const sleep = (ms) => new Promise((ok) => setTimeout(ok, ms));
const load = (f, d) => (fs.existsSync(f) ? JSON.parse(fs.readFileSync(f, "utf8")) : d);
const save = (f, j) => { fs.mkdirSync(path.dirname(f), { recursive: true }); fs.writeFileSync(f, JSON.stringify(j, null, 1)); };

// ---------- tải video (resumable, nối lại khi rớt mạng; phiên tải lưu trong state để chạy lại tiếp được) ----------
async function uploadVideo(item, st, stateFile, state) {
  const size = fs.statSync(item.file).size;
  if (!st.session) {
    const meta = {
      snippet: { title: item.title, description: item.description, tags: item.tags, categoryId: item.categoryId || "24",
                 defaultLanguage: "vi", defaultAudioLanguage: "vi" },
      status: { privacyStatus: item.publishAt ? "private" : item.privacy || "public", selfDeclaredMadeForKids: false,
                containsSyntheticMedia: true, ...(item.publishAt ? { publishAt: item.publishAt } : {}) },
    };
    const { r } = await call(`${UP}/videos?uploadType=resumable&part=snippet,status`, {
      method: "POST", raw: true, body: JSON.stringify(meta),
      headers: { "content-type": "application/json; charset=UTF-8", "x-upload-content-length": String(size), "x-upload-content-type": "video/mp4" },
    });
    st.session = r.headers.get("location");
    if (!st.session) throw new Error("YouTube không trả địa chỉ phiên tải");
    save(stateFile, state);
  }
  let off = await uploaded(st.session, size);
  const fd = fs.openSync(item.file, "r");
  try {
    let lastPct = -1;
    while (off < size) {
      const n = Math.min(CHUNK, size - off);
      const buf = Buffer.alloc(n);
      fs.readSync(fd, buf, 0, n, off);
      let r;
      try {
        r = await fetch(st.session, { method: "PUT", body: buf, headers: { authorization: `Bearer ${await accessToken()}`,
          "content-length": String(n), "content-range": `bytes ${off}-${off + n - 1}/${size}` } });
      } catch (e) {                                   // rớt mạng: hỏi YouTube đã nhận tới đâu rồi tải tiếp
        say(`  … mạng lỗi (${e.message}), nối lại`);
        await sleep(3000);
        off = await uploaded(st.session, size);
        continue;
      }
      if (r.status === 308) { off = nextOffset(r, off + n); }
      else if (r.ok) { const j = await r.json(); st.id = j.id; off = size; }
      else if (r.status >= 500) { await sleep(3000); off = await uploaded(st.session, size); }
      else throw new Error(errMsg(r.status, await r.text()));
      const pct = Math.floor((off / size) * 100);
      if (pct >= lastPct + 10 || off === size) { say(`  ↑ ${item.label}: ${pct}%`); lastPct = pct; }
    }
  } finally { fs.closeSync(fd); }
  if (!st.id) throw new Error("tải xong nhưng không nhận được mã video");
}

function nextOffset(r, dflt) {
  const m = (r.headers.get("range") || "").match(/bytes=0-(\d+)/);
  return m ? Number(m[1]) + 1 : dflt;
}

async function uploaded(session, size) {
  const r = await fetch(session, { method: "PUT", headers: { authorization: `Bearer ${await accessToken()}`, "content-range": `bytes */${size}`, "content-length": "0" } });
  if (r.status === 308) return nextOffset(r, 0);
  if (r.ok) return size;
  if (r.status === 404 || r.status === 410) throw new Error("phiên tải hết hạn — xoá mục session trong upload/publish_state.json rồi chạy lại");
  throw new Error(errMsg(r.status, await r.text()));
}

// ---------- các bước sau tải ----------
async function setThumb(id, file) {
  const type = file.toLowerCase().endsWith(".png") ? "image/png" : "image/jpeg";
  await call(`${UP}/thumbnails/set?videoId=${id}`, { method: "POST", body: fs.readFileSync(file), headers: { "content-type": type } });
}

async function insertCaption(id, file) {
  const b = "titi" + Date.now();
  const meta = JSON.stringify({ snippet: { videoId: id, language: "vi", name: "Tiếng Việt", isDraft: false } });
  const body = Buffer.concat([
    Buffer.from(`--${b}\r\ncontent-type: application/json; charset=UTF-8\r\n\r\n${meta}\r\n--${b}\r\ncontent-type: application/octet-stream\r\n\r\n`),
    fs.readFileSync(file), Buffer.from(`\r\n--${b}--`)]);
  await call(`${UP}/captions?uploadType=multipart&part=snippet`, { method: "POST", body, headers: { "content-type": `multipart/related; boundary=${b}` } });
}

async function playlistId(title, cache) {
  if (cache[title]) return cache[title];
  let page = "";
  do {
    const j = await call(`${API}/playlists?part=snippet&mine=true&maxResults=50${page ? `&pageToken=${page}` : ""}`);
    const hit = (j.items || []).find((p) => p.snippet.title === title);
    if (hit) return (cache[title] = hit.id);
    page = j.nextPageToken || "";
  } while (page);
  const j = await call(`${API}/playlists?part=snippet,status`, { method: "POST", headers: { "content-type": "application/json" },
    body: JSON.stringify({ snippet: { title, defaultLanguage: "vi" }, status: { privacyStatus: "public" } }) });
  say(`  + tạo playlist «${title}»`);
  return (cache[title] = j.id);
}

async function addToPlaylist(id, title, cache) {
  const pl = await playlistId(title, cache);
  await call(`${API}/playlistItems?part=snippet`, { method: "POST", headers: { "content-type": "application/json" },
    body: JSON.stringify({ snippet: { playlistId: pl, resourceId: { kind: "youtube#video", videoId: id } } }) });
}

// ---------- chạy job ----------
async function run(jobFile, stateFile) {
  if (!jobFile || !stateFile) die("thiếu job.json / state.json");
  needUpload();
  const job = load(jobFile, null);
  if (!job) die(`không đọc được ${jobFile}`);
  const state = load(stateFile, { items: {} });
  state.items ||= {};
  state.playlists ||= {};
  let wait = 0;                                      // bước bị YouTube chặn tạm: làm nốt bước khác, thoát mã 4 để titi làm bù sau
  for (const item of job.items) {
    const st = (state.items[item.key] ||= { done: [] });
    const step = async (name, fn) => {
      if (st.done.includes(name)) return;
      if ((await fn()) === false) return;            // chưa xong → không ghi là đã làm
      st.done.push(name);
      save(stateFile, state);
    };
    // Short cần link video dài: thay sau khi video dài có mã
    const fill = (s) => (s || "").replaceAll("{LONG_URL}", state.items[job.long_key]?.id ? `https://youtu.be/${state.items[job.long_key].id}` : "{LONG_URL}");
    if (fill(item.description).includes("{LONG_URL}")) throw new Error(`${item.label}: chưa có mã video dài để điền link`);
    item.description = fill(item.description);
    say(`▶ ${item.label}`);
    await step("upload", () => uploadVideo(item, st, stateFile, state));
    say(`  ✔ ${item.label}: https://youtu.be/${st.id}${item.publishAt ? ` · hẹn công khai ${item.publishAt}` : ""}`);
    if (item.thumbnail && item.k === undefined) await step("thumbnail", async () => {   // bìa Short: lệnh thumbs, sau xử lý
      try { await setThumb(st.id, item.thumbnail); say("  ✔ thumbnail"); }
      catch (e) {
        if (/ 429 /.test(e.message)) { wait++; say(`  ⚠ ảnh bìa chưa đặt được: ${e.message}`); return false; }
        if (!item.thumbnail_optional) throw e; say(`  ⚠ thumbnail bỏ qua: ${e.message.split("\n")[0]}`);
      }
    });
    if (item.captions) await step("captions", async () => { await insertCaption(st.id, item.captions); say("  ✔ phụ đề"); });
    if (item.playlist) await step("playlist", async () => { await addToPlaylist(st.id, item.playlist, state.playlists); say(`  ✔ playlist «${item.playlist}»`); });
  }
  if (!wait) state.finished = new Date().toISOString();
  save(stateFile, state);
  if (wait) process.exitCode = 4;
}

async function thumbs(jobFile, stateFile) {
  if (!jobFile || !stateFile) die("thiếu job.json / state.json");
  needUpload();
  const job = load(jobFile, null), state = load(stateFile, { items: {} });
  const todo = job.items.filter((it) => it.k !== undefined && it.thumbnail && state.items?.[it.key]?.id
                                  && !state.items[it.key].done.includes("thumbnail_processed"));
  if (!todo.length) return say("  · bìa Short: không còn Short nào chờ đặt bìa");
  const j = await call(`${API}/videos?part=processingDetails&id=${todo.map((it) => state.items[it.key].id).join(",")}`);
  const ready = new Set((j.items || []).filter((v) => v.processingDetails?.processingStatus === "succeeded").map((v) => v.id));
  let left = 0;
  for (const it of todo) {
    const st = state.items[it.key];
    if (!ready.has(st.id)) { left++; say(`  … ${it.label}: YouTube chưa xử lý xong — chưa đặt bìa`); continue; }
    try {
      await setThumb(st.id, it.thumbnail);
      st.done.push("thumbnail_processed");
      save(stateFile, state);
      say(`  ✔ bìa ${it.label}`);
    } catch (e) { left++; say(`  ✘ bìa ${it.label}: ${e.message.split("\n")[0]}`); }
  }
  if (left) process.exitCode = 3;
}

async function status(ids) {
  if (!ids) die("thiếu id");
  const j = await call(`${API}/videos?part=status,processingDetails,snippet&id=${ids}`);
  console.log(JSON.stringify((j.items || []).map((v) => ({
    id: v.id, title: v.snippet?.title, privacy: v.status?.privacyStatus, publishAt: v.status?.publishAt || null,
    upload: v.status?.uploadStatus, processing: v.processingDetails?.processingStatus || null,
  }))));
}

// Chạy sau khi mọi const/hàm ở trên đã khởi tạo (await ở đầu file gây lỗi "Cannot access … before initialization")
if (pos[0] === "run") await run(pos[1], pos[2]);
else if (pos[0] === "thumbs") await thumbs(pos[1], pos[2]);
else if (pos[0] === "status") await status(pos[1]);
else die("Lệnh: run <job.json> <state.json> | thumbs <job.json> <state.json> | status <id,id,…>");
