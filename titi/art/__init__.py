"""Hình "trang tô màu": một trang tranh nét được tô chậm bằng bút dạ, nhìn từ trên xuống, suốt video (kênh nghe truyện).

Không GPU, không ComfyUI, không API, không ảnh AI, không vẽ tay/người. Cấu hình: config/art.yaml.

- families.py  5 họ trang (mandala, florals, stained_glass, landscape, pattern) theo seed → page.py (nét + bản đồ vùng + màu)
- ledger.py    chống trùng giữa các video (data/visual/used_art.json)
- plan.py      kế hoạch tô (plan.json), lịch thời gian, chia khung trang theo AD_BREAK/SCENE, số trang theo thời lượng
- scene.py     bàn, sổ lò xo, bút dạ; text.py thẻ tên / mốc thời gian / chữ trôi (titi/watermark.py)
- render.py    renderer numpy+OpenCV → ffmpeg, song song mỗi khung trang, lật trang, Shorts
- story.py     ghép theo truyện (chưa nối vào `titi visual`)
- cli.py       `titi art gallery | preview` / `python -m titi.art …`
"""
