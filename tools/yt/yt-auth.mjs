#!/usr/bin/env node
// Đăng nhập kênh YouTube bằng OAuth (Desktop app, loopback 127.0.0.1 + PKCE). Chỉ xin quyền ĐỌC.
//   node tools/yt/yt-auth.mjs login [--revenue] [--upload]   mở link, đăng nhập tài khoản sở hữu kênh, lưu token ra ngoài repo
//   node tools/yt/yt-auth.mjs status              token còn hạn không, đang gắn với kênh nào, có những quyền gì
//   node tools/yt/yt-auth.mjs logout              thu hồi token trên Google và xoá file token
// --upload: xin thêm quyền đăng video/thumbnail/phụ đề/playlist (titi publish).
// --revenue: xin thêm quyền đọc doanh thu (yt-analytics-monetary.readonly), chỉ cần khi kênh đã bật kiếm tiền.
// Chạy trên máy KHÔNG có trình duyệt (máy chủ, container): mở link ở máy khác, đăng nhập xong trình duyệt sẽ báo
// "không kết nối được 127.0.0.1" — chép NGUYÊN địa chỉ trên thanh địa chỉ dán vào đây là xong.
import crypto from "node:crypto";
import http from "node:http";
import fs from "node:fs";
import readline from "node:readline";
import { args, readClient, readToken, saveToken, tokenRequest, accessToken, data, SCOPES, SCOPE_REVENUE, SCOPES_UPLOAD, TOKEN_PATH, die } from "./yt-lib.mjs";

const { flags, pos } = args();
const cmd = pos[0] || "status";

if (cmd === "login") await login();
else if (cmd === "status") await status();
else if (cmd === "logout") await logout();
else die("Lệnh: login [--revenue] | status | logout");

async function login() {
  const c = readClient();
  const scopes = [...SCOPES, ...(flags.revenue ? [SCOPE_REVENUE] : []), ...(flags.upload ? SCOPES_UPLOAD : [])];
  const verifier = crypto.randomBytes(48).toString("base64url");
  const challenge = crypto.createHash("sha256").update(verifier).digest("base64url");
  const state = crypto.randomBytes(16).toString("hex");

  const server = http.createServer();
  await new Promise((ok) => server.listen(0, "127.0.0.1", ok));
  const redirect = `http://127.0.0.1:${server.address().port}`;

  const url = new URL("https://accounts.google.com/o/oauth2/v2/auth");
  url.search = new URLSearchParams({
    client_id: c.client_id, redirect_uri: redirect, response_type: "code", scope: scopes.join(" "),
    access_type: "offline", prompt: "consent", code_challenge: challenge, code_challenge_method: "S256", state,
  });
  console.log("Mở link này, đăng nhập bằng tài khoản Google SỞ HỮU kênh (hoặc chọn đúng kênh thương hiệu):\n");
  console.log(url.toString() + "\n");
  console.log("Đang chờ Google chuyển về… (máy không có trình duyệt: dán địa chỉ trình duyệt báo lỗi vào đây rồi Enter)");

  const fromUrl = (u) => {
    const q = new URL(u, redirect).searchParams;
    if (q.get("error")) throw new Error(`Google từ chối: ${q.get("error")} (thường do chưa thêm tài khoản vào Test users — docs/YOUTUBE-API.md mục 3)`);
    if (q.get("state") !== state) throw new Error("state không khớp — thử lại lệnh login.");
    if (!q.get("code")) throw new Error("Địa chỉ không có ?code=");
    return q.get("code");
  };

  const rl = readline.createInterface({ input: process.stdin });
  const code = await new Promise((resolve, reject) => {
    server.on("request", (req, res) => {
      try {
        const code = fromUrl(req.url);
        res.writeHead(200, { "content-type": "text/html; charset=utf-8" }).end("<h2>Xong. Quay lại cửa sổ dòng lệnh.</h2>");
        resolve(code);
      } catch (e) {
        res.writeHead(400, { "content-type": "text/plain; charset=utf-8" }).end(e.message);
        if (!/favicon/.test(req.url)) reject(e);
      }
    });
    rl.on("line", (line) => { if (line.trim()) try { resolve(fromUrl(line.trim())); } catch (e) { reject(e); } });
  }).finally(() => { server.close(); rl.close(); });

  const t = await tokenRequest({ client_id: c.client_id, client_secret: c.client_secret, code, code_verifier: verifier, redirect_uri: redirect, grant_type: "authorization_code" });
  saveToken({ refresh_token: t.refresh_token, access_token: t.access_token, expiry: Date.now() + t.expires_in * 1000, scope: t.scope, created: new Date().toISOString() });
  console.log(`\nĐã lưu token: ${TOKEN_PATH} (ngoài repo, quyền 600).`);
  await status();
}

async function status() {
  const t = readToken();
  if (!t) return console.log("Chưa đăng nhập. Chạy: node tools/yt/yt-auth.mjs login");
  await accessToken();
  const ch = await data("channels", { part: "snippet,statistics", mine: "true" }, "oauth");
  const it = ch.items?.[0];
  console.log(`Token: ${TOKEN_PATH} (tạo ${t.created || "?"})`);
  console.log(`Quyền: ${(readToken().scope || "").split(" ").map((s) => s.split("/").pop()).join(", ")}`);
  if (!it) return console.log("Tài khoản này không có kênh YouTube. Đăng nhập lại và chọn đúng kênh thương hiệu.");
  console.log(`Kênh: ${it.snippet.title} (${it.snippet.customUrl || it.id}) — ${it.id}`);
  console.log(`Người đăng ký: ${it.statistics.hiddenSubscriberCount ? "ẩn" : Number(it.statistics.subscriberCount).toLocaleString("vi-VN")} · Video: ${it.statistics.videoCount}`);
}

async function logout() {
  const t = readToken();
  if (!t) return console.log("Không có token.");
  const r = await fetch("https://oauth2.googleapis.com/revoke", { method: "POST", headers: { "content-type": "application/x-www-form-urlencoded" }, body: new URLSearchParams({ token: t.refresh_token || t.access_token }) });
  fs.rmSync(TOKEN_PATH);
  console.log(r.ok ? "Đã thu hồi token trên Google và xoá file." : `Đã xoá file token (thu hồi trên Google trả ${r.status} — có thể token đã hết hạn sẵn).`);
}
