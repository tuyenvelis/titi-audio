# Hình ảnh

## Lớp dựng (render/)
HyperFrames (HTML + GSAP → MP4), lấy từ bộ công cụ edit-bds. `render/build-scene.mjs` nhận spec JSON của một cảnh và dựng thư mục
HyperFrames từ `render/templates/scene.html` (ngang 1920×1080 hoặc dọc 1080×1920) hoặc `thumb.html` (1280×720).

Spec một cảnh (do `titi/visual.py` sinh, xem `visual/scenes.json` của truyện):
```json
{"format":"ngang","duration":42.5,"vars":{
  "backgrounds":[{"src":"…/villa_living_02.png","at":0}],
  "camera":[{"at":0,"move":"push_in"},{"at":18.2,"move":"pan_left"}],
  "punches":[12.4],"particles":"dust",
  "cards":[{"name":"Nguyễn Ngọc Lan","role":"con dâu","img":"…/khóc_01.png","at":3.1,"hold":3.5}],
  "texts":[{"text":"Năm năm sau","at":20.0}],
  "grade":"rgba(110,25,15,.20)","fadeIn":0.45,"fadeOut":0.45}}
```
Chuyển động camera: `push_in`, `pull_out`, `pan_left`, `pan_right`, `drift_up`, `hold`. Hạt: `rain`, `dust`, `snow`, `none`.

Luật GSAP rút từ edit-bds (đã áp trong template): không đặt tween ở mốc âm (GSAP dời cả timeline); hiệu ứng tạm cần
`immediateRender: false`; không trộn `transform` CSS với tween scale; không dùng `onUpdate` cho chữ đổi theo thời gian.

## Thư viện ảnh
- Nền: `assets/visual/bg/<mã cảnh>/*.png`, 3–5 biến thể mỗi cảnh, khuyên ≥ 1920×1088 (camera đẩy 6–12%).
- Chân dung: `assets/visual/char/<nguyên mẫu>/<cảm xúc>_NN.png`, vuông. Nguyên mẫu ở `config/characters.yaml`.
- Phong cách chung ở `characters.style_prompt` (tranh minh họa bán thực, không phải ảnh chụp). Giữ một phong cách cho cả kênh.

## ComfyUI
1. Dựng workflow sinh ảnh với model của bạn (SDXL, Flux…), chạy thử trong ComfyUI.
2. Bật Dev mode → **Save (API Format)**.
3. Trong file JSON: thay chữ prompt dương bằng `%PROMPT%`, âm bằng `%NEG%`; thay giá trị seed bằng `"%SEED%"`, rộng/cao bằng `"%W%"`/`"%H%"`
   (giữ ngoặc kép, code tự đổi sang số). Lưu thành `config/comfy_workflow.json`.
4. `titi assets gen-bg villa_living -n 4`, `titi assets gen-char me_chong_quyen_quy -n 1`, hoặc `all`.
Mẫu SDXL (đã chạy trên RTX 2060 6 GB): `config/comfy_workflow.example.json` — sinh ở `%GW%×%GH%` (~1 MP cùng tỉ lệ, code tự tính
theo `comfy.base_pixels`), phóng Lanczos lên `%W%×%H%`, chạy lại denoise 0,4 (hires fix), giải mã VAE theo ô. Nền 1920×1088 ≈ 75 s,
chân dung 1024² ≈ 50 s. Không phóng ở không gian latent (bislerp) — ra sọc nhòe ngang.
Bật ComfyUI: `start_comfy.bat` (mặc định `D:\ComfyUI\ComfyUI_windows_portable`, đổi bằng biến `COMFY_DIR`).
Thử phong cách: `python tools/comfy_try.py --tag _v5` → `samples/comfy_try/` (không đụng thư viện). Phong cách đứng đầu prompt.

Muốn nhân vật nhất quán hơn: thêm IP-Adapter/LoRA nhân vật vào workflow; code không cần đổi.
