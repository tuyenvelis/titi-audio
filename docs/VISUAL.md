# Hình ảnh — hình đi theo câu chuyện

## Nguyên tắc
- Mỗi truyện có **bộ hình riêng** sinh từ `[SHOT]` của kịch bản; đổi hình đúng tại diễn biến, không cắt theo đồng hồ.
- Ảnh là chất liệu, motion graphics (HyperFrames + GSAP) là cách trình bày. Không ảnh nào dùng lại giữa các truyện.
- Chất liệu DUY NHẤT: **điện ảnh chân thật** (chủ kênh chốt 30/11/2026, phương án B của lưới thử) — `characters.yaml →
  style_prompt`. Không còn phân biệt A/B. Không chữ trong ảnh, không phụ đề.
- **Việt Nam hiện đại tận gốc** (mục 6): mô tả nguồn sạch (lint), mỏ neo Việt Nam theo cảnh, negative chung, tự duyệt ảnh.

## 1. Kịch bản → SHOT
- R1 (bible): mỗi nhân vật có `appearance` (tiếng Anh: tuổi, dáng, tóc, trang phục đặc trưng, nét mặt); mỗi cảnh dùng có
  `scenes[].look` (địa điểm, thời điểm, ánh sáng, chi tiết đặc trưng). Bible thiếu → R1 bị gọi lại.
- R1 liệt kê MỌI nhân vật có thoại hoặc xuất hiện trong SHOT (vai phụ: appearance ngắn). Nhân vật ở tuổi khác (hồi tưởng) có
  **biến thể tuổi**: `{"key": "Vy_10tuoi", "variant_of": "Vy", "age": 10, "appearance": …}` — kế thừa giọng/nguyên mẫu của gốc,
  có chân dung gốc riêng; SHOT hồi tưởng gắn key biến thể nên IP-Adapter dùng mặt trẻ con, không dùng mặt người lớn.
- R2 đặt `[SHOT: góc | nhân vật | mô tả | đồ vật]` trước câu mà khung hình minh họa (góc: cận / trung / toàn; nhân vật = key,
  "-" nếu không có người). Mỗi BEAT ≥ 1 SHOT; thêm SHOT khi nhân vật mới, cú lật, đồ vật then chốt, đỉnh cảm xúc, đổi địa điểm
  hoặc mốc thời gian. Lint: BEAT thiếu SHOT = lỗi; > 90 s không SHOT, hai SHOT < 8 s = cảnh báo (`rules.shot_*`).
- Lint SHOT nhất quán (lỗi chặn): nhân vật lạ (cột nhân vật hoặc "Ông Phúc", "cậu Quang"… trong mô tả mà bible không có);
  nhân vật bible được tả mà không gắn; cột "-" mà mô tả có người; tả trẻ em ("cô bé", "hồi nhỏ"…) mà gắn nhân vật người lớn.

## 2. Sinh ảnh — `titi shots N`
- **Hai model theo loại SHOT** (`shots.people_model` / `shots.scenery_model`):
  - **có_người** — cột nhân vật khác "-" (hoặc mô tả có danh từ chỉ người, `vn_guard.yaml → person_words`; "vắng người" không
    tính) → **Z-Image Turbo Q5 GGUF** (`config/comfy_workflow_zimage.json`: `UnetLoaderGGUF` + Qwen3-4B qua `CLIPLoaderGGUF`
    type `lumina2` + `ae.safetensors`; 8 bước res_multistep ~1536×864 → Real-ESRGAN ×4 → Lanczos về khung đích → tinh chỉnh
    5 bước denoise 0,33; CFG 1).
  - **không_người** — cảnh toàn, đồ vật, ngoại cảnh → **RealVisXL V5 Lightning** (`config/comfy_workflow_realvis.json`:
    5 bước dpmpp_sde karras ~1 MP → Real-ESRGAN → tinh chỉnh 3 bước 0,5; CFG 1,5).
  - Dự phòng: model kia → SDXL base (`shots.fallback_workflow`). `shots.json → shots[].kind / model / mode` ghi lại.
- **Sinh theo lô**: toàn bộ lô Z-Image (chân dung gốc + SHOT có người + bản 9:16 + mọi lần sinh lại do tự duyệt) rồi mới tới
  lô RealVisXL; mỗi model nạp một lần, `/free` sau mỗi lô. `shots.json → summary.per_model`: số ảnh, giây sinh, giây cả lô
  (gồm tự duyệt), VRAM đỉnh.
