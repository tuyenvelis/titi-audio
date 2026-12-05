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
| 7 | Mở đầu + câu treo (code đặt [AD_BREAK]; Shorts chọn SAU giọng — `titi shorts`, docs/RULES.md §7) | 1 lượt opus | `script.txt` | `review.finalize` |
| — | Cổng G2 (code), `content_facts.json`, `seo_draft.json`, `report.md` | seo: 1 lượt sonnet | `verdict.json` | `__init__.run_script` |

(Tiêu đề / câu móc: `titi hook` + `seo.py`, không thuộc remake.)

### 1. Làm sạch + chia cảnh
RÚT NGẮN (chủ kênh 02/12/2026, `clean.prefilter` + `clean.build_sentences`): (a) CODE lọc trước khi gọi model — gỡ mốc thời gian
đầu dòng, bỏ dòng không chữ Hán, dòng trùng dòng trước, lời rao (`clean.prefilter.promo`, dòng ngắn), câu râu ria ngoài truyện
(`clean.prefilter.off_story`); (b) thực thể gom trên toàn văn đã lọc (một lượt); (c) từng khúc ~2.400 ký tự (song song) model rẻ
KHÔNG chép lại chữ, chỉ trả JSON số dòng (`prompts/adapt_clean.md`): câu = dải dòng gốc (+ `at` khi một dòng chứa hai câu), dấu kết,
dẫn/thoại/nội tâm, người nói/nghe, chỗ sửa đã khai; `drop` = dòng NGOÀI TRUYỆN (người đọc nói với người nghe: giới thiệu, khen truyện,
"nghe hết đi", xin theo dõi…) + lý do; `scene_starts` = ranh giới cảnh. CODE ghép chữ câu từ dòng gốc, áp chỗ sửa (không có nguyên
văn → bỏ + cờ), kiểm mọi dòng thuộc đúng một câu hoặc bị bỏ, đúng thứ tự (sai → model làm lại khúc đó). Dòng bỏ (code + model) ghi
`adapt/aliases.json → dropped` và report.md. Truyện bắt đầu ở câu truyện thật đầu tiên; câu móc mở đầu của video dài (mục 7) giữ như cũ.
Cảnh: CODE cắt trước câu có ranh giới model trả (khi cảnh đã đủ `min_han`; không có ranh giới nào thì câu dẫn mở bằng mốc thời gian /
nơi chốn `scenes.markers`); cảnh quá `max_han` cắt ở câu dẫn kế tiếp. Không còn bản đồ nguồn (sự kiện, mồ côi, mâu thuẫn, bí mật).

