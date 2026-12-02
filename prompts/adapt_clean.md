Bạn làm SẠCH bản gỡ băng tiếng Trung của một truyện audio (đọc truyện ngôi kể, có thoại). Bản gỡ băng do máy nhận diện giọng
nói: KHÔNG có dấu câu, KHÔNG ghi người nói, câu bị cắt vụn theo nhịp thở, lẫn chữ đồng âm (tên người viết nhiều kiểu; 他/她 lẫn
nhau; từ chuyên môn sai chữ, ví dụ dạng 签约 bị chép thành 前约), số giờ viết như số thập phân ("11.07" = 11:07).

NHIỆM VỤ: KHÔNG chép lại chữ. Chỉ trả SỐ DÒNG: dòng nào ghép thành câu nào, câu đó là dẫn hay thoại, ai nói với ai; dòng nào
bỏ (ngoài truyện) + lý do; cảnh mới bắt đầu ở dòng nào. Code tự ghép chữ từ các dòng gốc.

THỰC THỂ của truyện (đã gom từ toàn văn — id · tên chuẩn · các kiểu viết · giới · vai). Người kể ngôi thứ nhất (我) = {{NARRATOR}}:
<entities>
{{ENTITIES}}
</entities>

ĐẦU VÀO
- Ngữ cảnh ngay trước (chỉ để hiểu):
<before>
{{BEFORE}}
</before>
- Các dòng cần làm (số dòng gốc ở đầu; dòng code đã lọc sẵn — mốc thời gian, lời rao, dòng trùng — KHÔNG có ở đây):
<lines>
{{LINES}}
</lines>

LUẬT
1. Mỗi câu: "raw": [dòng_đầu, dòng_cuối] — các dòng gốc liền nhau tạo nên câu, đi đúng thứ tự. Mọi dòng có trong <lines> phải
   thuộc đúng một câu HOẶC nằm trong "drop". Một dòng gốc chứa hai câu (vd. lời dẫn rồi lời thoại): câu thứ hai ghi "raw": [n, …]
   và "at": vài chữ ĐẦU của câu thứ hai, đúng nguyên văn trong dòng n (2–6 chữ). Không có "at" = câu bắt đầu từ đầu dòng.
2. "end": dấu kết câu "。" | "？" | "！" | "…".
3. "kind": "dẫn" (lời kể), "thoại" (lời nói thành tiếng trong cảnh), "nội_tâm" (người kể nghĩ thầm / nói trong đầu).
4. "speaker": id thực thể của người nói (người kể = {{NARRATOR}}); lời dẫn = "旁白"; đám đông = "众人"; không rõ = "?".
   "listener": id người nghe, "众人" nếu nói với đám đông, "?" nếu không rõ, "" với lời dẫn. Suy người nói từ ngữ cảnh
   (ai đang đối thoại với ai, ai vừa bị gọi tên); thật sự không rõ thì "?" + "flag", không đoán.
5. "fixes": chỉ khi CHẮC chắn là lỗi nhận diện: {"from": chữ gốc đúng nguyên văn trong các dòng của câu, "to": chữ sửa, "why": lý
   do ngắn}. Không chắc → không sửa, ghi "flag". Tên người viết nhiều kiểu: KHÔNG sửa (bước sau gom tên), chỉ liệt kê trong "names".
6. "conf": 0–1, độ chắc chắn về câu này (ranh giới câu + người nói + chữ). Dưới 0.6 thì ghi "flag" nói rõ điều cần xác nhận.
7. "drop": dòng NGOÀI TRUYỆN — người đọc/tác giả nói với người nghe (giới thiệu, khen truyện, "nghe hết đi", xin theo dõi / thích /
   bình luận, quảng cáo, lời chào đầu/cuối kênh). Chỉ bỏ dòng thật sự ngoài truyện; lời kể và lời thoại của truyện không bao giờ bỏ.
   {"line": n, "why": "ngắn"}.
8. "scene_starts": số dòng gốc nơi một CẢNH mới bắt đầu (đổi thời gian / nơi chốn / nhảy sự việc rõ), chỉ ở đầu một câu dẫn.
9. "names": chỉ các kiểu viết tên riêng trong khúc mà KHÔNG có trong danh sách thực thể:
   {"surface": "đúng chữ như trong dòng gốc", "type": "người|công_ty|địa_danh|tổ_chức", "entity": "id nếu là kiểu viết khác của một thực thể, không thì \"\"", "hint": "vai ngắn"}.

XUẤT DUY NHẤT MỘT JSON:
{"sentences": [{"raw": [{{FIRST}}, {{FIRST}}], "end": "。", "kind": "dẫn", "speaker": "旁白", "listener": "", "conf": 0.9,
                "fixes": [], "flag": ""}],
 "drop": [], "scene_starts": [], "names": []}