- **Tuổi**: prompt ghi tuổi bằng chữ + mô tả cụ thể (`age_hint`, vd 56 tuổi: "fifty-six year old woman, black hair with few
  grey strands, smooth skin, light smile lines"; bible đã tả màu tóc thì không chèn màu tóc). Nhân vật < 65 tuổi: bỏ các cụm
  làm già trong appearance (deep wrinkles, white hair, elderly, weathered) và — khi MỌI nhân vật trong SHOT < `young_below` —
  negative thêm `shots.young_negative` ("elderly, white hair, deep wrinkles"). Lưu ý: Z-Image chạy CFG 1 nên negative không có
  tác dụng trên Z-Image; chữ tuổi trong prompt dương + tự duyệt tuổi mới là đòn chính.
- **Giữ mặt**:
  - Z-Image: KHÔNG IP-Adapter. Mỗi nhân vật có **seed gốc cố định** (`char_seed` = hash truyện + key; dùng cho chân dung gốc và
    mọi SHOT mà nhân vật đứng đầu cột nhân vật), **nét mặt cố định** (bible `face`, không có thì chọn xác định theo key gốc từ
    `characters.yaml → face_traits`; biến thể tuổi dùng chung), **trang phục/kiểu tóc/phụ kiện cố định** = `appearance` của
    bible (R1 phải tả chi tiết); đổi trang phục theo cảnh bằng `outfits: {mã cảnh: appearance đầy đủ}` trong bible.
  - RealVisXL: IP-Adapter plus-face (`config/comfy_workflow_realvis_ipa.json`, weight `shots.ip_weight` = 0,5) chỉ khi SHOT
    có người rơi vào RealVisXL (dự phòng hoặc cấu hình khác); tham chiếu = chân dung gốc của nhân vật đầu tiên.
  - Không dùng IP-Adapter FaceID / InstantID / PuLID (cần model insightface — không dùng thương mại, `docs/LICENSES.md`).
    Face-fix (MediaPipe/YuNet + inpaint) chưa làm.
  - **Công cụ tham chiếu cho Z-Image (kiểm 30/11/2026)**: Z-Image-Edit vẫn "To be released" trên model card/README chính thức
    của Tongyi-MAI (mới có Turbo 26/11/2025 và Base 27/01/2026, Apache-2.0); chưa thấy IP-Adapter/PuLID cho Z-Image chạy 6 GB
    với giấy phép thương mại sạch; ControlNet cho Z-Image chỉ giữ dáng/bố cục, không giữ mặt; các model edit khác (Qwen-Image-
    Edit 20B, Zen Image Edit) cần ≥ 16 GB, FLUX Kontext dev không thương mại. → Giữ cách chữ cố định + seed cố định + tự chấm
    mặt. Khi Z-Image-Edit ra (Apache-2.0, có GGUF vừa 6 GB) thì thử lại.
- Chân dung gốc mỗi nhân vật (`visual/shots/cast/<key>_*.png`, sinh bằng people_model, seed gốc của nhân vật): thẻ nhân vật +
  tham chiếu IP-Adapter khi cần. Biến thể tuổi (`variant_of`) có chân dung riêng.
- Prompt = chất liệu + góc máy + mô tả SHOT (LLM dịch sang tiếng Anh, một lần cả truyện, cache `visual/shots/en.json`)
  + appearance nhân vật có mặt (tuổi bằng chữ + nét mặt + trang phục) + "Vietnamese people, Southeast Asian facial features,
  modern Vietnamese fashion" + 2–3 mỏ neo Việt Nam + scene.look + "set in present-day Vietnam". Không ghi "no text" (gợi chữ).
- 16:9 (1920×1088) cho mọi SHOT; SHOT trong đoạn SHORT có thêm 9:16 (1088×1920), cùng seed đã chọn, cùng lô model.
- Cache theo nội dung prompt + negative + seed + workflow: sửa một SHOT chỉ sinh lại SHOT đó (`--only 3,7` để ép sinh lại).
- GPU 6 GB: khóa GPU (`.cache/gpu.lock`) dùng chung với bước giọng và sinh âm — không chạy chồng.
- Cài đặt (đã làm trên máy này): ComfyUI-GGUF (city96), `ComfyUI_IPAdapter_plus` (ghim `a0f451a`), model trong
  `docs/LICENSES.md`. `tools/material_grid.py`: lưới so model × chất liệu (chất liệu truyền tường minh).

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
Lấy SHOT **có người** ở beat cao trào (`hook.peak_moment_beat`; không có thì beat kề, rồi cả truyện) có **cảm xúc mạnh nhất**
(đếm từ `shots.thumb_emotion_words` trong mô tả; hòa thì ưu tiên cận/trung, không bị cờ, ít người), sinh lại bằng **Z-Image**
(people_model) với prompt + negative + seed của SHOT đó: khung rộng 1344×768, nhân vật lệch trái, chừa khoảng tối cho chữ;
phương án chữ bên trái dùng ảnh lật ngang. 3 phương án chữ như cũ.

## 5. Dự phòng: thư viện nền
`assets/visual/bg/<mã cảnh>/*.png` + `assets/visual/char/<nguyên mẫu>/…` (`titi assets gen-bg|gen-char`, `tools/comfy_try.py`)
chỉ dùng khi một truyện chưa có ảnh SHOT (ComfyUI lỗi). Không còn xoay vòng thư viện cho video chính.

## 6. Việt hóa tận gốc (4 tầng)
1. **Mô tả nguồn** — `config/vn_guard.yaml`: `banned` (vi + en: chữ Hán, câu đối, đèn lồng, sườn xám, cổ phục, mái cong, chùa,
   pagoda, lantern, qipao, hanfu, kimono, palace, dim sum…) trong SHOT / `scenes[].look` / `characters[].appearance` → lint LỖI
   (R1 bị gọi lại nếu look/appearance dính); `warn` (sẹo, vết bỏng, máu, mặt tái, jade, dragon, shrine…) → cảnh báo; bàn thờ
   không ghi ảnh thờ → cảnh báo. Prompt R1/R2/dịch SHOT nhận cùng danh sách.
2. **Mỏ neo Việt Nam** — `scenes.yaml → <mã cảnh>.vn_anchors` (chi tiết Việt hiện đại, tiếng Anh); bộ dựng prompt chọn 2 theo seed
   của SHOT (xác định) + 1 theo chủ đề (`vn_topics`: mâm cơm, Tết, cưới, bàn thờ) nếu mô tả nhắc tới. `replace_en` thay cụm rủi ro
   còn sót trong bản dịch/look (lantern → lamp, pagoda gate → old stone gate, bàn thờ → bàn thờ Việt có ảnh thờ, không chữ).
3. **Negative chung** — `vn_guard.yaml → negative` (chữ + Trung/Nhật/cổ trang + chống "ma quỷ"/biến dạng) cho SHOT, chân dung gốc,
   thumbnail, thư viện dự phòng (`titi.shots.negative_prompt`). Chất liệu chân thật cộng `realistic` (painting, sketch, brush
   strokes, drawing, cartoon, flat colors…). Negative chỉ có tác dụng khi CFG > 1 (RealVisXL 1,5); Z-Image CFG 1 bỏ qua
   negative — Việt hóa trên Z-Image dựa vào prompt dương (người Việt, mỏ neo, bối cảnh) + tự duyệt.
4. **Tự duyệt ảnh** (`shots.self_review`) — sau mỗi ảnh 16:9, `claude -p` (chỉ bật công cụ Read, cwd = thư mục ảnh; mọi lần gọi
   LLM khác vẫn tắt công cụ) chấm JSON: yếu tố Trung/Nhật/cổ trang, chữ, vẻ kinh dị/vết trên mặt, biến dạng, khớp mô tả. Không đạt
   → sinh lại seed khác (tối đa `shots.review_retries` = 2); vẫn không đạt → gắn cờ DUYỆT 2. Kết quả: `visual/shots/review.json`
   (`summary`, `flagged`, từng lần thử) và `shots.json → shots[].review/flag`. ~11 s/lần gọi. Bản 9:16 dùng seed đã đạt.
   - **Tuổi**: model ước lượng tuổi nhân vật chính (`main_age_est`); lệch tuổi bible quá `shots.age_tolerance` (8) năm → blocker.
   - **Cùng một người?** (`shots.identity_check`): SHOT có người đã qua tự duyệt được so với **SHOT đạt đầu tiên** của từng
     nhân vật (ưu tiên SHOT nhân vật đứng một mình; tối đa 3 nhân vật/lần gọi, một lần gọi/ảnh) — chấm 0–10; < `identity_min`
     (6) → sinh lại SHOT sau với seed khác (chung ngân sách `review_retries`). Hết lượt: giữ lần qua tự duyệt có điểm mặt cao
     nhất, gắn cờ. `review.json → shots[].attempts[].identity`, `summary.identity_refs`, cache `identity`.
   - Ảnh gắn cờ được liệt kê trong `REVIEW.md` (DUYỆT 2, `titi qa`).

## ComfyUI
`start_comfy.bat` bật ComfyUI (mặc định `D:\ComfyUI\ComfyUI_windows_portable`, đổi bằng biến `COMFY_DIR`). Workflow API-format
dùng chỗ thay `%PROMPT%` `%NEG%` `"%SEED%"` `"%W%"` `"%H%"` `"%GW%"` `"%GH%"` `"%CFG%"` (+ `%REF%` `"%IPW%"` cho IP-Adapter).
