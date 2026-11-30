# Pipeline chi tiết

| Bước | Lệnh | Đầu vào | Đầu ra (trong `stories/NNN-slug/`) | Module |
|---|---|---|---|---|
| scout | `titi scout <link…>` | link Bilibili | điểm độ win, `data/scout_log.json` | `titi/bilibili.py` |
| ingest | `titi ingest N <link/file>` | link Bilibili hoặc .txt | `source.txt`, `scout.json`, `source_subtitles.json` (+ `source_asr.json`) | `titi/ingest.py`, `titi/bilibili.py` |
| remake | `titi remake N [--upto G0\|G1\|G2] [--scope 0.68\|ep1] [--practice]` | `source.txt` | `adapt/` (verdict.json, content_facts.json, report.md), `bible.json`, `script.txt`, `seo_draft.json` | `titi/adapt/` (chưa có thì `titi/remake.py`) |
| seo (đóng băng chữ) | `titi seo N [--title i]` | `seo_draft.json`, bible, `adapt/content_facts.json`, kịch bản | `upload/plan.json` (tiêu đề, từ khóa, mô tả ngắn, chữ thumbnail, nhãn sổ, hashtag, tag + băm đầu vào) | `titi/seo.py` (`plan`) |
| ✅ 1 | `titi approve N 1` (terminal, gõ lại số) | verdict G2 đạt + chữ đã đóng băng | | |
| voice | `titi voice N [--flagged]` | `script.txt`, `bible.json`, `config/voices.yaml` | `voice/lines/*.wav`, `voice/lines.json` | `titi/tts.py` |
| audio | `titi audio N` | voice + thư viện SFX | `timeline.json`, `transcript.json`, `audio/mix.wav`, `audio/mix.json` | `titi/timeline.py`, `titi/mix.py` |
| seo (gói đăng) | `titi seo N` (tự chạy trong `titi run`) | `plan.json`, timeline | `upload/metadata.{md,json}`, `captions.srt`, `chapters.txt`, `ad_breaks.txt`, `chapters.json` | `titi/seo.py` (`pack`) |
| visual | `titi visual N` | timeline, mix.wav, bible, tiêu đề đóng băng | `visual/art.json`, `visual/art/<k>/plan.json`, `visual/video.mp4`, `final.mp4`, sổ `data/visual/used_art.json` | `titi/visual.py`, `titi/art/` |
| shorts | `titi shorts N` | timeline, mix, `visual/art.json` | `shorts/short_k.mp4`, `shorts/shorts.json` (+ mục Shorts của metadata.md) | `titi/shorts.py` |
| thumb | `titi thumb N [--no-comfy] [--no-llm]` | `plan.json → thumb_texts`, `adapt/content_facts.json`, `bible.json` | `upload/thumbnail_{1,2,3}.png`, `upload/thumbnails.json` | `titi/thumb.py` (docs/THUMB.md) |
| qa | `titi qa N` | tất cả | `qa_final.json` (kỹ thuật + `content`), `REVIEW.md` | `titi/qa.py`, `titi/content_gate.py` |
| ✅ 2 | `titi approve N 2 [--force "lý do"]` (terminal) | nội dung đạt (không bỏ qua được); kỹ thuật đạt hoặc --force | | |

`titi run N` chạy các bước còn thiếu tới điểm duyệt kế tiếp, ghi `run.log`: chuyển thể G0 → G1 → G2 → đóng băng chữ → dừng ở
DUYỆT 1; sau đó kiểm tra trước (ổ đĩa, ComfyUI, thư viện âm) → voice → audio → seo (gói) → visual → shorts → thumb → qa → dừng ở
DUYỆT 2. **Tiêu đề chốt TRƯỚC visual** → nhãn sổ in đúng ngay lần dựng đầu (trước đây seo chạy sau shorts và in lại nhãn = dựng
lại cả video + Shorts: +187 s với 10 phút, +460 s với 43 phút). Làm lại một bước làm các bước phụ thuộc thành ↻ (stale).

**Cổng nội dung** (`titi/content_gate.py`): mọi lệnh sau G2 (seo, voice, audio, visual, shorts, thumb, qa, approve) chỉ chạy khi
`titi.adapt.gates.ok(st, "G2")` — verdict đạt, stage ≥ G2 và `script_sha` = sha1(script.txt) hiện tại; sửa kịch bản sau verdict →
bị chặn tới khi `titi remake` chấm lại. REVIEW.md có hai dòng riêng: "Kỹ thuật: …" và "Nội dung (verdict G2, mã băm khớp/không khớp): …".