### 2. Bảng Việt hóa
**Thời đại (chủ kênh 03/12/2026 — chọn TRƯỚC khi Việt hóa, `titi/adapt/era.py`, `prompts/adapt_era.md`).** Một lượt model đọc toàn văn,
lập bảng đạo cụ (loại trong `adapt.yaml → era.kinds`; mỗi món: chữ nguồn, then chốt hay không, tương đương hiện đại Việt hoặc "không có",
cách gọi cổ trang Việt). CODE chọn (`era.decide`): đạo cụ then chốt "không có" tương đương → `cổ_trang`; còn lại → `hiện_đại`.
Discover `viet_hoa` ≤ `era.low_viet_hoa` (2) → nghiêng cổ trang, trừ khi mọi đạo cụ đều có tương đương (bảng chứng minh chuyển được).
Ghi `localization.era`, `era_why`, `props` (cột `vn` = cách gọi theo thời đại đã chọn); bảng `localization.md` có mục Thời đại.
Cổ trang = cổ trang Việt chung chung: không triều đại / địa danh / thể chế Trung (địa danh lấy `era.ancient_places`), không công ty,
không đồ hiện đại; tiền theo luật đơn vị tiền của kênh (05/12/2026): lạng nguồn → chỉ / cây vàng (1 lạng bạc ≈ 1 chỉ, 1 lạng vàng ≈ 1 cây,
`vn_context.yaml → money.ancient_chi_per_tael`), dưới một chỉ → đồng (`ancient_coins_per_chi`), `money_units: [vàng, đồng]`; số chỉ / cây
vàng nói ra phải có trong bảng (`hard.gold_in_table`). Prompt dịch / viết lại / sửa câu nhận khối THỜI ĐẠI (`era_block`) và chỉ
dùng tương đương trong bảng; tiêu đề (`hooks.hard_problems`), SEO (`seo.failures`), chữ / cảnh thumbnail (`thumb_scene.md`) theo thời đại.
Một lượt opus đọc toàn văn đã làm sạch + danh sách cảnh. Tên người / công ty CODE bốc (`config/names.yaml`); tiền: code dò ứng
viên (`common.money_candidates`), model xác nhận khoản nào là tiền + là gì, code giữ khoản có chữ nguyên văn đúng câu và số khớp
(`zh_amount`), rồi quy đổi theo quy ước kênh 1 tệ = 5.000 đồng (`config/vn_context.yaml`). Xưng hô: model khai quan hệ trên tập đóng, code chọn một cách.
Gói thể loại: `titi.style.genres.pick(motifs)` → `localization.genre` (đưa nguyên văn `config/genres/<gói>.md` vào prompt dịch).
"Cần duyệt" KHÔNG dừng: liệt kê ở đầu `adapt/report.md` để chủ kênh xem ở lần duyệt 1.
Tiền thời cổ (两 bạc / vàng, 锭 nén): code dò thêm (`common.ancient_amounts`), quy ra nhân dân tệ theo
`vn_context.yaml → money.ancient_cny_per_tael` / `ingot_taels` rồi ra đồng như mọi khoản; khoản model bỏ sót → code thêm
(`localize.add_ancient_money`). Truyện chỉ một đơn vị tiền (`localization.money_units`, mặc định `[đồng]`).
Họ nhà (`viet.fix_house_names`, CODE sửa bảng ngay ở G0): cụm "nhà họ X" / "bà X" mà X không phải họ của nhân vật nào cùng nhà
→ đổi về họ gia đình (chữ Hán đầu của tên gốc → nhân vật cùng chữ đầu, ưu tiên người làm bố); "bà X" gọi một người → gọi bằng tên.
Ánh xạ ghi `localization.house_map`. Còn mâu thuẫn (con không theo họ bố, cụm họ sai) = lỗi chặn G0 (`viet.house_problems`).

### 3. Dịch + viết cho tai nghe (`prompts/adapt_translate.md`)
Đủ ý từng câu, mỗi dòng ghi ⟦n⟧; một giọng: mỗi lần đổi người nói phải rõ ai nói qua chữ (lời dẫn ngắn trước câu thoại, hoặc gọi
tên / xưng hô); nhân vật được biết qua hành động / lời nói (không chèn câu giới thiệu); bằng chứng nói bằng lời thường; không
thêm/bỏ sự kiện. Không số cứng trong prompt: nhịp câu, tỉ lệ thoại, cách báo người nói lấy từ `data/style/benchmark.json`
(`translate.style_notes`). Viết tuần tự (đưa ~400 chữ cuối lượt trước), kiểm + sửa các lượt chạy song song.

### 4. Kiểm mỗi lượt
(a) CODE (`code_checks`, mức "chặn"): phủ ⟦n⟧ (câu nguồn thiếu gắn vào id câu kề trước), lời không ghi ⟦n⟧ quá `unmarked_max`,
chữ Hán / dấu vết Trung (`vn_guard.yaml`), tên lạ, từ ngoại lai chưa có cách đọc, số bằng chữ, tiền đúng bảng + đủ khoản của đoạn,
câu trùng / gần trùng (`near_dup`), lint tag / mã / nhân vật / cảm xúc / [SFX]·[ENV] đã bỏ / gia phả / xưng hô / danh xưng, [BEAT] đúng cảnh.
Tỉ lệ âm tiết/Hán ngoài `ratio_warn` = S3 (cảnh báo). Câu trùng được miễn khi chính các câu nguồn cũng lặp (hồi tưởng nhắc lại
nguyên câu — `near_dups(src_same=…)`).
Ba kiểm Việt hóa (`titi/adapt/viet.py`, mức chặn; chạy ở G0 trên bảng, ở mỗi cảnh/lượt và ở G2): (1) họ nhà thống nhất — "nhà họ X",
"bà X", "ông X" với X là họ không thuộc gia đình đó; (2) đơn vị tiền của kênh — "lượng / lạng / nén / đĩnh / thỏi" bạc vàng
(`vn_guard.yaml → money_units.old_units`) bị chặn ở mọi thời đại; (3) đúng thời đại, hai chiều (`viet.era_traces`, `vn_guard.yaml → era_markers`):
cổ trang cấm đồ / thể chế hiện đại (`modern_only`: tập đoàn, điện thoại…), hiện đại cấm đồ / thể chế / hành động cổ
(`ancient_only` + `ancient_patterns` + `cn_traces.modern_block`: chuôi kiếm, hạ ba thành, cổng thành, đại nhân…). Danh sách vá mưu phản / phản loạn / rượu độc / nửa nén hương đã bỏ (chủ kênh 03/12/2026);
danh sách dấu vết Trung giữ làm lưới an toàn.

