# Tự săn truyện — `titi discover`

**Mục đích:** Bilibili là thị trường thử key. Tìm truyện **mới đăng** ở Bilibili nhưng **đã nổ**, mang về remake cho người Việt.
Chỉ dựa vào Bilibili để chọn. Phía Việt Nam **không** tham gia chọn, xếp hạng hay loại. Bản mình làm ra đã đổi sự kiện, lời
thoại, bối cảnh và thêm twist nên không trùng ai. `discover` mặc định **không gọi YouTube API**.

```powershell
titi discover                                   # mọi từ khóa trong pipeline.yaml → discover.keywords, cửa sổ 4 ngày
titi discover --keywords "婆媳,豪门"              # chỉ vài từ khóa
titi discover --window-days 3                   # cửa sổ 3–5 ngày
titi discover --auto 1                          # chạy luôn `titi go` cho truyện điểm cao nhất (dừng ở DUYỆT 1)
titi discover --no-llm                          # bỏ Claude: thể loại / đã kết / chữ ký / motif chính xác ghi "chưa kiểm" (không loại)
titi discover --vn                              # tham khảo: tìm bản Việt cho top 5 SAU khi xếp hạng (tốn hạn mức YouTube)
titi discover used                              # liệt kê sổ truyện đã dùng
titi discover unuse BV1xxxxxxxxx                # gỡ truyện khỏi sổ khi ghi nhầm (cả cụm)
```

Không qua cài đặt `titi`: `python -m titi discover …` (cùng tham số).

**discover không nằm trên đường làm video** (chủ kênh 02/12/2026): chạy nền mỗi ngày bằng `discover_daily.bat` (Task Scheduler,
mục cuối). `titi go` **không link** lấy truyện điểm cao nhất **chưa dùng**, gộp mọi báo cáo `data/discover/*.json` còn trong cửa sổ `window_days` (hạng 2–N của báo cáo trước vẫn làm được dù lần discover sau đã ẩn chúng qua shown.json — chủ kênh 27/12/2026); báo cáo mới nhất
cũ hơn `report_stale_hours` (48) giờ thì in cảnh báo.

**Mục tiêu một lần discover < 10 phút** (lần 02/12 14:24 mất 47,6 phút vì model gắn motif cho cả 3.238 video: 77/81 lượt gọi).
Thứ tự: lọc rẻ bằng code trước, model chỉ cho top K. Log in thời gian từng chặng (`⏱ chặng: N s · còn M video`) và số video còn
lại sau mỗi lớp lọc rẻ; báo cáo có bảng "Thời gian từng chặng".

## Nguyên tắc
- Đơn vị tìm kiếm là **từ khóa → video**. Không lấy kênh làm nguồn tìm, không resolve kênh theo tên ở bất kỳ đâu. Kênh chỉ là
  thuộc tính của video (mid lấy từ video; số theo dõi và trung vị view của kênh lấy qua API, có cache).
- Đo key bằng **trung vị** của nhiều video — không bằng video nổi nhất, không bằng số sub.
- Không xếp theo tổng view mọi thời đại. Không có sàn tổng view. Tổng view không cộng điểm.

## Luồng
1. **Thu thập** (`collect`). Mỗi từ khóa: API tìm kiếm với `pubtime_begin_s/pubtime_end_s` = cửa sổ `window_days`, rồi lọc lại
   theo `pubdate` (video cũ lọt vào → "quá cũ"). Sắp theo ngày đăng, đọc hết trang (tối đa `pubdate_max_pages`), cộng
   `hot_pages` trang sắp theo độ nóng trong cửa sổ. Tách theo dải thời lượng của API (`durations`: 10–30, 30–60, > 60 phút)
   để không chạm trần 1.000 kết quả. Mục tiêu ≥ 40 video ≥ 10 phút / từ khóa; thiếu → từ khóa ghi "thiếu dữ liệu".
   Kết quả tìm kiếm cache theo giờ: `data/discover/cache/search_YYYYMMDD_HH.json`.
