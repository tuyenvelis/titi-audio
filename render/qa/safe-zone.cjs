// Soát vùng an toàn cho một cảnh HyperFrames đã dựng (lấy từ edit-bds/scripts/qa/safe-zone.cjs, chuyển sang puppeteer-core).
//   node render/qa/safe-zone.cjs <thư mục cảnh>/index.html [--step 0.5] [--json]
// Tua timeline "main" từng --step giây, đo khung THẬT của phần tử đang hiện (độ mờ cộng dồn qua cha > 0,05):
//   - chữ trôi #wm: không ra ngoài vùng cho phép (ngang: dưới y 980 là thanh tua YouTube; dọc: chỉ trong x 60–940, y 250–1440),
//     không chồng lên thẻ nhân vật .card / thẻ mốc thời gian .tcard đang hiện;
//   - thẻ .card/.tcard: không vào vùng cấm của app (ngang: ngoài title-safe 96–1824 × 54–980; dọc: dải tab trên, cột nút phải, dải chú thích dưới).
// Chạm đúng một mốc (≤ một bước tua) = vật đang bay qua → chỉ cảnh báo. Thoát mã 1 nếu có vi phạm.
const path = require("path");
const fs = require("fs");
const puppeteer = require(path.join(__dirname, "..", "node_modules", "puppeteer-core"));

(async () => {
  const file = path.resolve(process.argv[2]);
  const argv = process.argv.slice(3);
  const step = +(argv.includes("--step") ? argv[argv.indexOf("--step") + 1] : 0.5);
  const asJson = argv.includes("--json");
  const html = fs.readFileSync(file, "utf8");
  const m = /data-width="(\d+)"[^>]*data-height="(\d+)"/.exec(html);
  const W = m ? +m[1] : 1920, H = m ? +m[2] : 1080;
  const horiz = W > H;
  const cardZones = horiz
    ? [{ n: "ngoài title-safe trái", x0: 0, x1: 96, y0: 0, y1: H }, { n: "ngoài title-safe phải", x0: 1824, x1: W, y0: 0, y1: H },
       { n: "ngoài title-safe trên", x0: 0, x1: W, y0: 0, y1: 54 }, { n: "thanh tua YouTube", x0: 0, x1: W, y0: 980, y1: H }]
    : [{ n: "dải tab TikTok trên", x0: 0, x1: W, y0: 0, y1: 250 }, { n: "cột nút phải", x0: 940, x1: W, y0: 700, y1: 1600 },
       { n: "dải chú thích dưới", x0: 0, x1: W, y0: 1440, y1: H }];
  const wmAllowed = horiz ? { x0: 0, x1: W, y0: 0, y1: 980 } : { x0: 60, x1: 940, y0: 250, y1: 1440 };
  const exe = process.env.HYPERFRAMES_BROWSER_PATH || process.env.CHROME_PATH || "C:/Program Files/Google/Chrome/Application/chrome.exe";
  const b = await puppeteer.launch({ executablePath: exe, headless: true, args: ["--allow-file-access-from-files", "--disable-gpu"] });
  const p = await b.newPage();
  await p.setViewport({ width: W, height: H });
  const errs = [];
  p.on("pageerror", (e) => errs.push(e.message));
  await p.goto("file:///" + file.replace(/\\/g, "/"), { waitUntil: "load" });
  await p.waitForFunction(() => !!(window.__timelines && window.__timelines.main), { timeout: 20000 });
  await p.evaluate(() => document.fonts.ready);
  const dur = await p.evaluate(() => window.__timelines.main.duration());
  const bad = new Map();
  let wmSeen = 0, samples = 0;
  for (let t = 0; t <= dur + 1e-6; t += step) {
    const r = await p.evaluate(({ t, cardZones, wmAllowed }) => {
      const tl = window.__timelines.main; tl.seek(t, false);
      const op = (e) => { let o = 1; for (let n = e; n && n.nodeType === 1; n = n.parentElement) { const cs = getComputedStyle(n);
        if (cs.display === "none" || cs.visibility === "hidden") return 0; o *= parseFloat(cs.opacity); } return o; };
      const box = (e) => { const r = e.getBoundingClientRect(); return { l: r.left, t: r.top, r: r.right, b: r.bottom, w: r.width, h: r.height }; };
      const hit = (a, z) => a.l < z.x1 && a.r > z.x0 && a.t < z.y1 && a.b > z.y0;
      const ov = (a, c) => a.l < c.r && a.r > c.l && a.t < c.b && a.b > c.t;
      const fmt = (a) => `(${Math.round(a.l)},${Math.round(a.t)})–(${Math.round(a.r)},${Math.round(a.b)})`;
      const out = [];
      const cards = [...document.querySelectorAll(".card, .tcard span")].filter((e) => op(e) > 0.05).map((e) => ({ id: (e.closest("[id]") || e).id, a: box(e) }))
        .filter((c) => c.a.w > 2 && c.a.h > 2);
      for (const c of cards) for (const z of cardZones) if (hit(c.a, z)) out.push(`thẻ ${c.id} chạm ${z.n} ${fmt(c.a)}`);
      let wm = false;
      for (const e of document.querySelectorAll("#wm, #wm .num")) {
        if (op(e) < 0.02) continue;
        const a = box(e); if (a.w < 2 || a.h < 2) continue; wm = true;
        if (a.l < wmAllowed.x0 || a.r > wmAllowed.x1 || a.t < wmAllowed.y0 || a.b > wmAllowed.y1) out.push(`chữ trôi ${e.id || e.className} ra ngoài vùng cho phép ${fmt(a)}`);
        for (const c of cards) if (ov(a, c.a)) out.push(`chữ trôi ${e.id || e.className} chồng ${c.id} ${fmt(a)}`);
      }
      return { out, wm };
    }, { t, cardZones, wmAllowed });
    samples++; if (r.wm) wmSeen++;
    for (const h of r.out) { const k = h.replace(/\(.*$/, ""); if (!bad.has(k)) bad.set(k, { first: t, msg: h, n: 0 }); bad.get(k).n++; }
  }
  await b.close();
  const res = { file, W, H, step, duration: dur, samples, wm_visible: wmSeen, page_errors: errs, issues: [] };
  let nb = 0;
  for (const [, v] of bad) { const brief = v.n <= 1; if (!brief) nb++; res.issues.push({ level: brief ? "warn" : "error", at: +v.first.toFixed(2), msg: v.msg, samples: v.n }); }
  res.pass = nb === 0 && errs.length === 0;
  if (asJson) console.log(JSON.stringify(res));
  else {
    for (const i of res.issues) console.log(`${i.level === "warn" ? "⚠ thoáng qua" : "✗"} ${i.at.toFixed(2)} s · ${i.msg} · ${i.samples} mốc`);
    console.log(`[vùng an toàn] ${res.pass ? "PASS" : "FAIL"}: ${W}×${H}, bước ${step} s, ${nb} lỗi, chữ trôi hiện ${wmSeen}/${samples} mốc`);
  }
  process.exit(res.pass ? 0 : 1);
})().catch((e) => { console.error(e); process.exit(2); });
