# SFX (tiếng động): đã bỏ hẳn (chủ kênh 02/12/2026)

Kênh chỉ dùng giọng đọc, không nhạc nền, không âm nền (ENV), không SFX. Thư mục này lưu lại bản chụp lúc cất:
- `sfxlib.py`, `sfxgen.py`, `sfxfetch.py`: thư viện âm, sinh âm bằng Stable Audio Open (ComfyUI), tải âm CC0.
- `sfx_manifest.yaml`, `sfx_whitelist.yaml`, `comfy_audio_workflow.json`: cấu hình.
- `SFX.md`: tài liệu cũ.
- `test_sfxfetch.py`, `test_sfx_pick.py`: test cũ.
- `sfx_listen.py`: công cụ nghe nhanh thư viện.

Luồng hiện tại:
- Lint báo lỗi mọi thẻ [SFX]; kèm hướng dẫn xóa dòng.
- Timeline và bước trộn bỏ qua thẻ [SFX] cũ.

File âm trong `assets/sfx/` (khoảng 105 MB) và model Stable Audio trên ổ D: chưa xóa, đang chờ chủ kênh quyết.
