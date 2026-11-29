"""Bản vá titi/cli.py cho `titi discover` mới (Bilibili-only) — áp khi titi/cli.py được nhả:

    .venv\\Scripts\\python tools\\patches\\cli_discover.py          # áp (idempotent: đã áp thì báo và thoát)
    .venv\\Scripts\\python tools\\patches\\cli_discover.py --check  # chỉ kiểm, không ghi

Thay:
1. hàm cmd_discover → gọi titi.discover.run (--keywords, --window-days, --no-llm, --vn, --auto N) + lệnh con used | unuse <BV>;
   --auto chạy titi go cho N truyện điểm Bilibili cao nhất với force=True (discover đã chọn bằng tiêu chí Bilibili), dừng ở DUYỆT 1.
2. dòng khai báo parser "discover" (bỏ --no-yt; vẫn nhận --no-yt im lặng cho lịch cũ).
3. chữ help của "iq": bỏ "rivals [add|remove|list <kênh>]" (đã bỏ ghim/danh sách tên).
Mỗi bước tìm đúng một chỗ (assert); không khớp → dừng, không ghi gì.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

CLI = Path(__file__).resolve().parents[2] / "titi" / "cli.py"

NEW_CMD = '''def cmd_discover(cfg, a):
    """titi discover [--keywords …] [--window-days N] [--no-llm] [--vn] [--auto N] | used | unuse <BV> (docs/DISCOVER.md)."""
    from . import discover as D
    act = getattr(a, "action", None) or "run"
    if act == "used":
        D.print_used()
        return
    if act == "unuse":
        if not a.bv:
            raise TitiError("dùng: titi discover unuse <BV…>")
        print(D.do_unuse(a.bv))
        return
    kws = [k.strip() for k in a.keywords.split(",") if k.strip()] if a.keywords else None
    res = D.run(cfg, keywords=kws, use_llm=not a.no_llm, vn=a.vn, window_days=a.window_days)
    D.print_summary(res)
    if a.auto:
        for c in res["top"][: a.auto]:
            log(f"── titi go {c['link']} ──")
            try:   # discover đã chọn theo tiêu chí Bilibili → không chặn lại bằng điểm scout cũ
                cmd_go(cfg, argparse.Namespace(link=c["link"], title=None, yes=True, force=True))
            except TitiError as e:
                log(f"  ✘ {c['bvid']}: {e}")


'''

NEW_PARSER = ('    s = sp.add_parser("discover", help="săn truyện MỚI ĐĂNG đã nổ trên Bilibili (chỉ dựa vào Bilibili) → data/discover/<ngày_giờ>.md; '
              'used | unuse <BV> (docs/DISCOVER.md)"); '
              's.add_argument("action", nargs="?", default="run", choices=["run", "used", "unuse"]); s.add_argument("bv", nargs="?"); '
              's.add_argument("--keywords", help="danh sách từ khóa, phân cách bằng dấu phẩy (mặc định discover.keywords)"); '
              's.add_argument("--window-days", type=int, help="chỉ video đăng trong N ngày (3–5, mặc định discover.window_days)"); '
              's.add_argument("--auto", type=int, default=0, help="chạy titi go cho N truyện điểm cao nhất (dừng ở DUYỆT 1)"); '
              's.add_argument("--no-llm", action="store_true", help="bỏ gắn key/kiểm thể loại/đã kết/chữ ký bằng Claude (ghi \'chưa kiểm\')"); '
              's.add_argument("--vn", action="store_true", help="tham khảo bản Việt trên YouTube cho top 5 SAU khi xếp hạng (tốn hạn mức YouTube, không đổi điểm)"); '
              's.add_argument("--no-yt", action="store_true", help=argparse.SUPPRESS); s.set_defaults(fn=cmd_discover)\n')


def patch(src: str) -> str:
    # 1) hàm cmd_discover
    m = re.search(r"^def cmd_discover\(cfg, a\):\n.*?(?=^\S)", src, re.S | re.M)
    assert m, "không thấy def cmd_discover"
    assert src.count("def cmd_discover(") == 1
    src = src[: m.start()] + NEW_CMD + src[m.end():]
    # 2) parser
    lines = src.splitlines(keepends=True)
    idx = [i for i, ln in enumerate(lines) if ln.startswith('    s = sp.add_parser("discover"')]
    assert len(idx) == 1, f"dòng parser discover: {len(idx)} chỗ"
    lines[idx[0]] = NEW_PARSER
    src = "".join(lines)
    # 3) help iq
    old = "rivals [add|remove|list <kênh>]"
    if old in src:
        assert src.count(old) == 1
        src = src.replace(old, "rivals [list] (đối thủ = channelId trong video top, chỉ báo cáo)")
    assert "argparse" in src and "def cmd_go(" in src and "TitiError" in src and "log" in src
    return src


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    src = CLI.read_text(encoding="utf-8")
    if 'choices=["run", "used", "unuse"]' in src and "D.print_summary(res)" in src:
        print("cli.py đã có bản vá discover — không làm gì.")
        return 0
    new = patch(src)
    compile(new, str(CLI), "exec")
    if "--check" in sys.argv:
        print("bản vá áp được (chưa ghi).")
        return 0
    CLI.write_text(new, encoding="utf-8")
    print(f"✔ đã vá {CLI}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
