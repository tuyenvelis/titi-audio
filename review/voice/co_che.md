# Cơ chế tạo giọng HIỆN TẠI (đọc mã, 02/12/2026)

Báo cáo chỉ đọc: không sửa mã/config, không chạy GPU. `file:dòng` là vị trí trong repo hoặc trong `.venv/Lib/site-packages`.

## 0. Tóm tắt luồng (đúng thứ tự chạy)

`titi voice N` → `cli.cmd_voice` (titi/cli.py:132) → `tts.synth` (titi/tts.py:525)
1. Parse `script.txt` → các Event lời nói (tts.py:528).
2. Chọn giọng: `VoiceMap` — MỘT giọng clone `narrator` cho mọi tag (tts.py:125-173, config/voices.yaml:19-21).
3. Từ điển phát âm của truyện = `config/lexicon.yaml` < `config/adapt_lexicon.yaml` < `adapt/localization.json["lexicon"]` (tts.py:509-522).
4. `normalize_for_tts` (titi/textnorm.py:146) → `say` = chèn tín hiệu `[cười]`/`[thở dài]` theo cảm xúc (tts.py:46-53, 545).
5. Tách câu dài > 40 tiếng thành "parts" (tts.py:327-348, 546).
6. Băm cache (tts.py:552-554); câu đã có wav thì bỏ qua (tts.py:558).
7. Tiến trình con (`_gpu_rounds`, tts.py:459) chạy `_rounds`: tối đa 3 vòng {VieNeu đọc → hậu kỳ `_post` → Whisper chấm CER → câu CER > 0,12 đọc lại} (tts.py:444-456).
8. Ghi `voice/lines.json` (tts.py:572-581).
`titi audio N` → `mix.render` (titi/mix.py:83) → `timeline.build` (titi/timeline.py:15) → trộn numpy → `audio.master` (titi/audio.py:140) → `mix.wav`; `visual.mux` ghép vào final.mp4 bằng AAC 128 kb/s, offset 0 (titi/visual.py:107-111, config/pipeline.yaml:121).

## 1. Chuẩn hóa chữ (titi/textnorm.py)

- `normalize_for_tts` (textnorm.py:146-156): NFC → thay `…`→`...`, ngoặc kép cong → `"`, `–`/`—` → `", "` (150) → từ điển phát âm (152) → đánh vần viết tắt toàn phụ âm 2–5 chữ in hoa theo `LETTERS` (130-143; bỏ qua câu viết hoa >80 %) → số thành chữ (154; giờ `7h30`, ngày `12/3/2020`, `%`, `k`/`tr`/`đ`, số chấm nghìn/phẩy thập phân, số bắt đầu bằng 0 đọc từng chữ số; 90-105).
- Từ điển: khớp cả từ, không phân biệt hoa thường, mục dài trước, một lượt (textnorm.py:118-126). `config/lexicon.yaml` 116 dòng, ví dụ `file: phai` (52), `micro: mi crô` (53), `email: i meo` (47). Cả 2 truyện có `localization.json` lexicon `"file": "phai"`.
- Sau đó VieNeu CHUẨN HÓA LẦN HAI bằng `sea_g2p` (Normalizer + G2P + `punc_norm`): `vieneu_utils/phonemize_text.py:11, 106-147, 354-388` — chữ đã "Việt hóa" ("phai", "mi crô", "Ti Ti Audio") đi qua G2P tiếng Việt; từ không phải tiếng Việt chuẩn có thể bị G2P đọc lệch.

## 2. Tách câu ("parts")

- `max_syllables_tts: 40` (config/pipeline.yaml:66). Câu > 40 tiếng: tách sau `,;:` hoặc trước liên từ (`nhưng|rồi|vì vậy|…|còn`) (tts.py:324); mảnh vẫn dài → cắt đều theo số từ; gộp mảnh ngắn vào mảnh trước nếu tổng ≤ 40 (tts.py:327-348).
- Các mảnh đọc RIÊNG (mỗi mảnh là một prompt độc lập, mất ngữ điệu nối) rồi nối với khoảng lặng `split_gap_s: 0.18` s (pipeline.yaml:67; tts.py:409-410), không crossfade.
- Bên trong VieNeu, mỗi text còn bị `normalize_to_chunks_v3_with_gaps(max_chars=256)` chia chunk theo câu (dấu chấm/hỏi) rồi nối với lặng tối thiểu `para 0.70 / sentence 0.50 / minor 0.30` s (`vieneu/v3turbo.py:816-841`, `vieneu_utils/core_utils.py:77, 230-260`). Chunk < 20 ký tự gộp lại (phonemize_text.py:354-388).
- Thực tế 2 video: 12/1107 câu có 2 parts (005: 5, 006: 7), không câu nào > 2. Câu nhiều câu con (vd "…chuông. Là Phạm Quốc Tùng.") được VieNeu chia chunk nội bộ.

