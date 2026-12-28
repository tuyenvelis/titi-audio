# Pipeline chi tiết

| Bước | Lệnh | Đầu vào | Đầu ra (trong `stories/NNN-slug/`) | Module |
|---|---|---|---|---|
| scout | `titi scout <link…>` | link Bilibili | in điểm độ win (tham khảo, không ghi file) | `titi/bilibili.py` |
| ingest | `titi ingest N <link/file>` | link Bilibili hoặc .txt | `source.txt`, `scout.json`, `source_subtitles.json` (+ `source_asr.json`) | `titi/ingest.py`, `titi/bilibili.py` |
| remake | `titi remake N [--practice]` (sáng tác từ cốt, RULES 2.8) · `--chuyen-the [--upto G0\|G2] [--scope …]` (luồng cũ) | `source.txt` | `write/` (cot, outline, dan.md, outline_check, report.md, verdict.json), `adapt/` (localization.json, verdict.json, content_facts.json, report.md), `bible.json`, `script.txt`, `seo_draft.json` | `titi/write/` (cũ: `titi/adapt/`) |
| seo (đóng băng chữ) | `titi seo N` | `seo_draft.json`, bible, `adapt/content_facts.json`, kịch bản | `upload/plan.json` (tiêu đề, từ khóa, mô tả ngắn, chữ thumbnail, nhãn sổ, hashtag, tag + băm đầu vào) | `titi/seo.py` (`plan`) |
| ✅ 1 | chat "duyệt 1 số N" → `titi approve N 1 --chat "…"` (hoặc terminal, gõ lại số) | verdict G2 đạt + chữ đã đóng băng | | |
| voice | `titi voice N [--flagged]` | `script.txt`, `bible.json`, `config/voices.yaml` | `voice/lines/*.wav`, `voice/lines.json` | `titi/tts.py`, `titi/omni_worker.py` |
| audio | `titi audio N` | voice | `timeline.json`, `transcript.json`, `audio/mix.wav`, `audio/mix.json` | `titi/timeline.py`, `titi/mix.py` |
| seo (gói đăng) | `titi seo N` (tự chạy trong `titi run`) | `plan.json`, timeline | `upload/metadata.{md,json}`, `captions.srt`, `chapters.txt`, `ad_breaks.txt`, `chapters.json` | `titi/seo.py` (`pack`) |
| visual | `titi visual N` | timeline, mix.wav, bible, tiêu đề đóng băng | `visual/art.json`, `visual/art/<k>/plan.json`, `visual/video.mp4`, `final.mp4`, sổ `data/visual/used_art.json` | `titi/visual.py`, `titi/art/` |
| shorts | `titi shorts N` (`--plan-only`: chỉ chọn đoạn) | script.txt, `voice/lines.json`, timeline, `visual/art.json` | `shorts/plan.json` + `plan.md` (chọn sau giọng), `shorts/short_k.mp4`, `shorts/shorts.json` (+ mục Shorts của metadata.md) | `titi/shorts_plan.py`, `titi/shorts.py` |
| thumb | `titi thumb N [--no-llm]` | tiêu đề đóng băng (`upload/plan.json`), `adapt/content_facts.json` | `upload/thumbnail.png`, `upload/thumbnails.json` | `titi/thumb.py` (docs/THUMB.md) |
| qa | `titi qa N` | tất cả | `qa_final.json` (kỹ thuật + `content`), `REVIEW.md`, gói đăng `goi_dang/` (video_dai.mp4, thumbnail + ảnh A/B, phu_de.srt, Short + bìa, GOI_DANG.txt — mẫu Số 1) | `titi/qa.py`, `titi/content_gate.py`, `titi/goi_dang.py` |
| ✅ 2 | chat "duyệt 2 số N" → `titi approve N 2 --chat "…" [--force "lý do"]` (hoặc terminal) | nội dung đạt (không bỏ qua được); kỹ thuật đạt hoặc --force | | |

