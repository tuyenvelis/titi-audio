# Ti Ti Audio

Pipeline biến một truyện gốc trên Bilibili thành video truyện audio 30–60 phút cho YouTube, kèm Shorts/TikTok và gói đăng.
Máy làm hết các bước; người chỉ duyệt ở **2 điểm**: kịch bản (DUYỆT 1) và thành phẩm (DUYỆT 2).

```
ingest → remake (R1 bible → R2 viết → R3 QA + tự sửa) → ✅ DUYỆT 1
→ voice (VieNeu, kiểm tra Whisper) → audio (timeline + trộn) → visual (HyperFrames) → shorts → seo → thumb → qa → ✅ DUYỆT 2
→ bạn tự đăng
```

Luật nội dung và luật kỹ thuật: [`docs/RULES.md`](docs/RULES.md). Chi tiết từng bước: [`docs/PIPELINE.md`](docs/PIPELINE.md).

## Cài đặt (Windows, có GPU NVIDIA)

1. **Công cụ hệ thống**: Python 3.10–3.12, Node.js 22+, ffmpeg (bản "full" của gyan.dev), Git. Thêm ffmpeg vào PATH.
2. **Python**:
   ```powershell
   py -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   pip install -e .
   ```
3. **VieNeu-TTS** (giọng đọc, chạy trên máy): cài PyTorch bản CUDA hợp với GPU, rồi cài VieNeu theo hướng dẫn ở
   https://github.com/pnnbao97/VieNeu-TTS (hoặc `pip install vieneu`). Kiểm tra: `python -c "from vieneu import Vieneu"`.
   Chưa cài được thì đặt `tts: {engine: dummy}` trong `config/pipeline.local.yaml` để chạy thử toàn pipeline với tiếng giả.
4. **Lớp dựng hình**:
   ```powershell
   cd render
   npm install
   cd ..
   ```
   Nếu HyperFrames báo không tìm thấy Chrome: chạy `npx hyperframes browser ensure` trong `render/`, hoặc khai đường dẫn Chrome ở
   `visual.hyperframes_browser`.
5. **LLM = Claude Code** (mặc định `llm.provider: claude_code`, dùng gói Claude đã đăng nhập, **không cần API key**):
   pipeline gọi `claude -p` (không dùng tool, không sửa file), prompt qua stdin. Cần lệnh `claude` đã đăng nhập:
   - Có Claude Code CLI: `claude` rồi gõ `/login` một lần.
   - Chỉ có app Claude Desktop: dùng bản đi kèm (`titi doctor` in đường dẫn `claude.exe`), chạy nó trong terminal rồi `/login`.
   - Đổi model: `llm.model` (`sonnet`, `opus` hoặc mã đầy đủ). Hết hạn mức giữa chừng: `titi remake N` báo giờ chạy lại,
     phần đã viết lưu ở `stories/<id>/remake/`, chạy lại là đi tiếp.
   Dự phòng (không bắt buộc): `llm.provider: anthropic` + `ANTHROPIC_API_KEY` trong `.env`, hoặc `openai_compat` + `llm.base_url`
   cho LLM chạy trên máy, đặt trong `config/pipeline.local.yaml`.
6. **ComfyUI** (sinh ảnh nền / chân dung): mở ComfyUI, dựng workflow với model bạn dùng, xuất "Save (API Format)", thay prompt bằng
   `%PROMPT%`/`%NEG%` và seed/kích thước bằng `"%SEED%"`, `"%W%"`, `"%H%"`, lưu thành `config/comfy_workflow.json`.
   Mẫu SDXL: `config/comfy_workflow.example.json`. Xem [`docs/VISUAL.md`](docs/VISUAL.md).
7. Chạy `titi doctor` để xem còn thiếu gì.

## Chuẩn bị thư viện (làm một lần, bổ sung dần)

