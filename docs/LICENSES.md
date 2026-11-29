# Giấy phép model và công cụ chạy trên máy

Tóm tắt điều kiện dùng cho kênh YouTube kiếm tiền. Đây là ghi chép đọc điều khoản, không phải tư vấn pháp lý — điều khoản gốc
ở link từng mục mới là căn cứ.

| Thành phần | Dùng ở | Giấy phép | Dùng thương mại / ghi chú |
|---|---|---|---|
| VieNeu-TTS v3 Turbo + giọng preset | giọng đọc | Apache-2.0 (model card) | Được, kể cả nội dung kiếm tiền; đồng ý của người đọc chỉ bảo đảm cho giọng preset. Clone giọng khác phải có quyền. |
| MOSS-Audio-Tokenizer-Nano | codec của VieNeu | Apache-2.0 | Được |
| faster-whisper large-v3-turbo | kiểm tra giọng, nhận diện tiếng Trung | MIT (Whisper) | Được |
| SDXL base 1.0 | ảnh dự phòng | CreativeML Open RAIL++-M | Được; tuân danh sách hành vi cấm (Attachment A) |
| SDXL-Lightning 8 bước (`sdxl_lightning_8step.safetensors`, ByteDance) | mốc so sánh (`tools/material_grid.py`), không còn là mặc định | CreativeML Open RAIL++-M | Được — "Licensor claims no rights in the Output"; tuân Attachment A |
| **ComfyUI_IPAdapter_plus** (cubiq, custom node, ghim commit `a0f451a`) | giữ khuôn mặt nhân vật | GPL-3.0 | Chỉ là phần mềm chạy trên máy, không phân phối lại → không phát sinh nghĩa vụ GPL. Repo ở chế độ "chỉ bảo trì" từ 04/2025. |
| **IP-Adapter plus-face SDXL ViT-H** (`ip-adapter-plus-face_sdxl_vit-h.safetensors`, h94) | giữ khuôn mặt | Apache-2.0 | Được |
| **CLIP ViT-H-14 laion2B-s32B-b79K** (bộ mã hóa ảnh cho IP-Adapter, bản h94 2,53 GB) | giữ khuôn mặt | MIT | Được; model card LAION ghi "triển khai" nằm ngoài phạm vi khuyến nghị — là lưu ý của tác giả, không phải điều khoản cấm |
| **Z-Image Turbo GGUF** (`z_image_turbo-Q5_K_M.gguf`, jayn7, lượng tử từ Tongyi-MAI/Z-Image-Turbo) | **ảnh SHOT có người**, chân dung gốc, thumbnail (`titi shots`) | Apache-2.0 | Được |
| **Qwen3-4B GGUF** (`Qwen3-4B-Q5_K_M.gguf`, unsloth) | bộ mã hóa chữ của Z-Image (qua `CLIPLoaderGGUF`, type `lumina2`) | Apache-2.0 | Được |
| **ae.safetensors** (VAE Flux/Z-Image, bản Comfy-Org) | VAE của Z-Image | Apache-2.0 | Được |
| **ComfyUI-GGUF** (city96, custom node) | nạp model GGUF | Apache-2.0 | Được; chạy trên máy |
| **RealVisXL V5.0 Lightning** (`RealVisXL_V5.0_Lightning_fp16.safetensors`, SG161222) | **ảnh SHOT không người** (+ IP-Adapter weight 0,5 khi SHOT có người rơi vào đây) | CreativeML Open RAIL++-M | Được; tuân Attachment A (không mạo danh người thật, không nội dung lừa dối…) |
| **Real-ESRGAN x4plus** (`RealESRGAN_x4plus.pth`, xinntao) | phóng to bằng model trước lượt tinh chỉnh | BSD-3-Clause | Được; giữ thông báo bản quyền nếu phân phối lại (ta không phân phối) |
| ~~Juggernaut XL~~ | — | điều khoản riêng (RunDiffusion) | **Loại**: điều khoản dùng thương mại không rõ ràng |
| ~~FaceDetailer / YOLOv8 face (Ultralytics)~~ | — | AGPL-3.0 | **Không tải**: AGPL, tránh rủi ro nghĩa vụ mã nguồn |
| ~~IP-Adapter FaceID / InstantID / PuLID~~ | — | trọng số adapter Apache/MIT nhưng **bắt buộc** model nhận diện mặt insightface (`buffalo_l`, `antelopev2`) | **Không dùng**: model insightface chỉ cho nghiên cứu phi thương mại (điều khoản repo deepinsight/insightface); kênh kiếm tiền → không được. Giữ mặt bằng IP-Adapter plus-face (CLIP ViT-H, không insightface) trên RealVisXL và chữ + seed cố định trên Z-Image |
| Stable Audio Open 1.0 | sinh SFX | Stability AI Community License | Được khi doanh thu năm < 1 triệu USD, **phải đăng ký** tại stability.ai/community-license |
| t5-base | bộ mã hóa chữ cho Stable Audio | Apache-2.0 | Được |
| soundfetch | lấy âm CC0 | MIT | Công cụ; âm lấy về chỉ nhận CC0 |
| HyperFrames, GSAP | dựng hình | xem `render/node_modules/*/LICENSE` | GSAP miễn phí cho mọi mục đích (kể cả thương mại) từ 2025 |

Nguyên tắc chung của kênh: không ảnh giống người thật, không mạo danh, khai báo nội dung tổng hợp (giọng AI) khi đăng.
