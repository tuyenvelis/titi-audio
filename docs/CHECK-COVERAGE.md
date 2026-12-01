# Bảng phủ kiểm — dịch chuyển thể (`titi/adapt`)

Trả lời trung thực câu hỏi "loại lỗi nào được bắt, bằng gì, bắt chắc tới đâu". Mỗi dòng có phản ví dụ chạy được ở
`tests/fixtures/remake_errors/` (test: `tests/test_adapt_fixtures.py`). Kiểu bảng học từ storyforge (bảng phủ + phản ví dụ).

**Mức phát hiện**
- 🟢 **cứng** — code quyết trên dữ liệu đóng (bảng Việt hóa, bản đồ nguồn, cây gia phả, danh sách mẫu). Chạy lại ra cùng kết quả.
- 🟡 **mềm (LLM)** — cần LLM nhìn ra (hoặc trích tham chiếu). Code chỉ quyết phần chắc: trích có đúng nguyên văn không (sai → hạ
  S4 / bỏ), mục có nằm trong tập đóng không, so cảnh/số. LLM bỏ sót thì lỗi lọt.
- 🔴 **chưa có** — không kiểm nào nhắm tới; nếu có bị bắt là do may (LLM kiểm mềm tình cờ thấy).

**Xử lý**: *chặn* = S1/S2 hoặc "chặn" của kiểm cứng → cổng fail (G1 viết lại lượt, G2 sửa cảnh, hết vòng thì dừng);
*cần duyệt* = vào `needs_review` của G0 → liệt kê ở đầu báo cáo lần duyệt 1 (không dừng); *ghi chú* = S3/S4 hoặc `problems`, không chặn.

## 1. Bảng phủ

