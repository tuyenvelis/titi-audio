# Ti Ti Audio

Pipeline biến một truyện gốc trên Bilibili thành video truyện audio 30–60 phút cho YouTube, kèm Shorts/TikTok và gói đăng.
Máy làm hết các bước; người chỉ duyệt ở **2 điểm**: kịch bản (DUYỆT 1) và thành phẩm (DUYỆT 2).

```
ingest → remake (R1 bible → R2 viết → R3 QA + tự sửa) → ✅ DUYỆT 1
→ voice (VieNeu, kiểm tra Whisper) → audio (timeline + trộn)
→ visual (tranh tô màu do code vẽ: sổ lò xo, bút dạ tô chậm, nhãn "Ti Ti Audio · Số N", chữ trôi chống reup — titi/art) → shorts → seo → thumb → qa (+ gói bằng chứng) → ✅ DUYỆT 2
→ bạn tự đăng
```

Luật nội dung và luật kỹ thuật: [`docs/RULES.md`](docs/RULES.md). Chi tiết từng bước: [`docs/PIPELINE.md`](docs/PIPELINE.md).
Hình: [`docs/VISUAL.md`](docs/VISUAL.md) · Âm: [`docs/SFX.md`](docs/SFX.md) · Săn truyện: [`docs/DISCOVER.md`](docs/DISCOVER.md) ·
Giấy phép model: [`docs/LICENSES.md`](docs/LICENSES.md) · Chỉnh Windows cho lần chạy dài: [`docs/WINDOWS.md`](docs/WINDOWS.md).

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
4. **Lớp dựng hình**: không cần cài thêm — tranh tô màu dựng bằng Python (numpy/OpenCV/Pillow) + ffmpeg; thumbnail dựng bằng
   Pillow (không còn HyperFrames/Node).
5. **LLM = Claude Code** (mặc định `llm.provider: claude_code`, dùng gói Claude đã đăng nhập, **không cần API key**):
   pipeline gọi `claude -p` (không dùng tool, không sửa file), prompt qua stdin. Cần lệnh `claude` đã đăng nhập:
   - Cài Claude Code CLI bản độc lập (lệnh `claude` có trong PATH), chạy `claude` rồi gõ `/login` một lần.
     Không dùng bản đi kèm app Claude Desktop. Cài chỗ khác PATH thì khai `llm.claude_bin` trong `pipeline.local.yaml`.
   - Đổi model: `llm.model` (`sonnet`, `opus` hoặc mã đầy đủ). Hết hạn mức giữa chừng: `titi remake N` báo giờ chạy lại,
     phần đã viết lưu ở `stories/<id>/remake/`, chạy lại là đi tiếp.
   Dự phòng (không bắt buộc): `llm.provider: anthropic` + `ANTHROPIC_API_KEY` trong `.env`, hoặc `openai_compat` + `llm.base_url`
   cho LLM chạy trên máy, đặt trong `config/pipeline.local.yaml`.
6. **ComfyUI** (chỉ cho ảnh thumbnail và `titi sfx gen`; không có thì thumbnail nền trơn): `start_comfy.bat`. Thumbnail dùng
   `config/comfy_workflow_zimage.json` (Z-Image Turbo Q5 GGUF + Qwen3-4B + ae VAE, cần custom node ComfyUI-GGUF), dự phòng
   `config/comfy_workflow_realvis.json` (RealVisXL V5 Lightning). Model + giấy phép: [`docs/LICENSES.md`](docs/LICENSES.md);
   cách dựng ảnh thumbnail: [`docs/VISUAL.md`](docs/VISUAL.md).
7. Chạy `titi doctor` để xem còn thiếu gì.

## Chuẩn bị thư viện (làm một lần, bổ sung dần)

```powershell
titi sfx status                                   # mã âm nào thiếu + từ khóa đi tìm
titi sfx import-legacy D:\edit-bds\sfx            # lấy lại ~25 tiếng dùng được từ thư viện cũ
titi sfx import door_slam D:\tai-ve\door*.wav --source "Freesound CC0 #12345"
titi sfx fetch lobby -n 8                         # tự tìm âm CC0 (Openverse/Freesound/Internet Archive) → hàng chờ
titi sfx gen lobby -n 4                           # hoặc sinh bằng Stable Audio Open (ComfyUI) → hàng chờ
titi sfx review lobby                             # nghe review.wav (giọng đọc số thứ tự) rồi
titi sfx accept lobby 1,3                         # nhập ứng viên đã chọn (ghi nguồn + giấy phép)
titi tts-calibrate                                # đo âm tiết/phút của giọng dẫn → ghi vào pipeline.local.yaml
```

Giọng: mặc định dùng giọng preset VieNeu, không cần clip (`titi voices list`, `titi voices preview` → `samples/voices_preview/`).
Clip giọng mẫu theo cảm xúc là tùy chọn: [`assets/voices/README.md`](assets/voices/README.md).

## Chọn truyện trên Bilibili

