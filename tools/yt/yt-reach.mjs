#!/usr/bin/env node
// Lượt hiển thị thumbnail + CTR của kênh mình — lấy từ YouTube Reporting API (Analytics API không trả hai số này).
//   node tools/yt/yt-reach.mjs setup    tạo job báo cáo hằng ngày "channel_reach_basic_a1" (làm MỘT lần; báo cáo đầu có sau ~1–2 ngày)
//   node tools/yt/yt-reach.mjs pull     tải các báo cáo mới về work/yt/reach/ rồi gộp thành work/yt/reach.json
//   node tools/yt/yt-reach.mjs show [VIDEO_ID] [--days 28]   in lượt hiển thị + CTR theo video
// Cần đăng nhập: node tools/yt/yt-auth.mjs login. Báo cáo chỉ giữ trên Google ~60 ngày → chạy pull ít nhất mỗi tháng
// (hoặc để chủ nhật chạy cùng lúc ghi số). work/ đã gitignore: số liệu ở lại máy, không commit.
import fs from "node:fs";
import path from "node:path";
import { args, die, reporting, ROOT, num, pct, table, addDays, day, REACH_DB as DB, sumReach } from "./yt-lib.mjs";

const TYPE = "channel_reach_basic_a1";
const DIR = path.join(ROOT, "work/yt/reach");
const { flags, pos } = args();
const cmd = pos[0] || "pull";

const findJob = async () => (await reporting("jobs")).jobs?.find((j) => j.reportTypeId === TYPE);

if (cmd === "setup") {
  const types = (await reporting("reportTypes")).reportTypes?.map((t) => t.id) || [];
  if (!types.includes(TYPE)) die(`Kênh này không có loại báo cáo ${TYPE}. Có: ${types.join(", ") || "(trống)"}`);
  const j = await findJob();
  if (j) console.log(`Đã có job ${j.id} (tạo ${j.createTime}). Chạy "pull" để tải.`);
  else {
    const n = await reporting("jobs", { method: "POST", body: { reportTypeId: TYPE, name: "vis-reach" } });
    console.log(`Đã tạo job ${n.id}. Google cần ~1–2 ngày để ra báo cáo đầu (thường kèm dữ liệu lùi về trước một ít). Sau đó: node tools/yt/yt-reach.mjs pull`);
  }
} else if (cmd === "pull") {
  const j = await findJob();
  if (!j) die('Chưa có job. Chạy trước: node tools/yt/yt-reach.mjs setup');
  fs.mkdirSync(DIR, { recursive: true });
  let pageToken, got = 0, all = 0;
  do {
    const r = await reporting(`jobs/${j.id}/reports${pageToken ? `?pageToken=${pageToken}` : ""}`);
    for (const rep of r.reports || []) {
      all++;
      const f = path.join(DIR, `${day(rep.startTime)}_${rep.id}.csv`);
      if (fs.existsSync(f)) continue;
      fs.writeFileSync(f, await reporting(rep.downloadUrl, { raw: true }));
      got++;
    }
    pageToken = r.nextPageToken;
  } while (pageToken);
  console.log(`Báo cáo trên Google: ${all} · tải mới: ${got}`);
  if (!all) console.log("Chưa có báo cáo nào — job mới tạo thì chờ 1–2 ngày.");
  rebuild();
} else if (cmd === "show") {
  if (!fs.existsSync(DB)) die("Chưa có work/yt/reach.json. Chạy: node tools/yt/yt-reach.mjs pull");
  const db = JSON.parse(fs.readFileSync(DB, "utf8"));
  const days = +flags.days || 28, from = addDays(db.lastDate, -days + 1);
  const rows = Object.entries(db.videos)
    .filter(([id]) => !pos[1] || id === pos[1])
    .map(([id, byDay]) => { const s = sumReach(byDay, from, db.lastDate); return [id, s.impressions, s.ctr]; })
    .filter((r) => r[1] > 0).sort((a, b) => b[1] - a[1]);
  console.log(`Lượt hiển thị thumbnail + CTR, ${from} → ${db.lastDate}\n`);
  console.log(table(["Video", "Hiển thị", "CTR"], rows.map(([id, i, c]) => [`https://youtu.be/${id}`, num(i), pct(c)])));
} else die("Lệnh: setup | pull | show [VIDEO_ID] [--days 28]");

// Gộp mọi CSV thành { videos: { id: { "YYYY-MM-DD": [hiển thị, lượt bấm] } }, lastDate }.
// Đọc cột theo tên trên dòng tiêu đề; Google đổi cột thì báo rõ thay vì ghi số sai.
function rebuild() {
  const videos = {};
  let lastDate = "", files = 0;
  for (const f of fs.readdirSync(DIR).filter((f) => f.endsWith(".csv")).sort()) {
    const lines = fs.readFileSync(path.join(DIR, f), "utf8").trim().split(/\r?\n/);
    if (lines.length < 2) continue;
    const h = lines[0].split(",");
    const iD = h.indexOf("date"), iV = h.indexOf("video_id");
    const iI = h.findIndex((c) => /thumbnail_impressions$/.test(c)), iC = h.findIndex((c) => /thumbnail_impressions_ctr$/.test(c));
    if ([iD, iV, iI, iC].includes(-1)) die(`Cột lạ trong ${f}: ${h.join(", ")} — cần sửa yt-reach.mjs theo cột mới.`);
    files++;
    for (const line of lines.slice(1)) {
      const c = line.split(",");
      const d = `${c[iD].slice(0, 4)}-${c[iD].slice(4, 6)}-${c[iD].slice(6, 8)}`, imp = +c[iI] || 0;
      const v = (videos[c[iV]] ??= {}), cur = (v[d] ??= [0, 0]);
      let ctr = +c[iC] || 0;
      if (ctr > 1) ctr /= 100; // phòng khi Google trả phần trăm thay vì tỉ lệ
      cur[0] += imp; cur[1] += imp * ctr;
      if (d > lastDate) lastDate = d;
    }
  }
  fs.writeFileSync(DB, JSON.stringify({ updated: new Date().toISOString(), lastDate, videos }));
  console.log(`Đã gộp ${files} file → work/yt/reach.json (dữ liệu tới ${lastDate || "—"}, ${Object.keys(videos).length} video)`);
}