| Loại lỗi | Cơ chế | Mã (file:hàm) | Mức phát hiện | Xử lý | Phản ví dụ |
|---|---|---|---|---|---|
| Tóm tắt mất mắt xích (bỏ câu nguồn) | mỗi dòng Việt ghi ⟦n⟧; phủ 100% câu nguồn của lượt; "gộp vì lặp ý" chỉ hợp lệ khi câu kề được dịch | `translate.py:g1_hard` | 🟢 | chặn | 01, 03 |
| Tóm tắt trá hình (đủ ⟦n⟧ nhưng rút ý) | tỉ lệ âm tiết Việt / ký tự Hán của lượt trong `translate.ratio` (0,9–1,8) | `translate.py:g1_hard` | 🟢 | chặn | 02 |
| Thiếu ý nhỏ trong câu đã có ⟦n⟧ | LLM trung thành `thiếu_ý` (không trích được câu Việt nên code không kiểm trích) | `translate.py:g1_faithful` | 🟡 | chặn nếu S1/S2 | (ống dẫn như 12) |
| Thêm nhân vật cứu nguy — người có trong bảng, lên tiếng ở bản nâng | người nói của bản nâng ⊆ người nói bản trung thành của hồi | `dramatize.py:check_act` | 🟢 | chặn (S2) | 04 |
| Bịa nhân vật có tên | từ viết hoa giữa câu ngoài bảng (tên/công ty/địa danh/thuật ngữ/`capital_ok`/lexicon) | `hard.py:strange_names` | 🟢 | chặn | 05 |
| Cứu nguy / bằng chứng từ trên trời (không tên, không lên tiếng) | kiểm mềm `nhân_quả` + quyết toán sổ (thêm đồ vật/bằng chứng ngoài nguồn) | `g2.py:soft_checks`, `ledger.py:settle` | 🟡 | chặn nếu S1/S2 và trích đúng | 41 |
| Một người hai vai / động cơ đổi đột ngột | kiểm mềm `động_cơ` | `g2.py:soft_checks` | 🟡 | chặn nếu S1/S2 và trích đúng | 06 |
| Đổi giới tính → danh xưng họ hàng không đổi theo ("cậu" thành nữ) | cây gia phả → bảng danh xưng; lint danh xưng + tên | `lint.py:kin_check` (G1: `hard.LINT_RULES_G1` có `danh_xưng`; G2: `g2.run_checks`) | 🟢 | chặn (G1 + G2) | 07, 07b |
| Đổi giới tính → hệ quả khác (sinh nở, con trai trưởng, nghĩa vụ quân sự…) | chỉ có dòng "cần duyệt: đổi_giới" ở G0; không kiểm hệ quả | `localize.py:build` | 🔴 | cần duyệt (chỉ việc đổi) | — |
| Tiền đổi theo tỷ giá / số ngoài bảng | mọi số tiền (đọc bằng chữ) phải có trong `localization.money` (+`money_extra`) | `hard.py:money_in_table` | 🟢 | chặn | 08 |
| Mất số tiền của đoạn (G1) | số tiền nguồn thuộc câu của lượt phải có trong bản Việt | `translate.py:g1_hard` | 🟢 | chặn | 09 |
| Bản nâng thêm/mất số tiền | tập số tiền bản nâng = bản trung thành | `dramatize.py:check_act` | 🟢 | chặn (S1/S2) | 28 |
| Tương quan tiền gãy sau quy đổi | quy đổi theo sức mua, làm tròn lại cặp lệch > `money_ratio_tol`; còn lệch → cần duyệt | `localize.py:money_map` | 🟢 | cần duyệt | — |
| Biến thể tên thành hai người — cùng kiểu viết ở hai thực thể | mỗi kiểu viết thuộc đúng một thực thể (validate → gọi lại → dừng) | `clean.py:entities_from_raw` | 🟢 | chặn (G0 dừng) | 10 |
| Biến thể tên tách hẳn (biệt danh/gọi tắt thành thực thể riêng, không trùng kiểu viết) | không có | — | 🔴 | — | 10b (lỗ hổng) |
| Đồng âm gỡ băng thành nhân vật | kiểu viết phải có nguyên văn trong nguồn, câu căn cứ nguyên văn, conf ≥ `min_conf` → không đạt = cờ | `clean.py:entities_from_raw` → `localize.py:build` | 🟡 | cần duyệt | 11 |
| Sai người nói (người nói khác vẫn có mặt) | LLM trung thành `sai_người_nói`, code kiểm trích | `translate.py:g1_faithful` | 🟡 | chặn nếu S1/S2 và trích đúng | 12 |
| Người ở hai nơi — lên tiếng ở cảnh nguồn không cho có mặt | người nói mỗi [BEAT] ⊆ `present` + người nói/nghe nguồn của cảnh | `g2.py:presence` | 🟢 | chặn (S2); S3 nếu cảnh có từ điện thoại/tin nhắn (theo ranh giới từ) | 13, 13b |
| Người ở hai nơi — chỉ trong lời dẫn, hoặc hai cảnh cùng lúc | không có (presence chỉ xét người LÊN TIẾNG) | — | 🔴 | — | — |
| Biết bí mật sớm | LLM trích (ai, bí mật trong danh mục, nguyên văn); code so cảnh với mốc biết của nguồn | `g2.py:knowledge` | 🟡 (code quyết) | chặn (S1/S2) | 14 |
| "Kiếp trước" dùng sai mốc | cụm "kiếp trước/đời trước…" chỉ được ở cảnh nguồn có 前世/上一世… hoặc timeline past_life | `g2.py:past_life` | 🟢 | chặn (S2) | 15 |
| Số năm mâu thuẫn | LLM trích cụm + chủ đề + khoảng; code thấy cùng chủ đề hai khoảng khác → S2 | `g2.py:times` | 🟡 (code quyết) | chặn | 16 |
| "Đêm này" nhập nhằng | LLM gắn `ambiguous`; code chỉ kiểm trích | `g2.py:times` | 🟡 | chặn (S2) | 17 |
| Xưng hô lệch tuổi (ngoài gia đình) | quan hệ (tập đóng) + tuổi → bảng xưng hô; lint thoại theo @người_nghe | `lint.py:address_check` | 🟢 | chặn | 18 |
| Xưng hô một cặp không đối xứng (A gọi B "anh", B gọi A "cháu") / xưng lệch với cách người kia gọi | code chọn cặp hai chiều trong tập hợp lệ (anh↔em, chú↔cháu…), ưu tiên theo tuổi; kiểm lại bảng | `localize.py:address_problems` (G0) | 🟢 | chặn | 47 |
| Gia phả sai tuổi / cấu trúc | `Family.check` (tuổi bố mẹ–con, họ, thứ, tổ tiên vòng…) | `kinship.py:Family.check` qua `lint.py:kin_check`; G0 `localize.py:build` | 🟢 | cần duyệt (G0) + chặn (G2) | 31 |
| Thủ tục pháp lý sai | cơ chế khóa trong `vn_context.yaml` (cần duyệt nếu mới/chưa xác minh) + kiểm mềm `thủ_tục_vn` | `localize.py:build`, `g2.py:soft_checks` | 🟡 | chặn nếu S1/S2 và trích đúng | 19 |
| Vòng lặp đóng muộn / câu trả lời sai chỗ | lint: chỉ CẢNH BÁO khi treo > `loop_close_within_min` (S4); vị trí câu trả lời: kiểm mềm `vòng_lặp` | `lint.py:lint`, `g2.py:soft_checks` | 🟡 | ghi chú (lint) / chặn nếu LLM S1/S2 | 20 |
| Vòng lặp không đóng / đóng khi chưa mở / mở hai lần | lint | `lint.py:lint` | 🟢 | chặn | 39 |
| Kết bằng khẩu hiệu / bài học | 8 câu cuối (trừ câu nhãn) chứa mẫu `ending.slogan_patterns` | `dramatize.py:slogan_ending` | 🟢 (theo danh sách mẫu) | chặn (S2) | 21 |
| Bản nâng đổi sự kiện (không đụng tiền/người nói/thứ tự cảnh) | chấm cặp (model khác) trích `changed_facts`; code giữ khi trích đúng → giữ bản trung thành; quyết toán lại sổ | `dramatize.py:judge`, `run_dramatize` | 🟡 | chặn (S2) + chọn bản trung thành | 22 |
| Bản nâng đổi thứ tự cảnh | dãy [BEAT] bản nâng = bản trung thành | `dramatize.py:check_act` | 🟢 | chặn | 29 |
| Câu mở đầu bịa | mỗi câu của BEAT:0 phải giống một câu bản trung thành ≥ `cold_open_sim`; lỗi từ câu "tự do" thứ 4 | `dramatize.py:check_act` | 🟢 (cho phép ≤ 3 câu tự do) | chặn (S2) | 30 |
| Chữ Hán còn sót | regex Hán | `hard.py:han_traces` | 🟢 | chặn | 23 |
| Dấu vết Trung Quốc — trong danh sách | `vn_guard.yaml → cn_traces` (block/patterns; warn = S3) | `hard.py:cn_traces` | 🟢 | chặn | 24 |
| Dấu vết Trung Quốc — ngoài danh sách | kiểm mềm `dấu_vết_tq` | `g2.py:soft_checks` | 🟡 | chặn nếu S1/S2 và trích đúng | — |
| Tên phiên âm Hán-Việt | tên ngoài bảng; họ trong `banned_hanviet_calque_surnames` ở đầu câu | `hard.py:strange_names` | 🟢 | chặn | 25 |
| Từ Latin không có cách đọc | không phải âm tiết Việt và không có trong lexicon | `hard.py:latin_readings` | 🟢 | chặn | 26 |
| Chữ số trong lời | `\d` trong lời | `hard.py:digits` | 🟢 | chặn | 27 |
| [BEAT] sai cảnh của lượt | dãy [BEAT] = các cảnh bắt đầu ở lượt | `translate.py:g1_hard` | 🟢 | chặn | 42 |
| SFX không gắn việc có thật | mã SFX cần từ khóa ở câu liền kề | `lint.py:lint` (sfx_nghĩa) | 🟢 | chặn | 33 |
| Tag [ENV] (đã bỏ) | `rules.env_allowed` | `lint.py:lint` (mã_env) | 🟢 | chặn | 34 |
| Giới thiệu nhân vật thiếu | lần đầu nhắc/lên tiếng: lời dẫn câu đó hoặc câu trước có tên + vai | `lint.py:intro_check` | 🟢 | chặn | 32 |
| Shorts thiếu START/END, trùng số | lint | `lint.py:lint` (short) | 🟢 | chặn | 40 |
| Làm sạch bỏ dòng gỡ băng | mọi dòng gốc a..b dùng đúng thứ tự | `clean.py:check_chunk` | 🟢 | chặn (gọi lại → dừng G0) | 35 |
| Sửa chữ nguồn không khai (> 3 ký tự) | chữ dựng lại = chữ gốc trừ `fixes` | `clean.py:check_chunk` | 🟢 | chặn | 36 |
| Sửa chữ nguồn không khai ≤ 3 ký tự có CON SỐ (vd 五千 → 五万) | mọi chỗ lệch không khai chứa chữ số/số Hán mà dãy số khác nhau = lỗi, bất kể ngưỡng | `clean.py:check_chunk` | 🟢 | chặn | 43 |
| Mất mắt xích đồ vật / tiền / "ai biết gì" so với nguồn | quyết toán: LLM trích từng mục của danh sách đóng; code kiểm trích nguyên văn; thiếu → S2 | `ledger.py:expected`, `ledger.py:settle` | 🟡 (code quyết) | chặn (S2) | 37 |
| Thêm tiền / đồ / bí mật / cái chết ngoài nguồn | quyết toán `extra` (loại trong tập đóng, trích nguyên văn) | `ledger.py:settle` | 🟡 | chặn (S2) | 38 |
| Chuỗi đồ vật xuyên truyện ở bản Việt | chỉ gián tiếp: sổ chỉ cập nhật bằng mục nguồn đã xác nhận từng lượt; `_item_chain` chỉ soát NGUỒN | `ledger.py:apply`, `srcmap.py:_item_chain` | 🟡 | chặn qua quyết toán; nguồn mâu thuẫn = ghi chú | — |
| Còn sống / đã chết (người chết lên tiếng, nhắc như còn sống) | không trích trạng thái sống/chết từ nguồn | — | 🔴 | — | — |
| Nghe khó hiểu / giọng AI | kiểm mềm `nghe_hiểu`, `giọng_ai` | `g2.py:soft_checks` | 🟡 | chặn nếu S1/S2 và trích đúng | — |
| Mở đầu bằng lời chào (40 giây đầu) | regex lời chào | `lint.py:lint` (hook) | 🟢 | chặn | — |
| Thiếu câu nhắc tên kênh giữa video | lint (video ≥ phút 9) | `lint.py:lint` (nhắc_kênh) | 🟢 | chặn | — |