### 4c. Kiểm cuốn chiếu theo cảnh (chủ kênh 02/12/2026; hai bước đổi 04/12/2026)
Cách cũ (một bước): ngay sau mỗi lượt — TRƯỚC lượt sau — CODE kiểm phần vừa viết (`local.findings`: dấu vết Trung, tên / tiền ngoài
bảng, câu quá dài + ba kiểm Việt hóa), lỗi → sửa đúng các câu đó MỘT lần (`local.check_fix`), lượt sau chỉ thấy bản đã sửa.
Hai bước (chủ kênh 04/12/2026): các cảnh viết SONG SONG từ bản dịch chuẩn nên cảnh sau không đọc bản viết lại của cảnh trước → mỗi
cảnh chỉ KIỂM (`local.scan`, ghi `adapt/scene_checks.json`), không sửa riêng; lỗi code (kể cả câu quá dài) sửa MỘT lần theo câu ở lượt
kiểm nhóm (mục 4 của Hai bước) cùng lỗi model. G2 vẫn kiểm lại toàn bộ làm lưới an toàn.
(b) MỘT lượt sonnet (`prompts/adapt_check.md`): thiếu_ý / sai_ý / thêm_ý / sai_người_nói / không_rõ_ai_nói / lệch_bảng /
lệch_thời_đại (đồ, thể chế lệch thời đại cả hai chiều + hành động phi lý với thời đại; luôn S1 — không thêm lượt gọi), theo id câu,
S1/S2/S3. Code nhận id trong phạm vi + loại trong tập đóng + trích đúng nguyên văn câu đó; sai → S4 (không tính).

### 5. Sửa theo câu (`prompts/adapt_fixline.md`, `linefix.apply_fixes`)
Một lượt opus nhận đúng các câu có lỗi (chặn/S1/S2/S3 có id), kèm câu nguồn + 2 câu ngữ cảnh mỗi bên; trả `{"lines": {id: dòng mới}}`
(1–3 dòng, giữ ⟦n⟧). Code so theo id: đổi câu ngoài danh sách → HỦY cả lần sửa; bản sửa làm tăng lỗi code chặn → hủy. Lỗi model trên
câu đã sửa → `đã_sửa`; còn lại thành cảnh báo. Không lặp.

### 6. Đọc toàn truyện (`prompts/adapt_review.md`)
1 lượt opus (2 lượt khi dài hơn `review.max_chars`, cắt ở [BEAT]): thời_gian / tiền / ai_biết / lặp_ý / lộ_trước / nhân_vật_không_rõ /
mâu_thuẫn_khác theo id câu → sửa theo câu 1 vòng như mục 5. Bản ghép còn ⟦n⟧: `adapt/script_marked.txt` (id lỗi lượt / đọc trỏ vào file này).

### 7. Mở đầu + câu treo (`prompts/adapt_open.md`, `review.finalize`)
CODE đặt [AD_BREAK] ngay trước dòng [BEAT:n] gần mỗi `open.ad_break_every_min` phút (cách nhau ≥ `rules.ad_break_min_gap_min`),
câu nhắc kênh sau AD_BREAK đầu tiên ≥ `rules.channel_mention_after_min`, câu nhãn cuối. MỘT lượt model: (1) đoạn mở đầu từ câu móc
mạnh nhất CÓ trong truyện (số câu theo benchmark `hook_sentences`; mỗi câu khai id dòng truyện lấy ý — id lạ thì bỏ cả đoạn), chèn
trước truyện dưới [BEAT:0]; (2) viết lại ĐÚNG câu ngay trước mỗi [AD_BREAK] thành câu treo (id ngoài danh sách bị bỏ qua; linefix);
Chèn theo id (`insert_lines`). Bước 7 KHÔNG chọn Shorts nữa (chủ kênh 02/12/2026): Shorts chọn sau giọng từ `script.txt` +
`voice/lines.json` (`titi/shorts_plan.py`), không ghi mốc vào kịch bản.
Câu làm sắc / câu treo được kiểm lại bằng lint của cổng: câu thay nào làm PHÁT SINH lỗi chặn (vd. lời dẫn mở câu bằng
"Em" trần) thì giữ câu cũ, ghi cảnh báo (chủ kênh 02/12/2026 sau p002).

