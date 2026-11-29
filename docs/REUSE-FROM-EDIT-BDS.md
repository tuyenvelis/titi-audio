# Những gì lấy từ edit-bds (nhánh claude/youtube-y02)

| Lấy | Ở repo mới | Ghi chú |
|---|---|---|
| Cách nhúng font woff2 + gsap của `scripts/build-video.mjs` | `render/build-scene.mjs` | viết lại cho spec cảnh |
| Quy ước HyperFrames + luật tránh lỗi GSAP (TOOLKIT §5.5) | `render/templates/scene.html`, `docs/VISUAL.md` | thêm luật mốc âm |
| `scripts/yt/*` (auth, report, reach, channel, lib) | `tools/yt/` | đổi đường dẫn; `yt-report --project stories/…` vẫn tra điểm rơi → câu thoại |
| `docs YOUTUBE-API.md` | `docs/YOUTUBE-API.md` | |
| Ý tưởng `scripts/asr/transcribe.py` (faster-whisper large-v3) | `titi/ingest.py`, `titi/tts.py` (Checker) | dùng GPU |
| Phân nhóm + chuẩn mức SFX của `sfx-import.mjs` | `titi/sfxlib.py` | mức mới cho truyện |
| Gán phiên bản SFX theo cảnh của `sfx-cues.mjs` | `sfxlib.Picker` | thêm chống lặp giữa truyện |
| Bài học `tron-am-truoc.mjs` (Windows ENAMETOOLONG) | `titi/mix.py` | trộn numpy theo khúc, không gọi ffmpeg nhiều đầu vào |
| `join-chapters.mjs` (srt, youtube-chapters, chapters.json) | `titi/seo.py`, `titi/timeline.py` | |
| ~25 tiếng trong `sfx/` | `titi sfx import-legacy` | gói thương mại → private |
| Ghi chú Windows (npx cần shell) | `titi/util.run` | |

Không lấy: phụ đề + ngắt dòng, align.mjs (TTS từng câu đã biết mốc), hoạt hình vẽ tay từng video, bản đồ/3D, preset chữ BĐS,
Gemini TTS (thay bằng VieNeu chạy trên máy).

## Học từ các repo phụ đề Bilibili
| Repo | Lấy gì |
|---|---|
| DavinciEvans/bilibili-subtitle-download-skill | luồng view → cid → player/v2 → subtitle_url → body[].content; phụ đề cần cookie |
| IndieKKY/bilibili-subtitle | dùng player/wbi/v2, lọc subtitle_url rỗng (AI chưa đăng nhập), http→https, hỗ trợ av/BV, nhiều P |
| AdvMaple/bilibili-subtitle-download-plugin | không dùng: viết cho bilibili.tv (bản quốc tế), không phải bilibili.com |
