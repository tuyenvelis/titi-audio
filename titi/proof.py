"""Gói BẰNG CHỨNG QUY TRÌNH (khôi phục 02/12/2026 theo lệnh chủ kênh; cất ở legacy/ từ audit mục 19): stories/<id>/proof/.

Chứng minh video là sản phẩm biến đổi của kênh (docs/RULES.md §11): cốt → dàn → kịch bản → lời
bình, bảng tên, báo cáo + sổ lượt gọi, kèm băm SHA-256 + thời điểm tạo của mọi file giọng / ảnh / video.
- Lưu NGOÀI git: stories/ không commit (.gitignore) — không đẩy chữ kịch bản lên repo công khai; sao lưu theo docs/RULES.md.
- Không chặn luồng: QA (titi qa) gọi khi đạt kỹ thuật; lỗi → chỉ cảnh báo.
"""
from __future__ import annotations

import hashlib
import shutil
from datetime import datetime, timezone
from pathlib import Path

from .config import Config
from .project import Story
from .util import log, write_json

COPY = ["write/cot.json", "write/outline.json", "write/dan.md", "write/outline_check.json", "write/report.md", "bible.json", "script_faithful.txt", "script.txt", "timeline.json", "seo_draft.json", "qa_final.json",
        "adapt/localization.json", "adapt/localization.md", "adapt/report.md", "adapt/calls.jsonl", "adapt/steps.jsonl",
        "adapt/sofar.json", "adapt/commentary.json", "adapt/verdict.json"]
HASH_GLOBS = ["voice/lines/*.wav", "audio/*.wav", "visual/shots/*.png", "visual/shots/cast/*.png", "visual/video.mp4",
              "final.mp4", "shorts/*.mp4", "upload/thumbnail.png", "upload/captions.srt", "upload/metadata.json"]


def sha256(p: Path, buf: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while chunk := f.read(buf):
            h.update(chunk)
    return h.hexdigest()


def build(cfg: Config, st: Story) -> Path:
    from .util import TitiError
    if st.practice:
        raise TitiError("Truyện bài tập không đóng gói bằng chứng (proof)")
    d = st.p("proof")
    d.mkdir(exist_ok=True)
    for name in COPY:
        if st.p(name).exists():
            (d / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(st.p(name), d / name)
    files = []
    for g in HASH_GLOBS:
        for f in sorted(st.dir.glob(g)):
            stt = f.stat()
            files.append({"path": f.relative_to(st.dir).as_posix(), "sha256": sha256(f), "bytes": stt.st_size,
                          "created": datetime.fromtimestamp(stt.st_mtime, timezone.utc).isoformat(timespec="seconds")})
    manifest = {"channel": cfg.channel["name"], "story": st.id, "index": st.index, "title": st.state.get("title", ""),
                "source": st.state.get("source", {}), "packed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "files": files}
    write_json(d / "manifest.json", manifest)
    lines = [f"{x['sha256']}  {x['path']}  {x['created']}" for x in files]
    (d / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    log(f"✔ proof/ · {len(files)} file đã băm · bản chụp quy trình (ngoài git)")
    return d