```powershell
titi sfx status                                   # mã âm nào thiếu + từ khóa đi tìm
titi sfx import-legacy D:\edit-bds\sfx            # lấy lại ~25 tiếng dùng được từ thư viện cũ
titi sfx import door_slam D:\tai-ve\door*.wav --source "Freesound CC0 #12345"
titi assets gen-bg all -n 4                       # ảnh nền cho mọi mã cảnh (ComfyUI)
titi assets gen-char all -n 1                     # chân dung mỗi nguyên mẫu × cảm xúc
titi assets status
titi tts-calibrate                                # đo âm tiết/phút của giọng dẫn → ghi vào pipeline.local.yaml
```

Giọng: mặc định dùng giọng preset VieNeu, không cần clip (`titi voices list`, `titi voices preview` → `samples/voices_preview/`).
Clip giọng mẫu theo cảm xúc là tùy chọn: [`assets/voices/README.md`](assets/voices/README.md).

## Chọn truyện trên Bilibili

```powershell
titi scout https://www.bilibili.com/video/BV1... https://www.bilibili.com/video/BV1...   # chấm điểm, xếp hạng
titi go https://www.bilibili.com/video/BV1...   # đạt WIN → tạo truyện → lấy phụ đề → remake → dừng ở DUYỆT 1
```

- Điểm 0–100 dựa trên lượt xem so với trung vị 30 video gần nhất của kênh, lượt xem/người theo dõi, tỉ lệ lưu (nghe lại),
  thích, xu, tốc độ lượt xem/ngày, độ dài. ≥ 60 WIN, 40–60 cân nhắc (`--yes`), < 40 bỏ (`--force`). Ngưỡng ở `pipeline.yaml → bilibili.score`.
- Phụ đề: lấy CC hoặc phụ đề AI của mọi P, gộp theo thứ tự. P nào không có phụ đề thì tải audio P đó và nhận diện bằng Whisper.
- **Phụ đề AI cần đăng nhập**: mở bilibili.com trên trình duyệt đã đăng nhập → F12 → Application → Cookies → chép chuỗi
  `SESSDATA=...; bili_jct=...; DedeUserID=...` vào file `~/.config/titi/bilibili_cookie.txt`. File này chỉ nằm trên máy bạn.

## Làm một truyện

```powershell
titi new "Con dâu bị đuổi giữa đêm mưa" --source https://www.bilibili.com/video/BV...
titi run 1          # remake → dừng ở DUYỆT 1
#   đọc stories/001-…/script.txt, qa_llm.json, lint.json; sửa tay nếu cần rồi `titi lint 1`
titi approve 1 1
titi run 1          # voice → audio → visual → shorts → seo → thumb → qa → dừng ở DUYỆT 2
#   mở stories/001-…/REVIEW.md, nghe/xem đúng các mốc, chọn tiêu đề/thumbnail
titi approve 1 2
```

Đăng: `final.mp4`, `upload/metadata.md` (tiêu đề, mô tả, tag, hashtag, mốc quảng cáo), `upload/thumbnail_*.png`,
`upload/captions.srt` (tải làm phụ đề, không hiện trên hình), `shorts/*.mp4`.

Làm lại một bước: chạy đúng lệnh bước đó (`titi voice 1 --flagged` chỉ đọc lại câu nghi lỗi; `titi seo 1 --title 2` đổi tiêu đề).
Các bước phía sau tự đánh dấu cần chạy lại (↻ trong `titi status`).

## Số liệu kênh

`tools/yt/` (lấy từ edit-bds, chỉ đọc): `node tools/yt/yt-auth.mjs login`, rồi
`node tools/yt/yt-report.mjs video <ID> --project stories/001-…` để thấy 3 điểm rơi giữ chân rơi vào câu thoại nào.
Hướng dẫn key/OAuth: [`docs/YOUTUBE-API.md`](docs/YOUTUBE-API.md).

## Thử nhanh không cần GPU

`python -m unittest discover tests` kiểm tra phần lõi. Đặt `tts.engine: dummy`, chép thư viện mẫu bất kỳ, rồi chạy các bước từ
`voice` để xem cả pipeline chạy ra `final.mp4`.