## Hai bước (chủ kênh 02/12/2026 — từ truyện kế tiếp; `titi/adapt/twostep.py`)
Thay mục 3–5 ở trên cho truyện MỚI. Giữ nguyên: làm sạch nguồn, bảng Việt hóa, chia tập, gia phả, tiêu đề, A/B, giọng, hình, mục 6–7,
cổng G2. Truyện đã dịch bằng cách cũ (có `adapt/passes/*.json`, chưa có `adapt/faithful/`) giữ cách cũ — không làm lại.
Tắt: `config/adapt.yaml → two_step.enabled: false`.

| # | Bước | Model (`models.*`) | File |
|---|---|---|---|
| 1 | DỊCH CHUẨN theo lượt 1–3 cảnh (`prompts/adapt_faithful.md`): đủ từng câu nguồn, đúng nghĩa + mức nghĩa, đúng người nói, áp bảng, giữ ⟦n⟧. Viết song song | `faithful` (sonnet — rẻ hơn model viết) | `stories/<id>/script_faithful.txt` (KHÔNG đọc thành audio), `adapt/faithful/` |
| 1 | Cùng lượt dịch trả kèm DANH SÁCH SỰ KIỆN (sau dòng `=== SỰ KIỆN ===`, JSON như `prompts/adapt_events.md`) — không còn lượt trích riêng; lượt nào thiếu / hỏng phần này thì gọi `adapt_events` riêng cho lượt đó (chủ kênh 04/12/2026) | `faithful` (dự phòng `events`) | `adapt/faithful/` |
| 1k | Kiểm CODE như mục 4 (phủ 100% câu nguồn, chữ Hán, tên, tiền đúng bảng…) → sửa theo câu, một vòng. KHÔNG còn lượt kiểm bằng model ở bước 1 (chủ kênh 04/12/2026): lượt kiểm nhóm (mục 4 dưới) so KỊCH BẢN CUỐI với nguồn, bắt cả lỗi nghĩa lọt từ bản dịch chuẩn | `faithful` (sửa) | trong `adapt/faithful/` |
| 2 | VIẾT LẠI THEO CẢNH, SONG SONG tối đa `two_step.parallel_scenes` (3, giới hạn gói) (`prompts/adapt_rewrite.md`): vào = bản dịch chuẩn của cảnh (không tiếng Trung), bảng Việt hóa bỏ chữ Hán, "truyện đến đây", đoạn nối = `two_step.tail_lines` câu cuối BẢN DỊCH CHUẨN cảnh trước (không chờ cảnh trước viết xong); mỗi việc = viết lại + kiểm code cảnh (không sửa riêng, §4c); GIỮ THOẠI: câu nguồn là thoại thì vẫn là thoại có người nói, không chuyển thành lời kể, không gộp nhiều câu thoại thành một câu dẫn; viết bằng lời kể của kênh cho tai nghe một giọng; giữ đủ sự kiện, nhân quả, bằng chứng, nhân vật, con số; không thêm sự kiện; giữ ⟦n⟧ | `rewrite` (opus) | `script.txt` (sau mục 6–7) |
| 3 | NGỮ CẢNH XA: MỘT lượt cho cả truyện (`prompts/adapt_sofar.md`, chủ kênh 04/12/2026): model tóm tắt điều xảy ra trong TỪNG cảnh của BẢN DỊCH CHUẨN (`two_step.sofar_scene_words` chữ / cảnh); CODE cộng dồn → "truyện đến đây" của cảnh k = tóm tắt cảnh 1..k-1 (tập 2 nối tiếp bản của tập 1). Xong lượt này mọi cảnh vào bể viết lại cùng lúc | `sofar` (haiku) | `adapt/sofar.json` |
| 4 | KIỂM BƯỚC 2, mỗi lượt kiểm 1–3 cảnh nguyên (`two_step.check_group_chars`), song song: (a) sự kiện do lượt dịch chuẩn trả kèm (mục 1; dự phòng `prompts/adapt_events.md`: việc, số câu nguồn, 0–3 từ khóa cứng chép nguyên văn, mỗi cái gắn loại tên / số / đồ vật) — CODE chỉ giữ từ khóa loại tên / số / đồ vật, ≤ `two_step.event_key_max_syl` âm tiết, có thật trong bản dịch chuẩn (cụm hành động / lời thoại không làm từ khóa — bản viết lại dùng chữ khác; việc đó do số câu nguồn + lượt kiểm model theo nghĩa; chủ kênh 02/12/2026 sau p002) rồi so: không dòng nào mang số câu nguồn của sự kiện hoặc thiếu từ khóa = `thiếu_sự_kiện` — mức **chặn** CHỈ khi lượt kiểm model cũng báo
thiếu ý ở cùng câu nguồn / cùng dòng (`twostep.confirm_events`), không thì S2 (cảnh báo; chủ kênh 02/12/2026: thiếu từ khóa một mình
không chặn); (b) câu viết lại giống ≥ `copy_line_ratio` câu dịch chuẩn cùng ⟦n⟧ = gần như chép; tỉ lệ > `copy_max_share` → mỗi câu chép là lỗi `chép_bản_dịch` (S2); (c) GIỮ THOẠI (`twostep.dialogue_findings`): từng cảnh, tỉ lệ thoại nguồn = câu nguồn kind thoại / mọi câu nguồn; tỉ lệ bản viết = câu nguồn có ⟦n⟧ trên một dòng [NAM…]/[NỮ…] / mọi câu nguồn; thấp hơn nguồn quá `two_step.dialogue_drop_max` (10 điểm %) → `thoại_thành_kể` S2 cho từng câu thoại nguồn chỉ còn trong lời dẫn; (d) các kiểm cũ (code mục 4a + MỘT lượt model so với nguồn). Tất cả sửa theo câu trong CÙNG một vòng (mục 5); lỗi còn lại: chặn → cổng, S2 → cảnh báo | `events` (haiku), `check`, `write` | `adapt/report.md` §Hai bước |

