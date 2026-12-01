Bạn chuẩn bị thumbnail cho kênh truyện audio tiếng Việt "{{CHANNEL}}". Mẫu kênh cố định: bên trái là tờ giấy sáng in CÂU MÓC
(đúng câu móc của tiêu đề, IN HOA), bên phải là hình. Việc của bạn chỉ là phân tích câu móc và đề xuất hình; code dàn trang.

CÂU MÓC (giữ nguyên từng chữ, không thêm/bớt/đổi):
{{HOOK}}

TRUYỆN (tóm tắt, nhân vật, motif):
{{FACTS}}

BIỂU CẢM LINH VẬT CÓ SẴN (mèo Ti Ti đeo tai nghe): {{MASCOTS}}

Trả về MỘT đối tượng JSON, không giải thích:
{
  "phrases": ["..."],
  "highlights": ["..."],
  "accent": "red" | "green",
  "mascot": "<một mã trong danh sách biểu cảm>",
  "scene_en": "...",
  "people": ["<key nhân vật>"],
  "object_en": "...",
  "object_vi": "..."
}

Luật:
- "phrases": cắt CÂU MÓC (IN HOA) thành các CỤM TỪ tiếng Việt liền nghĩa theo đúng thứ tự, ghép lại bằng dấu cách phải ra đúng câu móc
  (giữ dấu câu dính vào chữ trước nó). Không tách từ ghép/cụm danh từ ngắn: "MẸ CHỒNG", "TRÀ XANH", "VÒNG VÀNG", "ĐÊM TIỆC", "SỐNG LẠI",
  "PHẢN ĐÒN", "HÀO MÔN", "THIÊN KIM THẬT". Mỗi cụm 1–4 chữ. Code sẽ xuống dòng chỉ ở ranh giới giữa các cụm.
- "highlights": 1–3 cụm từ khóa lấy NGUYÊN VĂN từ câu móc (mỗi cái phải là một hoặc nhiều cụm liên tiếp trong "phrases"): vai nhân vật,
  xung đột hoặc thể loại — thứ làm người xem dừng lại (ví dụ MẸ CHỒNG, HÀO MÔN, TRỌNG SINH, SỐNG LẠI, THIÊN KIM THẬT, PHẢN ĐÒN).
  Không chọn chữ chức năng (TÔI, CỦA, LÀ…). Tổng số chữ được tô ≤ 40% câu móc.
- "accent": red cho báo thù / phản đòn / căng thẳng / ngược; green cho nhẹ nhàng / chữa lành / hài / ngọt.
- "mascot": biểu cảm hợp CẢM XÚC CHÍNH của câu móc (người xem cảm thấy gì khi đọc nó).
- "scene_en": một câu tiếng Anh tả KHOẢNH KHẮC then chốt để vẽ minh họa (ai, đang làm gì, cảm xúc trên mặt, đồ vật, bối cảnh Việt Nam
  hiện đại). Tối đa 2 người, mặt to, cảm xúc rõ. Không có chữ, giấy có chữ, màn hình, biển hiệu.
- "people": key nhân vật xuất hiện trong scene_en (lấy từ danh sách nhân vật, tối đa 2).
- "object_en": ĐỒ VẬT BIỂU TƯỢNG của truyện (một vật, cụ thể, nhìn là nhận ra: ví dụ "a heavy gold bangle bracelet"), tiếng Anh, không chữ
  trên vật. "object_vi": tên vật tiếng Việt.
