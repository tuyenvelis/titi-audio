# Giọng mẫu

Giọng đọc là MỘT clip giọng mẫu cho mọi vai (OmniVoice, docs/VOICE.md §OmniVoice). Clip + giấy đồng ý nằm ở
`assets/voices/private/` (git ignore, không commit); khai ở `config/voices.yaml → narrator` (`voice` + `ref_text` đúng từng
chữ của clip). Tạo bằng `titi voices clone --sample <file> --consent <file>` (hoặc `--ai-generated`), nghe thử
`titi voices test`, kiểm bằng `titi doctor`.

- Clip một người nói, không nhạc nền, kết thúc trong khe lặng thật (mẫu cụt đuôi → tiếng chớp đầu mọi khúc).
- Chỉ dùng giọng bạn có quyền dùng. **Không clone giọng nghệ sĩ hay người nổi tiếng.**