Trần lượt gọi: `budget.adapt` = base + per_pass × lượt dịch chuẩn + per_scene × cảnh viết lại. Ước tính (chủ kênh 04/12/2026, gộp
lượt): bước 1 ≈ 1–2 lượt gọi / lượt dịch (dịch + kèm sự kiện; sửa chỉ khi có lỗi code); "truyện đến đây" 1 lượt cả truyện; mỗi
cảnh 1 (viết lại); mỗi lượt kiểm bước 2 ≈ 2 (kiểm + sửa). p004 trước khi gộp: 286 lượt / ~187 phút; bỏ ~36 lượt truyện đến đây,
~35 lượt sửa cuốn chiếu, ~39 lượt kiểm + sửa bản dịch chuẩn, ~20 lượt trích sự kiện (ước còn ~160 lượt). Thời gian đồng hồ từng bước + bước con (1a lọc code, 1b thực thể, 1c làm sạch,
3a bước 1, 3b truyện đến đây, 3c viết lại từng cảnh, 3d trích sự kiện, 3e kiểm bước 2 từng nhóm…) ghi `adapt/steps.jsonl`
(`Ctx.substep`); `adapt/report.md` in bảng so với truyện mốc `report.baseline` (p002).

## Lời bình cuối tập (`titi/adapt/commentary.py`, `prompts/adapt_comment.md`)
Khi chạy hết truyện hoặc hết một tập (`--scope epN`), MỘT lượt `comment` (opus) viết ~1–2 phút (`comment.syllables`) góc nhìn riêng
của người kể về NHÂN VẬT và CÂU CHUYỆN này (đạo lý nói như người từng trải); chèn sau truyện, trước câu nhãn + câu kết cố định
(`[NGẮT:1.0]` ngăn với truyện). Kiểm:
- KHÔNG nhắc điều luật (chủ kênh 02/12/2026, đã bỏ `config/laws.yaml`): code dò `comment.law_markers` (bộ luật, luật, điều…, tội
  danh, mức án, phạt tù) → bỏ câu đó. Lời bình còn câu nhắc luật trong kịch bản → G2 báo `lời_bình_luật` (chặn, sửa tại chỗ).
- Riêng từng truyện: code — phải gọi ≥ `comment.min_names` tên nhân vật; một lượt `comment_check` (haiku) đọc kèm logline
  `comment.others` truyện khác của kênh: "thay tên thì dán được cho truyện khác không" → có = LOẠI cả lời bình.
