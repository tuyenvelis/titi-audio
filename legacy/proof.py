"""ĐÃ CẤT (audit mục 19, 12/2026): không còn trong luồng (QA không gọi, không có lệnh `titi proof`). Bản chụp lúc cất —
muốn dùng lại thì chép về titi/ và thêm lệnh. Test cũ: legacy/test_proof.py.

Gói bằng chứng chống reup: stories/<id>/proof/ — bản thảo + băm SHA-256 mọi file giọng/ảnh/video kèm thời điểm tạo.

Tạo tự động khi QA tổng đạt (titi qa) hoặc `titi proof <id>`. Thư mục proof (chỉ file chữ, nhẹ) được commit git riêng để có mốc
thời gian độc lập; video/ảnh nặng KHÔNG commit — giữ ở stories/ và sao lưu ra ổ ngoài/cloud (docs/RULES.md).
"""
from __future__ import annotations

import hashlib
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from .config import Config
from .project import Story
from .util import ROOT, log, write_json

COPY = ["bible.json", "script.txt", "timeline.json", "seo_draft.json", "qa_final.json"]
HASH_GLOBS = ["voice/lines/*.wav", "audio/*.wav", "visual/shots/*.png", "visual/shots/cast/*.png", "visual/video.mp4",
              "final.mp4", "shorts/*.mp4", "upload/thumbnail.png", "upload/captions.srt", "upload/metadata.json"]


def sha256(p: Path, buf: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while chunk := f.read(buf):
            h.update(chunk)
    return h.hexdigest()


def build(cfg: Config, st: Story, *, commit: bool = True) -> Path:
    from .util import TitiError
    if st.practice:
        raise TitiError("Truyện bài tập không đóng gói bằng chứng (proof)")
    d = st.p("proof")
    d.mkdir(exist_ok=True)
    for name in COPY:
        if st.p(name).exists():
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
    log(f"✔ proof/ · {len(files)} file đã băm")
    if commit:
        commit_proof(st, d)
    return d


def commit_proof(st: Story, d: Path) -> bool:
    """Commit RIÊNG thư mục proof (git commit -- <proof>), không đụng thay đổi khác đang stage. Không có git → bỏ qua."""
    if not (ROOT / ".git").exists() or not shutil.which("git"):
        log("  (không có git — bỏ qua commit proof)")
        return False
    rel = d.resolve().relative_to(ROOT.resolve()).as_posix() if d.resolve().is_relative_to(ROOT.resolve()) else None
    if rel is None or not rel.startswith("stories/"):
        log("  (truyện không nằm trong stories/ của repo, vd. chạy thử — bỏ qua commit proof)")
        return False
    run = lambda *a: subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True)  # noqa: E731
    run("add", "-f", "--", rel)
    r = run("commit", "-m", f"Bằng chứng {st.id} (Ti Ti Audio số {st.index})", "--", rel)
    ok = r.returncode == 0
    log(f"  {'✔ commit' if ok else '⚠ không commit được'} {rel}" + ("" if ok else f": {(r.stdout + r.stderr).strip()[-200:]}"))
    return ok
