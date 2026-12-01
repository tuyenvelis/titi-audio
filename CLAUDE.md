# Ti Ti Audio — hướng dẫn cho Claude Code

- Đọc `docs/RULES.md` (luật đã chốt) và `docs/PIPELINE.md` trước khi sửa gì.
- Ngưỡng luật nằm ở `config/pipeline.yaml` → `rules`; mã cảnh/âm/giọng/nguyên mẫu ở `config/*.yaml`. Đổi config, không hard-code.
- Prompt LLM ở `prompts/`. Cú pháp tag kịch bản ở `prompts/adapt_translate.md` (bản trung thành) và
  `prompts/adapt_dramatize.md` (bản nâng), parser ở `titi/script.py` — sửa cái này phải sửa cái kia.
- Remake = dịch chuyển thể (`titi/adapt`, docs/ADAPT.md): G0 → G1 → G2, pass/fail do code; bước sau cổng tự từ chối.
- Mọi bước chạy trên máy (VieNeu, Whisper, ComfyUI cho thumbnail, titi/art cho hình). Ngoại lệ duy nhất: gọi LLM — mặc định qua Claude Code
  (`claude -p`, gói đã đăng nhập, không key); provider API dự phòng thì key trong `.env` (không commit, không in ra).
- Sau khi sửa code: `python -m unittest discover tests`. Sửa template hình: build một cảnh, chụp vài khung kiểm tra trước khi render cả video.
- Không commit `stories/`, `.cache/`, `assets/**` (giọng mẫu, SFX thương mại, ảnh sinh), `config/pipeline.local.yaml`.
- Agent KHÔNG được tự `titi approve` (DUYỆT 1/2) — lệnh chỉ chạy trong terminal tương tác, người vận hành gõ lại số truyện.
  Ngoại lệ duy nhất: chế độ `--practice` (bài tập, không cấp số, không ghi sổ thật) được tự duyệt, nhưng cổng vẫn chặn.
  Agent viết kịch bản không được tự kết luận "đã soát đạt": pass/fail do code và cổng G1/G2 quyết.
- SAI CÂU NÀO SỬA CÂU ĐÓ: mọi bước sửa kịch bản chỉ thay các câu có id trong danh sách lỗi (code so theo id; đổi câu ngoài danh
  sách thì hủy lần sửa), một vòng; lỗi còn lại ghi cảnh báo. Cấm sinh lại cả cảnh/lượt/hồi để sửa lỗi.
- Tác vụ con (sub-agent, tiến trình nền): mỗi tác vụ có thời hạn (mặc định 2 giờ) và ngân sách lượt gọi; hết thì tự dừng và báo.
  Lệnh DỪNG của chủ kênh = dừng mọi tác vụ con và tắt mọi tiến trình nền. Báo cáo luôn kê tác vụ con đang chạy.
- Trả lời người dùng bằng tiếng Việt.
