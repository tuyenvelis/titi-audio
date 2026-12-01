# Trạng thái dự án — đọc nhanh cho người review (2026-12-01)

Ti Ti Audio: truyện Trung (Bilibili) → truyện audio tiếng Việt cho YouTube (video tranh tô màu + giọng đọc + Shorts + thumbnail).
Máy: Windows, RTX 2060 6 GB. LLM qua `claude -p` (gói đã đăng nhập, không key). Mọi bước khác chạy trên máy.
Luật đã chốt: `docs/RULES.md`; luồng: `docs/PIPELINE.md`; chuyển thể: `docs/ADAPT.md`; hướng dẫn agent: `CLAUDE.md`.

Commit này là ảnh chụp "WIP: trạng thái trước khi review" — có phần đang làm dở (mục 4).

## 1. Luồng hiện tại (một truyện) — `titi run <id>` chạy tiếp tới điểm duyệt kế tiếp

| # | Bước (lệnh) | Đọc | Ghi | Cổng / chặn |
|---|---|---|---|---|
| 0 | `titi discover` / `titi scout <link>` | Bilibili | `data/discover/*.md`, `scout.json` | điểm "độ win"; sổ chống trùng `data/discover/used.json` |
| 1 | `titi new` / `titi go <link>` → `titi ingest` | link Bilibili / file | `stories/<id>/source.txt`, `source_subtitles.json`, `scout.json` | — |
| 2 | `titi remake` (titi/adapt) **G0** | source | `adapt/source_clean.jsonl`, `source_map.json` (cảnh, sự kiện, bí mật), `localization.json/.md` (bảng Việt hóa) | G0 do code; dòng "cần duyệt" → `titi approve <id> plan` (TTY) |
| 3 | **G1** dịch trung thành theo cảnh | G0 | `adapt/script_faithful.txt`, `verdict.json` | phủ dòng, tỉ lệ âm tiết, kiểm trung thành, sổ trạng thái; fail → dừng |
| 4 | **G2** bản nâng + kiểm toàn truyện | G1 | `script.txt`, `bible.json`, `seo_draft.json`, `adapt/content_facts.json`, `adapt/verdict.json` (băm script) | G2 fail → mọi bước sau tự từ chối (`content_gate`) |
| 5 | `titi hook` | `scout.json` (tiêu đề gốc), bảng Việt hóa, `source_map` (bí mật) | `upload/hooks.json` | câu móc = dịch tiêu đề nguồn; kiểm đọc là hiểu + không lộ kết (phụ) |
| 6 | `titi seo` → seo.plan (đóng băng chữ) | hooks.json, seo_draft | `upload/plan.json` (tiêu đề `{Câu Móc} \| Ti Ti Audio Số N` — đã bỏ tiền tố `[Truyện Audio Full]`, từ khóa, mô tả, nhãn, hashtag) | thực thể lạ trong tiêu đề → loại phương án |
| 7 | **DUYỆT 1** `titi approve <id> 1` | | state | chỉ terminal, gõ lại số truyện; bài tập: máy tự duyệt (cổng vẫn chặn) |
| 8 | `titi voice` | script.txt, `config/voices.yaml` (giọng narrator clone duy nhất) | `voice/`, CER Whisper | câu CER cao → đọc lại 3 vòng, còn lại cảnh báo |
| 9 | `titi audio` | voice, `assets/sfx` | `timeline.json`, `audio/mix.wav`, `mix.json` | −14 LUFS, đỉnh ≤ −1,5 dBTP; ENV ducking, kiểm chuyển cảnh |
| 10 | seo.pack | timeline | `upload/metadata.*`, `captions.srt`, chương | — |
| 11 | `titi visual` (titi/art) | timeline, plan.label | `final.mp4` | 0 VRAM, render song song |
| 12 | `titi shorts` | script `[SHORT_*]` | `shorts/*.mp4` | — |
| 13 | `titi thumb` | plan.json (câu móc), `assets/brand/mascot` | `upload/thumbnail_*.png`, `thumbnails.json` | kiểm glyph, chữ không đè hình, đọc 320×180/168×94, chữ đỏ |
| 14 | `titi qa` | mọi thứ | `qa_final.json`, `REVIEW.md` | QA kỹ thuật + nội dung (verdict G2, băm khớp) |
| 15 | **DUYỆT 2** `titi approve <id> 2` | | registry | chỉ terminal |

`--practice` (bài tập): không cấp "Số N", không ghi sổ thật (registry, used.json, sổ tên/motif/tranh), máy tự duyệt nhưng cổng vẫn chặn.

## 2. Lệnh titi (`titi --help`)
new · scout · go · discover · ingest · remake · lint · kinship · approve (plan|1|2) · proof · voice · audio · visual · shorts ·
seo · hook · thumb · qa · run · status · tts-calibrate · voices (list|preview|clone|test) · sfx (status|import|fetch|gen|review|…) ·
doctor · iq (keywords|rivals|track|audit|daily) · style (bench|genres|pick) · art (gallery|preview).
Công cụ rời: `python -m titi.thumb_bench`, `python -m titi.brand.mascot`, `tools/thumb_compare.py`, `tools/mix_levels.py`, `tools/e2e_smoke.py`.

## 3. Cấu hình quan trọng
- `config/pipeline.yaml` (+ `pipeline.local.yaml` theo máy, không commit): `llm` (claude_code, model, timeout_s, retries, fallback,
  quota_wait…), `rules` (ngưỡng luật), `mix` (env_level nho/vua/ro, ducking, kẹp đỉnh), `visual`, `shorts`.