`titi run N` chạy các bước còn thiếu tới điểm duyệt kế tiếp, ghi `run.log`: chuyển thể G0 → G1 → G2 → đóng băng chữ → dừng ở
DUYỆT 1; sau đó kiểm tra trước (ổ đĩa, ComfyUI, thư viện âm) → voice → audio → seo (gói) → visual → shorts → thumb → qa → dừng ở
DUYỆT 2. **Tiêu đề chốt TRƯỚC visual** → nhãn sổ in đúng ngay lần dựng đầu (trước đây seo chạy sau shorts và in lại nhãn = dựng
lại cả video + Shorts: +187 s với 10 phút, +460 s với 43 phút). Làm lại một bước làm các bước phụ thuộc thành ↻ (stale).
Một bước thành phẩm (voice, audio, seo_pack, visual, shorts, thumb) chạy lại SAU qa, hoặc ảnh chính `upload/thumbnail.png` đổi →
`titi run` đánh qa + DUYỆT 2 thành ↻ và chạy lại qa (`qa.outdated`; chủ kênh 05/12/2026 — dựng lại bìa Shorts sau duyệt 2).

**Cổng nội dung** (`titi/content_gate.py`): mọi lệnh sau G2 (seo, voice, audio, visual, shorts, thumb, qa, approve) chỉ chạy khi
`titi.adapt.gates.ok(st, "G2")` — verdict đạt, stage ≥ G2 và `script_sha` = sha1(script.txt) hiện tại; sửa kịch bản sau verdict →
bị chặn tới khi `titi remake` chấm lại. REVIEW.md có hai dòng riêng: "Kỹ thuật: …" và "Nội dung (verdict G2, mã băm khớp/không khớp): …".

**Đóng băng chữ** (`upload/plan.json`): chạy lại `titi seo` mà một mục đã đóng băng đổi (tiêu đề, nhãn, chữ thumbnail, từ khóa,
mô tả, hashtag, tag) → báo các bước đã xong phải làm lại + phút ước tính (vd. đổi tiêu đề ở DUYỆT 2: visual ~5 phút cho 43 phút,
shorts, thumb, seo, qa); chỉ khi phải dựng lại video/Shorts (visual, shorts) mới cần gõ lại số truyện ở terminal — đổi gói A/B, chữ
thumbnail, mô tả, tag thì tự làm lại không hỏi (chủ kênh 06/12/2026); bài tập: chỉ ghi log. Các bước đó thành ↻ để `titi run` làm lại.
Kiểm cứng: tiêu đề/từ khóa không được có thực thể truyện không có (docs/IQ.md).

**Bài tập** (`--practice` ở `titi new|go|remake`, `state.json → practice`): thư mục `p001-…`, gọi `p1`; nhãn/chữ trôi không có
"Số N" ("Bài tập"); không ghi `data/registry.json`, `data/discover/used.json`, sổ chống trùng tranh thật (ghi bản riêng
`visual/used_art_practice.json`), log `titi iq track`. `titi run` tự duyệt 1/2 cho bài tập, cổng nội dung/QA vẫn chặn.

`titi approve all --chat "duyệt hết…"`: duyệt gộp mọi truyện đang chờ; câu có con số thì phải đúng bằng số truyện chờ; có "trừ", "số", câu hỏi thì từ chối (chủ kênh 28/12/2026).

`titi approve`: trong chat — `--chat "<nguyên văn câu chủ kênh>"`, câu phải có "duyệt <1|2> … số <N>" đúng điểm duyệt + số truyện (--force thì câu có "bỏ qua QA"), ghi nguyên văn vào sổ duyệt (chủ kênh 05/12/2026); hoặc terminal tương tác, gõ lại số truyện.

