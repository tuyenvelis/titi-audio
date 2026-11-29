# Giọng mẫu (tùy chọn)

Mặc định **không cần clip nào**: mọi vai dùng giọng preset của VieNeu (xem `config/voices.yaml`, `titi voices list`).
Cảm xúc được thể hiện bằng `emotion_style` (tín hiệu `[thở dài]`/`[cười]`, tốc độ, độ lớn).

Muốn một vai đọc cảm xúc nào đó tự nhiên hơn, thêm clip 3–8 giây (WAV, một người nói, không nhạc nền) và khai ở `clips:`:

```yaml
slots:
  NỮ_trẻ: {voice: ["preset:Trúc Ly", "preset:Đoan Trang"], clips: {khóc: nu_tre/khoc.wav, giận: nu_tre/gian.wav}}
```

```
assets/voices/nu_tre/khoc.wav
assets/voices/nu_tre/gian.wav
```

- Có file thì dùng clip (VieNeu v3 lấy **phong cách đọc từ clip**), thiếu file thì tự dùng giọng preset. Clip chỉ áp cho
  nhân vật đầu tiên của slot; giọng của clip nên gần giọng preset của slot để không lệch giữa các câu.
- Chỉ dùng giọng bạn có quyền dùng (giọng mình, người thân đồng ý, diễn viên lồng tiếng có hợp đồng).
  **Không clone giọng nghệ sĩ hay người nổi tiếng.** Bảo đảm thương mại của VieNeu chỉ áp cho giọng preset.
- `titi voices preview` đọc thử mọi slot × cảm xúc ra `samples/voices_preview/`; `titi doctor` kiểm tra cấu hình giọng.
