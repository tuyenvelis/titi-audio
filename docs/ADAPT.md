# Dịch chuyển thể (remake) — `titi/adapt`

Kịch bản Việt = bản dịch ĐỦ nội dung nguồn, đổi bối cảnh cho đúng người Việt, văn hóa Việt, luật Việt, viết để NGHE bằng một
giọng. **Cấm** tóm tắt, bỏ mắt xích, bịa sự kiện/nhân vật. Độ dài đi theo nguồn. Giữ: cây gia phả (`titi/kinship.py`), lint tag,
câu nhắc tên kênh, nhãn "Ti Ti Audio Số N", discover, iq.

## Luồng rút gọn (12/2026) — `titi remake` → `adapt.run(cfg, st, upto="G0|G2", practice=None, scope=None|0..1)`
Mục tiêu ~50 lượt gọi model / truyện (luồng cũ ~400). Sai câu nào sửa câu đó; không vòng lặp viết lại cả khối. Áp cho mọi truyện.

| # | Bước | Model | File (stories/<id>/adapt/) | Mã |
|---|---|---|---|---|
| 1 | Làm sạch nguồn (dựng câu, người nói, gom tên) + chia cảnh bằng code | entities opus, clean sonnet (cache) | `source_clean.jsonl`, `aliases.json`, `scenes.json` | `clean.py` |
| 2 | Bảng Việt hóa (tên, tiền theo sức mua, xưng hô, thể chế, mã cảnh) + gói thể loại theo motif | 1 lượt opus | `localization.json/.md` → verdict G0 | `localize.py` |
| 3 | Dịch + viết cho tai nghe, mỗi lượt 1–3 cảnh | opus, 1 lượt / lượt dịch | `passes/pass_NN.json` | `translate.write_pass` |
| 4 | Kiểm mỗi lượt: (a) code; (b) MỘT lượt model gộp | sonnet (không haiku) | trong `passes/` | `translate.code_checks`, `model_check` |
| 5 | Sửa theo câu, 1 vòng | opus | trong `passes/` | `translate.fix_lines` (+ `linefix`) |
| 6 | Đọc toàn truyện → sửa theo câu 1 vòng | opus 1–2 lượt + 1 lượt sửa | `script_marked.txt` | `review.review_story` |
| 7 | Mở đầu + câu treo + Shorts (code đặt [AD_BREAK]) | 1 lượt opus | `script.txt` | `review.finalize` |
| — | Cổng G2 (code), `content_facts.json`, `seo_draft.json`, `report.md` | seo: 1 lượt sonnet | `verdict.json` | `__init__.run_script` |

(Tiêu đề / câu móc: `titi hook` + `seo.py`, không thuộc remake.)

### 1. Làm sạch + chia cảnh
Như cũ (thực thể gom trên toàn văn trước, dựng câu từng khúc ~1.200 ký tự, code kiểm chữ không bị đổi lén). Cảnh: CODE cắt trước
câu dẫn mở bằng mốc thời gian / nơi chốn (`config/adapt.yaml → scenes.markers`) khi cảnh đã đủ `min_han`; cảnh quá `max_han` cắt ở
câu dẫn kế tiếp. Không còn bản đồ nguồn (sự kiện, mồ côi, mâu thuẫn, bí mật).

### 2. Bảng Việt hóa
Một lượt opus đọc toàn văn đã làm sạch + danh sách cảnh. Tên người / công ty CODE bốc (`config/names.yaml`); tiền: code dò ứng
viên (`common.money_candidates`), model xác nhận khoản nào là tiền + là gì, code giữ khoản có chữ nguyên văn đúng câu và số khớp
(`zh_amount`), rồi quy đổi theo sức mua (`config/vn_context.yaml`). Xưng hô: model khai quan hệ trên tập đóng, code chọn một cách.
Gói thể loại: `titi.style.genres.pick(motifs)` → `localization.genre` (đưa nguyên văn `config/genres/<gói>.md` vào prompt dịch).
"Cần duyệt" KHÔNG dừng: liệt kê ở đầu `adapt/report.md` để chủ kênh xem ở lần duyệt 1.

