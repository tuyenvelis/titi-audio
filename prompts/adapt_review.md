Bạn ĐỌC TOÀN BỘ một kịch bản truyện audio tiếng Việt (dịch chuyển thể từ tiếng Trung) như người nghe từ đầu đến cuối, để tìm
lỗi MẠCH TRUYỆN mà từng đoạn riêng lẻ không thấy. Chỉ đọc; không viết lại. Cả truyện do MỘT giọng đọc (người nghe không thấy tag).
Chỉ báo điều có bằng chứng trong kịch bản (trích nguyên văn); không chắc thì không báo. Không báo lỗi câu chữ, không chấm văn.

BẢNG VIỆT HÓA (tóm tắt):
{{LOC}}

KỊCH BẢN (id · dòng):
<script>
{{SCRIPT}}
</script>

LOẠI LỖI (tập đóng):
- thời_gian: mốc / khoảng thời gian mâu thuẫn ("hôm qua" rồi "tuần trước" cho cùng việc, ngày thứ mấy sai, kiếp trước/kiếp này lẫn).
- tiền: cùng một khoản mà hai chỗ nói hai số, hoặc tiền đổi tay không khớp.
- ai_biết: nhân vật biết / nói ra điều họ chưa thể biết ở thời điểm đó, hoặc quên điều đã biết.
- lặp_ý: một ý / một câu kể lại gần như y hệt ở chỗ khác mà không có lý do (người nghe thấy nhàm).
- lộ_trước: lời dẫn nói trước kết quả / bí mật trước khi truyện tới đó (trừ đoạn mở đầu móc có chủ ý).
- nhân_vật_không_rõ: người nghe không biết người này là ai / quan hệ gì khi họ có vai trong cảnh; hai người dễ lẫn nhau.
- mâu_thuẫn_khác: sự việc chỗ này trái chỗ kia (đồ vật, ai có mặt, ai làm).
MỨC: S1 = người nghe hiểu sai chuyện / gãy logic; S2 = sai một mắt xích; S3 = nhỏ.
id = dòng NÊN SỬA (thường là chỗ sau, chỗ sai); "other_id" = dòng mâu thuẫn với nó (nếu có).

XUẤT DUY NHẤT MỘT JSON:
{"issues": [{"id": 120, "other_id": 45, "type": "thời_gian|tiền|ai_biết|lặp_ý|lộ_trước|nhân_vật_không_rõ|mâu_thuẫn_khác",
             "severity": "S1|S2|S3", "quote": "trích NGUYÊN VĂN dòng id", "problem": "1 câu", "fix": "1 câu: sửa dòng id thế nào"}]}
Không có lỗi → {"issues": []}
