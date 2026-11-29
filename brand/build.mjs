#!/usr/bin/env node
// Ghép chữ/biểu tượng kênh bằng HTML → PNG (Chrome headless qua puppeteer-core của render/).
//   node brand/build.mjs            # dựng banner_*.png, avatar_*.png, preview.png
// Nền bìa lấy từ brand/bg/*.jpg (do brand/gen_bg.py sinh); chọn seed ở BANNERS bên dưới.
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath, pathToFileURL } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const NM = path.join(HERE, "..", "render", "node_modules");
const puppeteer = createRequire(path.join(NM, "x.js"))("puppeteer-core");
const CHROME = process.env.CHROME || "C:/Program Files/Google/Chrome/Application/chrome.exe";
const BUILD = path.join(HERE, "build");
fs.mkdirSync(BUILD, { recursive: true });
const url = (p) => pathToFileURL(p).href;

// ---- font (đủ dấu tiếng Việt) ----
let FONTS = "";
for (const [pkg, ws] of [["playfair-display", [600, 700, 800]], ["be-vietnam-pro", [500, 600, 700, 800]]]) {
  const dir = path.join(NM, "@fontsource", pkg);
  for (const w of ws)
    FONTS += fs.readFileSync(path.join(dir, `${w}.css`), "utf8").replace(
      /url\(\.\/files\/([^)]+\.woff2)\) format\('woff2'\),\s*url\([^)]+\) format\('woff'\)/g,
      (_, f) => `url(${url(path.join(dir, "files", f))}) format('woff2')`);
}

const GOLD = "#c9a24a";
const GOLD_GRAD = "linear-gradient(180deg,#f6e3a6 0%,#e2c272 35%,#c9a24a 62%,#8f6b24 100%)";
const page = (body, css = "") => `<!doctype html><html><head><meta charset="utf-8"><style>${FONTS}
*{margin:0;padding:0;box-sizing:border-box}html,body{background:#07080c}
.gold{background:${GOLD_GRAD};-webkit-background-clip:text;background-clip:text;color:transparent}
${css}</style></head><body>${body}</body></html>`;

// ---- ẢNH BÌA 2560×1440, vùng an toàn 1546×423 ở giữa ----
const SUB = "Truyện audio full trọn bộ · Hào môn · Gia đấu · Mẹ chồng nàng dâu";
const SUB2 = ["Truyện audio full trọn bộ", "Hào môn · Gia đấu · Mẹ chồng nàng dâu"];
// bg: tiền tố phương án (lấy file đầu) hoặc tên file cụ thể; side: chữ dồn nửa phải vùng an toàn (chủ thể ảnh nằm bên trái)
const BANNERS = {
  A: { bg: "villa_11.jpg", label: "Biệt thự hào môn về đêm" },
  B: { bg: "tea_777.jpg", label: "Bàn trà · tai nghe · sách cũ", side: true },
  C: { bg: "rain_777.jpg", label: "Bóng người trước cổng, mưa đêm", side: true },
};
const pickBg = (name) => {
  const forced = process.env[`BG_${name}`] || (name.endsWith(".jpg") ? name : "");
  if (forced) return path.join(HERE, "bg", forced);
  const f = fs.readdirSync(path.join(HERE, "bg")).filter((x) => x.startsWith(name + "_") && x.endsWith(".jpg")).sort()[0];
  if (!f) throw new Error(`chưa có nền brand/bg/${name}_*.jpg`);
  return path.join(HERE, "bg", f);
};
const bannerHtml = (bg, side) => page(`
<div class="bn${side ? " side" : ""}" style="background-image:url('${url(bg)}')">
  <div class="shade"></div>
  <div class="safe">
    <div class="orn"><i></i><b>✦</b><i></i></div>
    <h1 class="gold">Ti Ti Audio</h1>
    ${side ? `<p>${SUB2[0]}</p><p class="p2">${SUB2[1]}</p>` : `<p>${SUB}</p>`}
  </div>
</div>`, `
.bn{position:relative;width:2560px;height:1440px;background-size:cover;background-position:center;overflow:hidden}
.shade{position:absolute;inset:0;background:
  radial-gradient(ellipse 980px 330px at 50% 50%,rgba(5,6,10,.85) 0%,rgba(5,6,10,.65) 50%,rgba(5,6,10,0) 100%),
  linear-gradient(180deg,rgba(5,6,10,.35),rgba(5,6,10,0) 30%,rgba(5,6,10,0) 70%,rgba(5,6,10,.45))}
.side .shade{background:
  radial-gradient(ellipse 720px 380px at 63.5% 50%,rgba(5,6,10,.82) 0%,rgba(5,6,10,.55) 55%,rgba(5,6,10,0) 100%),
  linear-gradient(180deg,rgba(5,6,10,.35),rgba(5,6,10,0) 30%,rgba(5,6,10,0) 70%,rgba(5,6,10,.45))}
.safe{position:absolute;left:507px;top:508px;width:1546px;height:423px;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center}
.side .safe{padding-left:690px}
.orn{display:flex;align-items:center;gap:22px;color:${GOLD};font-size:30px;margin-bottom:6px}
.orn i{display:block;width:170px;height:2px;background:linear-gradient(90deg,transparent,${GOLD})}
.orn i:last-child{transform:scaleX(-1)}
h1{font-family:'Playfair Display';font-weight:700;font-size:188px;line-height:1.08;letter-spacing:2px;
  filter:drop-shadow(0 6px 18px rgba(0,0,0,.75))}
.side h1{font-size:148px}
p{margin-top:18px;font-family:'Be Vietnam Pro';font-weight:600;font-size:42px;letter-spacing:.5px;color:#f1e6cc;
  text-shadow:0 3px 14px rgba(0,0,0,.9)}
.side p{font-size:38px;margin-top:12px}.side p.p2{margin-top:4px;font-weight:500;font-size:33px;color:#e2c272}
`);

