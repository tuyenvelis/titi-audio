"""Tiến trình đọc giọng OmniVoice (k2-fsa) — chạy bằng Python của venv RIÊNG có omnivoice (tts.omnivoice.python), không
import gì của titi. titi.tts.OmniEngine mở tiến trình này một lần mỗi bước giọng, nạp mô hình một lần, rồi gửi từng lô.

Giao thức (một dòng JSON mỗi lượt, UTF-8):
  vào: {"texts": [...], "ref": "<wav mẫu>", "ref_text": "<lời mẫu>", "out": "<thư mục>", "opt": {...}}
  ra : {"files": ["<out>/000.npy", ...]}  hoặc  {"error": "..."}
  dòng đầu ra khi sẵn sàng: {"ready": true, "sr": 24000}

Cách đọc (docs/VOICE.md §OmniVoice, chủ kênh 17/12/2026 "đọc oke"):
- Mỗi chữ gửi vào đọc MỘT lượt (không để OmniVoice tự chia khúc 15 s — nó cắt cả ở dấu phẩy, cross-fade ăn tiếng).
- Tắt hậu kỳ của OmniVoice (cắt lặng, fade, pad): titi tự cắt lặng/chuẩn mức ở _post.
- speed < 1: OmniVoice chốt độ dài theo số chữ; ước hụt thì nén câu, bỏ chữ.
- use_kernels=False + USE_HUB_KERNELS=0: không tự tải mã tăng tốc từ HuggingFace (cần triton, lỗi trên Windows).
"""
import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("USE_HUB_KERNELS", "0")


def main() -> None:
    # chạy với -I (bỏ qua PYTHON* trong môi trường) → tự đặt UTF-8, không thì Windows đọc ống dẫn bằng cp1252 (chữ Việt thành rác)
    for st in (sys.stdin, sys.stdout, sys.stderr):
        st.reconfigure(encoding="utf-8")
    import numpy as np
    import torch
    from omnivoice import OmniVoice

    model_id = sys.argv[1] if len(sys.argv) > 1 else "k2-fsa/OmniVoice"
    dev = "cuda:0" if torch.cuda.is_available() else "cpu"
    model = OmniVoice.from_pretrained(model_id, device_map=dev, dtype=torch.float16 if dev != "cpu" else torch.float32,
                                      use_kernels=False)
    prompts: dict = {}
    out = sys.stdout
    sys.stdout = sys.stderr          # log của thư viện không lẫn vào kênh trả lời
    out.write(json.dumps({"ready": True, "sr": int(model.sampling_rate)}) + "\n")
    out.flush()
    for line in sys.stdin:
        if not line.strip():
            continue
        cur = None
        try:
            job = json.loads(line)
            key = (job["ref"], job.get("ref_text") or "")
            if key not in prompts:
                prompts[key] = model.create_voice_clone_prompt(ref_audio=job["ref"], ref_text=job.get("ref_text") or None)
            opt = job.get("opt") or {}
            d = Path(job["out"])
            d.mkdir(parents=True, exist_ok=True)
            files = []
            for i, t in enumerate(job["texts"]):
                t0 = time.time()
                cur = t
                if opt.get("raw"):
                    # chủ kênh 27/12/2026: một dòng kịch bản = MỘT lượt, đọc trọn — không tự chia khúc (audio_chunk_threshold),
                    # không cắt lặng giữa câu / fade / đệm (postprocess_output, fade, pad); độ dài do titi tính theo âm tiết
                    # (OmniVoice bắt buộc có độ dài; bộ ước sẵn đếm chữ cái → hụt → nuốt chữ)
                    durs = opt.get("durations") or []
                    kw = {"duration": float(durs[i])} if i < len(durs) and durs[i] else {}
                    w = model.generate(text=t, voice_clone_prompt=prompts[key], postprocess_output=False, fade_duration=0.0,
                                       pad_duration=0.0, audio_chunk_threshold=1e9, **kw)[0]
                else:
                    kw = {"speed": float(opt.get("speed", 0.9))}
                    if opt.get("position_temperature") is not None:
                        kw["position_temperature"] = float(opt["position_temperature"])
                    if opt.get("num_step"):
                        kw["num_step"] = int(opt["num_step"])
                    w = model.generate(text=t, voice_clone_prompt=prompts[key], postprocess_output=False, fade_duration=0.0,
                                       pad_duration=0.0, audio_chunk_threshold=1e5, **kw)[0]
                f = d / f"{i:03d}.npy"
                np.save(f, np.asarray(w, np.float32).reshape(-1))
                files.append(str(f))
                sys.stderr.write(f"    omnivoice {i + 1}/{len(job['texts'])} · {len(t)} ký tự · {time.time() - t0:.1f} s\n")
                sys.stderr.flush()
            out.write(json.dumps({"files": files}) + "\n")
        except Exception as e:  # noqa: BLE001 — báo lỗi về titi, không chết tiến trình
            out.write(json.dumps({"error": f"{type(e).__name__}: {e} · chữ: {cur!r}"}) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
