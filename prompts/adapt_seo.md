Bạn viết phần SEO cho một truyện audio tiếng Việt đã chuyển thể xong (kênh {{CHANNEL}}). Chỉ dùng người/vật/sự việc CÓ trong
CONTENT FACTS và kịch bản; không bịa, không lộ cú lật cuối.

CONTENT FACTS:
<facts>
{{FACTS}}
</facts>

CÁC CẢNH (BEAT · câu đầu):
<beats>
{{BEATS}}
</beats>

ĐOẠN SHORTS (k · câu đầu):
<shorts>
{{SHORTS}}
</shorts>

THAM CHIẾU TIÊU ĐỀ ĐANG THẮNG (chỉ học cấu trúc/nhịp chữ/từ khóa; không chép, không dùng lại cụm 4 từ liên tiếp):
<title_refs>
{{TITLE_REFS}}
</title_refs>

XUẤT DUY NHẤT MỘT JSON:
{"summary": "2–3 câu tóm tắt cho người đọc, KHÔNG lộ twist, KHÔNG câu hướng dẫn kiểu 'tìm số truyện', 'kênh này sẽ…'",
 "description_line1": "móc của tiêu đề + từ khóa chính, câu khác tiêu đề",
 "title_options": [{"type": "xung_đột_phản_đòn|kết_quả|tò_mò", "keyword": "từ khóa người Việt gõ tìm, viết thường",
                    "title": "… {{LABEL_FORMAT}}"}],
 "thumbnail_text_options": ["3–6 chữ", "…", "…"],
 "thumbnail_scene": "khoảnh khắc cao trào bằng tiếng Anh: nhân vật nào (key), biểu cảm, xung đột, ở đâu — Việt Nam hiện đại, không chữ",
 "chapters": [{"beat": 1, "label": "tên chương gây tò mò, không lộ twist"}],
 "shorts": [{"k": "1", "hook": "câu móc ≤ 30 ký tự"}],
 "hashtags": ["#…"]}

QUY TẮC
- Đúng 4 tiêu đề; phần móc nằm trong 45 ký tự đầu; tổng ≤ 100 ký tự; kết thúc ĐÚNG bằng "{{LABEL_FORMAT}}"; viết hoa chữ đầu mỗi
  từ, không viết hoa toàn bộ. Ít nhất 2 tiêu đề kể ngôi thứ nhất dạng xung đột → phản đòn. Từ khóa search intent người Việt thật
  sự gõ (full, trọn bộ, đêm khuya, báo thù, trọng sinh, công sở, sếp, đồng nghiệp, giả nghèo, nhân quả… — chọn cái hợp truyện).
- Hashtag 1–3 theo motif, không dấu, viết hoa chữ đầu mỗi từ (không cần #TiTiAudio #TruyenAudio).
- Chương: chương đầu ở BEAT đầu tiên; 5–10 chương; "beat" là số trong danh sách BEAT.
- Shorts: một mục cho mỗi k trong danh sách đoạn Shorts.