```powershell
titi scout https://www.bilibili.com/video/BV1... https://www.bilibili.com/video/BV1...   # chấm điểm, xếp hạng
titi go https://www.bilibili.com/video/BV1...   # đạt WIN → tạo truyện → lấy phụ đề → remake → dừng ở DUYỆT 1
titi discover                                   # săn truyện MỚI ĐĂNG đã nổ trên Bilibili (chỉ dựa vào Bilibili) → data/discover/<ngày>_<giờ>.md
titi discover --auto 1                          # … và làm luôn truyện cao điểm nhất (dừng ở DUYỆT 1); lịch hằng ngày: docs/DISCOVER.md
titi discover used | unuse BV1...               # sổ truyện đã dùng (ghi ngay khi go/new --source/ingest) / gỡ khi nhầm
```

- Điểm 0–100 dựa trên lượt xem so với trung vị 30 video gần nhất của kênh, lượt xem/người theo dõi, tỉ lệ lưu (nghe lại),
  thích, xu, tốc độ lượt xem/ngày, độ dài. ≥ 60 WIN, 40–60 cân nhắc (`--yes`), < 40 bỏ (`--force`). Ngưỡng ở `pipeline.yaml → bilibili.score`.
- Phụ đề: lấy CC hoặc phụ đề AI của mọi P, gộp theo thứ tự. P nào không có phụ đề thì tải audio P đó và nhận diện bằng Whisper.
- **Phụ đề AI cần đăng nhập**: mở bilibili.com trên trình duyệt đã đăng nhập → F12 → Application → Cookies → chép chuỗi
  `SESSDATA=...; bili_jct=...; DedeUserID=...` vào file `~/.config/titi/bilibili_cookie.txt`. File này chỉ nằm trên máy bạn.

## Làm một truyện

```powershell
titi new "Con dâu bị đuổi giữa đêm mưa" --source https://www.bilibili.com/video/BV...
titi run 1          # chuyển thể (cổng máy G0 → G1 → G2) → đóng băng chữ (titi seo: tiêu đề, từ khóa, chữ thumbnail, nhãn) → dừng ở DUYỆT 1
#   đọc stories/001-…/script.txt, adapt/report.md, upload/plan.json
titi approve 1 1    # chỉ trong terminal, gõ lại số truyện
titi run 1          # kiểm tra trước → voice → audio → seo (chương, srt, mốc QC) → visual → shorts → thumb → qa → dừng ở DUYỆT 2
#   mở stories/001-…/REVIEW.md (hai dòng: Kỹ thuật / Nội dung), nghe/xem đúng các mốc, chọn thumbnail
titi approve 1 2    # nội dung (verdict G2 của đúng bản script.txt) chưa đạt thì không duyệt được, kể cả --force "lý do"
```

Bài tập (luyện, không đăng): `titi new "…" --source … --practice` (hoặc `titi go … --practice`, `titi remake N --practice`) →
truyện `p001-…`, gọi bằng `p1`; không "Số N" (nhãn ghi "Bài tập"), không ghi sổ số, `data/discover/used.json`, sổ chống trùng tranh,
log iq, proof; `titi run p1` tự duyệt 1/2 nhưng các cổng nội dung/QA vẫn chặn.

Đăng: `final.mp4`, `upload/metadata.md` (tiêu đề, mô tả, tag, hashtag, mốc quảng cáo), `upload/thumbnail_*.png`,
`upload/captions.srt` (tải làm phụ đề, không hiện trên hình), `shorts/*.mp4`.

Làm lại một bước: chạy đúng lệnh bước đó (`titi voice 1 --flagged` chỉ đọc lại câu nghi lỗi; `titi thumb 1` sinh lại
thumbnail; `titi seo 1 --title 2` đổi tiêu đề — chữ đã đóng băng đổi thì báo bước phải làm lại + phút ước tính, gõ lại số
truyện để đồng ý). Các bước phía sau tự đánh dấu cần chạy lại (↻ trong `titi status`).
Đứt giữa chừng: xem `stories/<id>/run.log`, chạy lại `titi run 1`. Hết hạn mức Claude ở remake: `titi remake 1` đi tiếp từ chỗ dừng.
Bằng chứng chống reup: QA đạt thì tự đóng gói `stories/<id>/proof/` (băm SHA-256) và commit riêng; làm lại `titi proof 1`.

## Số liệu kênh

`tools/yt/` (lấy từ edit-bds, chỉ đọc): `node tools/yt/yt-auth.mjs login`, rồi
`node tools/yt/yt-report.mjs video <ID> --project stories/001-…` để thấy 3 điểm rơi giữ chân rơi vào câu thoại nào.
Hướng dẫn key/OAuth: [`docs/YOUTUBE-API.md`](docs/YOUTUBE-API.md).

## Thử nhanh không cần GPU

`python -m unittest discover tests` kiểm tra phần lõi. `python tools/e2e_smoke.py --engine dummy` chạy cả pipeline trên kịch bản
mẫu (môi trường riêng `.cache/e2e/`, không tốn số truyện); `--engine vieneu` dùng giọng thật; `--source <link> --minutes 5` chạy
thật từ Bilibili qua remake bằng Claude.
