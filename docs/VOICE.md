# Giọng: một giọng narrator (clone) cho cả dẫn và thoại

Chủ kênh 12/2026: cả truyện đọc bằng **một giọng** (`config/voices.yaml → mode: single`, giọng `narrator`).
Mọi tag `[DẪN]` / `[NAM:…]` / `[NỮ:…]` đọc bằng giọng đó. Kịch bản không đổi cú pháp; tag thoại vẫn điều cảm xúc và nhịp.

## VieNeu-TTS v3 Turbo cần gì ở giọng tham chiếu (đọc mã gói `vieneu` trong .venv)

| Mục | Giá trị | Nguồn trong gói |
|---|---|---|
| Độ dài | chỉ dùng **8 s đầu** (phần sau bị cắt) | `_v3_turbo_engine/inference_v3_turbo.py: _MAX_REF_SECONDS = 8.0`, `prepare_reference` |
| Tần số | đọc mọi tần số (soundfile), tự lấy mẫu lại: codec MOSS **48 kHz** (3840 mẫu/khung), speaker embedding fbank 16 kHz, khử ồn 44,1 kHz | `SAMPLE_RATE = 48000`, `speaker/fbank.py`, `onnx_denoiser.py` |
| Kênh | trộn về mono | `_load_mono`, `_preclean_reference_audio` |
| Tiền xử lý của gói | cắt lặng mép (librosa `top_db=30`) + khử ồn ONNX khi `add_voice` | `v3turbo.py` |
| Lời mẫu | **không cần** (`ref_phonemes` không dùng ở v3 Turbo) | `prompt_v3_turbo.build_prompt_2d` |

Nên ta giao: WAV 48 kHz mono, đã cắt lặng đầu/cuối, chuẩn mức, dài trong `clone.ref_seconds` (trần 8 s), là đoạn sạch nhất
của mẫu. Lời Whisper của đoạn chỉ ghi lại (`narrator.ref_text`) để kiểm.

## Clone — `titi voices clone`

```
titi voices clone --sample <file mẫu> --consent <file đồng ý> [--owner "Tên người đồng ý"] [--name narrator]
titi voices clone --sample <file mẫu> --ai-generated [--name narrator]     # giọng AI tổng hợp do chủ kênh cung cấp
```

- Giọng người thật: thiếu `--consent`, file không có hoặc rỗng → lỗi, không làm gì. `--ai-generated` bỏ yêu cầu này.
- Chép mẫu (+ file đồng ý) vào `assets/voices/private/` (git ignore), ghi `private/manifest.json`: nguồn, `source_kind`
  (`ai_generated` | `human_consented`), sha1 mẫu/đồng ý/tham chiếu, ngày, người đồng ý, đoạn đã chọn.
- Xử lý (ffmpeg): mono, `clone.sample_rate`, cắt lặng đầu/cuối (`clone.silence_db`), chuẩn RMS (`clone.target_rms_db`, đỉnh ≤ `clone.peak_db`).
- Chọn đoạn tham chiếu: cắt tại chỗ nghỉ, dài trong `clone.ref_seconds`, loại đoạn clipping; điểm = SNR so nền ồn − độ dao
  động năng lượng + tỉ lệ khung có tiếng + độ dài (`clone.score_weights`). Lời bằng faster-whisper (`tts.asr_model`).
- Ghi khối `narrator:` trong `config/voices.yaml` (trỏ `private/<name>_ref.wav` + `ref_text`) và mục **Giọng clone** trong
  `docs/LICENSES.md` (giữa hai dấu `titi:voice-clone`, không sửa tay): nguồn mẫu, sha1, đồng ý/quyền dùng, ngày, và nhắc
  xác minh giấy phép thương mại VieNeu (với giọng AI: thêm nhắc điều khoản dịch vụ đã tạo giọng mẫu) trước khi bật kiếm tiền.

Quay về preset: thay khối `narrator:` bằng `narrator_fallback`. Quay về nhiều giọng: `mode: multi` + bỏ comment khối LEGACY.

## Nghe thử — `titi voices test [--name narrator]`

Đọc đoạn kiểm tra cố định `voices.yaml → test_passage` (chung mọi giọng: dẫn, đối đáp nam/nữ, câu hỏi, số, cảnh căng)
→ `.cache/voice_test/<name>.mp3` (+ `.wav`, từng câu trong `<name>/`, báo cáo `<name>.json`) và CER Whisper từng câu
(như bước voice; ngưỡng `tts.max_cer`). Giữ `gpu_lock`.

## Cảm xúc trên một giọng

`emotion_style` (speed, gain_db, pause_s, tín hiệu `[thở dài]`/`[cười]`) vẫn áp cho tag thoại, nhưng độ lệch so với trung
tính nhân `single.style_scale` (biến thiên nhẹ); `single.dialogue` thêm lệch chung cho mọi câu thoại; `single.cues` bật/tắt tín
hiệu. `pause_s` = lặng thêm cuối câu. Các số này do người vận hành chọn sau khi nghe `titi voices test`.

## Kiểm mềm "ai đang nói" — `titi/adapt/whospeaks.py`

Một giọng thì người nghe chỉ biết ai nói nhờ lời dẫn và xưng hô. `whospeaks.check(cfg, script_text)` → danh sách
`{id (số dòng), line, reason, source}` — **cảnh báo**, không chặn cổng:
- code: hai câu thoại liền nhau đổi người nói, câu sau không gọi/nhắc tên người trong cặp và không có dẫn ngắn
  (≤ `whospeaks.short_narration_max_syllables` âm tiết) nêu tên người nói ngay sau → ứng viên;
- LLM (`config/adapt.yaml → models.check`, prompt `prompts/adapt_whospeaks.md`): đọc theo cửa sổ cảnh, đã bỏ hết tag
  người nói, trả câu thoại người nghe không biết ai nói. Code chỉ nhận id là câu thoại của cửa sổ.
