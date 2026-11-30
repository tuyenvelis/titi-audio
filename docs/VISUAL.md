# Hình ảnh

## Hướng cũ — ĐÃ BỎ (30/11/2026)
Truyện audio được nghe, không được xem: chủ kênh bỏ hẳn hướng "hình đi theo câu chuyện" bằng ảnh AI chân thật. Đã gỡ khỏi code,
config, prompt và `titi run`:
- tag `[SHOT: góc | nhân vật | mô tả | đồ vật]` trong kịch bản (parser, lint, autofix, vòng sửa remake, prompt R1/R2/R3) và
  luật tỉ lệ cận cảnh; kịch bản cũ còn `[SHOT]` → lint báo "tag đã bỏ" (lỗi chặn), `titi remake` / autofix tự xóa dòng;
- bước `titi shots` (Z-Image cho SHOT có người, RealVisXL cho SHOT không người, sinh theo lô, bản 9:16 cho Shorts), chân dung gốc
  từng nhân vật, IP-Adapter, nét mặt cố định, trang phục theo cảnh, tuổi/"cùng một người" tự duyệt bằng `claude -p` (`review.json`,
  mục ảnh gắn cờ trong REVIEW.md);
- thư viện nền/chân dung dự phòng (`titi assets gen-bg|gen-char`, `assets/visual/bg|char`), workflow SDXL base / SDXL-Lightning /
  IP-Adapter, Real-ESRGAN, công cụ `tools/material_grid.py`, `tools/ipa_compare.py`, `tools/comfy_try.py`;
- cờ khai báo nội dung tổng hợp bật mặc định vì ảnh chân thật (mô tả giờ ghi "Giọng đọc được tạo bằng AI.").

Tạm thời (tới khi bộ dựng mới được nối vào `titi visual`): nền trơn tối, thẻ nhân vật chỉ có chữ (tên + vai), thẻ mốc thời gian,
màu theo năng lượng, hạt theo cảnh, chữ "Ti Ti Audio" trôi chống reup (`titi/watermark.py`, không đổi). `titi qa` sẽ cảnh báo
"hình đứng yên ≥ 30 s" với nền trơn — dự kiến.

## Tranh tô màu (đang xây)

## Thumbnail — `titi thumb N` (titi/thumb.py, titi/vnguard.py)
- Ảnh nền từ `thumbnail_scene` (R3, tiếng Anh, khoảnh khắc cao trào). Prompt = `characters.yaml → style_prompt` + thumbnail_scene
  (thay cụm rủi ro `vn_guard.yaml → replace_en`, áo dài ghi rõ dáng) + tuổi bằng chữ + appearance ngắn của nhân vật được nhắc (tối đa 2)
  + "Vietnamese people…" + 2 mỏ neo Việt Nam của cảnh cao trào (`scenes.yaml → vn_anchors`, chọn theo seed của truyện; +1 theo chủ đề
  `vn_topics`) + "set in present-day Vietnam" + bố cục (nhân vật lệch trái, khoảng tối bên phải cho chữ).
- Negative chung `vn_guard.yaml → negative` (chữ, Trung/Nhật/cổ trang, vẻ kinh dị/vết, biến dạng, nét vẽ).
- Model (`pipeline.yaml → thumb`): **Z-Image Turbo Q5** (`config/comfy_workflow_zimage.json`: `UnetLoaderGGUF` + Qwen3-4B qua
  `CLIPLoaderGGUF` type `lumina2` + `ae.safetensors`; 8 bước res_multistep → Lanczos về khung đích → tinh chỉnh 5 bước denoise 0,33;
  CFG 1 nên negative không tác dụng) — lỗi (thiếu model / ComfyUI-GGUF…) thì dự phòng **RealVisXL V5 Lightning**
  (`config/comfy_workflow_realvis.json`, CFG 1,5, negative có tác dụng). Xong thì `/free`. Khung 1344×768, cache theo prompt
  (`upload/thumb_base_<băm>.png`). ComfyUI không chạy / `--no-comfy` → nền trơn.
- 3 phương án chữ (3–6 từ, chữ cuối màu nhấn; phương án 2 chữ bên trái dùng ảnh lật ngang; phương án 3 có nhãn "TI TI AUDIO SỐ N").
  Chủ kênh chọn ở DUYỆT 2 — không tự duyệt ảnh bằng LLM.
- Bible chỉ cần `appearance` ngắn mỗi nhân vật (tiếng Anh: tuổi, vóc dáng, trang phục chính); lint/R1 chặn từ cấm Trung/Nhật/cổ trang
  (`vn_guard.yaml → banned`).

## ComfyUI
`start_comfy.bat` bật ComfyUI (mặc định `D:\ComfyUI\ComfyUI_windows_portable`, đổi bằng biến `COMFY_DIR`). Chỉ dùng cho thumbnail và
`titi sfx gen` (Stable Audio Open). Workflow API-format dùng chỗ thay `%PROMPT%` `%NEG%` `"%SEED%"` `"%W%"` `"%H%"` `"%GW%"` `"%GH%"`
`"%CFG%"`. Model và giấy phép: docs/LICENSES.md.
