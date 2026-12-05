Bạn chuẩn bị thumbnail cho kênh truyện audio tiếng Việt "{{CHANNEL}}". Mẫu kênh cố định: bên trái là tờ giấy sáng in CÂU MÓC
(đúng câu móc của tiêu đề, IN HOA), bên phải là hình. Việc của bạn chỉ là phân tích câu móc và đề xuất hình; code dàn trang và kiểm.

CÂU MÓC (giữ nguyên từng chữ, không thêm/bớt/đổi):
{{HOOK}}

TRUYỆN (tóm tắt, nhân vật, motif):
{{FACTS}}

BIỂU CẢM LINH VẬT CÓ SẴN (mèo Ti Ti đeo tai nghe): {{MASCOTS}}

Trả về MỘT đối tượng JSON, không giải thích:
{
  "phrases": ["..."],
  "highlights": ["..."],
  "mascot": "<một mã trong danh sách biểu cảm>",
  "mascot_reason": "..."
}

Luật:
- "phrases": cắt CÂU MÓC (IN HOA) thành các CỤM NGHĨA tiếng Việt theo đúng thứ tự; ghép lại bằng dấu cách phải ra đúng câu móc (dấu câu
  dính chữ trước nó). Không tách cụm danh từ, cụm động từ, từ ghép; từ phủ định/mức độ (KHÔNG, CHƯA, CHẲNG, ĐỪNG, RẤT, QUÁ…) dính với
  từ nó bổ nghĩa. Mỗi cụm 1–5 chữ. Code chỉ xuống dòng ở ranh giới giữa các cụm, nên ranh giới cụm phải là chỗ xuống dòng đọc
  tự nhiên: động từ dính tân ngữ ("NHẬN 500 TRIỆU", không "NHẬN" | "500 TRIỆU"); từ nối (ĐẾN KHI, VÌ, ĐỂ, RỒI, MÀ…) dính vế
  sau nó ("ĐẾN KHI NHẬN 500 TRIỆU"); danh từ dính định ngữ ("VỢ THỰC VẬT", "TIẾNG LÒNG CÔ ẤY"); cụm sẽ tô đỏ nằm trọn trong một cụm.
- "highlights": tối đa 2 CỤM TRỌN NGHĨA lấy NGUYÊN VĂN từ câu móc để tô đỏ. Ưu tiên: từ khóa thể loại → chi tiết gây sốc cụ thể →
  cụm phản đòn của nhân vật chính. Không bao giờ tách phủ định hay từ mức độ khỏi cụm ("KHÔNG NHỊN NỮA" đúng, "NHỊN NỮA" sai).
  Phép thử: chỉ đọc các cụm đỏ ghép lại phải cùng nghĩa với câu móc, không ngược nghĩa, không vô nghĩa. Không tô chữ chức năng.
- "mascot": biểu cảm hợp CẢM XÚC CHÍNH của câu móc (người xem cảm thấy gì khi đọc nó); "mascot_reason": một câu vì sao.
