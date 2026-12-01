Bạn gắn nhãn CẤU TRÚC cho toàn bộ phần truyện của một video truyện audio tiếng Việt (MỘT giọng đọc cho mọi nhân vật).
Dữ liệu là phụ đề TỰ ĐỘNG đã tách câu: mỗi dòng = `số_câu câu`. Phụ đề không có ngoặc kép, có thể sai chính tả.
Chỉ đo — không chép, không tóm tắt nội dung, không ghi tên hay chi tiết của truyện vào câu trả lời.

1. `cliff`: danh sách số câu là CÂU TREO trong toàn truyện — câu khiến người nghe muốn nghe tiếp vì mở ra điều chưa biết:
   câu hỏi bỏ lửng chưa được trả lời ngay; hứa hẹn/báo trước ("sau này mới biết…", "đó là sai lầm lớn nhất…"); lời đe dọa/thách thức
   chưa thực hiện; tiết lộ dở dang; câu kết đoạn để lại tình huống chưa giải quyết. KHÔNG tính câu hỏi trong thoại được trả lời ngay
   ở câu sau, câu cảm thán thường.
2. `labels`: CHỈ cho các câu trong khoảng {{RANGES}} (mọi câu trong các khoảng đó, mỗi câu một nhãn):
   - "N" = câu dẫn truyện (kể, tả, nội tâm không nói thành lời);
   - "T:truoc" = câu thoại mà người nói đã được báo ở câu dẫn ngay trước (vd kiểu "X nói:" rồi lời thoại), hoặc câu chứa cả phần
     báo người nói đứng trước lời thoại;
   - "T:sau" = câu thoại có phần báo người nói đứng SAU lời thoại (lời thoại …, X nói);
   - "T:goi" = câu thoại tự làm rõ người nói/người nghe nhờ gọi tên hoặc xưng hô ngay trong câu (vd gọi "mẹ", "anh", tên riêng);
   - "T:ngucanh" = câu thoại không có dấu hiệu nào, người nghe phải suy ra người nói từ luân phiên/ngữ cảnh;
   - "T:tiep" = câu thoại nối tiếp lượt nói của cùng người ở câu thoại ngay trước.
3. `beats`: mốc cấu trúc của cả truyện, mỗi mốc `{"idx": số câu, "kind": một trong {{BEATS}}}`. "xung đột chính" một lần;
   "leo thang" mỗi lần xung đột/sự chèn ép tăng nấc rõ; "đảo chiều" mỗi lần thế cờ lật; "cao trào" lần đối đầu lớn nhất;
   "giải quyết" khi xung đột chính được giải; "kết" câu bắt đầu đoạn kết.
4. `ending`: `{"kind": một trong "trừng phạt/vả mặt" | "đoàn viên/hạnh phúc" | "bài học/chiêm nghiệm" | "kết mở" | "bi kịch" | "khác",
   "has_lesson": có câu rút ra bài học không, "has_next_teaser": có nhắc truyện/phần sau không}`.

Chỉ xuất JSON đúng dạng:
{"cliff": [12, 40], "labels": {"100": "N", "101": "T:truoc"}, "beats": [{"idx": 30, "kind": "xung đột chính"}],
 "ending": {"kind": "…", "has_lesson": false, "has_next_teaser": false}}

CÁC CÂU:
{{SENTENCES}}
