#!/usr/bin/env node
// Số liệu RIÊNG của kênh mình (YouTube Analytics API, cần: node tools/yt/yt-auth.mjs login). Chỉ đọc.
//
//   node tools/yt/yt-report.mjs channel [--days 28]
//       Tổng quan N ngày: lượt xem, giờ xem, AVD, đăng ký ±, nguồn lưu lượng, thiết bị, người đã/chưa đăng ký,
//       top video theo giờ xem, tiến độ điều kiện kiếm tiền (YPP) 365 ngày.
//
//   node tools/yt/yt-report.mjs video <VIDEO_ID> [--moc 24h|7d|28d] [--project stories/<id>] [--append]
//       Số của một video từ ngày đăng tới mốc: lượt xem, AVD (phút + %), giữ ở 0:30, nguồn chính, đăng ký mới,
//       3 điểm rơi lớn trên đường giữ chân → đổi ra giây → chương (chapters.json) + câu thoại (transcript.json) của project.
//       Hiển thị + CTR lấy từ cache yt-reach.mjs nếu có. --append ghi thêm một dòng vào data/SO-LIEU.md
//       (kênh khác: --so-lieu kenh-thi-ra-la-vay/SO-LIEU.md).
//
// Analytics trễ 1–3 ngày và tính theo NGÀY (giờ Thái Bình Dương): "24h" = ngày đăng + 1 ngày, gần đúng.
// Hạn mức Analytics API tách riêng Data API; mỗi lệnh ở đây chỉ vài truy vấn.
import fs from "node:fs";
import path from "node:path";
import { args, die, analytics, data, videosById, reachFor, isoDur, mmss, num, pct, day, addDays, table, ROOT } from "./yt-lib.mjs";

const { flags, pos } = args();
const today = day(Date.now());

const SRC = {
  YT_SEARCH: "Tìm kiếm", RELATED_VIDEO: "Đề xuất", SUBSCRIBER: "Duyệt (trang chủ / đăng ký)", SHORTS: "Shorts feed",
  EXT_URL: "Ngoài YouTube", NO_LINK_OTHER: "Trực tiếp / không rõ", PLAYLIST: "Playlist", YT_PLAYLIST_PAGE: "Trang playlist",
  YT_CHANNEL: "Trang kênh", NOTIFICATION: "Thông báo", END_SCREEN: "Màn hình kết thúc", ANNOTATION: "Thẻ (cards)",
  HASHTAGS: "Hashtag", YT_OTHER_PAGE: "Trang khác", ADVERTISING: "Quảng cáo", NO_LINK_EMBEDDED: "Nhúng",
  VIDEO_REMIXES: "Remix", SOUND_PAGE: "Trang âm thanh", LIVE_REDIRECT: "Chuyển từ live", CAMPAIGN_CARD: "Thẻ chiến dịch", PRODUCT_PAGE: "Trang sản phẩm",
};
const DEV = { MOBILE: "Điện thoại", DESKTOP: "Máy tính", TV: "TV", TABLET: "Máy tính bảng", GAME_CONSOLE: "Máy chơi game", UNKNOWN_PLATFORM: "Khác" };

if (pos[0] === "channel") await channel();
else if (pos[0] === "video" && pos[1]) await video(pos[1]);
else die("Cách dùng:\n  node tools/yt/yt-report.mjs channel [--days 28]\n  node tools/yt/yt-report.mjs video <VIDEO_ID> [--moc 24h|7d|28d] [--project stories/<id>] [--append]");

