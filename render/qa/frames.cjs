// Chụp khung tĩnh của một cảnh HyperFrames đã dựng (kiểm template trước khi render cả video) + đo khung thật của thẻ/chữ trôi.
//   node render/qa/frames.cjs <thư mục cảnh>/index.html <thư mục ảnh ra> <giây> [<giây> …]
// In JSON: mỗi mốc {t, file, boxes: {id: [x0, x1, y0, y1, opacity]}} cho .card, .tcard span, #wm.
const path = require("path");
const fs = require("fs");
const puppeteer = require(path.join(__dirname, "..", "node_modules", "puppeteer-core"));

(async () => {
  const file = path.resolve(process.argv[2]);
  const outDir = path.resolve(process.argv[3]);
  const times = process.argv.slice(4).map(Number);
  fs.mkdirSync(outDir, { recursive: true });
  const html = fs.readFileSync(file, "utf8");
  const m = /data-width="(\d+)"[^>]*data-height="(\d+)"/.exec(html);
  const W = m ? +m[1] : 1920, H = m ? +m[2] : 1080;
  const exe = process.env.HYPERFRAMES_BROWSER_PATH || process.env.CHROME_PATH || "C:/Program Files/Google/Chrome/Application/chrome.exe";
  const b = await puppeteer.launch({ executablePath: exe, headless: true, args: ["--allow-file-access-from-files", "--disable-gpu"] });
  const p = await b.newPage();
  await p.setViewport({ width: W, height: H });
  const errs = [];
  p.on("pageerror", (e) => errs.push(e.message));
  await p.goto("file:///" + file.replace(/\\/g, "/"), { waitUntil: "load" });
  await p.waitForFunction(() => !!(window.__timelines && window.__timelines.main), { timeout: 20000 });
  await p.evaluate(() => document.fonts.ready);
  const res = [];
  for (const t of times) {
    const boxes = await p.evaluate((t) => {
      window.__timelines.main.seek(t, false);
      const op = (e) => { let o = 1; for (let n = e; n && n.nodeType === 1; n = n.parentElement) o *= parseFloat(getComputedStyle(n).opacity); return o; };
      const o = {};
      for (const e of document.querySelectorAll(".card, .tcard span, #wm, #wm .num")) {
        const r = e.getBoundingClientRect();
        o[(e.closest("[id]") || e).id + (e.classList.contains("num") ? ".num" : "")] = [r.left, r.right, r.top, r.bottom, op(e)].map((v) => Math.round(v * 100) / 100);
      }
      return o;
    }, t);
    const f = path.join(outDir, `t${t.toFixed(2).padStart(6, "0")}.png`);
    await p.screenshot({ path: f });
    res.push({ t, file: f, boxes });
  }
  await b.close();
  console.log(JSON.stringify({ W, H, errors: errs, frames: res }));
})().catch((e) => { console.error(e); process.exit(2); });
