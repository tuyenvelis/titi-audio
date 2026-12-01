# Thumbnail mẫu B (minh họa ComfyUI) — đã cất

Đây là bản chụp lúc cất (audit mục 9, 12/2026). Luồng mặc định chỉ dựng **mẫu A** (linh vật + câu móc) và chỉ ghi `upload/thumbnail.png`.

Thư mục này giữ lại để **thử A/B khi chủ kênh yêu cầu**, không chạy trong luồng chính và không có test.

- `thumb.py` có `make(..., only="AB")`, `generate()` (Z-Image → RealVisXL), `scene_prompt`, `thumb_prompt` và phép kiểm "hình không chữ".
- `vnguard.py` là bộ Việt hóa prompt ảnh: `negative_prompt`, `vn_anchors`, `age_hint`, `scrub_en`, `vn_text`.
- Config đi kèm:
  - `characters.yaml` (`style_prompt`)
  - `vn_guard.yaml` (`replace_en`, `negative`, `people_en`, `context_en`, `altar_en`)
  - `scenes.yaml` (`vn_anchors`, `vn_topics`, `exterior_words`/`interior_words`)
  - `thumb.yaml` (khối `gen`/`art`/`strip_en`)
  - workflow `comfy_workflow_zimage.json` và `comfy_workflow_realvis.json`
- `prompts/thumb.md` là bản có `scene_en`/`people`.
- `test_vn.py` là test cũ của phần này.

Muốn dùng lại thì làm theo các bước sau:
1. Chép các file vào đúng chỗ (`titi/`, `config/`, `prompts/`).
2. Đổi `make()` trong `titi/thumb.py` để dựng thêm B, ghi ra `upload/thumbnail_B.png`.
3. Chạy ComfyUI (`start_comfy.bat`).
