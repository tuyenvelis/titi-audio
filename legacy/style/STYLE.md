# `titi style` — benchmark phong cách truyện thắng + gói thể loại

Mã: `titi/style/` (`benchmark.py`, `genres.py`, `cli.py`). Cấu hình: `config/style.yaml`. Prompt: `prompts/style_*.md`.
Kết quả: `data/style/benchmark.json` (commit), `config/genres/<gói>.md` (commit). Phụ đề + cache LLM: `data/style/subs/` (**không commit**).
Kiểm thử: `tests/test_style.py`.

> Phụ đề chỉ để **ĐO**. `benchmark.json` và các gói không chứa câu chữ, tên hay tình tiết của video nào. Luật áp cho mọi truyện.
> Mọi ngưỡng lint/kiểm về sau đọc từ `benchmark.json → thresholds` (`titi.style.benchmark.load_benchmark()`), không viết cứng.

## Lệnh

```powershell
titi style bench                 # dựng lại benchmark (dùng lại danh sách video + cache LLM nếu có)
titi style bench --select-only   # chỉ chọn video + lấy phụ đề (không LLM); ghi sớm danh sách vào benchmark.json (status partial)
titi style bench --reselect      # chọn lại danh sách video (dữ liệu titi iq mới)
titi style bench --reanalyze     # gọi LLM lại cho video mà cách tách câu đã đổi
titi style genres                # dựng lại config/genres/*.md + config/style.yaml → genre_keywords
titi style pick trọng_sinh_báo_thù công_sở_đấu_trí   # xem motif khớp gói nào
```

## 1. Chọn video (`bench.*` trong config/style.yaml)
- Nguồn: ảnh chụp lượt xem của titi iq (`data/iq/rivals/<kênh>.json`, 50 video gần nhất/kênh) → tỉ lệ = lượt xem / trung vị kênh.
  Kênh của mình bị bỏ.
- Lọc: tiêu đề có dấu hiệu truyện (`story_words`), không thuộc `exclude_words` (phim, hoạt hình, review, truyện ma…);
  tuổi ≥ `min_age_days`; tỉ lệ ≥ `outlier_x`; thời lượng `min_duration_s`–`max_duration_s` (videos.list, 1 đơn vị/50 video).
- Thể loại theo từ trong tiêu đề (`genres.<gói>.title_words`, trùng thì theo `genres.priority`); `core_words` được ưu tiên trong gói.
- Thể loại thiếu ứng viên → `search.list` theo `search_queries` (100 đơn vị/lần, tối đa `search_max_calls`), trung vị kênh mới đo
  từ 50 video gần nhất. Hạn mức ghi sổ `data/iq/quota.json → by.style`, trần `quota_budget`.
- Chọn tham lam: mỗi gói ≤ `per_genre` video tỉ lệ cao nhất, ≤ `max_per_channel`/kênh, phải có phụ đề tự động tiếng Việt;
  lấp tới `target_videos`.

## 2. Phụ đề
`yt-dlp --skip-download --write-auto-subs --sub-langs vi-orig,vi` → `data/style/subs/<id>.vtt`. Không tải video/âm thanh.
Phụ đề tự động của YouTube tiếng Việt hiện có dấu câu và mốc từng từ; **không có ngoặc kép**.

## 3. Đo (ghi đầy đủ ở `benchmark.json → method`)
| Số đo | Cách đo |
|---|---|
| Câu, âm tiết | code: gộp từ (dạng cuộn, bỏ cue lặp) thành câu theo `. ? ! …` hoặc khoảng lặng ≥ `sentence_gap_s`; câu > `sentence_max_syl` cắt ở khoảng lặng lớn nhất. Âm tiết = số tiếng |
| Đầu truyện | LLM (`model_main`) chỉ câu đầu của nội dung truyện (sau lời chào kênh); mọi số đo mở đầu tính từ đây |
| Thoại/dẫn, cách báo người nói | LLM (`model_cheap`) gắn nhãn 3 cửa sổ × 40 câu (25/50/75 % truyện): N, T:truoc, T:sau, T:goi, T:ngucanh, T:tiep. Code không tách được thoại vì phụ đề không có ngoặc kép |
| Tên riêng + thuật ngữ mở đầu | LLM ghi vị trí lần đầu (không ghi tên); code đếm trong 2 phút đầu truyện và 300 âm tiết đầu truyện |
| Câu treo | LLM (`model_cheap`) đọc toàn truyện, đánh dấu câu treo; code tính khoảng cách giây, trung vị mỗi video |
| Xung đột chính | LLM chỉ câu lộ xung đột trong 10 phút đầu; giây tính từ đầu truyện (chưa lộ → giá trị chặn, `conflict_censored`) |
| Hook | LLM phân tích 60–90 s đầu truyện: cờ hình ảnh cụ thể/xung đột/cái giá/câu hỏi treo/ngôi thứ nhất, mở bằng gì, số câu, mẫu trừu tượng theo vai |
| Cấu trúc | LLM đánh mốc xung đột chính/leo thang/đảo chiều/cao trào/giải quyết/kết (vị trí 0–1) + kiểu kết |

2 lượt LLM/video (cache `data/style/subs/<id>.analysis.json`), 1 lượt/gói thể loại; trần `llm_budget` cho cả hai lệnh.
Độ tin cậy nhãn thoại: thử cùng một video, haiku và sonnet đồng ý N/T ở 99/120 câu nhưng số câu thoại lệch (39 vs 58) → xem
`dialogue_share_*` là ước lượng thô (biên ±15 điểm %); số câu treo hai model gần nhau (8 vs 7).

## 4. Tổng hợp và ngưỡng
- Mỗi số đo là một giá trị/video; `aggregate` và `by_genre` = phân phối theo video (n, p25, trung vị, p75; nội suy tuyến tính).
- `thresholds`: `min` = p25, `target` = trung vị, `max` = p75; `max_only` = chỉ chặn trên (tên/thuật ngữ mở đầu, mốc xung đột,
  câu treo đầu). `hook_required` = cờ hook có ở ≥ `flag_required_share` video.
- Schema kiểm bởi `validate_benchmark()` (khóa bắt buộc: schema, generated, method, selection, videos, aggregate, by_genre,
  thresholds, runs).

## 5. Gói thể loại (`config/genres/*.md`) và `pick(motifs)`
- Mỗi gói: phần **Căn cứ** (n video, số đo — code viết) + Mở đầu / Leo thang / Câu treo / Kết / Tránh (LLM viết từ số đo và mẫu hook
  trừu tượng của video cùng thể loại; không ví dụ nội dung). n < 3 → ghi "ít mẫu".
- `titi.style.genres.pick(motifs)`: motif của bible/content_facts → gói (`motif_to_genre` khớp đúng tên đã bỏ dấu, 3 điểm;
  `motif_keywords` khớp chuỗi con, 1 điểm). Trả `{genre, name, path, text, matched}` hoặc None. Việc nối gói vào prompt chuyển thể
  do bước adapt làm.
- `config/style.yaml → genre_keywords`: từ khóa thể loại trong tiêu đề video vượt trội theo gói (khối tự ghi giữa hai dấu `# >>>`/`# <<<`),
  cho câu móc tiêu đề.
