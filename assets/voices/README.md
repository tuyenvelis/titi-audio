# Giọng mẫu

Đặt clip 3–8 giây (WAV, một người nói, không nhạc nền) theo đúng đường dẫn trong `config/voices.yaml`, ví dụ:

```
assets/voices/nu_tre/binh_thuong.wav
assets/voices/nu_tre/gian.wav
assets/voices/nu_tre/khoc.wav
assets/voices/nu_trung/lanh_lung.wav
```

- VieNeu v3 lấy **phong cách đọc từ clip mẫu**, nên mỗi cảm xúc cần một clip đọc đúng cảm xúc đó. Thiếu cảm xúc nào thì dùng `bình_thường`.
- Chỉ dùng giọng bạn có quyền dùng (giọng mình, người thân đồng ý, diễn viên lồng tiếng có hợp đồng). **Không clone giọng nghệ sĩ hay người nổi tiếng.**
- Có thể dùng giọng có sẵn của VieNeu bằng `preset:Tên` (danh sách: `Ngọc Huyền`, `Hải Đăng`, `Thùy Dung`, `Mai Anh`…).
- Chạy `titi doctor` để biết clip nào còn thiếu, `titi tts-calibrate` để đo tốc độ đọc.
