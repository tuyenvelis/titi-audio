# Ti Ti Audio — hướng dẫn cho Claude Code

- Đọc `docs/RULES.md` (luật đã chốt) và `docs/PIPELINE.md` trước khi sửa gì.
- Ngưỡng luật nằm ở `config/pipeline.yaml` → `rules`; mã cảnh/âm/giọng/nguyên mẫu ở `config/*.yaml`. Đổi config, không hard-code.
- Prompt LLM ở `prompts/`. Cú pháp tag kịch bản ở `prompts/r2_write.md`, parser ở `titi/script.py` — sửa cái này phải sửa cái kia.
- Mọi bước chạy trên máy (VieNeu, Whisper, ComfyUI, HyperFrames). Ngoại lệ duy nhất: gọi LLM — mặc định qua Claude Code
  (`claude -p`, gói đã đăng nhập, không key); provider API dự phòng thì key trong `.env` (không commit, không in ra).
- Sau khi sửa code: `python -m unittest discover tests`. Sửa template hình: build một cảnh, chụp vài khung kiểm tra trước khi render cả video.
- Không commit `stories/`, `.cache/`, `assets/**` (giọng mẫu, SFX thương mại, ảnh sinh), `config/pipeline.local.yaml`.
- Agent KHÔNG được tự `titi approve` (DUYỆT 1/2) — lệnh chỉ chạy trong terminal tương tác, người vận hành gõ lại số truyện.
  Ngoại lệ duy nhất: chế độ `--practice` (bài tập, không cấp số, không ghi sổ thật) được tự duyệt, nhưng cổng vẫn chặn.
  Agent viết kịch bản không được tự kết luận "đã soát đạt": pass/fail do code và cổng G1/G2 quyết.
- Trả lời người dùng bằng tiếng Việt.
