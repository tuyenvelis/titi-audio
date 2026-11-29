"""Sinh nền ảnh bìa kênh bằng ComfyUI (SDXL) — chỉ dùng cho thư mục brand/.

    python brand/gen_bg.py            # sinh mọi phương án × mọi seed
    python brand/gen_bg.py villa      # chỉ một phương án

Sinh 1344×768 → hires-fix 1920×1080 (denoise 0.4) → Lanczos lên 2560×1440 bằng Pillow.
Trước đợt sinh: kiểm VRAM (chờ nếu tiến trình khác đang dùng GPU). Sau đợt: POST /free.
"""
import json, subprocess, sys, time, urllib.request
from pathlib import Path

from PIL import Image

URL = "http://127.0.0.1:8188"
OUT = Path(__file__).parent / "bg"
NEG = ("text, letters, words, typography, watermark, signature, logo, caption, photo, photograph, photorealistic, "
       "3d render, lowres, blurry, jpeg artifacts, deformed, extra limbs, bad anatomy, ugly, oversaturated, cartoon, anime chibi")
STYLE = ("cinematic digital painting, elegant book cover illustration, painterly brush strokes, rich deep shadows, "
         "warm metallic gold accents, dark navy and black palette, luxurious, mysterious, moody night atmosphere, "
         "wide composition, highly detailed")
VARIANTS = {
    "villa": "a grand opulent mansion at night seen from across a long reflecting pool, warm golden light glowing from tall arched windows, "
             "ornate wrought iron gates with gilded details, manicured cypress trees, dark starry sky, soft mist, symmetrical, ",
    "tea": "intimate still life on a dark wooden tea table, a vintage brass lamp casting warm golden light, a pair of over-ear headphones "
           "resting beside an old open leather-bound book, a porcelain tea cup with gentle steam, dried flowers, dark background with soft bokeh, ",
    "rain": "the small silhouette of a lone woman seen from behind, long coat, standing before tall ornate iron gates of a grand mansion at night in heavy rain, "
            "warm golden light from the distant mansion windows, wet cobblestone reflections, rain streaks, dramatic and sorrowful, faceless figure, ",
    # chủ thể lệch trái, nửa phải tối trống cho chữ (bìa B/C)
    "teaL": "intimate still life placed on the left third of the frame, dark wooden tea table, a vintage brass lamp casting warm golden light, "
            "a pair of over-ear headphones resting on an old open leather-bound book, a porcelain tea cup with gentle steam, "
            "the right half of the image is empty dark shadowy space with soft golden bokeh, ",
    "rainL": "the small silhouette of a lone woman seen from behind standing on the left third of the frame, long coat, before tall ornate iron gates "
             "of a grand mansion at night in heavy rain, warm golden light from distant windows, wet cobblestone reflections, rain streaks, "
             "the right half of the image is dark rainy empty space, dramatic and sorrowful, faceless figure, ",
}
SEEDS = [11, 2024, 777]


def workflow(prompt: str, seed: int) -> dict:
    ks = dict(sampler_name="dpmpp_2m", scheduler="karras", model=["4", 0], positive=["6", 0], negative=["7", 0])
    tiled = dict(vae=["4", 2], tile_size=768, overlap=64, temporal_size=64, temporal_overlap=8)
    return {
        "4": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "sd_xl_base_1.0.safetensors"}},
        "5": {"class_type": "EmptyLatentImage", "inputs": {"width": 1344, "height": 768, "batch_size": 1}},
        "6": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["4", 1]}},
        "7": {"class_type": "CLIPTextEncode", "inputs": {"text": NEG, "clip": ["4", 1]}},
        "3": {"class_type": "KSampler", "inputs": {**ks, "seed": seed, "steps": 30, "cfg": 6.5, "denoise": 1.0, "latent_image": ["5", 0]}},
        "12": {"class_type": "VAEDecode", "inputs": {"samples": ["3", 0], "vae": ["4", 2]}},
        "13": {"class_type": "ImageScale", "inputs": {"upscale_method": "lanczos", "width": 1920, "height": 1080, "crop": "disabled", "image": ["12", 0]}},
        "14": {"class_type": "VAEEncodeTiled", "inputs": {"pixels": ["13", 0], **tiled}},
        "11": {"class_type": "KSampler", "inputs": {**ks, "seed": seed, "steps": 18, "cfg": 6.0, "denoise": 0.4, "latent_image": ["14", 0]}},
        "8": {"class_type": "VAEDecodeTiled", "inputs": {"samples": ["11", 0], **tiled}},
        "9": {"class_type": "SaveImage", "inputs": {"filename_prefix": "titi_brand", "images": ["8", 0]}},
    }


def req(path, data=None):
    body = json.dumps(data).encode() if data is not None else None
    r = urllib.request.Request(URL + path, body, {"Content-Type": "application/json"} if body else {})
    with urllib.request.urlopen(r, timeout=30) as f:
        raw = f.read()
    return json.loads(raw) if raw[:1] in (b"{", b"[") else raw


def vram_used() -> int:
    out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True)
    return int(out.stdout.strip().splitlines()[0])


def wait_gpu_free(limit_mib=1800):
    while (used := vram_used()) > limit_mib:
        print(f"GPU đang bận ({used} MiB) — chờ 30 s…", flush=True)
        time.sleep(30)


def run(name: str, seed: int) -> Path:
    pid = req("/prompt", {"prompt": workflow(VARIANTS[name] + STYLE, seed)})["prompt_id"]
    t0 = time.time()
    while True:
        h = req(f"/history/{pid}")
        if pid in h and h[pid].get("outputs"):
            break
        if pid in h and h[pid].get("status", {}).get("status_str") == "error":
            raise RuntimeError(json.dumps(h[pid]["status"])[:800])
        time.sleep(2)
    img = h[pid]["outputs"]["9"]["images"][0]
    raw = req(f"/view?filename={img['filename']}&subfolder={img['subfolder']}&type={img['type']}")
    OUT.mkdir(exist_ok=True)
    src = OUT / f"{name}_{seed}_1920.png"
    src.write_bytes(raw)
    big = OUT / f"{name}_{seed}.jpg"
    Image.open(src).convert("RGB").resize((2560, 1440), Image.LANCZOS).save(big, quality=92)
    src.unlink()
    print(f"{big.name}  ({time.time() - t0:.0f} s)", flush=True)
    return big


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    names = sys.argv[1:] or list(VARIANTS)
    wait_gpu_free()
    try:
        for n in names:
            for s in SEEDS:
                run(n, s)
    finally:
        req("/free", {"unload_models": True, "free_memory": True})
        print("đã gọi /free")
