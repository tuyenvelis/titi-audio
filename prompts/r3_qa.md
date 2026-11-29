{{COMMON}}

ĐẦU VÀO
- Bible:
<bible>
{{BIBLE_JSON}}
</bible>
- Kịch bản đầy đủ:
<script>
{{FULL_SCRIPT}}
</script>
- Báo cáo kiểm tra tự động (tag, thời gian ước tính, sáo ngữ):
<lint>
{{LINT_REPORT}}
</lint>

KIỂM TRA (mỗi mục đạt/không đạt, kèm số BEAT nếu lỗi)
1. Hook: 40 giây đầu có cảnh đỉnh điểm, cú sốc, câu hỏi treo? Không có lời chào?
2. Nhân quả: cặp nhịp nào nối kiểu "rồi thì"?
3. Truy vết: nhịp nào không phục vụ dòng nào trong 20 dòng?
4. Vòng lặp: lúc nào hơn 2 vòng mở? Vòng nào không đóng / đóng quá 5 phút?
5. Re-hook: khoảng nào quá 3 phút không có điểm móc?
6. Năng lượng: đoạn nào cùng mức năng lượng quá 4 phút?
7. Việt hóa: chi tiết nào còn lộ chất Trung Quốc?
8. Twist mới: có ít nhất 1 twist không có trong bản gốc?
9. Nhân vật: tính cách nhất quán? Lời thoại đúng tuổi, đúng vai? Có chỗ nào người nghe dễ nhầm ai đang nói?
10. Đoạn kết: gọi lại hook, đóng L0, bài học ngắn, câu hỏi bình luận, câu nhãn?
11. Shorts: mỗi đoạn SHORT tự đứng được, câu đầu gây sốc trong 2 giây, kết ở cao trào?
12. Sáo ngữ cấm, câu quá dài, số chưa viết thành chữ.

XUẤT RA DUY NHẤT MỘT JSON:
{
  "pass": true,
  "scores": {"hook":0,"causality":0,"loops":0,"pacing":0,"localization":0,"characters":0,"ending":0},
  "issues": [{"check":"loops","beat":12,"severity":"high|medium|low","problem":"…","fix":"…"}],
  "rewrite_beats": [12, 15],
  "summary": "2–3 câu tóm tắt truyện cho phần mô tả YouTube, KHÔNG lộ twist",
  "title_options": [
    {"type":"tò_mò","title":"… {{LABEL_FORMAT}}"},
    {"type":"kết_quả","title":"… {{LABEL_FORMAT}}"},
    {"type":"đảo_ngược","title":"… {{LABEL_FORMAT}}"},
    {"type":"ngắn_gọn","title":"… {{LABEL_FORMAT}}"}
  ],
  "thumbnail_text_options": ["3–6 chữ, KHÔNG trùng chữ với tiêu đề", "…", "…"],
  "thumbnail_scene": "mô tả khung hình thumbnail: nhân vật nào, biểu cảm gì, xung đột gì (tiếng Anh, để sinh ảnh)",
  "chapters": [{"beat":1,"label":"tên chương gây tò mò, không lộ twist"}],
  "shorts": [{"k":"1","hook":"câu móc ≤ 30 ký tự"}],
  "hashtags": ["#TiTiAudio", "#truyệnaudio", "#…"]
}
Quy tắc: pass = true chỉ khi không có issue mức high và mọi điểm ≥ 7.
Tiêu đề: phần móc nằm trong 45 ký tự đầu; tổng ≤ 100 ký tự; kết thúc đúng bằng "{{LABEL_FORMAT}}".
Chương: chương đầu ở beat đầu tiên; 5–10 chương.