2. **Độ nóng** (`titi/discover_heat.py`).
   - Tuổi giờ = now − pubdate. **< 12 giờ → danh sách theo dõi** (`data/discover/watch.json`), chấm lại lần sau, không bỏ.
   - Tốc độ = view / max(tuổi giờ, 6).
   - (a) so với **trung vị tốc độ của đúng nhóm tuổi** (12–24h, 24–48h, 48–72h, 72h+) trong cùng key; nhóm < 5 video gộp nhóm
     liền kề; (b) so với **trung vị view của chính kênh** (kênh có ≥ 10 video); (c) tỉ lệ lưu / thích / xu **co về mức nền**
     của key theo cỡ mẫu (Bayesian shrinkage, `prior_views`). Mỗi phần có trần (`cap_*`).
   - Độ tin cậy: < 12 giờ hoặc < 1.000 view → **thấp** (không vào top trừ khi ≥ 5× nhóm tuổi); < 24 giờ hoặc < 5.000 view →
     **vừa**; còn lại **cao**. Điểm độ nóng nhân `conf_factor`.
   - Vượt ngưỡng = tốc độ ≥ `hot_x` (2×) trung vị nhóm tuổi.
3. **KEY bằng code** (không gọi model): motif đầu tiên trong `discover.motif_terms` có từ Hán xuất hiện trong tiêu đề (thứ tự
   bảng = ưu tiên, motif cụ thể đặt trước); không khớp → "khác". Motif chính xác (đọc phụ đề) do model gắn chỉ cho top K, trong
   cùng lượt kiểm cổng (cột "Motif (model)"). Mỗi key: số video, trung vị tốc độ, p75, % vượt ngưỡng, số kênh khác nhau, % video vượt ngưỡng đến từ
   kênh nhỏ (< 50 nghìn theo dõi; chỉ tính video đã biết số theo dõi trong cache kênh — API kênh chỉ gọi ở bước kiểm sâu). Trạng thái: **thiếu dữ liệu** (< `key_min_videos`, không chấm) / **không đạt** (cờ
   **một cú nổ**: video đầu > 10× trung vị và < 3 video vượt ngưỡng; hoặc < `key_min_hot` video vượt ngưỡng) / **đạt**.
   Chỉ chọn truyện từ key đạt. Chưa có `motif_terms` → KEY = từ khóa tìm kiếm.
4. **Cổng Bilibili** (loại, ghi đúng lý do):
   - Độ dài 15–120 phút; tiêu đề có 完结/全集/全文 được tới 180 phút.
   - Cổng rẻ (code, không gọi API): vượt ngưỡng, đã dùng, độ dài, đã loại gần đây, đã hiện, key, độ tin cậy, gom tiêu đề giống.
   - Kiểm sâu **top K** (`gate_top`, mặc định 25) video nóng nhất còn lại: số liệu đầy đủ, kênh, phụ đề qua API phụ đề (~40 dòng
     đầu của P đầu, ~40 dòng cuối của P cuối — không tải audio), rồi **Claude theo lô `gate_batch`** (`prompts/discover_gate.md`):
     thể loại, đã kết, chữ ký truyện, motif chính xác, cờ Việt hóa. Kết quả cache theo BV (`data/discover/cache/gate.json`, dấu
     `_at`), **hết hạn sau `window_days`** — video đã chấm không chấm lại.
   - Thể loại: `story_audio` đi tiếp; `manga_video` chỉ khi phụ đề là lời kể liền mạch; `short_drama`, `clip_skit`,
     `commentary`, `compilation`, `series` → loại. "Clip / thông tin hạn chế" là **cổng chặn**.
   - **Truyện phải có kết**: đoạn cuối chưa kết → loại; không đọc được đoạn cuối → loại ("không xác định đã kết").
     抢先版 / 第N季 / 合集 chỉ còn nếu qua kiểm đoạn cuối.
   - **Mới thật**: tìm lại trên Bilibili bằng tiêu đề lõi của truyện (`tieu_de_loi` do Claude rút, kèm tên nhân vật), **không
     giới hạn thời gian**. Có bản cùng truyện (phụ đề giống, hoặc tiêu đề/nhân vật giống khi không có phụ đề) đăng sớm hơn
     > `max_prior_days` (7) ngày → "truyện cũ đăng lại", loại.
   - **Thời đại** (chủ kênh 05/12/2026): model chấm `thoi_dai` (đương_thời / niên_đại / dân_quốc / cổ_trang / giả_tưởng) trong
     cùng lượt kiểm cổng; chỉ `discover.allowed_eras` (mặc định `đương_thời`) đi tiếp. Cache cũ chưa có `thoi_dai` → chấm lại.
   - **Việt hóa 1–5 chỉ là cờ ghi chú** (vd "gắn chặt văn hóa Ấn Độ"): không loại, không trừ điểm. Người duyệt quyết.