### 3. Dịch + viết cho tai nghe (`prompts/adapt_translate.md`)
Đủ ý từng câu, mỗi dòng ghi ⟦n⟧; một giọng: mỗi lần đổi người nói phải rõ ai nói qua chữ (lời dẫn ngắn trước câu thoại, hoặc gọi
tên / xưng hô); nhân vật được biết qua hành động / lời nói (không chèn câu giới thiệu); bằng chứng nói bằng lời thường; không
thêm/bỏ sự kiện. Không số cứng trong prompt: nhịp câu, tỉ lệ thoại, cách báo người nói lấy từ `data/style/benchmark.json`
(`translate.style_notes`). Viết tuần tự (đưa ~400 chữ cuối lượt trước), kiểm + sửa các lượt chạy song song.

### 4. Kiểm mỗi lượt
(a) CODE (`code_checks`, mức "chặn"): phủ ⟦n⟧ (câu nguồn thiếu gắn vào id câu kề trước), lời không ghi ⟦n⟧ quá `unmarked_max`,
chữ Hán / dấu vết Trung (`vn_guard.yaml`), tên lạ, từ ngoại lai chưa có cách đọc, số bằng chữ, tiền đúng bảng + đủ khoản của đoạn,
câu trùng / gần trùng (`near_dup`), lint tag / mã / nhân vật / cảm xúc / [SFX]·[ENV] đã bỏ / gia phả / xưng hô / danh xưng, [BEAT] đúng cảnh.
Tỉ lệ âm tiết/Hán ngoài `ratio_warn` = S3 (cảnh báo).
(b) MỘT lượt sonnet (`prompts/adapt_check.md`): thiếu_ý / sai_ý / thêm_ý / sai_người_nói / không_rõ_ai_nói / lệch_bảng, theo id câu,
S1/S2/S3. Code nhận id trong phạm vi + loại trong tập đóng + trích đúng nguyên văn câu đó; sai → S4 (không tính).

### 5. Sửa theo câu (`prompts/adapt_fixline.md`, `linefix.apply_fixes`)
Một lượt opus nhận đúng các câu có lỗi (chặn/S1/S2/S3 có id), kèm câu nguồn + 2 câu ngữ cảnh mỗi bên; trả `{"lines": {id: dòng mới}}`
(1–3 dòng, giữ ⟦n⟧). Code so theo id: đổi câu ngoài danh sách → HỦY cả lần sửa; bản sửa làm tăng lỗi code chặn → hủy. Lỗi model trên
câu đã sửa → `đã_sửa`; còn lại thành cảnh báo. Không lặp.

### 6. Đọc toàn truyện (`prompts/adapt_review.md`)
1 lượt opus (2 lượt khi dài hơn `review.max_chars`, cắt ở [BEAT]): thời_gian / tiền / ai_biết / lặp_ý / lộ_trước / nhân_vật_không_rõ /
mâu_thuẫn_khác theo id câu → sửa theo câu 1 vòng như mục 5. Bản ghép còn ⟦n⟧: `adapt/script_marked.txt` (id lỗi lượt / đọc trỏ vào file này).

### 7. Mở đầu + câu treo + Shorts (`prompts/adapt_open.md`, `review.finalize`)
CODE đặt [AD_BREAK] ngay trước dòng [BEAT:n] gần mỗi `open.ad_break_every_min` phút (cách nhau ≥ `rules.ad_break_min_gap_min`),
câu nhắc kênh sau AD_BREAK đầu tiên ≥ `rules.channel_mention_after_min`, câu nhãn cuối. MỘT lượt model: (1) đoạn mở đầu từ câu móc
mạnh nhất CÓ trong truyện (số câu theo benchmark `hook_sentences`; mỗi câu khai id dòng truyện lấy ý — id lạ thì bỏ cả đoạn), chèn
trước truyện dưới [BEAT:0]; (2) viết lại ĐÚNG câu ngay trước mỗi [AD_BREAK] thành câu treo (id ngoài danh sách bị bỏ qua; linefix);
(3) chọn đoạn Shorts (`open.short_lines`, không qua điểm quảng cáo) → [SHORT_START/END:k]. Chèn theo id (`insert_lines`).