async function channel() {
  const days = +flags.days || 28;
  const end = addDays(today, -1), start = addDays(end, -days + 1);
  const base = { startDate: start, endDate: end };
  const M = "views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,subscribersGained,subscribersLost,likes,shares,comments";
  const [tot] = await analytics({ ...base, metrics: M });
  const out = [`# Kênh của mình — ${start} → ${end} (${days} ngày)\n`];
  if (!tot) return console.log(out[0] + "Chưa có dữ liệu trong khoảng này.");
  out.push(`- Lượt xem ${num(tot.views)} · giờ xem ${num(tot.estimatedMinutesWatched / 60)} · AVD ${mmss(tot.averageViewDuration)} (${pct(tot.averageViewPercentage)})`);
  out.push(`- Đăng ký +${num(tot.subscribersGained)} / −${num(tot.subscribersLost)} (ròng ${num(tot.subscribersGained - tot.subscribersLost)}) · thích ${num(tot.likes)} · chia sẻ ${num(tot.shares)} · bình luận ${num(tot.comments)}`);

  const share = (rows, key, map) => {
    const sum = rows.reduce((a, r) => a + r.views, 0) || 1;
    return table(["Nguồn", "Lượt xem", "Tỉ lệ", "Phút xem"], rows.sort((a, b) => b.views - a.views).map((r) => [map[r[key]] || r[key], num(r.views), pct((r.views / sum) * 100), num(r.estimatedMinutesWatched)]));
  };
  const src = await analytics({ ...base, metrics: "views,estimatedMinutesWatched", dimensions: "insightTrafficSourceType" });
  out.push(`\n## Nguồn lưu lượng\n${share(src, "insightTrafficSourceType", SRC)}`);
  const top1 = src.sort((a, b) => b.views - a.views)[0];
  if (top1 && top1.views / src.reduce((a, r) => a + r.views, 0) >= 0.8) out.push(`\n> Cảnh báo: ≥ 80 % lượt xem từ một nguồn (${SRC[top1.insightTrafficSourceType] || top1.insightTrafficSourceType}) — kênh dễ tụt khi nguồn đó đổi.`);
  out.push(`\n## Thiết bị\n${share(await analytics({ ...base, metrics: "views,estimatedMinutesWatched", dimensions: "deviceType" }), "deviceType", DEV)}`);
  out.push(`\n## Đã / chưa đăng ký\n${share(await analytics({ ...base, metrics: "views,estimatedMinutesWatched", dimensions: "subscribedStatus" }), "subscribedStatus", { SUBSCRIBED: "Đã đăng ký", UNSUBSCRIBED: "Chưa đăng ký" })}`);

  const top = await analytics({ ...base, metrics: "estimatedMinutesWatched,views,averageViewDuration,averageViewPercentage,subscribersGained", dimensions: "video", sort: "-estimatedMinutesWatched", maxResults: 10 });
  const info = Object.fromEntries((await videosById(top.map((r) => r.video), "oauth")).map((v) => [v.id, v]));
  out.push(`\n## Top 10 video theo giờ xem`);
  out.push(table(["Video", "Lượt xem", "Giờ xem", "AVD", "% xem", "Đăng ký"], top.map((r) => [`[${info[r.video]?.snippet.title || r.video}](https://youtu.be/${r.video})`, num(r.views), num(r.estimatedMinutesWatched / 60), mmss(r.averageViewDuration), pct(r.averageViewPercentage), num(r.subscribersGained)])));

  // YPP: giờ xem video dài công khai 365 ngày + người đăng ký. Tách Shorts bằng creatorContentType nếu API cho; không thì ghi rõ là gồm cả Shorts.
  const y0 = addDays(end, -364);
  let hours, note = "";
  try {
    const rows = await analytics({ startDate: y0, endDate: end, metrics: "estimatedMinutesWatched,views", dimensions: "creatorContentType" });
    hours = rows.filter((r) => r.creatorContentType !== "SHORTS").reduce((a, r) => a + r.estimatedMinutesWatched, 0) / 60;
    const s90 = await analytics({ startDate: addDays(end, -89), endDate: end, metrics: "views", dimensions: "creatorContentType" });
    note = ` · lượt xem Shorts 90 ngày ${num(s90.find((r) => r.creatorContentType === "SHORTS")?.views || 0)}`;
  } catch {
    const [r] = await analytics({ startDate: y0, endDate: end, metrics: "estimatedMinutesWatched" });
    hours = (r?.estimatedMinutesWatched || 0) / 60;
    note = " (gồm cả Shorts — số thật để xét YPP thấp hơn)";
  }
  const me = (await data("channels", { part: "statistics", mine: "true" }, "oauth")).items?.[0]?.statistics || {};
  out.push(`\n## Tiến độ kiếm tiền (YPP) — kiểm lại điều kiện hiện hành trong YouTube Studio → Kiếm tiền`);
  out.push(`- Người đăng ký: ${num(me.subscriberCount)} · giờ xem video dài 365 ngày: ${num(hours)}${note}`);
  out.push(`- Mốc tham khảo: 500 ĐK + 3.000 giờ (mức mở rộng) · 1.000 ĐK + 4.000 giờ (mức quảng cáo); hoặc theo lượt xem Shorts 90 ngày.`);
  console.log(out.join("\n"));
}