- `config/adapt.yaml` (model theo vai: write=opus, check=haiku, judge=sonnet…), `config/names.yaml`, `config/vn_context.yaml`.
- `config/thumb.yaml` (mẫu thumbnail, hooks.source_strip, kiểm), `config/channel.yaml` (tiền tố/nhãn tiêu đề, hashtag).
- `config/voices.yaml` (mode single, narrator → `assets/voices/private/narrator_ref.wav`), `config/sfx_manifest.yaml`, `sfx_whitelist.yaml`.
- `config/style.yaml` + `config/genres/*.md` (gói thể loại), `data/style/benchmark.json`, `data/style/thumb_bench.json`.

## 4. Lệnh đã giao mà CHƯA làm hoặc làm dở
- **Tự xử lý lỗi (lệnh "SỬA titi hook + CƠ CHẾ TỰ XỬ LÝ LỖI")** — làm dở, chưa chạy toàn bộ test sau khi sửa:
  - Đã có: `llm._claude_code` thử lại chờ tăng dần + nới hạn + model dự phòng + tự chờ hạn mức; `llm.see` thử lại;
    `titi/resilience.py` (note/optional/report); `titi run` làm tiếp việc không phụ thuộc, thử lại cuối, báo tổng kết;
    `Ctx.llm` in tiến độ từng lượt gọi; `titi hook` gọn (dịch 1 lượt, kiểm gộp 1 lượt, sửa câu chữ 1 lần).
  - Chưa: "rút gọn đầu vào / chia nhỏ việc" khi lỗi kéo dài (mới có đổi model); chưa bọc mọi bước kiểm phụ khác bằng
    `resilience.optional` (thumb dùng try/except riêng); chưa có test cho resilience/hooks mới.
- **Thumbnail A cho truyện bài tập theo câu móc mới**: đã dựng nhưng trượt 2 kiểm (đọc 168×94 = 79%: "ĐI TÙ" đọc thành "DÌ TỬ";
  phép thử "chỉ đọc chữ đỏ"). Vòng tự sửa thumbnail (bỏ bớt cụm đỏ, dàn chặt để chữ to hơn) CHƯA viết.
- **Chọn mức âm nền**: 3 bản nhỏ/vừa/rõ bằng giọng clone đã có ở `.cache/mix_levels/` — chưa gửi chủ kênh chọn (đang để `vua`).
- **Mục F (quy tắc chức năng cho chuyển thể) và G (bộ đánh giá nhiều truyện, tests/adapt_eval/)** của lệnh "CHUYỂN THỂ CHO TAI
  NGHE + GIỌNG VÀ ÂM THANH": CHƯA làm (hook từ nguồn, giới thiệu qua hành động, không lộ trước, thuật ngữ, chống lặp câu, nhịp
  theo benchmark; bộ ≥ 5 nguồn + chấm cặp). Ngưỡng benchmark đã có trong `data/style/benchmark.json` nhưng lint chưa đọc.
- Kiểm "ai đang nói" (`titi/adapt/whospeaks.py`) đã viết nhưng chưa nối vào G2 / lệnh nào.
- Phần mở đầu truyện bài tập bằng giọng clone + mức trộn đã chọn (mục H25 cuối): chưa làm.
- 5 mã SFX thiếu file từ trước (cần FREESOUND_API_KEY, chủ kênh tự thêm vào .env); `countryside` mới 1/2 biến thể ENV.

## 5. Lỗi / rủi ro đã biết
- `titi thumb --help` còn mô tả phương án C (đã bỏ trong code).
- (Đã kiểm lại) `titi proof` dùng sẵn `git add -f` cho `stories/<id>/proof` nên KHÔNG xung đột với `.gitignore` loại `stories/`;
  vẫn dùng: QA tự đóng gói bằng chứng chống reup cho truyện thật. Lưu ý: proof là file chữ (băm, kịch bản) — nằm trong repo công khai.
- Thư viện SFX/ENV sinh bằng Stable Audio Open (~100 file) được máy tự nhập — file nghe nhanh cả thư viện đã gửi chủ kênh
  (`tools/sfx_listen.py` → `.cache/sfx_listen/`, chờ danh sách loại); `party_wedding_01.wav`
  (gói edit-bds) trượt kiểm "vọt" nhưng vẫn dùng.
- Câu móc dịch tiêu đề gốc bị giới hạn ~56 ký tự (100 − tiền tố − nhãn) → bản dịch mất sắc thái "白月光" (người thầm thương).
- Chuyển thể: G1 của truyện bài tập không đạt khi chạy đầy đủ (14 lỗi chặn, đã sửa theo câu ở chế độ nhanh; 1 lỗi S2 còn lại dòng 998
  nghi là báo nhầm); bước nâng kịch tính hay gây lỗi G2 (84 → 61 → 48 lỗi chặn qua các vòng) — đang để tối thiểu.
- Giấy phép thương mại VieNeu và điều khoản dịch vụ đã tạo giọng mẫu AI phải xác minh trước khi bật kiếm tiền (`docs/LICENSES.md`).
- Kết quả test của commit này: xem mục 6.

## 6. Kết quả test (commit WIP 53efe94, `python -m unittest discover tests`, 195 s)
- 334 test: **332 đạt**, 1 "expected failure" (lỗ hổng 10b đã ghi trong CHECK-COVERAGE), **1 hỏng** (KHÔNG sửa, theo lệnh):
  - `tests/test_llm.py::Classify.test_transient_retry_then_quota` — `IndexError: pop from empty list`. Test cũ giả định hết hạn mức
    thì `_claude_code` dừng ngay (LLMQuotaError); code mới (tự xử lý lỗi) tự chờ hạn mức / đổi model dự phòng nên gọi thêm lượt
    vượt số kết quả giả trong test. Cần viết lại test theo hành vi mới (chờ hạn mức có trần, đổi model).
