Bạn chia phần ĐẦU một truyện audio tiếng Việt ĐÃ ĐỌC GIỌNG xong thành các Short (YouTube Shorts + TikTok, một bản dùng chung).
Mỗi Short là MỘT KHÚC TRUYỆN LIỀN: các câu liên tiếp đúng thứ tự kịch bản, không bỏ câu giữa, không kéo câu lên đầu, không lặp,
không cắt ghép tình tiết. Short 1 bắt đầu ở câu truyện đầu tiên; Short sau bắt đầu NGAY SAU câu cuối của Short trước. Bạn KHÔNG
viết chữ mới, chỉ chọn điểm cắt theo id.

NHÂN VẬT (bảng Việt hóa):
{{PEOPLE}}

KỊCH BẢN (id · giây · dòng) — chỉ các câu có giọng, đúng thứ tự:
<script>
{{SCRIPT}}
</script>

{{RETRY}}
VIỆC CẦN LÀM
1. "off_story": id các câu [DẪN] NGOÀI TRUYỆN — người đọc/tác giả nói với người nghe (giới thiệu, khen truyện, "nghe cho trọn",
   xin theo dõi, quảng cáo, nhắc tên kênh). Không có thì []. Câu móc mở đầu dựng từ tình tiết truyện KHÔNG phải ngoài truyện nhưng
   nằm trước câu truyện đầu tiên thì cũng không vào Short.
2. "first": id câu TRUYỆN đầu tiên (câu kể chuyện thật đầu tiên theo thứ tự thời gian kể — bỏ qua câu móc mở đầu và câu ngoài truyện).
3. "shorts": {{N_MIN}}–{{N_MAX}} Short nối tiếp nhau từ "first". Mỗi Short chỉ cần:
   - "end": id câu CUỐI của Short. Short đủ dài để trọn MỘT tình huống: mở – đẩy căng – treo. Tối đa {{MAX_S}} giây (cột giây là độ
     dài thật của từng câu, cộng ~0,3 giây nghỉ mỗi câu; quá một chút code tăng tốc đều tối đa ×{{MAX_SPEED}}). Không cần ngắn.
   - Câu cuối kết thúc một câu trọn vẹn và dừng NGAY TRƯỚC kết quả (câu hỏi chưa trả lời, hành động dở, lời đe dọa, bí mật sắp lộ,
     cú lật hé một nửa). "answer" = id câu LỜI GIẢI, phải là câu ĐẦU TIÊN ngay sau "end" (câu đó mở đầu Short kế tiếp).
   - "title": câu móc ≤ 30 ký tự (tính cả dấu cách), đúng chuyện trong Short và kịch bản, không lộ lời giải, KHÔNG dùng từ bạo lực
     ({{VIOLENT}}).
   - "gist": ai – chuyện gì – vì sao căng (một câu, theo kịch bản) — dùng để đối chiếu với người nghe nguội.
   Ưu tiên phần đầu truyện; không nhảy cóc; số Short theo số tình huống trọn vẹn, không cố đủ {{N_MAX}}.

XUẤT DUY NHẤT MỘT JSON:
{"off_story": [4, 5], "first": 7, "shorts": [{"end": 40, "answer": 41, "title": "…", "gist": "…"}]}