5. **Chống trùng** (`titi/discover_store.py`):
   - `data/discover/used.json` — ghi **ngay** khi `titi go` / `titi new --source` / `titi ingest` chạy (trong `titi/ingest.py`,
     trước mọi bước mạng; kể cả truyện bỏ dở): id truyện, mọi bvid cùng truyện, ngày, dấu vân tay. Nạp sẵn từ `stories/*/state.json`
     + `source.txt` mỗi lần chạy.
   - Dấu vân tay: (1) tiêu đề chuẩn hóa (bỏ 【完结】, 合集, số tập, tên kênh); (2) simhash ~40 dòng phụ đề đầu; (3) chữ ký Claude
     (tên nhân vật chính + 1 câu tiền đề). **Cùng truyện** khi (2) lệch ≤ `simhash_max_bits`, hoặc (3) khớp kèm (1) giống.
   - Truyện đã dùng: mọi video cùng cụm (đăng lại, hợp tập, từng tập) bị loại vĩnh viễn — bvid mới nhận ra được thêm vào cụm.
   - Trong một lần chạy: gom video cùng truyện, giữ 1 bản tốt nhất (ưu tiên tiêu đề 完结, rồi độ nóng); bản khác ghi
     "cùng truyện với <BV>".
   - `shown.json`: video đã vào báo cáo → ẩn tới khi rớt khỏi cửa sổ; chỉ hiện lại nếu tốc độ tăng > 2×.
   - `rejected.json`: video bị loại ở cổng (thể loại, chưa kết, độ dài, đăng lại, đã dùng) → không chấm lại trong 7 ngày.
6. **Xếp hạng**: chỉ truyện qua toàn bộ cổng. Điểm = độ nóng (0–100: so nhóm tuổi + so kênh + tương tác, co theo độ tin cậy)
   + thưởng truyện hoàn chỉnh (tiêu đề 完结/全集/全文 +6, Claude xác nhận đã kết +4) + thưởng tuổi nhỏ (< 24 giờ +6, < 48 giờ +3).
   **Tổng thưởng có trần `bonus_cap` (10); điểm cuối kẹp về thang 0–100.**
   Không có thành phần nào từ phía Việt Nam.
7. **`--vn`** (mặc định TẮT): chỉ tham khảo, chạy SAU khi đã xếp hạng, chỉ cho top 5: tìm YouTube (regionCode=VN) theo cụm tiếng
   Việt mô tả truyện, thêm cột (bản Việt, link, view). Không ảnh hưởng lọc, điểm hay thứ tự. Tốn ~101 đơn vị / truyện.

## Báo cáo
`data/discover/YYYY-MM-DD_HHMM.md` + `.json` (tên có giờ, không ghi đè):
- Thu thập: số video mỗi từ khóa, trạng thái đủ / thiếu dữ liệu.
- **Bảng KEY**: motif, số video, trung vị tốc độ, p75, % vượt ngưỡng, số kênh, % vượt ngưỡng từ kênh nhỏ, cờ một cú nổ, trạng thái.
- **Bảng TRUYỆN**: tuổi giờ, tốc độ, so nhóm tuổi, so kênh, tương tác, độ tin cậy, đã kết, cờ Việt hóa, thể loại, key, link.
- Danh sách theo dõi (< 12 giờ).
- **Bị loại**: mỗi video kèm lý do thật — quá cũ / đã dùng / cùng truyện với X / truyện cũ đăng lại / thể loại X / chưa kết /
  quá dài / quá ngắn / một cú nổ / thiếu mẫu / key không đạt / độ tin cậy thấp / đã hiện. Không có lý do nào về thị trường Việt Nam.
  Video chưa vượt ngưỡng chỉ đếm, không liệt kê.

## Hạn mức
- Bilibili: giãn cách `bilibili.request_delay_s`; bị chặn (-412/-352/-799) chờ 30 → 90 → 180 giây rồi thử lại
  (`bilibili.block_waits_s`). API danh sách video kênh (phụ, cho phần so với kênh) không chờ: bị chặn thì bỏ phần đó lần này.
- Claude (`claude -p`): chỉ kiểm cổng top K, `gate_batch` video / lần (≈ 5 lượt / lần chạy, ít hơn khi đã có cache).
  Báo cáo ghi số lần gọi.
