# Sáng tác từ cốt — thiết kế (chủ kênh 07/12/2026, CHƯA CODE)

Thay chuyển thể bám câu 1-1 (docs/ADAPT.md, docs/RULES.md §2). Lý do: chính sách kiếm tiền YouTube (§11, cập nhật 16/07/2026)
không kiếm tiền cho "Content that exclusively features readings of other materials you did not originally create" (áp cả khi có
phép tác giả) và nội dung "templated", "characters put in the same situation over and over again with the same outcome".
Dịch + Việt hóa đủ từng câu / từng sự kiện của truyện nguồn = đọc lại truyện người khác. Số 1, Số 2 (chuyển thể 1-1) đã xóa khỏi
kênh 07/12/2026.

**Nguyên tắc (chủ kênh 07/12/2026):**
- Nguồn nào cũng chỉ là CỐT: video Bilibili, truyện chữ Trung, Reddit, bài Tâm sự / Afamily / Webtretho. Bỏ toàn bộ câu chữ nguồn.
- Truyện là TỰ SÁNG TÁC: nhân vật Việt, quan hệ, tuyến phụ, cú lật, kết của kênh. Không so với nguồn, không chấm "độ khác biệt",
  không so id với câu nguồn.
- Kiểm ở DÀN Ý, ngay khi lấy truyện — không đẻ cả truyện rồi mới kiểm.
- Trùng tình huống + kết với truyện kênh đã làm → SỬA dàn ý cho khác đi (đổi cú lật / kết), không chặn.
- Trọng tâm kiểm: LOGIC truyện, nhân vật, quan hệ.
- Lồng câu hot trend hợp thời, hợp cảnh, hợp nhân vật.
- Không làm kẹt luồng: mỗi bước sửa một vòng, lỗi còn lại ghi cảnh báo cho DUYỆT 1.
- Kỹ thuật viết (chủ kênh 09/12/2026): đọc docs/KYTHUAT-VIET.md trước mọi bước viết dàn ý / viết truyện. Không chia chương,
  không ép số phút, không giảng bài học trong truyện.

## Luồng `titi go <nguồn>` (thay remake)
| # | Bước | Ai làm | File (stories/<id>/write/) |
|---|---|---|---|
| 1 | **Rút cốt**: tiền đề, xung đột lõi, cú lật chính, kết nguồn (để biết mà ĐỔI), motif — từ nguồn bất kỳ ngôn ngữ | 1 lượt model | `cot.json` |
| 2 | **Dàn ý**: bảng nhân vật (tên Việt do code bốc `config/names.yaml`, tuổi, giới, vai, nghề, quan hệ → cây gia phả + `ties`), bối cảnh (nơi, thời đại = đương thời), 3–4 hồi → cảnh (mục tiêu cảnh, ai có mặt, ai biết gì sau cảnh, cú lật), tuyến phụ, kết, độ dài mục tiêu theo phút | 1 lượt model | `outline.json` |
| 3 | **Kiểm dàn ý** (xem dưới) → sửa dàn ý MỘT vòng | code + 1 lượt model kiểm + 1 lượt sửa | `outline_check.json` |
| 4 | **Viết** theo cảnh (song song), cú pháp tag kịch bản hiện có (`prompts/adapt_translate.md` ↔ `titi/script.py`), câu hot trend từ danh sách | 1 lượt / 1–3 cảnh | `scenes/*.json` → `script.txt` |
| 5 | **Kiểm kịch bản** (code + 1 lượt model đọc cả truyện) → SỬA CÂU NÀO SỬA CÂU ĐÓ theo id câu của chính kịch bản, một vòng | code + model | `report.md`, `verdict.json` |
| 6 | Mở đầu + câu treo, lời bình cuối tập (giữ `commentary.py`), câu nhãn | như hiện tại | |
| — | DUYỆT 1 → giọng → audio → hình → Short → QA → DUYỆT 2 → kho đăng: giữ nguyên | | |

