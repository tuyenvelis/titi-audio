# Pipeline chi tiết

| Bước | Lệnh | Đầu vào | Đầu ra (trong `stories/NNN-slug/`) | Module |
|---|---|---|---|---|
| scout | `titi scout <link…>` | link Bilibili | điểm độ win, `data/scout_log.json` | `titi/bilibili.py` |
| ingest | `titi ingest N <link/file>` | link Bilibili hoặc .txt | `source.txt`, `scout.json`, `source_subtitles.json` (+ `source_asr.json`) | `titi/ingest.py`, `titi/bilibili.py` |
| remake | `titi remake N [--from bible\|write\|qa]` | `source.txt` | `bible.json`, `script.txt`, `lint.json`, `qa_llm.json`, `seo_draft.json` | `titi/remake.py`, `prompts/` |
| ✅ 1 | `titi approve N 1` | | | |
| voice | `titi voice N [--flagged]` | `script.txt`, `bible.json`, `config/voices.yaml` | `voice/lines/*.wav`, `voice/lines.json` | `titi/tts.py` |
| audio | `titi audio N` | voice + thư viện SFX/ENV | `timeline.json`, `transcript.json`, `audio/mix.wav`, `audio/mix.json` | `titi/timeline.py`, `titi/mix.py` |
| visual | `titi visual N` | timeline, mix.wav, bible, tiêu đề | `visual/art.json`, `visual/art/<k>/plan.json`, `visual/video.mp4`, `final.mp4`, sổ `data/visual/used_art.json` | `titi/visual.py`, `titi/art/` |
| shorts | `titi shorts N` | timeline, mix | `shorts/short_k.mp4`, `shorts/shorts.json` | `titi/shorts.py` |
| seo | `titi seo N [--title i]` | `seo_draft.json`, timeline | `upload/metadata.{md,json}`, `captions.srt`, `chapters.txt`, `ad_breaks.txt`, `chapters.json` | `titi/seo.py` |
| thumb | `titi thumb N [--no-comfy]` | `seo_draft.json` (thumbnail_scene, chữ), `bible.json` | `upload/thumb_base_*.png`, `upload/thumbnail_{1,2,3}.png` | `titi/thumb.py`, `titi/vnguard.py`, ComfyUI |
| qa | `titi qa N` | tất cả | `qa_final.json`, `REVIEW.md` | `titi/qa.py` |
| ✅ 2 | `titi approve N 2` | | | |

`titi run N` kiểm tra trước (ổ đĩa, ComfyUI, thư viện âm) rồi chạy các bước còn thiếu tới điểm duyệt kế tiếp (voice → audio → visual → shorts → seo → thumb → qa), ghi `run.log`. Làm lại một bước làm các bước phụ thuộc thành ↻ (stale).

## Remake
- **R1** đọc truyện gốc, xuất bible JSON (được kiểm schema: voice/archetype/scene hợp lệ, có L0…). Sai thì gọi lại kèm lỗi.
- **R2** viết từng phần (3–5 phút), nhận tóm tắt các phần trước từ bible + 15 dòng cuối để nối mạch. Sai cú pháp → viết lại phần đó.
- **Lint** (không LLM) đo thời gian ước tính theo âm tiết và kiểm luật ở `docs/RULES.md`.
- **R3** chấm 12 tiêu chí, chỉ ra nhịp cần viết lại; máy viết lại đúng các khối `[BEAT:n]` đó (`script.replace_beats`), tối đa
  `remake.max_fix_rounds` vòng.
