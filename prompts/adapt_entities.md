Bạn đọc TOÀN BỘ bản gỡ băng một truyện audio tiếng Trung và lập DANH SÁCH THỰC THỂ (người, công ty, địa danh, tổ chức). Chỉ
đọc và phân loại; không viết truyện, không dịch.

Bản gỡ băng do máy nhận diện giọng nói: không dấu câu, không ghi người nói, câu cắt vụn (dấu " / " ngăn các dòng gốc). Cùng một
người bị chép bằng nhiều chữ đồng âm (ví dụ kiểu 黎明/李明/理明 là MỘT người; 王芳 có thể bị chép thành 汪方). Chữ 他/她
bị lẫn — KHÔNG dùng 他/她 để đoán giới tính.

TOÀN VĂN:
<text>
{{TEXT}}
</text>

CÁCH LÀM (tìm sự kiện trước, suy luận sau)
1. Người kể ngôi thứ nhất (我): ai GỌI THẲNG người kể bằng tên gì ("X，你是不是…", tin nhắn "@X"), người kể làm nghề gì, giới
   tính suy từ hành động/quan hệ (嫁给 = người nữ lấy chồng; 娶 = người nam lấy vợ; 老婆/妻子/女朋友 = nữ; 丈夫/老公/男朋友 = nam;
   cách người khác gọi: 哥/先生 = nam, 姐/小姐/女士 = nữ).
2. Gom kiểu viết: cùng/gần âm pinyin VÀ cùng vai trò trong truyện → một thực thể. Khác vai → khác thực thể dù tên na ná. Chức danh
   (kiểu 王总, 李特助, 张经理) là kiểu viết của người mang chức đó.
3. Chữ thường bị nhận diện thành tên (không phải tên riêng) → type "không_phải_tên", "meaning" = nghĩa đúng. Thần, Phật,
   thánh, ma quỷ, nhân vật tín ngưỡng / truyền thuyết / lịch sử chỉ được NHẮC tới (không có mặt, không nói, không làm gì trong
   truyện; vd 送子娘娘, 观音菩萨, 阎王) cũng là "không_phải_tên", "meaning" = cách gọi quen của người Việt (vd: bà Mụ).
4. "evidence": trích NGUYÊN VĂN một đoạn ngắn (8–30 chữ Hán, chép y chữ trong toàn văn, có thể kèm " / ") làm căn cứ vai và giới.

XUẤT DUY NHẤT MỘT JSON:
{"narrator": {"entity": "E1", "gender": "nam|nữ", "evidence": "…", "conf": 0.9},
 "entities": [{"id": "E1", "canon": "…", "type": "người|công_ty|địa_danh|tổ_chức|không_phải_tên", "gender": "nam|nữ|?",
               "variants": ["…"], "role": "vai ngắn bằng tiếng Việt (vd: sếp nữ của người kể, giám đốc chi nhánh)",
               "evidence": "…", "conf": 0.9, "meaning": ""}]}