async function video(id) {
  const [v] = await videosById([id], "oauth");
  if (!v) die(`Không thấy video ${id} (hoặc không thuộc kênh đang đăng nhập).`);
  const dur = isoDur(v.contentDetails.duration);
  const pub = day(v.snippet.publishedAt);
  const moc = flags.moc || "7d";
  const span = { "24h": 1, "7d": 7, "28d": 28 }[moc];
  if (!span) die("--moc chỉ nhận 24h, 7d, 28d");
  let end = addDays(pub, span), warn = "";
  if (end >= today) { end = addDays(today, -1); warn = `\n> Chưa đủ mốc ${moc}: số tính tới ${end} (Analytics trễ 1–3 ngày, có thể còn thiếu).`; }
  if (end < pub) die("Video vừa đăng, Analytics chưa có số. Chờ 1–2 ngày.");
  const base = { startDate: pub, endDate: end, filters: `video==${id}` };

  const [m] = await analytics({ ...base, metrics: "views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,subscribersGained,subscribersLost,likes,shares,comments" });
  const src = (await analytics({ ...base, metrics: "views", dimensions: "insightTrafficSourceType" })).sort((a, b) => b.views - a.views);
  const srcSum = src.reduce((a, r) => a + r.views, 0) || 1;
  let curve = [];
  try {
    curve = await analytics({ ...base, metrics: "audienceWatchRatio,relativeRetentionPerformance", dimensions: "elapsedVideoTimeRatio", sort: "elapsedVideoTimeRatio" });
  } catch (e) { warn += `\n> Không lấy được đường giữ chân: ${e.message.split("\n")[0]}`; }
  const reach = reachFor(id, pub, end);

  // Giữ ở 0:30 (nội suy) và 3 điểm rơi lớn nhất
  const at = (sec) => {
    if (!curve.length) return null;
    const x = sec / dur, i = curve.findIndex((p) => p.elapsedVideoTimeRatio >= x);
    if (i <= 0) return curve[Math.max(0, i)].audienceWatchRatio;
    const a = curve[i - 1], b = curve[i], t = (x - a.elapsedVideoTimeRatio) / (b.elapsedVideoTimeRatio - a.elapsedVideoTimeRatio);
    return a.audienceWatchRatio + t * (b.audienceWatchRatio - a.audienceWatchRatio);
  };
  const hold30 = dur > 30 ? at(30) : null;
  const drops = curve.slice(1).map((p, i) => ({ sec: p.elapsedVideoTimeRatio * dur, drop: curve[i].audienceWatchRatio - p.audienceWatchRatio, rel: p.relativeRetentionPerformance }))
    .filter((d) => d.sec < dur - 25) // bỏ 20 giây end screen
    .sort((a, b) => b.drop - a.drop)
    .reduce((keep, d) => (keep.length < 3 && keep.every((k) => Math.abs(k.sec - d.sec) > Math.max(10, dur * 0.05)) ? [...keep, d] : keep), [])
    .sort((a, b) => a.sec - b.sec);

  // Đổi giây → chương / câu thoại theo project
  const prj = flags.project ? path.resolve(ROOT, flags.project) : null;
  const load = (f) => (prj && fs.existsSync(path.join(prj, f)) ? JSON.parse(fs.readFileSync(path.join(prj, f), "utf8")) : null);
  const chapters = load("chapters.json"), tr = load("transcript.json");
  const where = (sec) => {
    const ch = chapters?.find((c) => sec >= c.start && sec < c.end);
    const line = tr?.chunks?.find((c) => sec >= c.start && sec < c.end + 0.5)?.text;
    return [ch ? `ch.${ch.n} ${ch.title}` : "", line ? `“${line}”` : ""].filter(Boolean).join(" ");
  };

  const r = [];
  r.push(`# ${v.snippet.title}\nhttps://youtu.be/${id} · đăng ${pub} · dài ${mmss(dur)} · mốc ${moc}: ${pub} → ${end}${warn}\n`);
  r.push(`- Hiển thị ${reach ? num(reach.impressions) : "— (chạy yt-reach.mjs)"} · CTR ${reach ? pct(reach.ctr) : "—"}`);
  r.push(`- Lượt xem ${num(m?.views)} · giờ xem ${num((m?.estimatedMinutesWatched || 0) / 60)} · AVD ${mmss(m?.averageViewDuration || 0)} (${pct(m?.averageViewPercentage)})`);
  r.push(`- Giữ ở 0:30: ${hold30 === null ? "—" : pct(hold30 * 100, 0)} (mốc: ≥ 70 % ổn, ≥ 80 % rất tốt)`);
  r.push(`- Đăng ký +${num(m?.subscribersGained)} / −${num(m?.subscribersLost)} · thích ${num(m?.likes)} · chia sẻ ${num(m?.shares)} · bình luận ${num(m?.comments)}`);
  r.push(`\n## Nguồn lưu lượng\n${table(["Nguồn", "Lượt xem", "Tỉ lệ"], src.map((s) => [SRC[s.insightTrafficSourceType] || s.insightTrafficSourceType, num(s.views), pct((s.views / srcSum) * 100)]))}`);
  if (curve.length) {
    r.push(`\n## Điểm rơi lớn (tra SHOTBOOK theo giây để biết cảnh)`);
    r.push(table(["Giây", "Rơi", "So với video cùng độ dài", "Chương / câu"], drops.map((d) => [mmss(d.sec), pct(d.drop * 100), d.rel > 0.6 ? "trên mức chung" : d.rel < 0.4 ? "dưới mức chung" : "ngang", where(d.sec) || "—"])));
    const step = Math.max(1, Math.round(curve.length / 20));
    r.push(`\nĐường giữ chân (mỗi ${step} %): ` + curve.filter((_, i) => i % step === 0).map((p) => `${mmss(p.elapsedVideoTimeRatio * dur)} ${Math.round(p.audienceWatchRatio * 100)}%`).join(" · "));
  }
  console.log(r.join("\n"));

  if (flags.append) {
    const f = path.resolve(ROOT, flags["so-lieu"] || "data/SO-LIEU.md");
    if (!fs.existsSync(f)) die(`Không thấy sổ số liệu ${f}`);
    const topSrc = src[0] ? `${SRC[src[0].insightTrafficSourceType] || src[0].insightTrafficSourceType} ${Math.round((src[0].views / srcSum) * 100)}%` : "—";
    const row = [`[${v.snippet.title}](https://youtu.be/${id})`, pub, moc + (warn.includes("Chưa đủ") ? " (chưa đủ)" : ""), reach ? num(reach.impressions) : "—", reach ? pct(reach.ctr) : "—",
      num(m?.views), `${mmss(m?.averageViewDuration || 0)} / ${pct(m?.averageViewPercentage, 0)}`, hold30 === null ? "—" : pct(hold30 * 100, 0), topSrc,
      num(m?.subscribersGained), drops.map((d) => `${mmss(d.sec)}${where(d.sec) ? " " + where(d.sec).split(" “")[0] : ""}`).join("; ") || "—"];
    fs.appendFileSync(f, `| ${row.map((c) => String(c).replace(/\|/g, "/")).join(" | ")} |\n`);
    console.log(`\nĐã thêm một dòng vào ${path.relative(ROOT, f)}`);
  }
}
