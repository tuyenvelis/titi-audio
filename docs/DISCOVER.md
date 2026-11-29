# Tự săn truyện — `titi discover`

```powershell
titi discover                         # mọi từ khóa trong pipeline.yaml → discover.keywords
titi discover --keywords "豪门,婆媳"    # chỉ vài từ khóa
titi discover --auto 1                # chạy luôn `titi go` cho truyện cao nhất (dừng ở DUYỆT 1)
titi discover --no-yt --no-llm        # bỏ đo YouTube VN / bỏ gọi LLM
```

Luồng: tìm Bilibili (theo lượt xem + theo ngày đăng, ≥ 15 phút) + video mới của kênh trong `data/discover/sources.json`
+ bảng xếp hạng → bỏ BV đã có (`data/scout_log.json`, registry, stories, đã lên báo cáo ngày trước) → chấm điểm
`bilibili.score` cho top 40 → LLM (một lần gọi) tóm motif + 3 từ khóa tiếng Việt cho top 20, bỏ truyện không hợp ngách và
truyện trùng ≥ 2 motif với 10 truyện gần nhất → YouTube VN theo từng từ khóa (regionCode=VN, relevanceLanguage=vi):
số kênh khác nhau + trung vị view của 20 video đầu → nhãn **còn đất / đông / bão hòa** → điểm tổng
= 0,6 × Bilibili + 0,4 × VN → `data/discover/YYYY-MM-DD.md` (top 10) và `.json`.

- Kênh có video đạt WIN tự được thêm vào `data/discover/sources.json` (sửa tay được).
- Cache trong ngày: `data/discover/cache/YYYY-MM-DD.json` — chạy lại trong ngày không gọi lại API/LLM đã có.
- Bilibili chặn tạm thời (-412/-352): tự chờ 30 s → 90 s → 180 s rồi thử lại; vẫn bị thì báo cần cookie mới.
- YouTube: cần `YOUTUBE_API_KEY=...` trong `.env` (docs/YOUTUBE-API.md mục 2). Mỗi từ khóa = 1 `search.list` (100 đơn vị)
  + 1 `videos.list` (1 đơn vị); hạn mức 10.000 đơn vị/ngày; trần `discover.yt_max_queries` (30). Từ khóa trùng chỉ tra một lần.
  Không có key → bỏ phần VN, điểm tổng = điểm Bilibili.
- Mọi ngưỡng ở `config/pipeline.yaml → discover`.

## Chạy mỗi sáng bằng Windows Task Scheduler
1. Mở **Task Scheduler** (gõ "Task Scheduler" ở Start) → **Create Task…** (không dùng "Basic Task").
2. Tab **General**: Name `Ti Ti Audio discover`; chọn **Run only when user is logged on** (cần cùng tài khoản đã đăng
   nhập Claude Code và có cookie Bilibili).
3. Tab **Triggers** → New → **Daily**, giờ ví dụ 07:00 → OK.
4. Tab **Actions** → New → Program/script: `D:\TI TI AUDIO\titi-audio\discover_daily.bat`;
   Start in: `D:\TI TI AUDIO\titi-audio`. (Muốn tự làm 1 truyện: Add arguments `--auto 1`.)
5. Tab **Conditions**: bỏ chọn "Start the task only if the computer is on AC power" nếu dùng laptop; chọn
   "Wake the computer to run this task" nếu muốn máy tự thức.
6. Tab **Settings**: "Run task as soon as possible after a scheduled start is missed" → OK.
7. Thử ngay: chuột phải task → **Run**; xem `data\discover\<ngày>.md` và log `data\discover\logs\<ngày>.log`.

Hoặc tạo bằng một lệnh PowerShell (chạy trong PowerShell thường, không cần quyền admin):
```powershell
schtasks /Create /TN "Ti Ti Audio discover" /TR "\"D:\TI TI AUDIO\titi-audio\discover_daily.bat\"" /SC DAILY /ST 07:00
```
