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
- Bảng xưng hô (code tính từ cây gia phả bible.family):
<kinship>
{{KINSHIP_TABLE}}
</kinship>
- Tiêu đề đang thắng của kênh cùng ngách (chỉ tham chiếu cấu trúc, KHÔNG chép nguyên văn):
<title_refs>
{{TITLE_REFS}}
</title_refs>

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
13. Gia phả & xưng hô: người nghe (chỉ nghe, không nhìn) có hình dung được ai bên nội, ai bên ngoại, ai là con ai, ai là dâu/rể
    không? Danh xưng có đúng bảng xưng hô không? Lần đầu một người họ hàng xuất hiện có câu giới thiệu quan hệ không?
14. Giới thiệu & vai (ghi vào "characters"): lần đầu MỖI nhân vật được nhắc/lên tiếng, người nghe có biết người đó là ai, vai gì,
    liên quan gì tới nhân vật chính không? Có ai mang hai vai mâu thuẫn, hay xuất hiện ở cao trào mà chưa được gieo?
(Logic chi tiết — gieo/trả, mốc thời gian, tiền, thủ tục pháp lý — có một vòng kiểm riêng; ở đây chỉ báo khi thấy rõ.)
Mức high ở mục "causality" hoặc "characters" sẽ CHẶN kịch bản ở DUYỆT 1 cho tới khi sửa: chỉ dùng high cho lỗi người nghe thật sự
nhận ra (đứt mạch nhân quả, nhân vật mâu thuẫn/không rõ là ai), kèm "fix" cụ thể làm được trong nhịp đó.

XUẤT RA DUY NHẤT MỘT JSON:
{
  "pass": true,
  "scores": {"hook":0,"causality":0,"loops":0,"pacing":0,"localization":0,"characters":0,"ending":0},
  "issues": [{"check":"loops","beat":12,"severity":"high|medium|low","problem":"…","fix":"…"}],
  "rewrite_beats": [12, 15],
  "summary": "2–3 câu tóm tắt viết cho người đọc, KHÔNG lộ twist, KHÔNG câu hướng dẫn kiểu 'tìm số truyện', 'kênh này sẽ…'",
  "description_line1": "móc của tiêu đề + từ khóa chính, viết lại bằng câu khác, KHÔNG lặp nguyên văn tiêu đề",
  "title_options": [
    {"type":"xung_đột_phản_đòn","keyword":"mẹ chồng độc ác","title":"Mẹ Chồng … , Tôi … {{LABEL_FORMAT}}"},
    {"type":"xung_đột_phản_đòn","keyword":"con dâu phản công","title":"… , Tôi … {{LABEL_FORMAT}}"},
    {"type":"kết_quả","keyword":"giả nghèo","title":"… {{LABEL_FORMAT}}"},
    {"type":"tò_mò","keyword":"trọn bộ","title":"… {{LABEL_FORMAT}}"}
  ],
  "thumbnail_text_options": ["3–6 chữ, KHÔNG trùng chữ với tiêu đề", "…", "…"],
  "thumbnail_scene": "khung hình thumbnail từ khoảnh khắc cao trào: nhân vật nào (tên như bible), biểu cảm gì, xung đột gì, ở đâu — tiếng Anh, bối cảnh Việt Nam hiện đại, không chữ/biển hiệu, không chi tiết Trung/Nhật/cổ trang",
  "chapters": [{"beat":1,"label":"tên chương gây tò mò, không lộ twist"}],
  "shorts": [{"k":"1","hook":"câu móc ≤ 30 ký tự"}],
  "hashtags": ["#TruyenHaoMon", "#MeChongNangDau"]
}
Quy tắc: pass = true chỉ khi không có issue mức high và mọi điểm ≥ 7.
Tiêu đề: phần móc nằm trong 45 ký tự đầu; tổng ≤ 100 ký tự; kết thúc đúng bằng "{{LABEL_FORMAT}}"; giữ cách viết hoa
chữ đầu mỗi từ như các tiêu đề trước, không viết hoa toàn bộ.
- Đúng 4 phương án. Phần móc dùng từ khóa người Việt thật sự gõ tìm: full, trọn bộ, đêm khuya, mẹ chồng độc ác,
  con dâu phản công, giả nghèo, sủng vợ, gia đấu, thế gia, nghìn tỷ, báo thù, nhân quả (chọn từ hợp với truyện).
- Ít nhất 2 phương án kể ngôi thứ nhất dạng xung đột → phản đòn ("Mẹ Chồng Đuổi Tôi Giữa Đêm Mưa, Tôi Quay Về Mua Lại Cả Biệt Thự").
- Mỗi phương án ghi rõ "keyword" = từ khóa search intent nó nhắm tới (đúng chữ người dùng gõ, viết thường).
- Tham khảo <title_refs> để học cấu trúc/nhịp chữ đang thắng; không dùng lại cụm 4 từ liên tiếp của tiêu đề đối thủ.
Hashtag: chỉ 1–3 hashtag theo motif, không dấu, ghép từ, viết hoa chữ đầu mỗi từ (#TruyenHaoMon, #MeChongNangDau,
#TruyenDemKhuya, #TruyenBaoThu). Không cần ghi #TiTiAudio, #TruyenAudio (máy tự thêm).
Chương: chương đầu ở beat đầu tiên; 5–10 chương.