// ---- ẢNH ĐẠI DIỆN 800×800, chi tiết trong vòng tròn giữa ----
const defs = `<defs>
 <linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f6e3a6"/><stop offset=".4" stop-color="#e0bf6c"/>
  <stop offset=".7" stop-color="${GOLD}"/><stop offset="1" stop-color="#8f6b24"/></linearGradient>
 <radialGradient id="bgr" cx=".5" cy=".42" r=".7"><stop offset="0" stop-color="#1d1a24"/><stop offset=".65" stop-color="#0d0c12"/><stop offset="1" stop-color="#050508"/></radialGradient>
</defs>`;
const ring = `<circle cx="400" cy="400" r="352" fill="none" stroke="url(#g)" stroke-width="10"/>
<circle cx="400" cy="400" r="330" fill="none" stroke="${GOLD}" stroke-opacity=".45" stroke-width="3"/>`;
const AVATARS = {
  // 1. chữ lồng TT (svg gán bên dưới)
  A: { label: "Chữ lồng TT", svg: "" },
  // 2. tai nghe ôm lấy cuốn sách mở
  B: { label: "Tai nghe + sách", svg: `${defs}<rect width="800" height="800" fill="url(#bgr)"/>${ring}
    <path d="M222 452 V392 A178 178 0 0 1 578 392 V452" fill="none" stroke="url(#g)" stroke-width="40" stroke-linecap="round"/>
    <rect x="178" y="410" width="92" height="150" rx="40" fill="url(#g)"/>
    <rect x="530" y="410" width="92" height="150" rx="40" fill="url(#g)"/>
    <path d="M400 470 C350 440 300 436 262 446 V590 C302 580 352 584 400 612 C448 584 498 580 538 590 V446 C500 436 450 440 400 470 Z" fill="#0d0c12" stroke="url(#g)" stroke-width="16" stroke-linejoin="round"/>
    <path d="M400 474 V606" stroke="url(#g)" stroke-width="12"/>
    <path d="M300 492 C330 488 360 494 384 506 M300 528 C330 524 360 530 384 542 M416 506 C440 494 470 488 500 492 M416 542 C440 530 470 524 500 528" stroke="${GOLD}" stroke-opacity=".75" stroke-width="7" fill="none" stroke-linecap="round"/>` },
  // 3. vương miện nhỏ + TT đậm
  C: { label: "TT + vương miện", svg: `${defs}<rect width="800" height="800" fill="url(#bgr)"/>${ring}
    <path d="M318 262 L340 196 L372 236 L400 176 L428 236 L460 196 L482 262 Z" fill="url(#g)"/>
    <rect x="314" y="268" width="172" height="16" rx="4" fill="url(#g)"/>
    <text x="400" y="560" text-anchor="middle" font-family="Be Vietnam Pro" font-weight="800" font-size="290" letter-spacing="-16" fill="url(#g)">TT</text>` },
};
// Phương án A dùng chữ Playfair thật thay vì path vẽ tay: hai chữ T dính nhau, chữ T thứ hai đổ bóng lệch.
AVATARS.A.svg = `${defs}<rect width="800" height="800" fill="url(#bgr)"/>${ring}
  <linearGradient id="g2" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#c9a24a"/><stop offset="1" stop-color="#6e5119"/></linearGradient>
  <text x="462" y="596" text-anchor="middle" font-family="Playfair Display" font-weight="800" font-size="420" fill="url(#g2)">T</text>
  <text x="340" y="536" text-anchor="middle" font-family="Playfair Display" font-weight="800" font-size="420" fill="url(#g)" stroke="#0d0c12" stroke-width="14" paint-order="stroke">T</text>`;
const avatarHtml = (svg) => page(`<svg width="800" height="800" viewBox="0 0 800 800" xmlns="http://www.w3.org/2000/svg">${svg}</svg>`);