## Cổng
`verdict.json` stage **G2**, `script_sha` = sha1(script.txt) (`content_gate` → `gates.ok(st, "G2")` như cũ). ĐẠT khi không còn lỗi
mức trong `gate.fail_severities` (mặc định `[S1, chặn]`): kiểm code cuối (`review.final_checks`: lint đầy đủ, dấu vết, tên, số,
tiền, kết khẩu hiệu) + phủ ⟦n⟧ / trùng / tiền trên bản ghép + S1 còn lại (lượt và đọc toàn truyện). Còn S1 → vẫn ghi `script.txt`
nháp + verdict liệt kê S1 kèm vị trí (`where`, `line`), không sửa thêm. S2/S3 = cảnh báo trong `report.md`.
`--practice`: không cấp Số N, không ghi registry / used.json / motif / tên đã dùng; duyệt 1/2 tự động (lệnh khác), cổng vẫn chặn.

## Sổ lượt gọi + ngân sách
`adapt/calls.jsonl` (bước, model, giây, độ dài vào/ra; chỉ lượt gọi thật), `adapt/steps.jsonl` (giờ đồng hồ từng bước),
`report.md` (bảng lượt, lỗi theo mức/loại). Cache theo băm (model + prompt) ở `adapt/cache/`; chạy lại = không gọi lại.
Trần lượt gọi THẬT tính theo TỪNG LẦN CHẠY (một lệnh titi) và TỪNG BƯỚC, không cộng dồn qua các lần chạy (`config/adapt.yaml → budget`):
dịch chuyển thể = `base` + `per_pass` × số lượt dịch; tiêu đề `hook`; SEO `seo`. Chạm trần → dừng có báo lỗi. Tổng tích lũy của truyện vẫn
ghi ở `adapt/calls.jsonl` + `report.md` (chi phí), không dùng để chặn.

## Đã cất (`legacy/`, git mv giữ lịch sử)
`legacy/titi_adapt/`: srcmap.py (bản đồ nguồn), ledger.py (sổ + quyết toán), dramatize.py (nâng kịch tính cả hồi + chấm cặp),
g2.py (G2 7 loại kiểm mềm, có mặt, biết sớm, thời gian, logic "stall"), whospeaks.py (gộp vào mục 4b).
`legacy/prompts/`: adapt_settle, adapt_dramatize, adapt_judge, adapt_g2_knows/times/soft, adapt_map, adapt_map_global,
adapt_whospeaks, adapt_fix, adapt_faithful (gộp vào adapt_check), adapt_cliff (gộp vào adapt_open).
Bỏ luật "giới thiệu nhân vật lần đầu" (`lint.intro_check`, `autofix.fix_intro`, luật 3 cũ của adapt_translate).

## File khác (tương thích)
- `bible.json` sinh từ bảng Việt hóa (characters + family) → tts, thumb, lint chạy như trước.
- `content_facts.json`: nhân vật / quan hệ / motif / gói thể loại / địa danh / công ty / tiền CÓ trong script; `peak_moment.why` =
  đoạn mở đầu.
- `seo_draft.json`: 1 lượt sonnet (seo.plan đọc).

## Học từ (MIT — docs/LICENSES.md)
oh-story-claudecode (kiểm chỉ đọc, S1–S4, viết theo đoạn + đọc lại đuôi, tên AI hay dùng); storyforge (bảng phủ trung thực, duyệt
gắn mã băm, sửa có mục tiêu, LLM trích nguyên văn — code so trên tập đóng). Viết lại ý tưởng, không chép mã.