## 2. Phản ví dụ (`tests/fixtures/remake_errors/`)

Mỗi fixture: **một** lỗi (`input`) + bản đã sửa (`input_ok`). Test khẳng định bản lỗi bị đúng `expected_check` chặn và không có lỗi
chặn nào khác; bản sửa không còn lỗi chặn nào. Fixture mềm: LLM được giả bằng câu trả lời ghi sẵn — bản sửa dùng lại đúng câu trả
lời đó nên câu trích không còn khớp → code phải hạ S4/bỏ (kiểm ống dẫn của code, không kiểm LLM). `known_gap` = test
`expectedFailure` (sửa code xong sẽ báo "unexpected success" → bỏ cờ).

| Fixture | Loại lỗi | check | Chế độ | Hàm chạy | Kết quả |
|---|---|---|---|---|---|
| 01_tom_tat_mat_mat_xich | tóm tắt mất mắt xích | phủ_dòng | cứng | g1_hard | đạt |
| 02_tom_tat_ti_le | tóm tắt trá hình | tỉ_lệ | cứng | g1_hard | đạt |
| 03_gop_lap_y_gia | "gộp vì lặp ý" để bỏ câu | phủ_dòng | cứng | g1_hard | đạt |
| 04_them_nhan_vat_cuu_nguy | thêm nhân vật cứu nguy (bản nâng) | nhân_vật | cứng | check_act | đạt |
| 05_nhan_vat_bia_ten_la | bịa nhân vật có tên | tên_lạ | cứng | g1_hard | đạt |
| 06_mot_nguoi_hai_vai | một người hai vai | động_cơ | mềm (LLM mock) | soft_checks | đạt (ống dẫn) |
| 07_doi_gioi_he_qua_khong_doi | đổi giới tính, danh xưng không đổi | lint:danh_xưng | cứng | run_checks (G2) | đạt |
| 07b_doi_gioi_danh_xung_o_G1 | như 07, ở cổng G1 | lint:danh_xưng | cứng | g1_hard | đạt (đã sửa 01/12) |
| 08_tien_ty_gia | tiền theo tỷ giá | tiền | cứng | g1_hard | đạt |
| 09_tien_doan_thieu | mất số tiền của đoạn | tiền | cứng | g1_hard | đạt |
| 10_bien_the_ten_hai_nguoi | biến thể tên ở hai thực thể | thực_thể | mềm (LLM mock), code quyết | entities_from_raw | đạt |
| 10b_bien_the_tach_han | biến thể tách hẳn | cần_xác_nhận | mềm (LLM mock) | entities_from_raw | **lỗ hổng** (expectedFailure) |
| 11_dong_am_thanh_nhan_vat | đồng âm thành nhân vật | cần_xác_nhận | mềm (LLM mock), code quyết | entities_from_raw | đạt |
| 12_sai_nguoi_noi | sai người nói | trung_thành | mềm (LLM mock) | g1_faithful | đạt (ống dẫn) |
| 13_nguoi_o_hai_noi | người ở hai nơi | có_mặt | cứng | run_checks (G2) | đạt |
| 13b_nguoi_o_hai_noi_loay_hoay | như 13, cảnh có "loay hoay" | có_mặt | cứng | run_checks (G2) | đạt (đã sửa 01/12) |
| 14_biet_bi_mat_som | biết bí mật sớm | biết_sớm | mềm (LLM mock), code quyết | run_checks (G2) | đạt |
| 15_kiep_truoc_sai_moc | "kiếp trước" sai mốc | mốc_thời_gian | cứng | run_checks (G2) | đạt |
| 16_so_nam_mau_thuan | số năm mâu thuẫn | thời_gian | mềm (LLM mock), code quyết | run_checks (G2) | đạt |
| 17_dem_nay_nhap_nhang | "đêm này" nhập nhằng | thời_gian | mềm (LLM mock) | run_checks (G2) | đạt (ống dẫn) |
| 18_xung_ho_lech_tuoi | xưng hô lệch tuổi | lint:xưng_hô | cứng | run_checks (G2) | đạt |
| 19_thu_tuc_phap_ly_sai | thủ tục pháp lý sai | thủ_tục_vn | mềm (LLM mock) | soft_checks | đạt (ống dẫn) |
| 20_vong_lap_dong_muon | vòng lặp đóng muộn/sai chỗ | vòng_lặp | mềm (LLM mock) | soft_checks | đạt (ống dẫn) |
| 21_ket_khau_hieu | kết bằng khẩu hiệu | kết_khẩu_hiệu | cứng | run_checks (G2) | đạt |
| 22_ban_nang_doi_su_kien | bản nâng đổi sự kiện | chấm_cặp | mềm (LLM mock) | judge | đạt (ống dẫn) |
| 23_chu_han_con_sot | chữ Hán còn sót | dấu_vết_TQ | cứng | g1_hard | đạt |
| 24_dau_vet_tq_tu_khoa | dấu vết TQ ("thiếu gia") | dấu_vết_TQ | cứng | g1_hard | đạt |
| 25_ten_phien_am_han_viet | tên phiên âm Hán-Việt | tên_lạ | cứng | g1_hard | đạt |
| 26_tu_ngoai_lai_khong_cach_doc | từ Latin không cách đọc | từ_ngoại_lai | cứng | g1_hard | đạt |
| 27_chu_so | chữ số | chữ_số | cứng | g1_hard | đạt |
| 28_ban_nang_mat_tien | bản nâng mất số tiền | tiền | cứng | check_act | đạt |
| 29_ban_nang_doi_thu_tu_canh | bản nâng đổi thứ tự cảnh | cảnh | cứng | check_act | đạt |
| 30_mo_dau_bia | câu mở đầu bịa | mở_đầu | cứng | check_act | đạt |
| 31_gia_pha_sai_tuoi | gia phả sai tuổi | lint:gia_phả | cứng | run_checks (G2) | đạt |
| 32_gioi_thieu_thieu | giới thiệu nhân vật thiếu | lint:giới_thiệu | cứng | g1_hard | đạt |
| 33_sfx_khong_viec_that | SFX không gắn việc thật | lint:sfx_nghĩa | cứng | g1_hard | đạt |
| 34_env_tag | tag [ENV] | lint:mã_env | cứng | g1_hard | đạt |
| 35_lam_sach_bo_dong | làm sạch bỏ dòng gỡ băng | làm_sạch | cứng | check_chunk | đạt |
| 36_sua_chu_khong_khai | sửa chữ không khai | làm_sạch | cứng | check_chunk | đạt |
| 37_so_mat_do_vat | mất mắt xích đồ vật | sổ | mềm (LLM mock), code quyết | settle | đạt |
| 38_so_them_tien | thêm tiền ngoài nguồn | sổ | mềm (LLM mock) | settle | đạt (ống dẫn) |
| 39_vong_lap_khong_dong | vòng lặp không đóng | lint:vòng_lặp | cứng | run_checks (G2) | đạt |
| 40_short_thieu_end | Shorts thiếu END | lint:short | cứng | run_checks (G2) | đạt |
| 41_cuu_nguy_tu_troi | cứu nguy từ trên trời (không tên) | nhân_quả | mềm (LLM mock) | soft_checks | đạt (ống dẫn) |
| 42_beat_sai_canh | [BEAT] sai cảnh | lint:cú_pháp | cứng | g1_hard | đạt |
| 43_sua_so_tien_mot_chu | sửa số tiền 1 chữ không khai | làm_sạch | cứng | check_chunk | đạt (đã sửa 01/12) |
| 47_xung_ho_khong_doi_xung | anh ↔ cháu trong bảng Việt hóa | xưng_hô | cứng | address_problems (G0) | đạt |

