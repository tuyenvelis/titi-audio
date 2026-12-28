# YouTube API cho kênh Vis: lấy key, đăng nhập, kiểm kênh, ghi số

Bổ sung cho `brand/YOUTUBE-KENH-A-Z.md` (mục M "Đo và học"). Trước đây số liệu ghi tay từ YouTube Studio; giờ có bộ script **chỉ đọc** trong `tools/yt/` lấy số qua API chính thức của Google. Cách làm rút từ hai repo tham khảo:
- [AgriciDaniel/claude-youtube](https://github.com/AgriciDaniel/claude-youtube): API key cho dữ liệu công khai, OAuth cho Analytics; lấy video qua playlist "uploads" thay vì `search` (rẻ gấp ~100 lần); đếm hạn mức.
- [darkzOGx/youtube-automation-agent](https://github.com/darkzOGx/youtube-automation-agent): OAuth "Desktop app" + thêm Test user; đo theo mốc 24 giờ / 7 ngày; đọc đường giữ chân rồi đổi ra cảnh; mọi bài học phải được người duyệt.

Không lấy: tự đăng video, tự trả lời bình luận, đổi tiêu đề/thumbnail qua API. Script ở đây không xin các quyền đó (`youtube.upload`, `youtube.force-ssl`). Muốn tự động hoá các việc này thì làm thành bước riêng và người dùng phải đồng ý trước.

---

## 1. Ba API và lấy được gì

| API | Xác thực | Dữ liệu | Dùng cho |
|---|---|---|---|
| **YouTube Data API v3** | API key (công khai) hoặc OAuth | Thông tin kênh, số người đăng ký (làm tròn), lượt xem / thích / bình luận từng video, thời lượng, ngày đăng, playlist, bình luận | Kiểm kênh mình và **kênh đối thủ** |
| **YouTube Analytics API v2** | OAuth, chỉ kênh mình sở hữu / quản lý | Giờ xem, AVD (phút và %), **đường giữ chân**, nguồn lưu lượng, thiết bị, đã/chưa đăng ký, đăng ký ±, chia sẻ, địa lý, tuổi/giới; doanh thu (cần thêm quyền) | Đo từng video, chẩn đoán |
| **YouTube Reporting API** | OAuth, kênh mình | Báo cáo CSV hằng ngày, trong đó có **lượt hiển thị thumbnail + CTR** (Analytics API không trả hai số này) | Cột Hiển thị / CTR |

**Không có API nào xem được CTR, giờ xem hay giữ chân của kênh người khác.** Với đối thủ chỉ có số công khai: lượt xem, thích, bình luận, ngày đăng, độ dài.

## 2. Lấy API key (cho dữ liệu công khai) — 5 phút

1. Vào <https://console.cloud.google.com/>, đăng nhập tài khoản Google (nên dùng tài khoản quản lý kênh), **tạo project** mới, ví dụ `titi-youtube`.
2. **APIs & Services → Library**: bật cả ba **YouTube Data API v3**, **YouTube Analytics API**, **YouTube Reporting API**.
3. **APIs & Services → Credentials → Create credentials → API key.**
4. Bấm vào key vừa tạo → **API restrictions → Restrict key → chỉ chọn YouTube Data API v3** → Save. (Nếu chỉ chạy trên một máy có IP cố định thì đặt thêm Application restrictions theo IP.)
5. Ghi vào file `.env` ở gốc repo (đã gitignore, giống key Gemini):
   ```
   YOUTUBE_API_KEY=AIza...
   ```
   **Không** dán key vào chat, không commit, không ghi vào file `.md`.

Thử: `node tools/yt/yt-channel.mjs @tenkenh`

## 3. Tạo OAuth client (cho số riêng của kênh mình) — 10 phút

Vẫn trong project đó, menu **Google Auth Platform** (bản cũ gọi là "OAuth consent screen"):

1. **Branding:** tên ứng dụng (ví dụ "Vis số liệu"), email hỗ trợ, email liên hệ.
2. **Audience:** chọn **External**, để **Testing**, mục **Test users → Add users →** thêm email Google **sở hữu / quản lý kênh**. Thiếu bước này đăng nhập sẽ báo `Error 403: access_denied`.
3. **Data access → Add or remove scopes:** thêm `.../auth/youtube.readonly` và `.../auth/yt-analytics.readonly`. Chỉ khi kênh đã bật kiếm tiền và muốn xem doanh thu mới thêm `.../auth/yt-analytics-monetary.readonly`.
4. **Clients → Create client → Application type: Desktop app** (không chọn Web application) → Create → **Download JSON**.
5. Lưu file JSON đó **ngoài repo**:
   ```bash
   mkdir -p ~/.config/titi && mv ~/Downloads/client_secret_*.json ~/.config/titi/client_secret.json && chmod 600 ~/.config/titi/client_secret.json
   ```
6. Đăng nhập (một lần):
   ```bash
   node tools/yt/yt-auth.mjs login
   ```
   Mở link, chọn tài khoản. Nếu kênh là **kênh thương hiệu** (Brand Account) thì chọn đúng kênh khi Google hỏi. Google sẽ cảnh báo "ứng dụng chưa được xác minh" vì đây là app riêng của bạn; bấm *Advanced → Go to …* để tiếp tục. Token lưu ở `~/.config/titi/token.json` (quyền 600).
   Chạy trên máy không có trình duyệt: mở link ở máy khác, đăng nhập xong trình duyệt báo "không kết nối được 127.0.0.1". Chép nguyên địa chỉ trên thanh địa chỉ, dán vào dòng lệnh là xong.
7. Kiểm: `node tools/yt/yt-auth.mjs status` (in tên kênh và các quyền đang có).

**Hạn 7 ngày:** khi app ở chế độ *Testing*, Google huỷ refresh token sau 7 ngày nên mỗi tuần phải `login` lại. Lịch ghi số mỗi Chủ nhật vẫn chạy được, chỉ cần login trước khi chạy. Muốn bỏ việc này thì chuyển *Audience → Publish app* sang *In production*: app dùng riêng dưới 100 người vẫn hiện cảnh báo "chưa xác minh" nhưng token không hết hạn sau 7 ngày (theo tài liệu Google hiện hành, kiểm lại khi làm).

**Thu hồi:** `node tools/yt/yt-auth.mjs logout`, hoặc vào <https://myaccount.google.com/permissions> → xoá app.

## 4. Lệnh

| Lệnh | Cần | Làm gì |
|---|---|---|
| `node tools/yt/yt-channel.mjs <@handle\|UC…\|link\|mine> [--videos 30] [--out f.md] [--json]` | API key | Kiểm kênh bất kỳ: nhịp đăng, video dài và Shorts, trung vị lượt xem, **video vượt trội ≥ 2× trung vị**, bảng video gần nhất có lượt xem/ngày và tỉ lệ tương tác |
| `node tools/yt/yt-report.mjs channel [--days 28]` | OAuth | Kênh mình: lượt xem, giờ xem, AVD, đăng ký ±, nguồn lưu lượng (cảnh báo khi một nguồn ≥ 80 %), thiết bị, đã/chưa đăng ký, top 10 video theo giờ xem, **tiến độ YPP** (giờ xem video dài 365 ngày, lượt xem Shorts 90 ngày) |
| `node tools/yt/yt-report.mjs video <ID> --moc 24h\|7d\|28d --project projects/y01-… [--append]` | OAuth | Một video: hiển thị, CTR, lượt xem, AVD, **giữ ở 0:30**, nguồn chính, đăng ký mới, **3 điểm rơi lớn → giây → chương + câu thoại** (đọc `chapters.json`, `transcript.json` của project). `--append` ghi một dòng vào `kenh/SO-LIEU.md` |
| `node tools/yt/yt-reach.mjs setup` | OAuth | Tạo job báo cáo hiển thị/CTR (một lần; báo cáo đầu có sau 1–2 ngày) |
| `node tools/yt/yt-reach.mjs pull` / `show [ID] [--days 28]` | OAuth | Tải CSV mới về `work/yt/reach/` (không commit), in hiển thị + CTR theo video |

Analytics tính theo **ngày** (giờ Thái Bình Dương) và trễ 1–3 ngày nên mốc "24h" chỉ gần đúng. Mốc nào chưa đủ ngày thì dòng ghi vào SO-LIEU có thêm chữ "(chưa đủ)" để tuần sau chạy lại. Google chỉ giữ báo cáo Reporting khoảng 60 ngày, vì vậy chạy `pull` ít nhất mỗi tháng.

## 5. Hạn mức

- **Data API: 10.000 đơn vị / ngày / project**, reset lúc 0 giờ giờ Thái Bình Dương (14–15 giờ Việt Nam). Các lệnh `list` tốn 1 đơn vị **mỗi lần gọi**, mỗi lần lấy được tối đa 50 mục. `search` tốn 100. Đăng video tốn rất nhiều (không dùng).
- `yt-channel.mjs` cho 30 video tốn khoảng **3 đơn vị**; link kênh kiểu cũ `/c/…` hoặc `/user/…` có thể tốn thêm 100 cho `search`. Dùng `@handle` hoặc `UC…` thì không tốn khoản này. Mỗi ngày kiểm được hàng trăm kênh đối thủ mà vẫn dư hạn mức.
- Analytics API và Reporting API có hạn mức riêng, mỗi lệnh ở đây chỉ gọi vài truy vấn.
- Hết hạn mức thì script báo `quotaExceeded`. Chờ reset, hoặc xin tăng ở *IAM & Admin → Quotas* (phải qua kiểm duyệt của YouTube, không cần cho kênh một người).

## 6. Dùng API để chạy kênh nhanh hơn: câu hỏi → lệnh

| Câu hỏi | Lệnh | Đọc thế nào (mốc ở A–Z mục M) |
|---|---|---|
| Video tuần trước ra sao? | `yt-report video <ID> --moc 7d --project … --append` | Ghi thẳng vào SO-LIEU, không cần chép tay từ Studio |
| Thumbnail / tiêu đề có hỏng không? | `yt-reach show <ID>` | Hiển thị cao mà CTR < 3 % → làm biến thể A/B trong Studio |
| Hook có giữ người xem không? | `yt-report video` → *Giữ ở 0:30* | < 70 % → sửa hook. Rơi ≥ 20 % trong 15 giây đầu → hook hỏng |
| Video hụt ở đoạn nào? | `yt-report video … --project` → *Điểm rơi lớn* | Giây → chương / câu → tra SHOTBOOK, rồi ghi bài học vào `kenh/BAI-HOC.md` (người dùng duyệt) |
| Kênh đang sống nhờ nguồn nào? | `yt-report channel` | Cảnh báo khi một nguồn ≥ 80 %. Tìm kiếm thấp → làm thêm video Help (từ khoá) |
| Làm đề tài gì tiếp? | `yt-channel @doithu --videos 50 --out work/yt/doithu.md` | Video vượt trội ≥ 2× trung vị của đối thủ → đề tài và cách đóng gói đã có cầu → chấm điểm vào `kenh/Y-TUONG.md` |
| Đối thủ đăng nhịp nào, dài bao lâu? | `yt-channel @doithu` | Nhịp đăng, trung vị độ dài → ghi `kenh/DOI-THU.md` |
| Còn bao xa tới kiếm tiền? | `yt-report channel` → *Tiến độ YPP* | So với điều kiện hiện hành trong Studio → Kiếm tiền |

**Lịch Chủ nhật (thay bước ghi tay trong A–Z):**
```bash
node tools/yt/yt-auth.mjs status
```
```bash
node tools/yt/yt-reach.mjs pull
```
```bash
node tools/yt/yt-report.mjs video <ID_video_tuần_này> --moc 24h --project projects/y<NN>-… --append
```
```bash
node tools/yt/yt-report.mjs video <ID_video_tuần_trước> --moc 7d --project projects/y<NN>-… --append
```
```bash
node tools/yt/yt-report.mjs channel --days 28
```
Sau đó nhờ Claude đọc kết quả, đối chiếu điểm rơi với SHOTBOOK và đề xuất bài học. Bài học chỉ được ghi vào `kenh/BAI-HOC.md` sau khi bạn duyệt.

## 7. Chạy ở đâu

- **Máy của bạn** (khuyên dùng): key ở `.env`, token ở `~/.config/titi/`, giữ được lâu.
- **Phiên Claude trên cloud:** container bị thu hồi sau một thời gian không dùng, token mất theo. Muốn Claude tự chạy `yt-channel.mjs` trong phiên cloud thì thêm biến môi trường `YOUTUBE_API_KEY` trong cài đặt môi trường (menu môi trường trên thanh tiêu đề phiên → Edit), phiên mới sẽ đọc được. Phần OAuth nên chạy trên máy bạn rồi dán kết quả cho Claude, hoặc đăng nhập lại trong phiên mỗi lần cần.

## 8. Bảo mật

- Key và token **không bao giờ** nằm trong repo: `.env` đã gitignore, token và client secret nằm ở `~/.config/titi/`.
- API key giới hạn chỉ cho YouTube Data API v3. OAuth chỉ xin quyền **đọc**.
- Lộ key: vào Credentials → xoá key → tạo key mới. Lộ token: `yt-auth.mjs logout`, hoặc gỡ app ở trang quyền của tài khoản Google.
- `work/yt/` (CSV hiển thị/CTR) nằm trong `work/`, không commit.

## 9. Studio tự động: A/B tiêu đề + thumbnail, Video liên quan cho Short (`titi studio`)

API không làm được hai việc này nên dùng Playwright điều khiển Chrome có sẵn trên máy, hồ sơ đăng nhập riêng `~/.titi_studio/<profile>`
(ngoài repo). Selector rút từ `creator_v2/webauto` của github.com/nguyent0810/vietneu-tts (PR #600, #601, #603), giao diện Anh và Việt.

```powershell
pip install playwright                 # dùng Chrome đã cài (channel="chrome"), không cần playwright install
titi studio login                      # mở Chrome; CHỦ KÊNH tự đăng nhập đúng kênh Ti Ti Audio rồi đóng cửa sổ (1 lần)
titi studio abtest 2 --video <ID>      # chạy thử: điền 3 gói, chụp review/studio/<ID>_abtest_filled.png, đóng KHÔNG lưu
titi studio abtest 2 --video <ID> --go # đặt thật: chế độ "Tiêu đề và hình thu nhỏ", Lưu, mở lại xác nhận "Thử nghiệm đang chạy"
titi studio related 2 --video <ID> --short 1=<ID> --short 2=<ID> [--go]   # Video liên quan của từng Short → video dài
```

- **A/B**: ô 1 luôn là tiêu đề + thumbnail đang chạy của video (gói 1, không đổi); ô 2–3 = gói 2–3 trong `upload/metadata.json → ab`
  + `upload/ab/goi_N/thumbnail.png` CÙNG số (không ghép chéo). Ảnh > 2 MB tự nén JPEG cùng kích thước. Video đã có thử nghiệm →
  báo `running`, không đụng; có báo cáo thử nghiệm cũ → chạy thử không xoá, chỉ `--go` mới bắt đầu thử mới.
- **Video liên quan**: tìm video dài theo 40 ký tự đầu tiêu đề trong hộp "Search your videos", chọn, Lưu, tải lại xác nhận. Short đã
  trỏ đúng → `already`; đang trỏ video khác → `other`, không đổi (trừ `--force`).
- Mã video: `--video`/`--short` > `upload/published.json` (khi có `titi publish`) > registry `youtube_id`. Kết quả ghi `upload/studio.json`.
- Lỗi giao diện: ảnh + HTML ở `review/studio/<ID>_*_fail.*`, dừng, không bấm mò; 3 Short lỗi liên tiếp thì dừng cả loạt.
- Kênh đăng nhập nhiều tài khoản Google trong cùng hồ sơ: thêm `--authuser N`.

## 10. Kho đăng (`titi kho` — giao diện; chủ kênh 06/12/2026)

Nháy đúp **`kho.bat`** (hoặc `titi kho`) → trình duyệt mở http://127.0.0.1:8765. Duyệt 2 KHÔNG tự đăng; chủ kênh mở kho và bấm.

- **Hàng chờ**: số truyện Chờ đăng (đã DUYỆT 2, chưa đăng) · Đăng dở · Đã hẹn giờ · Đã đăng · Chưa duyệt 2.
- **Giờ đăng video dài mỗi ngày**: chủ kênh đặt (lưu `data/kho.json`). Mỗi ngày một video dài; máy gợi ý ngày trống kế tiếp
  cho từng truyện chờ, đổi ngày/giờ được.
- **Short**: rải đều từ 1 giờ sau video dài tới 2 giờ trước video dài ngày hôm sau (vd dài 18:00 → ngắn 19:00, 02:00, 09:00,
  16:00); sửa từng giờ được; "Rải lại giờ Short" tính lại. Thông số: `pipeline.yaml → publish`.
- **Lịch 10 ngày**: video dài + Short đã hẹn trên YouTube (viền liền) và kế hoạch chưa bấm (viền gạch).
- **Bấm liền nhiều truyện được** (chủ kênh 28/12/2026): đang đăng truyện khác thì lệnh vào hàng chờ, truyện trước xong (kể cả lỗi)
  máy tự đăng truyện kế. Chưa tới lượt thì "Bỏ khỏi hàng chờ" được. Truyện lỗi giữ nhật ký riêng dưới khung đăng. Tắt kho là mất
  hàng chờ: truyện vẫn ở Chờ đăng với giờ đã lưu, mở lại thì bấm lại.
- **Lên lịch đăng** (hỏi xác nhận) → `titi publish N --at … --shorts-at …`, nhật ký hiện ngay trên trang:
  1. API (`tools/yt/yt-publish.mjs`): video dài — tiêu đề, mô tả, tag (≤ 500 ký tự), danh mục, tiếng Việt, khai báo nội dung
     tổng hợp (`containsSyntheticMedia`), không dành cho trẻ em, HẸN giờ + thumbnail + phụ đề + playlist "Ti Ti Audio"; từng Short
     hẹn giờ riêng, mô tả có link video dài, bìa (nếu YouTube nhận), playlist "Ti Ti Audio Short". Giờ đã qua = công khai ngay.
     Trạng thái `upload/publish_state.json` ghi sau MỖI bước → lỗi giữa chừng bấm "Đăng tiếp phần dở", không đăng trùng.
  2. Studio (§9): chờ YouTube xử lý xong → A/B (khi ≥ 2 gói). Video liên quan chỉ trỏ được tới video ĐÃ công khai, nên video dài
     còn hẹn giờ thì bỏ qua; mỗi lần mở kho (`titi kho`), kho tự gắn bù cho Short của các truyện mà video dài đã lên sóng.
  3. Việc còn làm tay (mốc quảng cáo giữa video) hiện ở thẻ truyện.

Một lần trước truyện đầu tiên (chủ kênh tự đăng nhập):
```powershell
.\.venv\Scripts\activate; pip install playwright
node tools/yt/yt-auth.mjs login --upload   # thêm quyền đăng video/thumbnail/phụ đề/playlist
titi studio login                          # Chrome hồ sơ riêng cho bước Studio
```
Hạn mức (06/12/2026): videos.insert bucket riêng 1 đơn vị/lần, 100 video/ngày; còn lại chung 10.000/ngày (thumbnail 50,
phụ đề 400, playlist 50). Từ 02/11/2026 project chưa xác minh không còn bị khoá ở chế độ riêng tư (không cần audit).
