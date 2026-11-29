#!/usr/bin/env node
// Kiểm nhanh một kênh bằng dữ liệu CÔNG KHAI (Data API v3) — dùng cho kênh mình lẫn kênh đối thủ.
//   node tools/yt/yt-channel.mjs @handle | UC… | https://youtube.com/@… | mine   [--videos 30] [--out file.md] [--json]
// Cần YOUTUBE_API_KEY (hoặc đã đăng nhập yt-auth.mjs; "mine" luôn dùng OAuth).
// Hạn mức: ~3 đơn vị cho 30 video (channels 1 + playlistItems 1 + videos 1). Link /c/ hoặc /user/ cũ có thể tốn thêm 100 (search).
// In ra: thông số kênh, nhịp đăng, dài vs Shorts, trung vị lượt xem, video vượt trội (≥ 2× trung vị), bảng video mới nhất.
// Lưu ý: số người đăng ký công khai bị làm tròn 3 chữ số; không có CTR / thời lượng xem (chỉ kênh mình, qua yt-report.mjs).
import fs from "node:fs";
import { args, die, getChannel, recentVideos, isoDur, mmss, num, pct, day, table, quota } from "./yt-lib.mjs";

const { flags, pos } = args();
if (!pos[0]) die("Cách dùng: node tools/yt/yt-channel.mjs <@handle | UC… | link kênh | mine> [--videos 30] [--out file.md] [--json]");
const N = Math.min(+flags.videos || 30, 500);
const SHORT_MAX = 180; // Shorts ≤ 3 phút (API không có cờ Shorts; ước theo thời lượng, video dọc ≤ 3 phút)

const ch = await getChannel(pos[0]);
if (!ch) die(`Không tìm thấy kênh: ${pos[0]}`);
const vids = await recentVideos(ch.contentDetails.relatedPlaylists.uploads, N);
const now = Date.now();

const rows = vids.map((v) => {
  const sec = isoDur(v.contentDetails.duration), views = +v.statistics.viewCount || 0;
  const likes = +v.statistics.likeCount || 0, comments = +v.statistics.commentCount || 0;
  const ageDays = Math.max(1, (now - Date.parse(v.snippet.publishedAt)) / 864e5);
  return {
    id: v.id, title: v.snippet.title, date: day(v.snippet.publishedAt), sec, kind: sec <= SHORT_MAX ? "Short" : "Dài",
    live: v.snippet.liveBroadcastContent !== "none" || !!v.liveStreamingDetails,
    views, likes, comments, perDay: views / ageDays, eng: views ? ((likes + comments) / views) * 100 : null,
  };
});

if (flags.json) { console.log(JSON.stringify({ channel: ch, videos: rows, quotaUnits: quota.units }, null, 1)); process.exit(0); }

const med = (a) => { if (!a.length) return 0; const s = [...a].sort((x, y) => x - y), m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
const long = rows.filter((r) => r.kind === "Dài"), shorts = rows.filter((r) => r.kind === "Short");
const gaps = rows.slice(0, -1).map((r, i) => (Date.parse(r.date) - Date.parse(rows[i + 1].date)) / 864e5);
const s = ch.statistics;
const medLong = med(long.map((r) => r.views)), medShort = med(shorts.map((r) => r.views));
const out = (r) => (r.kind === "Dài" ? medLong : medShort) > 0 && r.views >= 2 * (r.kind === "Dài" ? medLong : medShort);

const md = [];
md.push(`# Kênh ${ch.snippet.title} (${ch.snippet.customUrl || ch.id})`);
md.push(`Lấy lúc ${new Date().toLocaleString("vi-VN", { timeZone: "Asia/Ho_Chi_Minh" })} · ${rows.length} video gần nhất · tốn ~${quota.units} đơn vị hạn mức\n`);
md.push(`- ID: \`${ch.id}\` · tạo ${day(ch.snippet.publishedAt)} · quốc gia ${ch.snippet.country || "—"}`);
md.push(`- Người đăng ký: ${s.hiddenSubscriberCount ? "ẩn" : num(s.subscriberCount)} · tổng lượt xem ${num(s.viewCount)} · ${num(s.videoCount)} video`);
md.push(`- Lượt xem / người đăng ký (cả kênh): ${s.subscriberCount > 0 ? (s.viewCount / s.subscriberCount).toFixed(0) : "—"}`);
md.push(`- Nhịp đăng: trung bình ${gaps.length ? (gaps.reduce((a, b) => a + b, 0) / gaps.length).toFixed(1).replace(".", ",") : "—"} ngày/video · dài nhất ${gaps.length ? Math.max(...gaps).toFixed(0) : "—"} ngày không đăng`);
md.push(`- Video dài: ${long.length} cái, trung vị ${num(medLong)} lượt xem, dài trung vị ${long.length ? mmss(med(long.map((r) => r.sec))) : "—"}`);
md.push(`- Shorts (≤ 3 phút): ${shorts.length} cái, trung vị ${num(medShort)} lượt xem`);
md.push(`- Tương tác (thích + bình luận) / lượt xem, trung vị: ${pct(med(rows.filter((r) => r.eng !== null).map((r) => r.eng)), 2)}`);
const kw = ch.brandingSettings?.channel?.keywords;
if (kw) md.push(`- Từ khoá kênh: ${kw}`);

const top = rows.filter(out).sort((a, b) => b.views - a.views).slice(0, 8);
md.push(`\n## Video vượt trội (≥ 2× trung vị cùng loại) — học tiêu đề / thumbnail / đề tài từ đây`);
md.push(top.length ? table(["Ngày", "Loại", "Tiêu đề", "Lượt xem", "× trung vị"], top.map((r) => [r.date, r.kind, `[${r.title}](https://youtu.be/${r.id})`, num(r.views), (r.views / (r.kind === "Dài" ? medLong : medShort)).toFixed(1)])) : "Không có.");

md.push(`\n## ${rows.length} video gần nhất`);
md.push(table(["Ngày", "Loại", "Dài", "Tiêu đề", "Lượt xem", "Xem/ngày", "Thích", "B.luận", "Tương tác"],
  rows.map((r) => [r.date, r.kind + (r.live ? " (live)" : ""), mmss(r.sec), `[${r.title}](https://youtu.be/${r.id})`, num(r.views), num(r.perDay), num(r.likes), num(r.comments), pct(r.eng, 2)])));

const text = md.join("\n") + "\n";
if (flags.out) { fs.writeFileSync(flags.out, text); console.log(`Đã ghi ${flags.out}`); }
else console.log(text);
