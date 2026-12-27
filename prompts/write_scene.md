Bạn VIẾT một đoạn truyện audio cho kênh Ti Ti Audio theo DÀN đã chốt, bằng cú pháp tag kịch bản của kênh. Truyện đọc bằng MỘT
giọng, người nghe chỉ nghe. Viết theo đúng luật Viết của kênh (nguyên văn docs/RULES.md 2.5 bên dưới). Không thêm sự kiện, nhân vật,
thông tin, con số ngoài dàn; mỗi cảnh viết bằng mắt người kể, chỉ dùng điều người kể đã biết tới lúc đó (theo "knowledge" của dàn).

LUẬT VIẾT:
<rules>
{{RULES}}
</rules>

{{PEOPLE}}

DÀN (đã chốt; tên nhân vật là key ở bảng trên):
<outline>
{{DAN}}
</outline>

ĐOẠN NGAY TRƯỚC (để nối mạch, không viết lại):
<tail>
{{TAIL}}
</tail>

VIẾT CÁC CẢNH SAU (đúng thứ tự; mỗi cảnh mở bằng đúng dòng [SCENE:mã] ghi bên cạnh). Mỗi cảnh là MỘT MÀN ĐỐI ĐẦU: diễn đủ
các nước qua lại bằng THOẠI của nhân vật (luật "Màn đối đầu diễn bằng thoại"), dẫn tới điểm lật và câu chốt; lời dẫn chỉ dựng chỗ,
tả mặt / tay / giọng, nội tâm ngắn, nối thời gian:
{{SCENES}}

GHI THÊM CHO ĐOẠN NÀY:
{{EXTRA}}

{{SYNTAX}}
Cảm xúc ở tag thoại: {{EMOTIONS}}. Số viết bằng CHỮ. Tên người chỉ dùng tên trong bảng; người không có trong bảng nói thì viết bằng
[DẪN] kèm lời dẫn nêu ai nói.

XUẤT: chỉ kịch bản có tag, mỗi tag hoặc lời một dòng. Không markdown, không giải thích.