**Đóng băng chữ** (`upload/plan.json`): chạy lại `titi seo` mà một mục đã đóng băng đổi (tiêu đề, nhãn, chữ thumbnail, từ khóa,
mô tả, hashtag, tag) → báo các bước đã xong phải làm lại + phút ước tính (vd. đổi tiêu đề ở DUYỆT 2: visual ~5 phút cho 43 phút,
shorts, thumb, seo, qa), cần gõ lại số truyện ở terminal (bài tập: chỉ ghi log), rồi các bước đó thành ↻ để `titi run` làm lại.
Kiểm cứng: tiêu đề/từ khóa không được có thực thể truyện không có (docs/IQ.md).

**Bài tập** (`--practice` ở `titi new|go|remake`, `state.json → practice`): thư mục `p001-…`, gọi `p1`; nhãn/chữ trôi không có
"Số N" ("Bài tập"); không ghi `data/registry.json`, `data/discover/used.json`, sổ chống trùng tranh thật (ghi bản riêng
`visual/used_art_practice.json`), log `titi iq track`, proof. `titi run` tự duyệt 1/2 cho bài tập, cổng nội dung/QA vẫn chặn.

`titi approve` chỉ chạy trong terminal tương tác (stdin + stdout là TTY), người duyệt gõ lại số truyện; `--force "lý do"` cũng vậy.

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
  `visual/video.mp4`. Kế hoạch tô cache ở `visual/art/<k>/plan.json`. Nhãn sổ lấy tiêu đề đã đóng băng (`upload/plan.json`).
  Đổi tiêu đề sau khi đã dựng → dựng lại cả video (không vá riêng dải nhãn: nhãn nhân vào vân giấy, thân bút đi qua nó khi tô mép
  trên, tờ giấy lật ở mỗi lần lật trang — vá đúng vẫn phải dựng các khung đó và mã hoá lại cả video).

## Hiệu năng (đo 30/11/2026, i7-12700F 20 luồng, 32 GB, libx264, không GPU)
Tranh tô màu dựng bằng Python (không trình duyệt). Mỗi khung trang chia thành các **đoạn thời gian** render song song
(`visual.parallel_renders` tiến trình, mặc định 4): đoạn k phát lại tất định các nét đã đóng dấu trước nó (không vẽ bút/chữ, không mã
hoá, ~12.000 khung/s) rồi render tiếp — khung giống từng bit với render liền (`tests/test_visual_pipeline.py`); các đoạn nối
`-c copy`, chỗ nối chỉ là một keyframe như keyframe thường của x264. Mỗi tiến trình ~100 khung/s (trộn bút/chữ trôi bằng uint8,
khung YUV 4:2:0 qua ống), 4 tiến trình ~150–160 khung/s (CPU ~70 %, thêm tiến trình không nhanh hơn).

| Mẫu (1080p 15 fps) | trước | sau |
|---|---|---|
| remake5, 5 phút, 1 trang: render | 84 s (54 khung/s, 1 tiến trình) | 28–31 s (~150 khung/s) |
| remake5: visual (render + ghép tiếng) | 79.8 s + in lại nhãn 115.2 s | 41.5 s, không in lại |
| remake5: shorts (2 Short) | 19.0 s | 12.7 s (song song) |
| fake40, 43,1 phút, 2 trang: visual | 453.5 s + in lại nhãn 459.7 s | 268.6 s (~150 khung/s), không in lại |
| fake40: shorts | 17.8 s | 8.7 s |

Dung lượng thật: video libx264 CRF 24 ~220–340 kb/s (tranh tô thật ~330 kb/s) + AAC. Âm thanh giờ **AAC 128 kb/s**
(`visual.audio_kbps`, trước 192 kb/s ≈ 86 MB/giờ riêng phần tiếng; YouTube phát lại ~128 kb/s) → ~200–210 MB/giờ (đo: remake5
206,7 MB/giờ = video 327 + tiếng 128 kb/s; trước 214–270 MB/giờ). Video 43 phút ≈ 150 MB.
`visual.gpu_encode` mặc định false (libx264 — dùng 0 VRAM, chừa GPU cho VieNeu/ComfyUI); true → NVENC.
Giọng: VieNeu ~3× thời gian thực (gồm nạp model + Whisper ~20 s). ComfyUI chỉ còn dùng cho thumbnail và `titi sfx gen`.

## Bilibili
- API: `x/web-interface/view` (thông tin + chỉ số + danh sách P), `x/relation/stat` (người theo dõi),
  `x/space/wbi/arc/search` (30 video gần nhất của kênh, cần chữ ký WBI), `x/player/wbi/v2` (danh sách phụ đề từng P, dự phòng `x/player/v2`).
- Phụ đề AI (`ai-zh`) trả `subtitle_url` rỗng khi chưa đăng nhập → cần cookie. Ưu tiên: zh-cn → zh-hans → ai-zh → zh-hant.
- Có giãn cách 0,6 s giữa các yêu cầu. Bị chặn tạm thời (mã -352/-412) thì đợi rồi chạy lại, hoặc thêm cookie.
- `titi go` = scout + new + ingest + remake. `titi new … --source <link>` vẫn dùng được (không chặn theo điểm).
