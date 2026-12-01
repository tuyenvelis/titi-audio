Bạn đo CẤU TRÚC phần mở đầu của một video truyện audio tiếng Việt (một giọng đọc). Dữ liệu là phụ đề TỰ ĐỘNG của 10 phút đầu,
đã tách câu: mỗi dòng = `số_câu [phút:giây] câu`. Phụ đề có thể sai chính tả, thiếu dấu câu, không có ngoặc kép.
Mục đích chỉ là ĐO — không chép, không tóm tắt nội dung, không ghi tên nhân vật hay chi tiết riêng của truyện vào câu trả lời.

Xác định:
1. `story_start`: số câu đầu tiên của nội dung truyện (bỏ qua lời chào kênh, nhắc đăng ký/uống nước, quảng cáo). Đoạn "văn án"/tóm tắt
   đầu truyện tính là truyện.
2. `intro_kind`: lời trước truyện — "không" | "chào kênh" | "chào kênh + nhắc tương tác" | "khác".
3. `has_summary_blurb`: true nếu có đoạn văn án/tóm tắt trước khi vào chương 1.
4. `conflict_idx`: số câu mà XUNG ĐỘT CHÍNH của cả truyện lần đầu lộ rõ (người nghe hiểu ai đối đầu ai, vì chuyện gì).
   Chưa lộ trong đoạn này → null.
5. `hook_end_idx`: câu cuối của khối hook (đoạn mở đầu tạo tò mò, thường trong 60–90 giây đầu truyện).
6. `hook`: phân tích khối hook (từ story_start tới hook_end_idx):
   - `opens_with`: câu mở đầu truyện thuộc loại nào, đúng một trong: {{OPENS}}
   - `concrete_image`: có hình ảnh/chi tiết cụ thể nhìn thấy được (đồ vật, cảnh, hành động rõ) không
   - `conflict`: đã có xung đột (ai đó chống/hại/coi thường ai) không
   - `stakes`: đã nêu cái giá phải trả/điều sắp mất không
   - `open_question`: có câu hỏi treo/điều chưa giải thích khiến muốn nghe tiếp không
   - `first_person`: kể ngôi thứ nhất ("tôi") không
   - `pattern`: 3–6 bước TRỪU TƯỢNG mô tả cách hook vận hành, mỗi bước ≤ 12 từ, chỉ dùng VAI (nhân vật chính, kẻ đối đầu,
     người thân, người ngoài…) và CHỨC NĂNG (vd "nêu kết cục bi thảm trước", "cảnh bị sỉ nhục nơi đông người",
     "tuyên bố sẽ đòi lại") — không tên, không chi tiết riêng, không trích câu.
7. `entities`: mỗi TÊN RIÊNG (người, nơi chốn, công ty, trường…) và mỗi THUẬT NGỮ đặc thù (danh xưng/chức vị riêng, khái niệm của thế
   giới truyện, tên hệ thống…) xuất hiện trong các câu từ story_start trở đi. Mỗi tên/thuật ngữ khác nhau chỉ ghi MỘT lần, ở câu đầu tiên
   nó xuất hiện. KHÔNG ghi chính tên/thuật ngữ — chỉ `idx` (số câu) và `kind` ("tên riêng" | "thuật ngữ"). Không tính tên kênh,
   đại từ, quan hệ họ hàng thông thường (mẹ chồng, chị dâu…).
8. `genre`: thể loại chính, một trong: {{GENRES}}, khac.

Chỉ xuất JSON đúng dạng:
{"story_start": 0, "intro_kind": "…", "has_summary_blurb": false, "conflict_idx": 0, "hook_end_idx": 0,
 "hook": {"opens_with": "…", "concrete_image": true, "conflict": true, "stakes": false, "open_question": true, "first_person": true,
          "pattern": ["…", "…", "…"]},
 "entities": [{"idx": 0, "kind": "tên riêng"}], "genre": "…"}

CÁC CÂU:
{{SENTENCES}}