## Remake = sáng tác từ cốt (`titi/write`, docs/RULES.md §2.8) — mặc định
`titi remake <id> [--practice]` / `titi go [link] [--practice]` → `write.run`: 1 rút cốt (`cot.json`) → 2 dàn (`outline.json`, `dan.md`;
nhân vật là id p1…, CODE bốc tên + dựng cây gia phả + bảng xưng hô như bảng Việt hóa cũ → `adapt/localization.json`, `bible.json`)
→ 3 kiểm dàn: code (`titi/write/check.py`: cấu trúc, tuổi/số năm, mốc thời gian, ai biết gì từ cảnh nào, có mặt, phép tính tiền,
dấu dàn so 3 truyện gần nhất ở `data/write/outlines.json`, câu trend theo `config/trends.yaml`; gia phả + xưng hô qua `titi/kinship.py`)
+ một lượt model kiểm logic → sửa dàn MỘT vòng (`outline_check.json/.md`); dàn còn lỗi chặn → verdict G0 chưa đạt, không viết
→ 4 viết theo cảnh, 2 cảnh / lượt, cú pháp tag của `prompts/adapt_translate.md` (`[BEAT]` do code đặt) → 5 kiểm: lint + dấu vết +
tên + số + tiền + Việt hóa + câu trend (bỏ kiểm riêng của chuyển thể: phủ câu nguồn, thiếu sự kiện, chép bản dịch, trung thành) +
MỘT lượt model đọc độc lập (không đưa dàn, bảng 2.7) → sai câu nào sửa câu đó, một vòng → 6 `review.finalize` như cũ (làm sắc mở
đầu, câu treo, AD_BREAK, câu nhắc kênh, lời bình, câu nhãn cuối, câu kết cố định); câu nhãn sau câu móc do bước viết đặt, câu hỏi
bình luận chuyển xuống sau lời bình → cổng G2 (`review.final_checks` + lỗi người đọc chưa sửa) → `adapt/verdict.json` như cũ, mọi
bước sau DUYỆT 1 không đổi. Model + trần lượt gọi: `config/adapt.yaml` (`write_*`, `budget.write`). Ghi dấu dàn + tên đã dùng chỉ
khi truyện thật đạt G2.

## Remake cũ = dịch chuyển thể (`titi/adapt`, chi tiết docs/ADAPT.md) — chỉ khi gõ `--chuyen-the`
`titi remake <id> --chuyen-the [--practice] [--upto G0|G1|G2] [--scope 0.68|ep1|ep2]` → `adapt.run` (`epN` = đúng tập N theo bảng Việt hóa;
tập ≥ 2 dịch từ cảnh đầu của tập, cùng bảng Việt hóa; quyết định tách tập/giới tính của chủ kênh: `adapt/decisions.json`). Mọi file ở `stories/<id>/adapt/`; chạy lại đi
tiếp từ chỗ dừng (cache theo mã băm); hết hạn mức Claude → báo giờ có lại, tự chờ rồi chạy tiếp (CLAUDE.md §VẬN HÀNH).
Luồng rút gọn 12/2026 (~50 lượt gọi model / truyện thay vì ~400; sai câu nào sửa câu đó, không viết lại cả khối):
1. **Làm sạch nguồn** (`source_clean.jsonl`, `aliases.json`; cache) + **chia cảnh bằng code** (`scenes.json`, mốc thời gian/nơi
   chốn ở `config/adapt.yaml → scenes`).
2. **Bảng Việt hóa** (G0, 1 lượt opus): tên do code bốc, tiền theo sức mua (code dò số tiền, model xác nhận), xưng hô, thể chế,
   mã cảnh, gói thể loại theo motif. Dòng "cần duyệt" không dừng — liệt kê ở đầu báo cáo lần duyệt 1.
3. **Dịch + viết cho tai nghe** theo lượt 1–3 cảnh (opus, mỗi dòng ⟦n⟧; một giọng: đổi người nói phải rõ qua chữ; gói thể loại;
   nhịp câu từ `data/style/benchmark.json`).
4. **Kiểm mỗi lượt**: code (phủ ⟦n⟧, chữ Hán/dấu vết Trung, tên/tiền/xưng hô, số bằng chữ, câu trùng/gần trùng, tag) + MỘT lượt
   sonnet (thiếu/sai ý, sai người nói, nghe không rõ ai nói, lệch bảng) → lỗi theo id câu, S1/S2/S3.
5. **Sửa theo câu** 1 vòng (`linefix`: đổi câu ngoài danh sách → hủy lần sửa); lỗi còn lại = cảnh báo.
6. **Đọc toàn truyện** (1–2 lượt opus: thời gian/tiền/ai biết gì/lặp ý/lộ trước/nhân vật không rõ) → sửa theo câu 1 vòng.
7. **Mở đầu + câu treo** (1 lượt): code đặt [AD_BREAK] ở ranh giới cảnh, model viết đoạn mở đầu từ câu móc mạnh nhất có
   trong truyện, sửa đúng câu trước mỗi [AD_BREAK]; chèn/thay theo id câu. (Shorts chọn sau giọng ở `titi shorts`.)