## Kiểm dàn ý (bước 3) — chỗ quan trọng nhất
**Logic quan hệ — CODE (chặn ở dàn ý, model sửa một vòng):**
- Cây gia phả đúng (`titi/kinship.py`, `config/kinship.yaml`): một bố một mẹ, không vòng, tuổi bố mẹ ≥ con + 16, họ khai sinh.
- Mỗi cặp có thoại có đúng MỘT cách xưng hô theo tuổi + quan hệ (`PAIR_OK`), kể cả mẹ kế / con riêng / con ngoài giá thú (RULES §2).
- Tuổi, mốc thời gian không mâu thuẫn (ai bao nhiêu tuổi lúc nào, khoảng cách các hồi).
- Ai biết bí mật gì từ cảnh nào: không ai dùng một thông tin trước cảnh họ biết nó.
- Mỗi nhân vật có mặt trong cảnh phải có trong bảng; nhân vật có tên phải có vai trong ít nhất một cảnh.

**Logic truyện — MODEL (1 lượt, trả danh sách lỗi có chỗ):** động cơ hụt, nhân quả gãy, cú lật không được gieo trước, tình
tiết thừa không dẫn đến đâu, nhân vật hành xử trái tính cách đã dựng, kết không giải quyết xung đột chính, chi tiết phi lý với
bối cảnh Việt đương thời (thủ tục, luật, tiền — `config/vn_context.yaml`).

**So với truyện kênh đã làm — CODE + MODEL (không chặn):** mỗi truyện lưu "dấu dàn ý" (motif, tình huống mở, cú lật chính, kiểu
kết) vào sổ `data/write/outlines.json`. Dàn ý mới trùng tình huống + kiểu kết với truyện trong `recent_n` truyện gần nhất → lượt sửa
dàn ý được yêu cầu đổi cú lật hoặc kết (ghi rõ truyện trùng). Không chặn.

## Câu hot trend
- Danh sách `config/trends.yaml`: câu / cụm, nghĩa, sắc thái, kiểu nhân vật hợp (tuổi, giới, vai: trẻ / trung niên / già), hoàn cảnh
  hợp (cãi nhau, khoe, mỉa, an ủi…), **ngày hết hạn**, nguồn.
- Người viết (model) chỉ được dùng câu trong danh sách còn hạn, đặt vào thoại của nhân vật đúng kiểu.
- CODE kiểm: câu trend đúng kiểu nhân vật nói; mật độ ≤ `trend.max_per_10min`; không câu trend ở lời dẫn của người kể nếu
  `trend.narrator: false`; câu hết hạn → lỗi sửa câu.
- Cập nhật danh sách: đề xuất làm sau (lấy từ bình luận kênh đối thủ `titi iq`, trend TikTok / YouTube Việt) — chủ kênh duyệt.

## Bỏ / giữ so với chuyển thể hiện tại
- BỎ: làm sạch nguồn từng dòng, bảng Việt hóa tiền theo tỉ giá nguồn, dịch chuẩn đủ câu, phủ 100% câu nguồn, đếm "thiếu sự kiện",
  `chép_bản_dịch`, so câu nguồn.
- GIỮ: tên do code bốc, cây gia phả + xưng hô, luật tiền / đơn vị của kênh (đặt số ở dàn ý), khí hậu / địa danh Việt, thời đại,
  không dấu vết Trung, lint kịch bản (tag, câu dài, giới thiệu nhân vật, AD_BREAK, câu nhắc kênh), lời bình cuối tập, cổng G2
  (pass/fail do code), DUYỆT 1/2.
- Nguồn tiếng Anh / Việt không cần đường riêng: bước 1 đọc mọi ngôn ngữ.

## Cần chủ kênh chốt trước khi code
1. Độ dài mục tiêu mỗi truyện (phút) khi cốt ngắn: cố định (vd 35–45) hay theo độ dày cốt?
2. `recent_n` (so dàn ý với bao nhiêu truyện gần nhất), `trend.max_per_10min`, người kể có được dùng câu trend không.
3. Đánh số truyện sau khi xóa Số 1, Số 2: truyện mới là Số 1 hay Số 3.
