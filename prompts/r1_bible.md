{{COMMON}}

ĐẦU VÀO
- Truyện gốc:
<source>
{{SOURCE_TEXT}}
</source>
- Độ dài mục tiêu: {{TARGET_MINUTES}} phút (khoảng {{TARGET_SYLLABLES}} âm tiết)
- Motif đã dùng gần đây (tránh lặp): {{RECENT_MOTIFS}}
- Mã cảnh được dùng: {{SCENE_CODES}}
- Nguyên mẫu nhân vật (archetype): {{ARCHETYPES}}
- Giọng (voice): {{VOICE_SLOTS}}

LÀM THEO ĐÚNG THỨ TỰ
1. 5 DÒNG CỦA BẢN GỐC (Hoàn cảnh / Khao khát / Xung đột / Bước ngoặt / Kết quả), mỗi dòng 1 câu cụ thể.
2. BẢN ĐỒ NHỊP BẢN GỐC: 20–30 nhịp, mỗi nhịp ghi vị trí %, CHỨC NĂNG cảm xúc, mức năng lượng. Không chép sự kiện cụ thể.
3. 5 DÒNG BẢN VIỆT với nhân vật, bối cảnh Việt. Kết quả khác Hoàn cảnh rõ rệt.
4. 20 DÒNG BẢN VIỆT, chia 5–7 phần, mỗi dòng gắn nhãn D1–D5. Các dòng nối nhau bằng "nhưng" hoặc "vì vậy", KHÔNG BAO GIỜ "rồi thì".
5. NHÂN VẬT: tối đa 2 nam + 2 nữ thoại nhiều. Mỗi nhân vật: key (một từ không dấu cách, vd "Lan", "bà_Hồng"), tên đầy đủ, tuổi, vai,
   tính cách 1 câu, cách nói 1 câu, archetype (chọn trong danh sách), voice (chọn trong danh sách, đúng giới và tuổi),
   appearance = NGOẠI HÌNH để họa sĩ vẽ nhất quán suốt truyện, viết bằng TIẾNG ANH, cụ thể: tuổi nhìn thấy, dáng người,
   kiểu tóc + màu, trang phục đặc trưng (màu, chất liệu, phụ kiện cố định), nét mặt đặc trưng. Người Việt, bối cảnh Việt.
   Người từ 45 tuổi: ghi rõ dấu tuổi nhìn thấy ("grey hair", "wrinkles", "age spots"…), không chỉ ghi con số. Trang phục Việt
   hiện đại (sơ mi, áo bà ba, áo dài…); áo dài ghi "Vietnamese ao dai"; tránh mô tả gợi kimono/sườn xám/hán phục.
6. VÒNG LẶP MỞ: id, câu hỏi, phút mở, phút đóng. Tối đa 2 vòng mở cùng lúc (không tính L0); mỗi vòng đóng trong 3–5 phút;
   L0 = vòng lớn nhất, mở ở hook, đóng ở cuối.
7. KẾ HOẠCH NHỊP BẢN VIỆT: ánh xạ từng nhịp bản gốc sang nhịp Việt (giữ vị trí %, giữ chức năng, sự kiện MỚI hoàn toàn).
   Đánh dấu: twist mới; re-hook (không cách nhau quá 3 phút); AD_BREAK (chỗ chuyển cảnh, cách nhau 6–10 phút);
   3–5 ứng viên Shorts (cao trào tự đứng được); mã cảnh (scene) cho mỗi nhịp.
8. CẢNH (scenes): mỗi mã cảnh mà các nhịp dùng → "look" = cách cảnh đó hiện ra TRONG TRUYỆN NÀY, viết bằng TIẾNG ANH:
   địa điểm cụ thể, thời điểm trong ngày, thời tiết, ánh sáng, 2–3 chi tiết đặc trưng (đồ vật, màu, chất liệu). Bối cảnh Việt.
   KHÔNG đưa vào look thứ có chữ (câu đối, hoành phi, thư pháp, lịch, biển hiệu, băng rôn, sách báo) và đèn lồng kiểu Trung/Nhật:
   ảnh sinh sẽ vẽ chữ giả. Bàn thờ thì ghi "ancestral altar with framed photo, incense and fruit".
9. HOOK: chọn khoảnh khắc kịch tính nhất (thường ở 60–80% truyện) để kể trước: thả vào cảnh đỉnh điểm (0–8s) → cú sốc (8–20s)
   → câu hỏi treo mở L0 (20–40s) → câu chuyển "Mọi chuyện bắt đầu từ…".

XUẤT RA DUY NHẤT MỘT JSON hợp lệ (không markdown, không giải thích):
{
  "logline": "…",
  "target_minutes": {{TARGET_MINUTES}},
  "source_five_lines": {"situation":"…","desire":"…","conflict":"…","change":"…","result":"…"},
  "source_beats": [{"n":1,"pos_pct":0,"function":"…","energy":"CAO|VỪA|TRẦM|TĂNG"}],
  "five_lines": {"situation":"…","desire":"…","conflict":"…","change":"…","result":"…"},
  "twenty_lines": [{"id":"T01","line":"D1","part":1,"text":"…","link":"mở đầu|nhưng|vì vậy"}],
  "characters": [{"key":"Lan","name":"Nguyễn Ngọc Lan","age":27,"role":"con dâu","personality":"…","speech":"…","archetype":"con_dau_que","voice":"NỮ_trẻ",
                  "appearance":"slender Vietnamese woman, 27, shoulder-length black hair tied low, plain cream cotton blouse, small silver earrings, gentle tired eyes"}],
  "scenes": [{"code":"villa_living","look":"vast villa living room in Saigon at night, rain streaking the tall windows, cold white chandelier light, black marble floor, ancestral altar in the corner"}],
  "loops": [{"id":"L0","question":"…","open_min":0.5,"close_min":38}],
  "beats": [{"n":1,"pos_pct":0,"source_n":1,"function":"…","event":"…","energy":"CAO","twenty_line":"T01","scene":"villa_living",
             "new_twist":false,"rehook":false,"ad_break":false,"short_candidate":false}],
  "hook": {"peak_moment_beat":17,"step1":"…","step2":"…","step3":"…","bridge":"Mọi chuyện bắt đầu từ…"},
  "parts": [{"part":1,"title":"…","beats":[1,2,3,4],"target_min":6}],
  "motif_tags": ["giả_nghèo","con_dâu_quê","di_chúc"],
  "title_seed": "nỗi oan + mốc thời gian + kết quả gây tò mò"
}
