Bạn làm SẠCH bản gỡ băng tiếng Trung của một truyện audio (đọc truyện ngôi kể, có thoại). Bản gỡ băng do máy nhận diện giọng
nói: KHÔNG có dấu câu, KHÔNG ghi người nói, câu bị cắt vụn theo nhịp thở, lẫn chữ đồng âm (tên người viết nhiều kiểu; 他/她 lẫn
nhau; từ chuyên môn sai chữ, ví dụ dạng 签约 bị chép thành 前约), số giờ viết như số thập phân ("11.07" = 11:07).

NHIỆM VỤ: dựng lại câu, thêm dấu câu, gán từng câu: dẫn hay thoại, ai nói, nói với ai. KHÔNG dịch, KHÔNG tóm tắt, KHÔNG thêm bớt ý.

THỰC THỂ của truyện (đã gom từ toàn văn — id · tên chuẩn · các kiểu viết · giới · vai). Người kể ngôi thứ nhất (我) = {{NARRATOR}}:
<entities>
{{ENTITIES}}
</entities>

ĐẦU VÀO
- Ngữ cảnh ngay trước (chỉ để hiểu, KHÔNG xuất lại):
<before>
{{BEFORE}}
</before>
- Các dòng cần làm (số dòng gốc ở đầu):
<lines>
{{LINES}}
</lines>

LUẬT
1. Mỗi câu xuất ra ghi "raw": [dòng_đầu, dòng_cuối] — các dòng gốc tạo nên câu. Câu đi theo đúng thứ tự; PHẢI dùng HẾT mọi
   dòng từ {{FIRST}} đến {{LAST}}, không bỏ dòng nào. Một dòng gốc chứa hai câu thì tách thành hai câu cùng "raw" [n, n].
2. "zh" = chữ của các dòng đó, GIỮ NGUYÊN từng chữ, chỉ thêm dấu câu. Chỉ được đổi chữ khi chắc chắn là lỗi nhận diện, và
   PHẢI khai trong "fixes" ({"from": chữ gốc, "to": chữ sửa, "why": lý do ngắn}). Không chắc → GIỮ chữ gốc và ghi "flag".
   Tên người viết nhiều kiểu (cùng âm khác chữ): GIỮ nguyên chữ gốc trong "zh" (bước sau sẽ gom tên), chỉ liệt kê trong "names".
3. "kind": "dẫn" (lời kể), "thoại" (lời nói thành tiếng trong cảnh), "nội_tâm" (người kể nghĩ thầm / nói trong đầu).
4. "speaker": id thực thể của người nói (người kể = {{NARRATOR}}); lời dẫn = "旁白"; đám đông = "众人"; không rõ = "?".
   "listener": id người nghe, "众人" nếu nói với đám đông, "?" nếu không rõ, "" với lời dẫn. Suy người nói từ ngữ cảnh
   (ai đang đối thoại với ai, ai vừa bị gọi tên); thật sự không rõ thì "?" + "flag", không đoán.
5. "conf": 0–1, độ chắc chắn về câu này (ranh giới câu + người nói + chữ). Dưới 0.6 thì ghi "flag" nói rõ điều cần xác nhận.
6. "names": chỉ các kiểu viết tên riêng trong khúc mà KHÔNG có trong danh sách thực thể:
   {"surface": "đúng chữ như trong zh", "type": "người|công_ty|địa_danh|tổ_chức", "entity": "id nếu là kiểu viết khác của một thực thể, không thì \"\"", "hint": "vai ngắn"}.

XUẤT DUY NHẤT MỘT JSON:
{"sentences": [{"raw": [{{FIRST}}, {{FIRST}}], "zh": "…", "kind": "dẫn", "speaker": "旁白", "listener": "", "conf": 0.9,
                "fixes": [], "flag": ""}],
 "names": []}
