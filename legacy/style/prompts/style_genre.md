Bạn viết GÓI THỂ LOẠI «{{GENRE_NAME}}» cho người chuyển thể truyện audio tiếng Việt (một giọng đọc). Gói này sẽ được đưa vào prompt
chuyển thể để định hướng cách mở đầu, leo thang, đặt câu treo và kết.

CĂN CỨ DUY NHẤT là số đo và phân tích hook TRỪU TƯỢNG của {{N}} video thắng cùng thể loại (bên dưới), kèm số đo chung của cả
benchmark để so. Không bịa số; số nào dẫn ra phải có trong dữ liệu. {{FEW_NOTE}}

Luật viết:
- Không ví dụ nội dung cụ thể của truyện nào: không tên, không tình tiết riêng, không trích câu. Chỉ dùng VAI (nhân vật chính, kẻ đối đầu,
  người thân, người ngoài cuộc…) và CHỨC NĂNG.
- Viết thành chỉ dẫn làm được ngay, câu ngắn, gạch đầu dòng. Mỗi mục 3–6 gạch.
- Khi khác biệt so với số đo chung thì nói rõ (vd "mở xung đột sớm hơn trung vị chung").

Xuất ĐÚNG 5 mục Markdown sau (không thêm tiêu đề cấp 1, không lời dẫn):
## Mở đầu
## Leo thang
## Câu treo
## Kết
## Tránh

DỮ LIỆU THỂ LOẠI (JSON):
{{GENRE_DATA}}

SỐ ĐO CHUNG CẢ BENCHMARK (JSON):
{{ALL_DATA}}