"đạt (ống dẫn)": chỉ chứng minh code giữ phát hiện khi trích đúng và hạ S4/bỏ khi trích bịa — KHÔNG chứng minh LLM thật sẽ thấy lỗi.

## 3. Tóm tắt

🟢 34 loại cứng + 🟡 16 mềm + 🔴 4 chưa có (54 dòng ở bảng 1; 47 phản ví dụ: 46 đạt, 1 lỗ hổng đã biết — 10b).

## 4. Lỗ hổng và lỗi kiểm đã biết

**Lỗi kiểm đã sửa (01/12/2026):** `hard.LINT_RULES_G1` thêm `danh_xưng` (07b); `g2.presence` dò từ điện thoại theo ranh giới từ, "gọi" chỉ tính khi "gọi điện/cho/lại…" (13b); `hard.strange_names` bỏ qua "thứ Hai…Bảy", "tháng Giêng/Chạp"; `clean.check_chunk` chặn mọi chỗ đổi con số không khai (43).

**Lỗ hổng (chưa có kiểm / ngưỡng lỏng):**
- Sửa chữ nguồn không khai ≤ `max(3, 2%)` ký tự KHÔNG phải con số (vd đổi một chữ tên) vẫn lọt qua `clean.check_chunk`.
- Biến thể tên tách hẳn thành hai thực thể (biệt danh 凯哥, gọi tắt) không bị bắt — `entities_from_raw` chỉ bắt kiểu viết trùng
  (fixture 10b). Đồng âm thành nhân vật chỉ bị cờ khi LLM để lộ (kiểu viết không có trong nguồn / căn cứ bịa / conf thấp).
