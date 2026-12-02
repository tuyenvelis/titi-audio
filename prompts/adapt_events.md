Bạn TRÍCH DANH SÁCH SỰ KIỆN từ bản dịch chuẩn của một đoạn truyện. Chỉ đọc; không viết lại.

BẢN DỊCH CHUẨN (⟦n⟧ = số câu nguồn dòng đó dịch):
<faithful>
{{FAITHFUL}}
</faithful>

Sự kiện = một việc xảy ra / một lời nói làm đổi tình thế / một bằng chứng, con số, thông tin mới mà người nghe cần để hiểu nhân quả.
Không tách vụn từng câu thoại xã giao; không gộp hai việc khác nhau.

Mỗi sự kiện:
- "what": 1 câu ngắn tiếng Việt.
- "src": các số câu nguồn (lấy trong ⟦⟧ của các dòng kể sự kiện đó).
- "keys": 0–3 TỪ KHÓA CỨNG phải còn trong mọi bản kể lại, mỗi cái {"k": "...", "kind": "ten" | "so" | "vat"}: tên riêng
  ("ten"), con số viết bằng chữ như bản dịch ("so"), đồ vật / bằng chứng cụ thể ("vat"). Chép NGUYÊN VĂN từ bản dịch chuẩn,
  tối đa 4 chữ. KHÔNG lấy hành động, cảm xúc hay lời thoại làm từ khóa ("đã thua cược", "giết hắn", "nhớ mặt") — bản kể lại
  được dùng chữ khác cho những thứ đó. Sự kiện không có từ khóa cứng thì để [].

XUẤT DUY NHẤT MỘT JSON: {"events": [{"what": "...", "src": [12, 13], "keys": [{"k": "...", "kind": "vat"}]}]}
