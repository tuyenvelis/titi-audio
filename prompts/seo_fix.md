Sửa CÂU CHỮ các mục chữ đăng YouTube bị trượt kiểm. CHỈ sửa các mục trong danh sách lỗi (mỗi mục là MỘT câu); mỗi mục chỉ đổi
chỗ lỗi cho đúng, giữ giọng gợi tò mò, không lộ cú lật cuối, không thêm chi tiết kịch bản không có.

LỖI (id · [loại] chữ hiện tại · lỗi gì):
{{PROBLEMS}}

TIÊU ĐỀ GÓI MẶC ĐỊNH: {{TITLE}}
TÊN / VAI PHẢI GỌI ĐÚNG NHƯ TIÊU ĐỀ: {{ROLES}}
TỪ KHÓA CHÍNH: {{PRIMARY}} · TỪ KHÓA PHỤ: {{SECONDARY}}

BẢNG NHÂN VẬT (tên · vai · giới): {{PEOPLE}}

MÔ TẢ HIỆN TẠI (để giữ mạch, KHÔNG sửa câu nào ngoài danh sách lỗi):
{{DESC}}

CÁC CẢNH (BEAT · câu đầu):
{{BEATS}}

Luật từng loại mục:
- line1: MỘT câu tự nhiên gợi tò mò; có từ khóa chính nếu lỗi nêu thiếu; không gạch nối thêm cụm từ khóa, không lặp từ khóa.
- sumN: MỘT câu tóm tắt, không lộ twist, không câu hướng dẫn kênh; gọi nhân vật đúng chữ như tiêu đề; không viết câu khiến người
  đọc hiểu nhầm hai nhân vật là một; chen 1 từ khóa phụ nếu đọc tự nhiên, không nhồi.
- chN: một cụm 3–8 chữ nói rõ chuyện gì xảy ra trong cảnh N (ai – làm gì), dùng tên/vai đã Việt hóa; không câu móc, không câu bí
  ẩn, không trích thoại, không dấu hỏi/chấm than/ngoặc kép; chen từ khóa chính/phụ khi tự nhiên.

Trả JSON chỉ gồm ĐÚNG các id trong danh sách lỗi (trả id khác thì cả lần sửa bị hủy):
{"<id>": "<chữ đã sửa>", "changed": "<đã sửa gì>"}