## 3. Engine VieNeu

- Gói `vieneu 3.8.5` (`.venv/Lib/site-packages/vieneu-3.8.5.dist-info`, Apache-2.0), mode `v3turbo` (pipeline.yaml:64; tts.py:229 `Vieneu(mode=…)`).
- Model: `pnnbao-ump/VieNeu-TTS-v3-Turbo` snapshot `61b85e3d…`, thư mục con `update` (305 MB) + codec `OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano` (85 MB), nằm trong `.cache/huggingface/hub` (HF_HOME = `.cache/huggingface`, pipeline.yaml:8; config.py:68-71). Đầu ra 48 kHz (`v3turbo.py:156`), codec MOSS 3840 mẫu/khung = 12,5 khung/s.
- Backend GPU PyTorch; `dtype="auto"` → **bfloat16 nếu `torch.cuda.is_bf16_supported()`, không thì float16** (`_v3_turbo_engine/inference_v3_turbo.py:460-465`). RTX 2060 (Turing, CC 7.5) không có bf16 thật: torch 2.8 thường trả True (bf16 giả lập) hoặc rơi về fp16. Không kiểm được vì không chạy GPU — **giả thuyết cần A/B** (`dtype="float32"`).
- Tham số sinh: `infer_kwargs: {}` (pipeline.yaml:68; tts.py:231, 262) → dùng mặc định gói: `temperature=0.8, top_k=25, top_p=0.95, max_new_frames=300 (=24 s), repetition_penalty=1.2, repetition_window=64, max_chars=256, apply_watermark=True` (`vieneu/v3turbo.py:781-788`). Trần khung theo độ dài phoneme `max_expected_frames` (core_utils.py:152-168; 2 khung/phoneme + 24; câu ≤ 4 tiếng trần 13 + 5/tiếng), chunk ≤ 3 tiếng mà "nói thêm" thì sinh lại tối đa `BABBLE_MAX_RETRIES=2` (core_utils.py:807; v3turbo.py:152).
- Batch: `batch_size 16`, thang hạ khi OOM `[16,8,4,1]` (pipeline.yaml; tts.py:366-385). Trong gói, chunk của mọi câu cùng giọng bị trộn thành lô, **sắp theo độ dài phoneme**, cùng trần khung của chunk dài nhất lô (v3turbo.py:584-601). Câu cùng `group` (giọng+tốc độ+gain) đọc chung lô (tts.py:396-404) — câu `thì_thầm`, `giận`… là các lô riêng.
- Watermark: gói gọi `_apply_watermark` nhưng cần `resemble-perth`; KHÔNG có trong .venv → không đóng dấu (base.py:121-144, 393-397). Không phải nguồn méo.

## 4. Clip giọng mẫu (clone)

- `narrator.voice: private/narrator_ref.wav` (voices.yaml:20) → `assets/voices/private/narrator_ref.wav`: **48 kHz, PCM 24-bit, mono, 7,68 s**, đỉnh −8,95 dBFS, RMS −21,4 dBFS (đo bằng soundfile). Đoạn 0,40–8,08 s của bản sạch, SNR 28,6 dB, CV năng lượng 0,421, tỉ lệ khung có tiếng 0,693 (manifest.json).
- Nguồn: `narrator_sample.mp3` = **MP3 44,1 kHz 122 kb/s của một giọng AI tổng hợp** ("giọng AI tổng hợp, do chủ kênh cung cấp", manifest.json). Phổ clip mẫu: −20 dB ở 11–12 kHz, −37 dB ở 15–16 kHz, −55 dB trên 16 kHz (so với 1–2 kHz) → dấu lọc thông thấp của MP3; clone của một giọng TTS khác qua MP3 = "bản sao của bản sao".
- titi chuẩn bị clip (titi/voice_clone.py:61-160): giải mã → mono 48 kHz → `silenceremove` −50 dB hai đầu → chuẩn RMS −20 dB, đỉnh ≤ −1 dB → chọn đoạn sạch nhất 3–8 s cắt tại chỗ nghỉ (voices.yaml:51-66).
- VieNeu nhận clip (tts.py:238-244 `add_voice("clip:"+sha1(ref)[:12], ref)`): `_preclean_reference_audio` librosa `trim(top_db=30)` (v3turbo.py:78-134) → `prepare_reference(max_seconds=8.0)` chỉ lấy 8 s đầu, **khử ồn ONNX và lấy mẫu lại 44,1 kHz** (inference_v3_turbo.py:40, 138-148), speaker embedding (fbank 16 kHz) + mã tham chiếu MOSS (48 kHz). Tức clip: 44,1k MP3 → 48k → khử ồn 44,1k → codec 48k.
- `ref_sig` (khóa cache câu) = sha1 NỘI DUNG file clip (tts.py:495-507), nên clone lại → mọi câu đọc lại.

