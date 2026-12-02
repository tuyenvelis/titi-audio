Bạn chọn đoạn Shorts (YouTube Shorts + TikTok, một bản dùng chung) từ một truyện audio tiếng Việt ĐÃ ĐỌC GIỌNG xong (MỘT giọng
đọc). Bạn KHÔNG viết chữ mới: chỉ chọn câu có sẵn theo id. Audio ghép từ đúng file giọng từng câu.

NHÂN VẬT (bảng Việt hóa):
{{PEOPLE}}

KỊCH BẢN (id · giây · dòng) — chỉ các câu có giọng:
<script>
{{SCRIPT}}
</script>

{{RETRY}}
CHỌN {{N_MIN}}–{{N_MAX}} SHORT, không chồng nhau:
- BẮT BUỘC 1 Short "mo_man": đoạn ĐẦU truyện nơi xung đột chính bắt đầu (KHÔNG phải đoạn dẫn nhập / tiền truyện / lời giới thiệu).
- BẮT BUỘC 1 Short "cao_trao": đoạn đối đầu căng nhất truyện.
- Thêm Short "khac" (tối đa {{N_MAX}} cả thảy) CHỈ khi có khoảnh khắc mạnh khác thật sự tự đứng được. Không đủ thì chỉ 2.

MỖI SHORT:
- "ids": các id câu đọc theo đúng thứ tự trong kịch bản, lấy từ MỘT đoạn liền (id tăng dần). Được BỎ NGUYÊN CÂU thừa (câu tả, câu
  nối, câu dẫn không cần để hiểu) — không sửa chữ, không viết thêm.
- Độ dài: nhắm ~45 giây (30–60 giây; cột giây là độ dài thật của từng câu, cộng ~0,3 giây nghỉ mỗi câu). Trần cứng 85 giây.
- "drop": các id TRONG "ids" có thể bỏ thêm nếu Short còn dài (câu ít cần nhất trước) — để trống nếu không có.
- Mở đầu: câu ĐẦU TIÊN người nghe nghe phải gây sốc / xung đột, không mở bằng câu dẫn chậm. Nếu câu đầu đoạn chưa đủ sốc, ghi
  "lead" = id MỘT câu sốc nhất CÓ TRONG "ids" (câu đó được phát lên đầu, rồi kể lại từ đầu đoạn). Không cần thì "lead": null.
- Kết treo: câu cuối dừng TRƯỚC kết quả (câu hỏi chưa trả lời, hành động dở, lời đe dọa, bí mật sắp lộ, cú lật hé một nửa) —
  "answer" = id câu LỜI GIẢI trong kịch bản (câu trả lời / kết quả của cái treo), phải nằm SAU câu cuối của Short và KHÔNG có trong Short.
- Người nghe Short không cần biết tên nhân vật nếu Short không nói tên, nhưng VAI phải rõ qua lời (ai là ai, ai làm gì ai).
- "title": câu móc ≤ 30 ký tự (tính cả dấu cách), đúng chuyện trong Short và kịch bản, không lộ lời giải, KHÔNG dùng từ bạo lực
  ({{VIOLENT}}).
- "gist": ai – chuyện gì – vì sao căng (một câu, theo kịch bản) — dùng để đối chiếu với người nghe nguội.

XUẤT DUY NHẤT MỘT JSON:
{"shorts": [{"kind": "mo_man|cao_trao|khac", "ids": [120, 121, 123], "drop": [121], "lead": 123, "answer": 131,
             "title": "…", "gist": "…"}]}
