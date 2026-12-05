Sửa CÂU CHỮ các mục chữ đăng YouTube bị trượt kiểm. CHỈ sửa các mục trong danh sách lỗi (mỗi mục là MỘT câu); mỗi mục chỉ đổi
chỗ lỗi cho đúng, giữ giọng gợi tò mò, không lộ cú lật cuối, không thêm chi tiết kịch bản không có.

LỖI (id · [loại] chữ hiện tại · lỗi gì):
{{PROBLEMS}}

TIÊU ĐỀ GÓI MẶC ĐỊNH: {{TITLE}}
TÊN / VAI PHẢI GỌI ĐÚNG CHỮ NHƯ TIÊU ĐỀ (toàn bộ mô tả phải có đủ): {{ROLES}}
TỪ KHÓA CHÍNH: {{PRIMARY}} · TỪ KHÓA PHỤ: {{SECONDARY}}

BẢNG NHÂN VẬT (tên · vai · giới): {{PEOPLE}}

MÔ TẢ HIỆN TẠI (để giữ mạch, KHÔNG sửa câu nào ngoài danh sách lỗi):
{{DESC}}

CÁC CẢNH (BEAT · câu đầu):
{{BEATS}}

KỊCH BẢN (nguồn sự thật duy nhất — mọi chi tiết thêm vào câu sửa: ai, ở đâu, lúc nào, gặp ai, làm gì phải đúng như ở đây; chèn
tên / vai / từ khóa mà không chắc ngữ cảnh thì chèn vào chỗ không tạo thêm sự việc):
{{SCRIPT}}

Luật từng loại mục:
- line1: MỘT câu tự nhiên gợi tò mò, đúng kịch bản. Thiếu từ khóa chính thì đưa nó vào như một cụm của câu (vd mở câu "Truyện
  hào môn về …", hoặc "… trong một truyện hào môn …") — KHÔNG nối đuôi cụm từ khóa, không lặp một từ hai lần.
- sumN: MỘT câu tóm tắt, không lộ twist, không câu hướng dẫn kênh; chen 1 từ khóa phụ nếu đọc tự nhiên, không nhồi.
- line1 và sumN: gọi nhân vật đúng chữ như tiêu đề; mỗi vai một người rõ ràng — khi hai người dễ lẫn (vd cậu ấm thật và người giả
  làm cậu ấm), gọi kèm tên để người đọc không hiểu nhầm hai nhân vật là một.
- chN: TỐI ĐA 8 tiếng, tối thiểu 3 (đếm từng tiếng cách nhau bởi dấu cách). Nói một việc chính xảy ra trong cảnh N theo mẫu
  "ai + làm gì" (vd "Thần y cứu cô tiểu thư"), dùng tên/vai đã Việt hóa; không câu móc, không câu bí ẩn, không trích thoại, không
  dấu hỏi/chấm than/ngoặc kép/dấu phẩy nối hai việc; chen từ khóa khi tự nhiên.

Trả JSON chỉ gồm ĐÚNG các id trong danh sách lỗi (trả id khác thì cả lần sửa bị hủy):
{"<id>": "<chữ đã sửa>", "changed": "<đã sửa gì>"}