// ---- render ----
const browser = await puppeteer.launch({ executablePath: CHROME, headless: true, args: ["--allow-file-access-from-files"] });
const shot = async (html, name, w, h) => {
  const f = path.join(BUILD, name.replace(/\.png$/, ".html"));
  fs.writeFileSync(f, html);
  const p = await browser.newPage();
  await p.setViewport({ width: w, height: h, deviceScaleFactor: 1 });
  await p.goto(url(f), { waitUntil: "networkidle0" });
  await p.evaluate(() => document.fonts.ready);
  const out = path.join(HERE, name);
  await p.screenshot({ path: out, clip: { x: 0, y: 0, width: w, height: h } });
  await p.close();
  console.log(name, (fs.statSync(out).size / 1048576).toFixed(2), "MB");
  return out;
};

const only = process.argv[2];
if (!only || only === "banner")
  for (const [k, b] of Object.entries(BANNERS)) await shot(bannerHtml(pickBg(b.bg), b.side), `banner_${k}.png`, 2560, 1440);
if (!only || only === "avatar")
  for (const [k, a] of Object.entries(AVATARS)) await shot(avatarHtml(a.svg), `avatar_${k}.png`, 800, 800);

// ---- preview: kích thước hiển thị thật trên kênh ----
if (!only || only === "preview") {
  const av = Object.entries(AVATARS).map(([k, a]) => `
    <div class="avc"><div class="tag">Avatar ${k} — ${a.label}</div>
      <div class="row"><img class="r" src="${url(path.join(HERE, `avatar_${k}.png`))}" width="176" height="176">
        <div class="ch"><img class="r" src="${url(path.join(HERE, `avatar_${k}.png`))}" width="48" height="48"><div><b>Ti Ti Audio</b><span>@titiaudio · 48 px</span></div></div>
        <div class="ch"><img class="r" src="${url(path.join(HERE, `avatar_${k}.png`))}" width="36" height="36"><div><b>Ti Ti Audio</b><span>36 px (bình luận)</span></div></div>
      </div></div>`).join("");
  // máy tính: thấy dải 2560×423 giữa, hiển thị ~1060×175; điện thoại: vùng 1546×423, ~390×107; TV: cả ảnh
  const bn = Object.entries(BANNERS).map(([k, b]) => {
    const src = url(path.join(HERE, `banner_${k}.png`));
    return `<div class="bnc"><div class="tag">Bìa ${k} — ${b.label}</div>
      <div class="lbl">Máy tính (dải giữa 2560×423)</div>
      <div class="crop" style="width:1060px;height:175px"><img src="${src}" style="width:1060px;margin-top:${-(508 * 1060) / 2560}px"></div>
      <div class="row2">
        <div><div class="lbl">Điện thoại (vùng an toàn 1546×423)</div>
          <div class="phone"><div class="crop" style="width:390px;height:107px"><img src="${src}" style="width:${(2560 * 390) / 1546}px;margin-left:${-(507 * 390) / 1546}px;margin-top:${-(508 * 390) / 1546}px"></div>
          <div class="ch" style="padding:10px 12px"><img class="r" src="${url(path.join(HERE, "avatar_A.png"))}" width="48" height="48"><div><b>Ti Ti Audio</b><span>@titiaudio</span></div></div></div></div>
        <div><div class="lbl">TV (cả ảnh 2560×1440)</div><img src="${src}" width="400" height="225" style="display:block;border-radius:6px"></div>
      </div></div>`;
  }).join("");
  const html = page(`<div class="wrap"><h2>Ti Ti Audio — ảnh đại diện</h2><div class="avs">${av}</div>
    <h2>Ti Ti Audio — ảnh bìa</h2>${bn}</div>`, `
  body{background:#0f0f0f;color:#f1f1f1;font-family:'Be Vietnam Pro'}
  .wrap{width:1200px;padding:36px 40px}
  h2{font-size:26px;font-weight:700;margin:6px 0 18px;color:${GOLD}}
  .tag{font-weight:700;font-size:18px;margin-bottom:12px}
  .lbl{font-size:13px;color:#aaa;margin:10px 0 6px}
  .avs{display:flex;flex-direction:column;gap:18px;margin-bottom:34px}
  .avc{background:#181818;border-radius:12px;padding:18px 22px}
  .row{display:flex;align-items:center;gap:40px}
  .r{border-radius:50%;display:block}
  .ch{display:flex;align-items:center;gap:12px}.ch b{display:block;font-size:16px}.ch span{font-size:12px;color:#aaa}
  .bnc{background:#181818;border-radius:12px;padding:18px 22px;margin-bottom:22px}
  .crop{overflow:hidden;border-radius:6px}.crop img{display:block}
  .row2{display:flex;gap:40px;align-items:flex-start}
  .phone{width:390px;background:#0f0f0f;border:1px solid #333;border-radius:10px;overflow:hidden}`);
  const f = path.join(BUILD, "preview.html");
  fs.writeFileSync(f, html);
  const p = await browser.newPage();
  await p.setViewport({ width: 1280, height: 800, deviceScaleFactor: 1 });
  await p.goto(url(f), { waitUntil: "networkidle0" });
  await p.evaluate(() => document.fonts.ready);
  await p.screenshot({ path: path.join(HERE, "preview.png"), fullPage: true });
  await p.close();
  console.log("preview.png");
}
await browser.close();
