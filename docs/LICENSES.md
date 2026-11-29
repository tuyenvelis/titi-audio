# Giấy phép model và công cụ chạy trên máy

Tóm tắt điều kiện dùng cho kênh YouTube kiếm tiền. Đây là ghi chép đọc điều khoản, không phải tư vấn pháp lý — điều khoản gốc
ở link từng mục mới là căn cứ.

| Thành phần | Dùng ở | Giấy phép | Dùng thương mại / ghi chú |
|---|---|---|---|
| VieNeu-TTS v3 Turbo + giọng preset | giọng đọc | Apache-2.0 (model card) | Được, kể cả nội dung kiếm tiền; đồng ý của người đọc chỉ bảo đảm cho giọng preset. Clone giọng khác phải có quyền. |
| MOSS-Audio-Tokenizer-Nano | codec của VieNeu | Apache-2.0 | Được |
| faster-whisper large-v3-turbo | kiểm tra giọng, nhận diện tiếng Trung | MIT (Whisper) | Được |
| SDXL base 1.0 | ảnh dự phòng | CreativeML Open RAIL++-M | Được; tuân danh sách hành vi cấm (Attachment A) |
| **SDXL-Lightning 8 bước** (`sdxl_lightning_8step.safetensors`, ByteDance) | ảnh SHOT, chân dung | CreativeML Open RAIL++-M | Được — "Licensor claims no rights in the Output"; tuân Attachment A |
| **ComfyUI_IPAdapter_plus** (cubiq, custom node, ghim commit `a0f451a`) | giữ khuôn mặt nhân vật | GPL-3.0 | Chỉ là phần mềm chạy trên máy, không phân phối lại → không phát sinh nghĩa vụ GPL. Repo ở chế độ "chỉ bảo trì" từ 04/2025. |
| **IP-Adapter plus-face SDXL ViT-H** (`ip-adapter-plus-face_sdxl_vit-h.safetensors`, h94) | giữ khuôn mặt | Apache-2.0 | Được |
| **CLIP ViT-H-14 laion2B-s32B-b79K** (bộ mã hóa ảnh cho IP-Adapter, bản h94 2,53 GB) | giữ khuôn mặt | MIT | Được; model card LAION ghi "triển khai" nằm ngoài phạm vi khuyến nghị — là lưu ý của tác giả, không phải điều khoản cấm |
| Stable Audio Open 1.0 | sinh SFX | Stability AI Community License | Được khi doanh thu năm < 1 triệu USD, **phải đăng ký** tại stability.ai/community-license |
| t5-base | bộ mã hóa chữ cho Stable Audio | Apache-2.0 | Được |
| soundfetch | lấy âm CC0 | MIT | Công cụ; âm lấy về chỉ nhận CC0 |
| HyperFrames, GSAP | dựng hình | xem `render/node_modules/*/LICENSE` | GSAP miễn phí cho mọi mục đích (kể cả thương mại) từ 2025 |

Nguyên tắc chung của kênh: không ảnh giống người thật, không mạo danh, khai báo nội dung tổng hợp (giọng AI) khi đăng.