- **Vòng sửa hội tụ**: mỗi vòng (1) sửa tất định `titi/autofix.py` (dòng tag đã bỏ như `[SHOT]`, vòng lặp mồ côi, mã lạ,
  câu nhắc kênh, danh xưng trần/sai…), (2) lỗi cây gia phả → một lần gọi nhỏ sửa `bible.family` (`prompts/r1_family_fix.md`),
  (3) thời lượng lệch → rút gọn / viết đầy, (4) nhịp còn lỗi + nhịp R3 đánh dấu → LLM viết lại kèm lỗi chính xác, vòng lặp đang mở,
  tag bắt buộc, bảng xưng hô người có mặt và bản hiện tại; mỗi nhịp mới được lint lại ngay, làm tăng lỗi chặn thì bỏ; nhịp còn lỗi
  gọi lại tối đa `remake.beat_fix_attempts` lần. Số liệu từng vòng ở `remake/fix_log.json`.
- R3 cũng sinh tiêu đề, chữ thumbnail, mô tả ngắn, chương, móc Shorts, hashtag → `seo_draft.json`.

## Timeline (quy tắc khoảng nghỉ)
Sau mỗi câu 0,28 s; đổi người nói +0,22 s; đổi cảnh +0,9 s (ranh giới cảnh nằm giữa khoảng này); SFX có 0,7 s riêng;
`[NGẮT:x]` +x; `[IM_LẶNG:x]` +x và tắt ENV; `[AD_BREAK]` +0,8 s; đầu phần +0,6 s. Số ở `pipeline.yaml` → `timeline.gaps`.
Lint dùng cùng quy tắc nên thời lượng ước tính sát thực tế (sau khi `tts-calibrate`).

## Cache
- Giọng: theo băm (chữ đã chuẩn hóa + giọng + cảm xúc + cao độ). Sửa một câu chỉ đọc lại câu đó.
- Hình: `visual/art.json` = băm (khung trang, overlay, nhãn, mã nguồn `titi/art`, `config/art.yaml`); không đổi thì dùng lại
  `visual/video.mp4`. Kế hoạch tô cache ở `visual/art/<k>/plan.json`. `titi seo` đổi tiêu đề → nhãn sổ đổi → tự dựng lại video + Shorts.

## Hiệu năng (ước tính)
Tranh tô màu dựng bằng Python (không trình duyệt): video 40 phút @15 fps = 36.000 khung; mỗi khung trang một tiến trình (~40–58
khung/s), 3 trang song song ~120 khung/s → ~5 phút (máy 20 luồng). `visual.gpu_encode` → NVENC. Dung lượng ~95 MB/giờ (CRF 24).

Đo trên máy RTX 2060 6 GB · 20 luồng CPU · NVENC (`python tools/e2e_smoke.py --engine vieneu`, truyện mẫu 76 s, 20 câu, 3 cảnh):
voice 34 s (gồm nạp VieNeu + Whisper large-v3-turbo ~20 s; đọc ~3× thời gian thực) · audio 5 s · visual 81 s (đo với HyperFrames cũ; tranh tô màu
nhanh hơn ~8×) · shorts 20 s · thumb 56 s (gồm ComfyUI ~45 s) · qa 2 s. Ước tính video 40 phút: voice ~15 phút, visual ~5 phút.
ComfyUI chỉ còn dùng cho thumbnail (Z-Image Q5, một ảnh/truyện) và `titi sfx gen`. Bước voice tự bảo ComfyUI nhả VRAM trước khi nạp model.

## Bilibili
- API: `x/web-interface/view` (thông tin + chỉ số + danh sách P), `x/relation/stat` (người theo dõi),
  `x/space/wbi/arc/search` (30 video gần nhất của kênh, cần chữ ký WBI), `x/player/wbi/v2` (danh sách phụ đề từng P, dự phòng `x/player/v2`).
- Phụ đề AI (`ai-zh`) trả `subtitle_url` rỗng khi chưa đăng nhập → cần cookie. Ưu tiên: zh-cn → zh-hans → ai-zh → zh-hant.
- Có giãn cách 0,6 s giữa các yêu cầu. Bị chặn tạm thời (mã -352/-412) thì đợi rồi chạy lại, hoặc thêm cookie.
- `titi go` = scout + new + ingest + remake. `titi new … --source <link>` vẫn dùng được (không chặn theo điểm).
