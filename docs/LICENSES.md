# Giấy phép model và công cụ chạy trên máy

Tóm tắt điều kiện dùng cho kênh YouTube kiếm tiền. Đây là ghi chép đọc điều khoản, không phải tư vấn pháp lý — điều khoản gốc
ở link từng mục mới là căn cứ.

| Thành phần | Dùng ở | Giấy phép | Dùng thương mại / ghi chú |
|---|---|---|---|
| VieNeu-TTS v3 Turbo + giọng preset | giọng đọc | Apache-2.0 (model card) | Được, kể cả nội dung kiếm tiền; đồng ý của người đọc chỉ bảo đảm cho giọng preset. Clone giọng khác phải có quyền. |
| MOSS-Audio-Tokenizer-Nano | codec của VieNeu | Apache-2.0 | Được |
| faster-whisper large-v3-turbo | kiểm tra giọng, nhận diện tiếng Trung | MIT (Whisper) | Được |
| **Z-Image Turbo GGUF** (`z_image_turbo-Q5_K_M.gguf`, jayn7, lượng tử từ Tongyi-MAI/Z-Image-Turbo) | **ảnh thumbnail** (`titi thumb`) | Apache-2.0 | Được |
| **Qwen3-4B GGUF** (`Qwen3-4B-Q5_K_M.gguf`, unsloth) | bộ mã hóa chữ của Z-Image (qua `CLIPLoaderGGUF`, type `lumina2`) | Apache-2.0 | Được |
| **ae.safetensors** (VAE Flux/Z-Image, bản Comfy-Org) | VAE của Z-Image | Apache-2.0 | Được |
| **ComfyUI-GGUF** (city96, custom node) | nạp model GGUF | Apache-2.0 | Được; chạy trên máy |
| RealVisXL V5.0 Lightning (`RealVisXL_V5.0_Lightning_fp16.safetensors`, SG161222) | **chỉ dự phòng thumbnail** khi Z-Image lỗi | CreativeML Open RAIL++-M | Được; tuân Attachment A (không mạo danh người thật, không nội dung lừa dối…) |
| ~~SDXL base 1.0~~ | — (đã gỡ cùng hướng ảnh theo SHOT, 30/11/2026) | CreativeML Open RAIL++-M | **Không dùng nữa** |
| ~~SDXL-Lightning 8 bước~~ | — (đã gỡ) | CreativeML Open RAIL++-M | **Không dùng nữa** |
| ~~ComfyUI_IPAdapter_plus~~, ~~IP-Adapter plus-face SDXL~~, ~~CLIP ViT-H-14~~ | — (giữ mặt nhân vật, đã gỡ) | GPL-3.0 / Apache-2.0 / MIT | **Không dùng nữa** |
| ~~Real-ESRGAN x4plus~~ | — (phóng to trong workflow cũ, đã thay bằng Lanczos) | BSD-3-Clause | **Không dùng nữa** |
| ~~Juggernaut XL~~ | — | điều khoản riêng (RunDiffusion) | **Loại**: điều khoản dùng thương mại không rõ ràng |
| ~~FaceDetailer / YOLOv8 face (Ultralytics)~~ | — | AGPL-3.0 | **Không tải**: AGPL, tránh rủi ro nghĩa vụ mã nguồn |
| ~~IP-Adapter FaceID / InstantID / PuLID~~ | — | adapter Apache/MIT nhưng **bắt buộc** model insightface | **Không dùng**: model insightface chỉ cho nghiên cứu phi thương mại |
| Stable Audio Open 1.0 | sinh SFX | Stability AI Community License | Được khi doanh thu năm < 1 triệu USD, **phải đăng ký** tại stability.ai/community-license |
| t5-base | bộ mã hóa chữ cho Stable Audio | Apache-2.0 | Được |
| soundfetch | lấy âm CC0 | MIT | Công cụ; âm lấy về chỉ nhận CC0 |
| NumPy | tranh tô màu (titi/art), âm thanh | BSD-3-Clause | Được |
| OpenCV (`opencv-python-headless`) | tranh tô màu: raster nét, vùng, renderer | Apache-2.0 (OpenCV ≥ 4.5) / MIT (gói wheel) | Được |
| SciPy | tranh tô màu: Voronoi, lấp vùng | BSD-3-Clause | Được |
| Pillow | chữ trên video (thẻ, nhãn sổ, chữ trôi) | MIT-CMU (HPND) | Được |
| Be Vietnam Pro, Playfair Display (`titi/art/fonts/`, từ github.com/google/fonts) | chữ trên video | SIL Open Font License 1.1 | Được, nhúng/render vào video; kèm `OFL-*.txt`, nguồn ở `SOURCES.txt` |
| HyperFrames, GSAP | chỉ còn dựng thumbnail | xem `render/node_modules/*/LICENSE` | GSAP miễn phí cho mọi mục đích (kể cả thương mại) từ 2025 |

Nguyên tắc chung của kênh: không ảnh giống người thật, không mạo danh; khi đăng trả lời đúng câu hỏi "nội dung đã thay đổi/tổng hợp" của YouTube Studio (giọng AI; hình video là tranh do code vẽ, không chân thật).
