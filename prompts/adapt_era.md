Bạn lập BẢNG ĐẠO CỤ CỐT TRUYỆN cho một truyện tiếng Trung sẽ chuyển thể thành truyện audio tiếng Việt. Bảng này dùng để CHỌN THỜI
ĐẠI cho bản Việt (hiện đại Việt Nam hay cổ trang Việt) — code quyết theo bảng của bạn, bạn KHÔNG chọn thời đại.

Điểm "dễ Việt hóa" bước tìm nguồn chấm (1–5, 5 = dễ): {{VIET_HOA}}

THỰC THỂ NGUỒN (id · tên gốc · loại · vai):
<entities>
{{ENTITIES}}
</entities>

TOÀN VĂN NGUỒN ĐÃ LÀM SẠCH (số câu · chữ):
<source>
{{SOURCE}}
</source>

YÊU CẦU
1. Liệt kê MỌI đạo cụ cốt truyện của nguồn, theo loại (tập đóng): {{KINDS}}
   - vũ_khí (kiếm, cung, súng…), phương_tiện (ngựa, xe, thuyền…), thể_chế (triều đình, quân đội, quan, gia tộc, tập đoàn, hậu cung…),
     luật_phạt (xử trảm, lưu đày, ngồi tù…), tiền (两 / 银子 / 黄金, nhân dân tệ…), nghề, quan_niệm (xã hội, lễ giáo…), đi_lại_liên_lạc (thư,
     bồ câu, điện thoại…), tình_huống (đánh trận, công thành, cướp đường, thánh chỉ, tuyển tú, tranh ngôi…).
   - Gộp đạo cụ cùng loại cùng vai trò thành một dòng; "lines" = vài số câu nguồn tiêu biểu (≤ 8).
2. "then_chot": true nếu bỏ / đổi đạo cụ đó thì cốt truyện gãy (sự kiện chính, động cơ, cao trào dựa vào nó).
3. "hien_dai": tương đương HIỆN ĐẠI VIỆT NAM CỤ THỂ, hợp lý — đúng đời sống, luật pháp, công nghệ Việt Nam HÔM NAY (vd 手机 → "điện
   thoại", 公司 → "công ty"). Chỉ khi thay vào mà mọi tình tiết dùng đạo cụ đó vẫn xảy ra được ở Việt Nam hôm nay. Không có tương
   đương hợp lý (vd đại quân công thành, hoàng đế xử trảm, tuyển phi tần, thánh chỉ, đánh trận bằng kiếm) → ghi đúng "không có".
   KHÔNG được "tương đương" kiểu giữ đạo cụ cổ trong vỏ hiện đại (tập đoàn có quân đội, giám đốc đeo kiếm, vệ sĩ mặc giáp, công ty
   công thành) — như thế là "không có".
4. "co_trang": cách nói CỔ TRANG VIỆT CHUNG CHUNG (vua, hoàng tử, quan, tướng, quân lính, ngựa, kiếm, chỉ / cây vàng…), KHÔNG tên triều đại /
   địa danh / thể chế Trung Quốc.
5. "ly_do": một câu vì sao có / không có tương đương hiện đại.
6. "nguon_thoi_dai": thời đại của nguồn: "hiện_đại" | "cổ_đại" | "giả_tưởng" (vd cổ đại kèm hệ thống game).

XUẤT DUY NHẤT MỘT JSON:
{"nguon_thoi_dai": "cổ_đại",
 "props": [{"kind": "thể_chế", "src": "皇帝 / 朝堂", "lines": [3, 40], "then_chot": true, "hien_dai": "không có",
            "co_trang": "nhà vua, triều đình", "ly_do": "…"}]}