- **Cổng G2**: đạt khi kiểm code cuối sạch và không còn S1. Còn S1 → vẫn ra `script.txt` nháp + `verdict.json` (danh sách S1 kèm
  vị trí). Ra `bible.json`, `seo_draft.json`, `adapt/content_facts.json`, `adapt/report.md`, `adapt/calls.jsonl` (lượt + giây),
  `adapt/steps.jsonl` (giờ đồng hồ từng bước). Trần lượt gọi theo lần chạy + theo bước: `config/adapt.yaml → budget`.
- Mọi bước sau (voice → … → qa) từ chối chạy khi `adapt.gates.ok(st, "G2")` sai (verdict chưa đạt hoặc script đã đổi).
- `--practice`: không cấp Số N, không ghi registry/used.json/motif/tên đã dùng/used_art/usage log; cổng vẫn chặn.

## Vị trí tệp (chủ kênh 27/12/2026 — mọi thứ trong titi-audio)
| Thứ | Chỗ |
|---|---|
| TTS chính OmniVoice (venv riêng, torch 2.8) | `engines/omnivoice-venv` (`tts.omnivoice.python`) |
| ComfyUI (thumbnail mẫu B) | `engines/ComfyUI_windows_portable` (`start_comfy.bat`) |
| Mô hình Whisper large-v3 + OmniVoice | `.cache/huggingface` (`paths.hf_home`) |
| Tạm của mọi bước + tiến trình con | `.cache/tmp` (`paths.tmp` → TEMP/TMP) |
| Giọng mẫu | `assets/voices/private` (file gốc ở `goc/`) |
| Thư mục làm việc `claude -p` | `D:\TI TI AUDIO\.titi-llm` (ngoài repo: không nạp CLAUDE.md) |
`engines/`, `.cache/`, `stories/`, `assets/voices/private/` không commit. `legacy/` và `review/` cũ đã xóa (lấy lại từ lịch sử git
nếu cần, commit 500d2fb trở về trước).

## Bài tập → truyện thật (`titi promote <pN>`, chủ kênh 27/12/2026)
Bài tập đã qua G2 → cấp số thật kế tiếp (data/registry.json), thư mục `pNNN-slug` → `NNN-slug`, câu nhãn "bài tập luyện chuyển
thể" → "truyện số N" (chỉ câu này), chấm lại G2 bằng code (không gọi model), ghi sổ tên/dàn/motif. Mọi bước sau G2 hết hiệu lực:
`titi run N` làm lại seo_plan → DUYỆT 1 (chủ kênh) → giọng… → DUYỆT 2 (chủ kênh) → gói đăng + Kho.

## Short tạm ngưng (`shorts.enabled: false`, chủ kênh 27/12/2026)
`titi run` bỏ bước shorts; qa / Kho / đăng / SEO coi truyện không có Short (`project.short_items`). Bật lại: `enabled: true`.

## Timeline (quy tắc khoảng nghỉ)
Sau mỗi câu 0,28 s; đổi người nói +0,22 s; đổi cảnh +0,9 s (ranh giới cảnh nằm giữa khoảng này); [SFX]/[ENV] cũ bị bỏ qua (chỉ giọng);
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
`visual.gpu_encode` mặc định false (libx264 — dùng 0 VRAM, chừa GPU cho OmniVoice/ComfyUI); true → NVENC.
Giọng: OmniVoice (từ 17/12/2026, venv riêng — docs/VOICE.md §OmniVoice) đọc 386 s tiếng trong 351 s máy (không nghe lại) / 615 s (có nghe lại `asr_check`). ComfyUI chỉ còn dùng cho thumbnail mẫu B (gói A/B số 2).

## Bilibili
- API: `x/web-interface/view` (thông tin + chỉ số + danh sách P), `x/relation/stat` (người theo dõi),
  `x/space/wbi/arc/search` (30 video gần nhất của kênh, cần chữ ký WBI), `x/player/wbi/v2` (danh sách phụ đề từng P, dự phòng `x/player/v2`).
- Phụ đề AI (`ai-zh`) trả `subtitle_url` rỗng khi chưa đăng nhập → cần cookie. Ưu tiên: zh-cn → zh-hans → ai-zh → zh-hant.
- Có giãn cách 0,6 s giữa các yêu cầu. Bị chặn tạm thời (mã -352/-412) thì đợi rồi chạy lại, hoặc thêm cookie.
- `titi go` = new + ingest + remake (không chấm điểm, không chặn; `scout.json` = {bvid, title, owner}). `titi new … --source <link>` cũng vậy.
