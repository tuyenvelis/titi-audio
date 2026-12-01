# Tập 1 — kết quả 4 phép thử (truyện bài tập 002, cảnh 1–7, câu nguồn 1–468)

Phiên bản: `script.txt` có mã băm 295f35b27ea5. Cổng **G2 · ĐẠT**, không còn lỗi chặn, S1 hay S2. Còn lại 1 lỗi S3 và 42 lỗi S4; danh sách nằm trong report.md và review_tech.md.

| # | Phép thử | Kết quả | Bằng chứng |
|---|---|---|---|
| a | Không có mở đầu lặp cảnh | **ĐẠT** | Mở đầu chỉ làm sắc 6 câu tại chỗ, không chèn đoạn trích. Câu 1–9 là cảnh tiệc nguyên gốc. Luật code `mở_đầu_lặp` (≥ 80% giống một câu trong 5 phút sau) không báo lỗi. |
| b | Không có từ chỉ giới tính sai với người kể (Khoa, nam) | **ĐẠT** | Bước kiểm gộp (`sai_giới`) và lint xưng hô không còn lỗi. Lời dẫn xưng "tôi", gọi Hạnh là "chị ấy". |
| c | "bị cả ngành 封杀" không dịch nhẹ đi | **ĐẠT, 4/4 chỗ** | Câu 7 "Tôi ngồi tù, rồi bị cả ngành cấm cửa." · câu 41 "sau khi bị cả ngành cấm cửa…" · câu 220 "Anh không chỉ có thể bị cả ngành cấm cửa…" · câu 293 "…ngồi tù, bị cả ngành cấm cửa, rồi mất luôn mạng sống." |
| d | Không có [BEAT] thừa | **ĐẠT** | [BEAT:1] … [BEAT:7], mỗi số đúng một lần, do code đặt theo cảnh nguồn. |

## Luật chung đã sửa trong lúc chạy lại (không sửa tay câu nào)
- **7f8c670:**
  - Gợi ý sửa của bước kiểm phải viết bằng tiếng Việt thuần. Trước đây bước kiểm gợi ý "phong sát", luật chặn từ đó vì là dấu vết tiếng Trung, nên câu bị trả về bản dịch nhẹ.
  - Prompt sửa câu không phiên âm Hán-Việt.
  - Prompt dịch thêm luật 8: giữ đúng mức nghĩa ở mọi lần nhắc.
  - SFX `keyboard_type` nhận thêm "đăng nhập".
- **9c452ee:** trong [DẪN], đại từ đứng sau dấu hai chấm là lời thuật của vai không tên, lint xưng hô không bắt lỗi. Có thêm test. SFX `papers_throw` nhận thêm "báo cáo" và "tài liệu".
- **b724a6e:** SFX `phone_vibrate` nhận thêm "gọi", `message_notify` nhận thêm "email".

## Cần chủ kênh quyết (report.md)
- Giới tính của 唐宇宁.
- Đề xuất tách 2 tập: tập 1 là cảnh 1–7, tập 2 là cảnh 8–14.
