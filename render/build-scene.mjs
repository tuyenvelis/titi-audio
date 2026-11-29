#!/usr/bin/env node
// Dựng một thư mục HyperFrames cho MỘT cảnh từ file spec JSON (do titi/visual/render.py sinh).
//   node render/build-scene.mjs <spec.json> <out-dir>
// spec: { format: "ngang"|"doc"|"thumb", template?: "scene.html"|"thumb.html", duration, accent, vars: {...} }  — vars.backgrounds[].src / vars.cards[].img là đường dẫn file thật.
// Lấy lại cách nhúng font woff2 + gsap của edit-bds/scripts/build-video.mjs; ảnh được chép vào assets/img/.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const NM = path.join(HERE, "node_modules");
const FORMATS = { ngang: { w: 1920, h: 1080 }, doc: { w: 1080, h: 1920 }, thumb: { w: 1280, h: 720 } };
const FONTS = [["playfair-display", [700]], ["be-vietnam-pro", [500, 600, 700, 800]]];

const [specPath, out] = process.argv.slice(2);
if (!specPath || !out) { console.error("dùng: node render/build-scene.mjs <spec.json> <out-dir>"); process.exit(2); }
const spec = JSON.parse(fs.readFileSync(specPath, "utf8"));
const F = FORMATS[spec.format || "ngang"];
if (!F) throw new Error(`format không hợp lệ: ${spec.format}`);

fs.rmSync(out, { recursive: true, force: true });
for (const d of ["assets/fonts", "assets/vendor", "assets/img"]) fs.mkdirSync(path.join(out, d), { recursive: true });

let fonts = "";
for (const [pkg, weights] of FONTS) {
  const dir = path.join(NM, "@fontsource", pkg);
  for (const w of weights)
    fonts += fs.readFileSync(path.join(dir, `${w}.css`), "utf8").replace(
      /url\(\.\/files\/([^)]+\.woff2)\) format\('woff2'\),\s*url\([^)]+\) format\('woff'\)/g,
      (_, f) => (fs.copyFileSync(path.join(dir, "files", f), path.join(out, "assets/fonts", f)), `url(assets/fonts/${f}) format('woff2')`),
    );
}
fs.copyFileSync(path.join(NM, "gsap/dist/gsap.min.js"), path.join(out, "assets/vendor/gsap.min.js"));

// Chép ảnh, đổi đường dẫn sang tương đối. Trùng tên khác file thì thêm hậu tố.
const copied = new Map();
const imp = (src) => {
  if (!src) return src;
  const abs = path.resolve(src);
  if (copied.has(abs)) return copied.get(abs);
  if (!fs.existsSync(abs)) throw new Error(`không thấy ảnh: ${abs}`);
  const name = `${copied.size}-${path.basename(abs)}`;
  fs.copyFileSync(abs, path.join(out, "assets/img", name));
  const rel = `assets/img/${name}`;
  copied.set(abs, rel);
  return rel;
};
const vars = structuredClone(spec.vars || {});
(vars.backgrounds || []).forEach((b) => (b.src = imp(b.src)));
(vars.cards || []).forEach((c) => (c.img = imp(c.img)));
(vars.people || []).forEach((c) => (c.img = imp(c.img)));
if (vars.image) vars.image = imp(vars.image);

const r = (n) => Math.round(n * 1000) / 1000;
const html = fs
  .readFileSync(path.join(HERE, "templates", spec.template || "scene.html"), "utf8")
  .replace("{{FONTS}}", fonts)
  .replace("{{VARS_JSON}}", () => JSON.stringify(vars))
  .replaceAll("{{DURATION}}", String(r(spec.duration)))
  .replaceAll("{{W}}", String(F.w))
  .replaceAll("{{H}}", String(F.h))
  .replaceAll("{{ACCENT}}", spec.accent || "#c9a24a");
fs.writeFileSync(path.join(out, "index.html"), html);
console.log(`✔ ${out} · ${spec.format || "ngang"} ${F.w}×${F.h} · ${r(spec.duration)}s · ${copied.size} ảnh`);
