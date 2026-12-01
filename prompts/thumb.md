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
  "mascot_reason": "...",
  "scene_en": "...",
  "people": ["<key nhân vật>"]
}

Luật:
- "phrases": cắt CÂU MÓC (IN HOA) thành các CỤM NGHĨA tiếng Việt theo đúng thứ tự; ghép lại bằng dấu cách phải ra đúng câu móc (dấu câu
  dính chữ trước nó). Không tách cụm danh từ, cụm động từ, từ ghép; từ phủ định/mức độ (KHÔNG, CHƯA, CHẲNG, ĐỪNG, RẤT, QUÁ…) dính với
  từ nó bổ nghĩa. Mỗi cụm 1–4 chữ. Code chỉ xuống dòng ở ranh giới giữa các cụm.
- "highlights": tối đa 2 CỤM TRỌN NGHĨA lấy NGUYÊN VĂN từ câu móc để tô đỏ. Ưu tiên: từ khóa thể loại → chi tiết gây sốc cụ thể →
  cụm phản đòn của nhân vật chính. Không bao giờ tách phủ định hay từ mức độ khỏi cụm ("KHÔNG NHỊN NỮA" đúng, "NHỊN NỮA" sai).
  Phép thử: chỉ đọc các cụm đỏ ghép lại phải cùng nghĩa với câu móc, không ngược nghĩa, không vô nghĩa. Không tô chữ chức năng.
- "mascot": biểu cảm hợp CẢM XÚC CHÍNH của câu móc (người xem cảm thấy gì khi đọc nó); "mascot_reason": một câu vì sao.
- "scene_en": một câu tiếng Anh tả khoảnh khắc then chốt để vẽ minh họa: ưu tiên cảm xúc của NHÂN VẬT CHÍNH (mặt to, cảm xúc rõ) hoặc
  khoảnh khắc ĐỐI MẶT rõ ràng giữa hai người (cả hai mặt thấy rõ). Không tiếp xúc cơ thể dễ hiểu sai (nắm tay, giữ cổ tay, kéo,
  đẩy). Bối cảnh Việt Nam hiện đại. Không chữ, giấy có chữ, màn hình, biển hiệu. Tối đa 2 người.
- "people": key nhân vật xuất hiện trong scene_en (lấy từ danh sách nhân vật, tối đa 2).
