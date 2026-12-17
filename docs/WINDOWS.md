# Chỉnh Windows để một lần chạy dài không bị đứt

Một truyện 40 phút chạy liền nhiều giờ (giọng ~15 phút, sinh hình, dựng hình ~40 phút). Máy ngủ, Windows Update khởi động
lại, hoặc GPU bị app khác chiếm là những lý do hay làm đứt giữa chừng. Pipeline ghi `stories/<id>/run.log` và chạy lại
`titi run <id>` là đi tiếp từ bước dở, nhưng tránh được thì đỡ mất thời gian.

## 1. Không cho máy ngủ khi cắm điện
Settings → System → **Power & battery** (Windows 11) → **Screen, sleep & hibernate timeouts**:
- *When plugged in, put my device to sleep after*: **Never**.
- *When plugged in, turn off my screen after*: tùy (tắt màn hình không làm dừng pipeline).

Hoặc bằng lệnh (PowerShell thường):
```powershell
powercfg /change standby-timeout-ac 0
```
```powershell
powercfg /change hibernate-timeout-ac 0
```
Muốn trả lại sau khi chạy xong (ví dụ 30 phút): `powercfg /change standby-timeout-ac 30`.

Chế độ nguồn: Settings → System → Power & battery → **Power mode: Best performance** khi cắm điện.

## 2. Tạm dừng Windows Update trong lúc render
Settings → **Windows Update** → **Pause updates** → chọn 1–5 tuần. Nhớ bỏ tạm dừng sau đợt làm việc.
Đặt thêm **Active hours** (Settings → Windows Update → Advanced options) phủ giờ bạn hay chạy pipeline để Windows không tự
khởi động lại trong khung giờ đó.

## 3. GPU 6 GB: không chạy chồng
- Trước `titi run`, đóng game, trình duyệt nhiều tab video, phần mềm dựng phim. `titi run` tự bảo ComfyUI nhả VRAM và
  kiểm ổ đĩa/thư viện trước khi chạy (`--skip-check` để bỏ qua).
- Bước giọng đọc bằng OmniVoice (venv riêng), xong mới nạp Whisper nếu bật kiểm (`tts.asr_check`). Hết VRAM thì tự giảm batch theo `tts.batch_ladder`.
  Vẫn chật: đặt `tts: {asr_device: cpu}` trong `config/pipeline.local.yaml` (Whisper chạy CPU, chậm hơn).
- Không chạy `titi thumb` (ComfyUI, mẫu B) cùng lúc với `titi voice`.

## 4. Khi bị đứt
```powershell
Get-Content "stories\<id>\run.log" -Tail 20
```
```powershell
titi run <id>
```
`run.log` ghi giờ bắt đầu/kết thúc và lỗi của từng bước. Hết hạn mức Claude: lệnh báo giờ có lại, tự chờ
rồi chạy tiếp từ chỗ dở (cache theo bước) — CLAUDE.md §VẬN HÀNH.