## 5. Cảm xúc trên một giọng

Không đổi cao độ (pitch luôn 1.0, tts.py:167). Mỗi cảm xúc chỉ đổi: **tốc độ** (atempo), **gain_db** (cộng vào mức RMS đích), `pause_s` (không dùng hiện tại) và **tín hiệu phi ngôn ngữ** `[cười]`/`[thở dài]` chèn vào chữ (VieNeu đổi thành `<|emotion_k|>`, phonemize_text.py:122-147).
- Lệch so với trung tính nhân `single.style_scale: 0.5` (voices.yaml:30; tts.py:142-154): speed cuối = 1,10 × (1 + (s−1)·0,5); gain cuối = gain·0,5.
- Kết quả thực tế: bình_thường 1,100 · lạnh_lùng 1,0835 (−0,5 dB) · giận 1,1275 (+0,75 dB) · mỉa_mai 1,089 + `[cười]` đầu câu ở 1/3 câu · thì_thầm 1,078 (−3,5 dB) · sợ 1,0615 (−1 dB) · vui 1,1165 + `[cười]` cuối 1/3 câu · khóc 1,0615 + `[thở dài]` 1/2 câu (voices.yaml:41-48). Chọn câu có tín hiệu theo băm chữ (tts.py:50-52).
- Cảm xúc KHÔNG được truyền vào model (không có prompt cảm xúc; v3 Turbo bỏ `style`, v3turbo.py:188-191) — giọng đọc mọi cảm xúc như nhau, chỉ khác tốc độ/độ lớn.

## 6. Tăng tốc ×1,1

- `voices.yaml:17 speed: 1.10` nhân hệ số cảm xúc (tts.py:157). VieNeu không có tham số tốc độ gốc.
- Trong `_post` (tts.py:590-617): ghi bản thô 48 kHz `*.raw.wav` (596) → nếu speed ≠ 1 → `A.pitch_tempo` (601) = ffmpeg `-af atempo=<speed>` (audio.py:94-115, `tts.stretch: atempo` pipeline.yaml:83). atempo = WSOLA của ffmpeg (ghép các khung chồng lấp, giữ cao độ).
- Áp cho **100 % câu** (không câu nào speed 1,0). Bản thô trước atempo bị xóa (tts.py:616-617) → không đo được méo do atempo trên dữ liệu có sẵn.

## 7. Kiểm Whisper

- Model `large-v3-turbo` (config/pipeline.local.yaml:6 ghi đè `large-v3` ở pipeline.yaml:73), CUDA float16 (tts.py:287-289), thư mục `.cache/huggingface/whisper/large-v3-turbo` (util.py:144-161).
- `transcribe(language="vi", beam_size=3, vad_filter=False)` trên wav ĐÃ hậu kỳ (đã atempo), lấy mẫu lại 16 kHz (tts.py:297).
- Bản chép được chuẩn hóa lại cùng từ điển (tts.py:299), rồi `asr_fold`: bỏ dấu câu, bí danh (`tt audio`→`ti ti audio`…), **gộp phụ âm đầu tr=ch, gi=d, r=d, s=x** (pipeline.yaml:77-81; tts.py:303-312).
- "CER" = `1 − difflib.SequenceMatcher.ratio()` trên chuỗi bỏ dấu cách (tts.py:315-320) — không phải CER Levenshtein chuẩn (ratio = 2·khớp/(tổng độ dài) → thường thấp hơn CER thật).
- Ngưỡng `max_cer: 0.12` (pipeline.yaml:76). Câu vượt → đọc lại, **tối đa `max_retakes: 3` vòng tổng** (= 1 lần đầu + 2 lần đọc lại) (pipeline.yaml:82; tts.py:448-454); giữ bản CER thấp nhất (`.best.wav`, tts.py:432-435, 620-629). Hết vòng vẫn > 0,12 → `flag: true` trong lines.json, **câu vẫn được trộn vào video** (timeline.py:44-45 chỉ chép cờ). `titi voice --flagged` đọc lại câu cờ (tts.py:559-560).