- Câu có chữ số / chữ Hán / dấu vết Trung → bỏ câu. Ngoài khoảng âm tiết → cảnh báo.
Không chặn luồng (lỗi → không có lời bình + cảnh báo). Luật "cấm kết khẩu hiệu" xét đoạn kết của TRUYỆN, không xét lời bình.
Kết quả: `adapt/commentary.json`.

## Gói bằng chứng quy trình (`titi/proof.py`, khôi phục 02/12/2026)
QA đạt kỹ thuật (truyện thật) → `stories/<id>/proof/`: chép bản dịch chuẩn, kịch bản, bảng Việt hóa, báo cáo chuyển thể, sổ lượt
gọi, "truyện đến đây", lời bình, verdict; băm SHA-256 + thời điểm tạo mọi file giọng / ảnh / video (`manifest.json`,
`SHA256SUMS.txt`). Lưu NGOÀI git (stories/ không commit). Lỗi → chỉ cảnh báo, không chặn QA. Mục đích: docs/RULES.md §Chính sách
kiếm tiền.

## Cổng
`verdict.json` stage **G2**, `script_sha` = sha1(script.txt) (`content_gate` → `gates.ok(st, "G2")` như cũ). ĐẠT khi không còn lỗi
mức trong `gate.fail_severities` (mặc định `[S1, chặn]`): kiểm code cuối (`review.final_checks`: lint đầy đủ, dấu vết, tên, số,
tiền, kết khẩu hiệu) + phủ ⟦n⟧ / trùng / tiền trên bản ghép + S1 còn lại (lượt và đọc toàn truyện). Còn S1 → vẫn ghi `script.txt`
nháp + verdict liệt kê S1 kèm vị trí (`where`, `line`). S2/S3 = cảnh báo trong `report.md`.
`--practice`: không cấp Số N, không ghi registry / used.json / motif / tên đã dùng; duyệt 1/2 tự động (lệnh khác).

### Trượt G2 = sửa tại chỗ, KHÔNG sinh lại truyện (chủ kênh 02/12/2026, `titi/adapt/regate.py`)
- Lỗi chặn → sửa ĐÚNG các câu trong danh sách trên `script.txt` hiện có (`fix_lines`, câu sửa làm phát sinh lỗi chặn thì giữ câu
  cũ), kiểm lại G2; tối đa `gate.fix_rounds` (2) vòng. Không chạy lại dịch / viết lại / đọc toàn truyện / lời bình / mở đầu vì trượt cổng.
- Truyện thật: còn lỗi sau 2 vòng → dừng, verdict + `adapt/report.md` §Kiểm lại G2 liệt kê (dòng, câu, lý do) cho chủ kênh.
- Bài tập (`--practice`): như truyện thật — còn lỗi sau 2 vòng → DỪNG (chủ kênh 05/12/2026 "làm như bản thương mại", bỏ "đạt có
  cảnh báo (practice)" của 02/12/2026). Sửa gốc lỗi rồi `titi remake` lại.
- Chạy lại `titi remake` khi đã có verdict G2 cùng phạm vi + `script.txt` + `adapt/script_marked.txt` → chỉ kiểm lại + sửa tại chỗ
  (`regate_existing`), không gọi bước sinh. Muốn sinh lại phải `--force` bước đó.
- Câu lỗi code không bắt (người soát thấy ở DUYỆT 1): `titi fixlines <id> --line N "lý do" [--line M "lý do"…]` (chủ kênh
  05/12/2026, Số 1) — chỉ các dòng `script.txt` trong danh sách (DẪN / NAM / NỮ, mỗi dòng một lý do), MỘT vòng qua cùng
  `regate.fix_round` (giữ tag / người nói; câu sửa sinh lỗi chặn mới thì giữ câu cũ), rồi kiểm lại G2 như `titi remake`. Chỉ
  trước DUYỆT 1. Danh sách + câu cũ ghi `adapt/operator_fixes.jsonl`.

## Sổ lượt gọi + ngân sách
`adapt/calls.jsonl` (bước, model, giây, độ dài vào/ra; chỉ lượt gọi thật), `adapt/steps.jsonl` (giờ đồng hồ từng bước),
`report.md` (bảng lượt, lỗi theo mức/loại). Cache theo băm (model + prompt) ở `adapt/cache/`; chạy lại = không gọi lại.
Khóa cache = model + prompt + dữ liệu vào, KHÔNG gồm mã băm code: sửa code kiểm chỉ chạy lại phần kiểm trên chữ đã có (kết quả lượt
kiểm model của bước 2 cache ở `adapt/checks/`), không sinh lại chữ.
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
