# Âm thanh: nền ENV + SFX + mức trộn (12/2026)

Mục tiêu (chủ kênh, mục C): nghe được lúc làm việc và lúc ngủ — nền luôn dưới giọng, tự hạ khi có lời, không có tiếng
to đột ngột, đổi cảnh không có "đùng"/stinger; SFX bám hành động cụ thể trong câu, thưa, không lặp một file.
Mọi số nằm ở `config/pipeline.yaml` → `mix` và `rules` (ghi chú nguồn từng số: "người vận hành chọn ở bước 3 mức"
hoặc "chờ benchmark"). Code: `titi/mix.py`, `titi/sfxlib.py`, `titi/sfxgen.py`, `tools/mix_levels.py`.
Docs cũ `docs/SFX.md` (mục "KHÔNG âm nền") đã lỗi thời ở phần ENV; phần SFX/whitelist vẫn đúng.

## 1. Nền ENV

| Việc | Cách làm | Khóa |
|---|---|---|
| Mã nền của cảnh | `[ENV:mã]` trong cảnh (cái đầu tiên) > `config/scenes.yaml → scenes.<cảnh>.env` | `rules.env_allowed`, `mix.env_enabled` |
| Thư viện chưa có âm cho mã | nền dự phòng `room_tone`; không có nốt → cảnh đó không nền (preflight cảnh báo) | `mix.env_fallback` |
| Kịch bản không sửa | ENV suy ra lúc trộn, ghi `audio/mix.json → beds`, `env.scenes` (kịch bản gắn băm với cổng duyệt nên không chèn tag) | |
| Cảnh liền nhau cùng mã | một lớp liên tục, không crossfade | |
| Biến thể | `sfxlib.Picker` xoay vòng tất định theo truyện; lần đầu né file truyện liền trước mở đầu (qa kiểm) | |
| Mức | RMS 400 ms (trung vị) = giọng (`tts.line_target_rms_db`) + `env_levels[env_level]` | `mix.env_level`, `mix.env_levels` |
| Ducking | từ timeline câu: hạ `env_duck_db` bắt đầu `attack` trước câu, nâng lại trong `release`; câu cách nhau < `hold` coi như liền lời (không nhấp nhô) | `mix.env_duck_*` |
| Không to đột ngột | lọc trầm/cao; cửa sổ 400 ms nào > mức nền + `env_max_swell_db` bị ép xuống, hụt dưới mức nền − `env_max_dip_db` được nâng (≤ `env_max_boost_db`, hụt rồi vọt nghe như có gì bật ra); đỉnh lớp nền kẹp `env_peak_db` (giới hạn nhìn trước + chặn cứng) | `mix.env_highpass_hz`, `env_lowpass_hz`, `env_max_swell_db`, `env_max_dip_db`, `env_max_boost_db`, `env_peak_db` |
| Đổi cảnh | crossfade năng lượng không đổi (sin/cos) dài `env_crossfade_s`, tâm ở ranh giới cảnh; KHÔNG chèn âm gì | `mix.env_crossfade_s` |
| `[IM_LẶNG]` | nền tắt (vào/ra mềm) | `mix.env_silence_fade_s` |
| Đầu/cuối truyện | fade | `mix.env_fade_in_s`, `env_fade_out_s` |
| Vòng lặp | nhập vào thư viện: đuôi crossfade vào đầu (`sfxlib.make_loop`, sources.json `loop: true`); file cũ chưa lặp thì làm lúc trộn | `mix.env_loop_crossfade_s` |

Kiểm sau trộn (`mix.json → transitions`): trong khoảng không lời quanh mỗi ranh giới cảnh (trừ chỗ có SFX thật), RMS
cửa sổ `transition_window_s` (400 ms) không được tăng quá `mix.transition_max_jump_db` so với mức thấp nhất
`transition_span_s` trước đó. (Cửa sổ 100 ms quá mịn: kết cấu mưa/đám đông tự dao động 5–15 dB.) Vượt → log
cảnh báo; test `tests/test_mix_env.py` chặn (và có test chứng minh bộ kiểm bắt được tiếng "đùng").