## 8. Hậu kỳ từng câu (`_post`, tts.py:590-617) — POST_VERSION 2

1. Ghép parts (lặng 0,18 s) → ghi raw 48 kHz 24-bit (ffmpeg, audio.py:28-35).
2. atempo (§6), `-ar 48000`.
3. Đọc lại 48 kHz mono → `trim` −45 dBFS trên |mẫu|, đệm 30 ms (audio.py:59-65; pipeline.yaml:70).
4. Chuẩn RMS phần có tiếng (khung 20 ms > −45 dB) về `−20 + gain_db` dBFS (tts.py:607; audio.py:46-56).
5. Đỉnh > −1 dBFS → hạ cả câu (không kẹp) (tts.py:608-611).
6. Fade-in 10 ms / fade-out 20 ms (tts.py:612). Lưu `voice/lines/<băm>.wav` 48 kHz PCM24.

## 9. Timeline + trộn + master

- Khoảng nghỉ: sau câu 0,28 s; đổi người nói +0,22; đổi cảnh 0,9; SFX 0,7; quảng cáo 0,8; phần 0,6; đuôi 2,0 (pipeline.yaml:88-96; timeline.py:41-49). Câu nối bằng lặng tuyệt đối (không âm nền).
- Trộn numpy theo khúc 30 s, cộng đơn giản (mix.py:133-152); SFX lọc trầm, RMS −32, đỉnh ≤ −16 dB (mix.py:67-79).
- Master: độ lợi tĩnh tới −14 LUFS + `alimiter` (lấy mẫu ×4 = 192 kHz, attack 5 ms, release 80 ms) chặn ở −1,7 dBTP (audio.py:140-161). Đo thật: 005 vào −21,77 LUFS, +7,77 dB, bộ giới hạn chạm 0,0014 % mẫu; 006 +7,75 dB, 0,0012 % (audio/mix.json) → **master không ép giọng**.
- final.mp4: AAC 128 kb/s (visual.py:111).

## 10. Cache

- Băm câu = sha1(say, ref_sig, pitch, speed, gain_db, engine, vieneu_mode, parts nếu >1, POST_VERSION, stretch, pause_s≠0) (tts.py:552-554). Wav đã có → không đọc lại, CER lấy từ lines.json cũ (tts.py:558, 575).
- VieNeu cache clip tham chiếu theo blake2b nội dung (v3turbo.py:340-369); phonemize có cache (phonemize_text.py:106).
- Hệ quả: đổi `infer_kwargs` (temperature…) hay dtype **không nằm trong băm** → không tự đọc lại.

## 11. Những chỗ có thể gây méo/khó nghe (xếp theo khả năng, kèm bằng chứng)

