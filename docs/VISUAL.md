# Hình ảnh — hình đi theo câu chuyện

## Nguyên tắc
- Mỗi truyện có **bộ hình riêng** sinh từ `[SHOT]` của kịch bản; đổi hình đúng tại diễn biến, không cắt theo đồng hồ.
- Ảnh là chất liệu, motion graphics (HyperFrames + GSAP) là cách trình bày. Không ảnh nào dùng lại giữa các truyện.
- Tranh minh họa (style chung `characters.yaml → style_prompt`), không ảnh giống người thật, không chữ trong ảnh, không phụ đề.

## 1. Kịch bản → SHOT
- R1 (bible): mỗi nhân vật có `appearance` (tiếng Anh: tuổi, dáng, tóc, trang phục đặc trưng, nét mặt); mỗi cảnh dùng có
  `scenes[].look` (địa điểm, thời điểm, ánh sáng, chi tiết đặc trưng). Bible thiếu → R1 bị gọi lại.
- R2 đặt `[SHOT: góc | nhân vật | mô tả | đồ vật]` trước câu mà khung hình minh họa (góc: cận / trung / toàn; nhân vật = key,
  "-" nếu không có người). Mỗi BEAT ≥ 1 SHOT; thêm SHOT khi nhân vật mới, cú lật, đồ vật then chốt, đỉnh cảm xúc, đổi địa điểm
  hoặc mốc thời gian. Lint: BEAT thiếu SHOT = lỗi; > 90 s không SHOT, hai SHOT < 8 s = cảnh báo (`rules.shot_*`).

## 2. Sinh ảnh — `titi shots N`
- Model: **SDXL-Lightning 8 bước** (`sdxl_lightning_8step.safetensors`, Euler + sgm_uniform, CFG 1 — theo model card ByteDance),
  workflow `config/comfy_workflow_lightning.json`: sinh ~1 MP cùng tỉ lệ → phóng Lanczos → lượt tinh chỉnh denoise 0,35.
  Dự phòng: SDXL base 30 bước (`config/comfy_workflow.json`).
- Nhân vật nhất quán: chân dung gốc mỗi nhân vật (seed cố định theo truyện + nhân vật) → `visual/shots/cast/<key>_*.png`, vừa làm
  thẻ nhân vật vừa làm tham chiếu khuôn mặt cho **IP-Adapter plus-face** (`config/comfy_workflow_lightning_ipa.json`,
  weight `shots.ip_weight`). IP-Adapter giữ khuôn mặt; trang phục, vóc dáng lấy từ `appearance` trong prompt. SHOT nhiều người:
  tham chiếu nhân vật đầu tiên. IP-Adapter lỗi → tự sinh lại không IP-Adapter (ghi `ipa_broken` trong shots.json).
- Prompt = style chung + góc máy + mô tả SHOT (LLM dịch sang tiếng Anh, một lần cả truyện, cache `visual/shots/en.json`)
  + appearance nhân vật có mặt + scene.look + "no text".
- 16:9 (1920×1088) cho mọi SHOT; SHOT trong đoạn SHORT có thêm 9:16 (1088×1920).
- Cache theo nội dung prompt + seed + workflow: sửa một SHOT chỉ sinh lại SHOT đó (`--only 3,7` để ép sinh lại).
- GPU 6 GB: khóa GPU (`.cache/gpu.lock`) dùng chung với bước giọng và sinh âm — không chạy chồng; `/free` sau khi sinh.
- Cài đặt (đã làm trên máy này): `ComfyUI/custom_nodes/ComfyUI_IPAdapter_plus` (ghim commit `a0f451a`),
  `models/ipadapter/ip-adapter-plus-face_sdxl_vit-h.safetensors`, `models/clip_vision/CLIP-ViT-H-14-laion2B-s32B-b79K.safetensors`.
  Giấy phép: `docs/LICENSES.md`.

## 3. Dựng — `titi visual N` (titi/visual.py + render/templates/scene.html)
- Mốc đổi ảnh = mốc SHOT trên timeline (`timeline.json → shots`, lấy từ độ dài giọng thật). Cùng SCENE: hòa tan
  `visual.shot_xfade_s` (~1 s); đổi SCENE: dip-to-black `visual.fade_s`.
- Trong một SHOT camera luôn trôi chậm theo năng lượng (CAO/TĂNG đẩy, VỪA lia/trôi, TRẦM kéo ra; biên độ 1.0 → 0.5); nhấn camera
  ở REHOOK và sau NGẮT. Shorts dùng ảnh 9:16, đổi hướng camera mỗi `short_camera_segment_s` (~3 s).
- Giữ các lớp: thẻ nhân vật khi nói lần đầu (chân dung gốc), thẻ mốc thời gian, màu theo năng lượng, mưa/bụi theo SCENE.

Spec một cảnh (do `titi/visual.py` sinh, xem `visual/scenes.json` của truyện):
```json
{"format":"ngang","duration":42.5,"vars":{
  "backgrounds":[{"src":"…/shot_003_h_….png","at":0,"xfade":1.0},{"src":"…/shot_004_h_….png","at":11.2,"xfade":1.0}],
  "camera":[{"at":0,"move":"push_in","amt":1.0},{"at":11.2,"move":"pan_left","amt":0.7}],
  "punches":[12.4],"particles":"dust",
  "cards":[{"name":"Nguyễn Ngọc Lan","role":"con dâu","img":"…/cast/Lan_….png","at":3.1,"hold":3.5}],
  "texts":[{"text":"Năm năm sau","at":20.0}],
  "grade":"rgba(110,25,15,.20)","fadeIn":0.45,"fadeOut":0.45}}
```
Luật GSAP (đã áp trong template): không đặt tween ở mốc âm; hiệu ứng tạm cần `immediateRender: false`; không trộn `transform`
CSS với tween scale; không dùng `onUpdate` cho chữ đổi theo thời gian.

## 4. Thumbnail — `titi thumb N`
Sinh từ SHOT cao trào của chính truyện (beat `hook.peak_moment_beat`): khung rộng 1344×768, nhân vật lệch trái, chừa khoảng
tối cho chữ; phương án chữ bên trái dùng ảnh lật ngang. 3 phương án chữ như cũ.

## 5. Dự phòng: thư viện nền
`assets/visual/bg/<mã cảnh>/*.png` + `assets/visual/char/<nguyên mẫu>/…` (`titi assets gen-bg|gen-char`, `tools/comfy_try.py`)
chỉ dùng khi một truyện chưa có ảnh SHOT (ComfyUI lỗi). Không còn xoay vòng thư viện cho video chính.

## ComfyUI
`start_comfy.bat` bật ComfyUI (mặc định `D:\ComfyUI\ComfyUI_windows_portable`, đổi bằng biến `COMFY_DIR`). Workflow API-format
dùng chỗ thay `%PROMPT%` `%NEG%` `"%SEED%"` `"%W%"` `"%H%"` `"%GW%"` `"%GH%"` (+ `%REF%` `"%IPW%"` cho IP-Adapter).