- YouTube: 0 đơn vị (trừ khi `--vn`).
- Mọi ngưỡng ở `config/pipeline.yaml → discover`.

## Chạy mỗi sáng bằng Windows Task Scheduler
**Đã đăng ký 02/12/2026:** task `Ti Ti Audio discover`, hằng ngày 06:00, chỉ chạy khi đã đăng nhập (Interactive only).

`discover_daily.bat` chạy `python -m titi discover` (thêm tham số nào thì chuyển nguyên cho lệnh này) rồi `titi iq daily`. Log: `data\discover\logs\<ngày>_<giờ>.log`.
1. Mở **Task Scheduler** → **Create Task…** (không dùng "Basic Task").
2. Tab **General**: Name `Ti Ti Audio discover`; chọn **Run only when user is logged on** (cần cùng tài khoản đã đăng nhập
   Claude Code và có cookie Bilibili).
3. Tab **Triggers** → New → **Daily**, ví dụ 07:00 (có thể thêm 19:00 — báo cáo có giờ trong tên, không ghi đè).
4. Tab **Actions** → New → Program/script: `D:\TI TI AUDIO\titi-audio\discover_daily.bat`; Start in: `D:\TI TI AUDIO\titi-audio`.
   (Muốn tự làm 1 truyện: Add arguments `--auto 1`.)
5. Tab **Conditions**: bỏ "Start the task only if the computer is on AC power" nếu dùng laptop.
6. Tab **Settings**: "Run task as soon as possible after a scheduled start is missed" → OK.
7. Thử ngay: chuột phải task → **Run**; xem `data\discover\<ngày>_<giờ>.md`.

Hoặc một lệnh PowerShell:
```powershell
schtasks /Create /TN "Ti Ti Audio discover" /TR "\"D:\TI TI AUDIO\titi-audio\discover_daily.bat\"" /SC DAILY /ST 06:00
```

## Truyện chữ — Reddit (`titi discover reddit`, chủ kênh 07/12/2026)
Nguồn chữ tiếng Anh, cùng nguyên tắc: bài MỚI ĐĂNG đã nổ, đo tương đối, lọc rẻ bằng code trước, model chỉ cho top K
(`titi/discover_reddit.py`, `prompts/discover_text_gate.md`, ngưỡng ở `pipeline.yaml → discover.reddit`).
```powershell
titi discover reddit              # → data/discover/text/<ngày>_<giờ>_reddit.md + .json
titi go https://www.reddit.com/r/…/comments/<id>/…   # tạo truyện + source.txt (tiếng Anh)
```
- **API:** có `REDDIT_CLIENT_ID` / `REDDIT_CLIENT_SECRET` trong `.env` (tạo app loại *script* ở reddit.com/prefs/apps) → API chính
  thức; không có → JSON công khai (giãn cách `delay_s`, 429 chờ `block_waits_s`; bị 401/403 thì báo cần tạo app).
- **Thu thập:** mỗi subreddit `new` (tới hết cửa sổ `window_days`) + `top` tuần. KEY = subreddit.
- **Lọc rẻ:** bài chữ, chưa xóa, không NSFW, `min_words`–`max_words` từ (phút ≈ từ / `words_per_minute`), chưa dùng / chưa hiện /
  chưa bị loại 7 ngày; < `watch_hours` giờ tuổi → theo dõi.
- **Độ nóng:** điểm/giờ so trung vị nhóm tuổi trong cùng subreddit + tỉ lệ bình luận co về nền; vượt ngưỡng ≥ `hot_x`.
- **Cổng model (top K):** truyện kể (không phải hỏi ý kiến / tin / bài vụn), đã kết, thời đại (`allowed_eras`), motif, cờ Việt hóa,
  tóm tắt tiếng Việt, chữ ký chống trùng. Sổ đã dùng chung với Bilibili (khóa `rd_<id>`).
- **Chạy nền:** `discover_daily.bat` chạy thêm `titi discover reddit` sau Bilibili (log `data\discover\logs\<ngày>_<giờ>_reddit.log`).
- **Giới hạn hiện tại:** chuyển thể G0→G2 viết cho nguồn tiếng Trung, nên `titi go <link Reddit>` chỉ tạo truyện + lấy chữ rồi DỪNG
  (không chạy remake trên nguồn tiếng Anh). `titi go` không link vẫn chỉ lấy từ báo cáo Bilibili.