1. **Clip mẫu kém gốc**: giọng AI tổng hợp → MP3 122 kb/s 44,1 kHz → nhiều lần đổi tần số (44,1→48→khử ồn 44,1→codec 48) → speaker embedding + mã tham chiếu học cả dấu vết codec MP3/TTS cũ. Câu đầu ra có băng thông thực ~10 kHz (99,99 % năng lượng < 10,5 kHz, trung vị trên 111 câu mẫu) — giọng "đục/ù". Đo cả clip chỉ 7,68 s, CV 0,42.
2. **atempo ×1,06–1,13 trên 100 % câu**: WSOLA trên tiếng từ codec thần kinh dễ sinh "rung/lặp mảnh/âm kim loại" ở nguyên âm kéo dài và chỗ chuyển phụ âm; mã ghi CER atempo = bản gốc (pipeline.yaml:83) nhưng CER không đo độ tự nhiên. Không đo được vì bản thô bị xóa.
3. **Câu ngắn ≤ 6 tiếng**: CER trung bình 0,024 (0–4 tiếng) và 0,017 (5–9 tiếng) so với 0,005 (25–29 tiếng); 24 % câu 0–4 tiếng có CER > 0,05. VieNeu nói câu ngắn kém ổn định (gói có cả cơ chế chống "nói thêm" riêng cho chunk ≤ 3 tiếng).
4. **Tín hiệu `[cười]`** (mỉa_mai/vui): 5/17 câu có tín hiệu có CER ≥ 0,057 (đều là `[cười]` đầu câu mỉa_mai ở 005; 2 trong số đó bị cờ/gần ngưỡng); tiếng cười làm chậm câu (tốc độ 0,55–0,74× trung vị) và lẫn vào lời. Tương quan Spearman tín hiệu–CER +0,14 (p 5e-6) — mạnh nhất trong các đặc trưng.
5. **Độ chính xác số**: bf16 (giả lập) / fp16 trên RTX 2060 khi lấy mẫu token (temperature 0,8, top_k 25) — chưa kiểm, cần A/B float32.
6. **Cổng Whisper lỏng**: ngưỡng 0,12 theo "1−ratio" (dễ dãi hơn CER thật), gộp tr/ch, s/x, gi/d/r (giấu đúng loại lỗi "nghe không rõ phụ âm"), chỉ 3 vòng, câu cờ vẫn lên video (6 câu). 95/1107 câu (8,6 %) có CER 0,05–0,154 đã qua cổng.
7. **Ghép mảnh**: câu > 40 tiếng tách thành prompt riêng, nối lặng 0,18 s không crossfade, ngữ điệu reset giữa câu (12 câu). Trong VieNeu, câu con nối lặng 0,3–0,7 s.
8. Từ mượn Việt hóa đi qua G2P tiếng Việt lần nữa: "mi crô" (1 câu) CER 0,123; 4 câu "Ti Ti Audio" CER 0,088–0,10 (có thể một phần do Whisper chép tên kênh khác cách mà bí danh chưa phủ); "phai" (59 câu) phần lớn ổn, vài câu 0,06–0,13 (đứng đầu câu: "phai sai được…").
Không phải nguyên nhân (đo được): clipping (0 mẫu ≥ 0,99; đỉnh cao nhất −3,0 dBFS), master (giới hạn chạm ~0,001 % mẫu), lặng bất thường (lặng giữa câu lớn nhất 0,76 s, đầu/cuối ≤ 0,5 s), lệch mức (RMS có tiếng −20 ± 0,5 dB).

## 12. Đo đạc (cách tính trong metrics_*.csv)

- Âm tiết = tách khoảng trắng của `say` sau khi bỏ `[tín hiệu]` và dấu câu; `syl_per_s` = âm tiết / thời lượng file; `rate_ratio` = so trung vị truyện (câu ≥ 4 tiếng; 005: 4,904; 006: 4,926 tiếng/s).
- Đỉnh mẫu, đỉnh "thật" (lấy mẫu ×4 `resample_poly`), tỉ lệ mẫu ≥ 0,99 (clip) và ≥ 0,89 (−1 dBFS).
- Lặng: khung RMS 20 ms < −45 dBFS; lặng đầu/cuối; số đoạn lặng giữa câu > 0,6 s và đoạn dài nhất.
- Phổ (khung 40 ms Hann, khung trong 35 dB của khung to nhất): độ phẳng phổ 100 Hz–8 kHz (trung vị, p95), tỉ lệ năng lượng > 8 kHz, < 300 Hz; bước nhảy mức lớn nhất giữa hai khung 20 ms; z robust (median/MAD) trong từng truyện.
- `badness` = 3·min(CER,0,5)/0,12 + 1,5·|ln rate_ratio|/ln 1,3 (câu ≥ 4 tiếng) + 1·[(lặng giữa−0,6)/0,6 + (lặng đầu−0,3)/0,3 + (lặng cuối−0,3)/0,3, phần dương] + 1·[(z_phẳng−3)/3 + (z_HF−3)/6, phần dương] + 0,5·[(|z mức so với −20+gain_db|−3)/3 + 2·có clipping].
- Bộ chấm chất lượng tự động (MOS): **không có cái nào chạy được offline**. torchaudio 2.8 có mã `SQUIM_OBJECTIVE/SQUIM_SUBJECTIVE` nhưng chưa có trọng số trong cache (sẽ tải ~ vài chục MB khi gọi); không có speechmos/DNSMOS, UTMOS, NISQA, pesq. Ứng viên (chưa cài): DNSMOS P.835 ONNX (Microsoft DNS-Challenge, MIT, ~3 file ONNX vài MB, chạy CPU); UTMOS22 / UTMOSv2 (MIT, ~100 MB–1 GB, PyTorch); NISQA (giấy phép trọng số cần kiểm lại trước khi dùng — có thể chỉ phi thương mại, ~50 MB); TorchAudio-SQUIM (BSD mã, trọng số ~ 30 MB tải khi dùng). Lưu ý: các bộ này huấn luyện chủ yếu tiếng Anh.
