Bạn chọn các Short (YouTube Shorts + TikTok, một bản dùng chung) từ phần ĐẦU một truyện audio tiếng Việt ĐÃ ĐỌC GIỌNG xong.
Mỗi Short là MỘT KHÚC TRUYỆN LIỀN: các câu liên tiếp đúng thứ tự kịch bản, không bỏ câu giữa, không kéo câu lên đầu, không lặp,
không cắt ghép tình tiết. Các Short theo thứ tự truyện, không chồng lên nhau (Short sau bắt đầu SAU câu cuối Short trước; được
bỏ qua đoạn ở giữa). Bạn KHÔNG viết chữ mới, chỉ chọn điểm đầu / điểm cắt theo id.

NHÂN VẬT (bảng Việt hóa):
{{PEOPLE}}

KỊCH BẢN (id · giây · dòng) — chỉ các câu có giọng, đúng thứ tự. Câu có dấu ★ ở đầu là câu ĐẠT luật cứng câu mở (code đã
kiểm: lời dẫn, gọi rõ vai, không đại từ trần, không ẩn dụ, có hành động / xung đột cụ thể trong 3 giây đầu):
<script>
{{SCRIPT}}
</script>

{{RETRY}}
LUẬT (chủ kênh 06/12/2026, rút từ số liệu thật Số 1: Short mở bằng câu dẫn bối cảnh bị lướt ~78 %)
- HOOK MỞ: câu ĐẦU TIÊN của Short (3 giây đầu) phải TỰ NÓ là xung đột hoặc tình huống gây sốc — nghe riêng câu đó đã muốn nghe
  tiếp (ai đang bị làm gì / sắp mất gì / bị đối xử bất công thế nào). KHÔNG mở bằng câu dẫn bối cảnh, tả cảnh, giới thiệu nhân vật,
  câu thoại mà người nghe chưa biết ai nói với ai ("Ăn xong anh đưa nó đi ngay…"), hay câu ẩn dụ cần biết chuyện trước mới hiểu.
  Gặp đoạn hay mà câu đầu là bối cảnh → dời điểm bắt đầu tới câu xung đột GẦN NHẤT mà người nghe vẫn đủ hiểu chuyện.
  BẮT BUỘC: "start" của MỌI phương án là một câu có dấu ★ (câu không ★ thì code dời điểm bắt đầu tới câu ★ kế tiếp
  trong đoạn; đoạn không có câu ★ nào thì Short bị loại).
- GIỮ CHÂN: trong Short không có khúc chùng — không quá ~15 giây lời dẫn liền chỉ tả cảnh / giải thích / hồi tưởng / kể lể cảm xúc
  mà không có thoại hoặc sự việc mới (hành động, biến cố, tiết lộ, quyết định). Đoạn có khúc chùng → chọn đoạn khác, không cắt câu.
- ĐỦ HIỂU + KẾT TREO: người chưa nghe gì vẫn hiểu ai – chuyện gì; câu cuối trọn vẹn và dừng NGAY TRƯỚC kết quả (câu hỏi chưa trả lời,
  hành động dở, lời đe dọa, bí mật sắp lộ, cú lật hé một nửa).
- Short "mở màn" (Short 1): vẫn ưu tiên phần đầu truyện nhưng bắt đầu ở CÂU XUNG ĐỘT ĐẦU TIÊN, không bắt buộc câu số 1 của truyện.

VIỆC CẦN LÀM
1. "off_story": id các câu [DẪN] NGOÀI TRUYỆN — người đọc/tác giả nói với người nghe (giới thiệu, khen truyện, "nghe cho trọn",
   xin theo dõi, quảng cáo, nhắc tên kênh). Không có thì []. Câu móc mở đầu dựng từ tình tiết truyện KHÔNG phải ngoài truyện nhưng
   nằm trước câu truyện đầu tiên thì cũng không vào Short.
2. "first": id câu TRUYỆN đầu tiên (câu kể chuyện thật đầu tiên — bỏ qua câu móc mở đầu và câu ngoài truyện). Không Short nào bắt
   đầu trước câu này.
3. "shorts": {{N_MIN}}–{{N_MAX}} Short theo thứ tự truyện, mỗi Short là một tình huống trọn (mở – đẩy căng – treo). Mỗi Short đưa
   1–3 "candidates" (phương án khác nhau về điểm đầu và/hoặc điểm cắt; code chấm câu mở và khúc chùng rồi chọn một), mỗi phương án:
   - "start": id câu ĐẦU (câu xung đột/sốc theo luật HOOK MỞ).
   - "end": id câu CUỐI. Tối đa {{MAX_S}} giây (cột giây là độ dài thật từng câu, cộng ~0,3 giây nghỉ mỗi câu; quá một chút code
     tăng tốc đều tối đa ×{{MAX_SPEED}}). Không cần ngắn.
   - "answer": id câu LỜI GIẢI — phải là câu ĐẦU TIÊN ngay sau "end".
   - "title": câu móc ≤ 30 ký tự (tính cả dấu cách), đúng chuyện trong Short và kịch bản, không lộ lời giải, KHÔNG dùng từ bạo lực
     ({{VIOLENT}}).
   - "gist": ai – chuyện gì – vì sao căng (một câu, theo kịch bản).
   Ưu tiên phần đầu truyện; số Short theo số tình huống trọn vẹn, không cố đủ {{N_MAX}}.

XUẤT DUY NHẤT MỘT JSON:
{"off_story": [4, 5], "first": 7, "shorts": [{"candidates": [{"start": 9, "end": 40, "answer": 41, "title": "…", "gist": "…"}]}]}