## 2. SFX

- Chỉ mã trong `config/sfx_whitelist.yaml` (như cũ). Cách SFX dùng trước ≥ `rules.sfx_min_gap_s` — dày hơn thì mix bỏ
  (`sfx_dropped`, lý do "quá dày"). Lint vẫn cảnh báo `sfx_dày` từ ước tính.
- Biến thể `assets/sfx/fx/<mã>/*.wav`: thứ tự trộn theo (mã truyện, mã âm) → chạy lại cùng truyện cho cùng lựa chọn;
  dùng hết mọi biến thể mới lặp, không lặp liền; một file ≤ `rules.sfx_max_repeat_per_story` lần/truyện (vượt → bỏ SFX).
- Mức như cũ: lọc trầm 4 cực, RMS 400 ms to nhất = giọng + `sfx_rel_db`, đỉnh ≤ `sfx_peak_db` (hạ cả tiếng), fade.
  `mix.json → sfx[].peak_db` ghi đỉnh thật đã kẹp.

## 3. Thư viện: nguồn và sinh bù

Nguồn file MỚI: chỉ CC0 (`titi sfx fetch`) hoặc Stable Audio Open 1.0 sinh trên máy. Mỗi file có mục trong
`sources.json` cạnh file (provider, seed/url, prompt, giấy phép, `reviewed`). File cũ từ gói thương mại edit-bds vẫn dùng
(repo private).

```
python -m titi.sfxgen status            # mã ENV (mọi mã) + FX (whitelist) còn thiếu biến thể
python -m titi.sfxgen fill --env        # sinh bù ENV (~45 s → vòng lặp ~43 s), giữ gpu_lock, ComfyUI 127.0.0.1:8188
python -m titi.sfxgen fill --fx         # sinh bù FX whitelist (4 s)
titi sfx review <mã>                    # nghe lại (bản sinh tự nhập có reviewed: false)
```

- Prompt ENV: `gen_prompt` của mã trong `config/sfx_manifest.yaml` (nền nhẹ, đều, xa) + `sfx_gen.env_style`; negative
  thêm lời nói/nhạc/còi/tiếng đập. FX: từ `keywords`.
- Kiểm máy trước khi nhập (`sfxgen.qc`): không im, không cắt đỉnh, ENV không chênh to-nhỏ quá `qc_env_max_swing_db`
  và — sau khi xử lý như lúc trộn — không chỗ nào vọt quá `mix.transition_max_jump_db` (cùng thước đo kiểm chuyển cảnh,
  tính cả chỗ nối vòng). Trượt → sinh lại (tối đa `max_tries_per_variant`).
- `python -m titi.sfxgen audit [--remove]`: kiểm lại mọi file nền trong thư viện; `--remove` xóa file sinh máy trượt
  (file nguồn khác chỉ báo, thay tay).
- Số biến thể đích: ENV `sfx_manifest.variants_env`, FX `sfx_gen.fx_target` (hoặc `variants` riêng của mã).

## 4. Chọn mức nền (3 mức)

```
python tools/mix_levels.py                      # đoạn ~75 s tự chọn (nhiều lần đổi nền + có SFX), giọng narrator
python tools/mix_levels.py --script <script.txt> --lines 105:140 --voice "preset:Ngọc Huyền"
python tools/mix_levels.py --choose vua         # ghi mix.env_level cho mọi truyện
```

Ra `.cache/mix_levels/<truyện>_L<a>-<b>_{nho,vua,ro}.mp3` + `levels.json`. Không cấp số truyện, không ghi sổ biến thể.
Giọng đọc qua `tts.synth` (giữ gpu_lock), câu đã đọc giữ ở `.cache/mix_levels/voice_cache`.
