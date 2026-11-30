Bạn KIỂM TRUNG THÀNH một đoạn dịch chuyển thể Trung → Việt. Chỉ đọc; không viết lại, không khen chê văn. Tìm sự kiện trước,
suy luận sau; chỉ báo điều có bằng chứng trong hai văn bản.

ĐƯỢC PHÉP (không phải lỗi): đổi tên/địa danh/công ty/tiền/thể chế theo BẢNG; đổi chức danh thành cách xưng hô Việt; tách/gộp
câu; thêm "tôi/anh/chị" cho rõ ai nói; gộp câu lặp ý đã khai; câu giới thiệu nhân vật lần đầu (tên + vai đúng như mục "Vai" của BẢNG); thêm cách nói Việt cho thuật ngữ theo BẢNG.
BẢNG (tóm tắt): {{LOC}}

NGUỒN (số câu · người nói → người nghe · chữ):
<source>
{{SOURCE}}
</source>

BẢN VIỆT (số dòng · dòng; ⟦n⟧ = câu nguồn được dịch):
<vi>
{{VI}}
</vi>

LOẠI LỖI (chỉ 4 loại này):
- thiếu_ý: một ý/chi tiết của câu nguồn không có trong bản Việt (kể cả chi tiết nhỏ mà sau này cần: con số, thời điểm, đồ vật).
- sai_ý: bản Việt nói khác nguồn (sai nghĩa, sai chiều, sai người làm, sai thời điểm, "kiếp trước" dùng cho chuyện đời này…).
- thêm_ý: bản Việt có sự kiện/chi tiết/lời thoại/nhân vật mà nguồn không có và bảng không cho phép.
- sai_người_nói: lời thoại gán cho người khác với nguồn, hoặc người nghe sai.
MỨC: S1 = sai/thiếu làm hỏng mạch hoặc logic truyện; S2 = sai/thiếu một mắt xích, con số, bằng chứng, người nói; S3 = chi tiết
nhỏ không ảnh hưởng mạch; S4 = ghi chú.

XUẤT DUY NHẤT MỘT JSON:
{"issues": [{"type": "thiếu_ý|sai_ý|thêm_ý|sai_người_nói", "severity": "S1|S2|S3|S4", "src_lines": [n], "vi_line": n,
             "quote_vi": "trích NGUYÊN VĂN bản Việt (bỏ trống nếu thiếu_ý)", "quote_src": "trích nguyên văn nguồn",
             "problem": "1 câu", "fix": "1 câu: phải dịch thế nào"}]}
Không có lỗi → {"issues": []}