- "Người ở hai nơi" chỉ xét qua có mặt theo cảnh so với nguồn, và chỉ với người LÊN TIẾNG; người được lời dẫn tả là đang ở đó mà
  nguồn không cho, hay hai cảnh cùng lúc, không ai kiểm.
- "Còn sống / đã chết" không được trích từ nguồn; người chết lên tiếng / được nhắc như còn sống không bị bắt (quyết toán chỉ bắt
  cái chết THÊM ngoài nguồn).
- Chuỗi đồ vật xuyên truyện chỉ qua quyết toán từng lượt (sổ chỉ ghi mục nguồn đã xác nhận); `srcmap._item_chain` chỉ soát nguồn
  và chỉ ghi chú. Không có kiểm "đồ đang ở tay A mà B dùng" trên bản Việt.
- Đổi giới tính: chỉ hệ quả về danh xưng họ hàng được kiểm (lint); hệ quả khác không có luật nào.
- Vòng lặp đóng muộn: lint chỉ cảnh báo (S4); vị trí câu trả lời chỉ kiểm mềm.
- Câu mở đầu: cho phép tới 3 câu "tự do" (không giống câu nào của bản trung thành) trước khi báo.
- Kết khẩu hiệu: chỉ theo danh sách mẫu `ending.slogan_patterns` ở 8 câu cuối; bài học diễn đạt khác lọt (trông vào `giọng_ai`).
- Khoảng thời gian mâu thuẫn: code so CHUỖI `duration` do LLM ghi ("ba năm" ≠ "ba năm trời") và `topic` phải trùng chữ — phụ
  thuộc LLM chuẩn hóa (prompt có đưa danh sách chủ đề đã gặp).
- `thiếu_ý` của kiểm trung thành không có câu Việt để trích → code không lọc được phát hiện bịa (luôn tính).
- G1 bỏ mọi lỗi lint không có số dòng (lỗi cây gia phả, "thiếu quan hệ xưng hô") — cố ý vì G0 đã đưa vào "cần duyệt"; G2 bắt lại.
