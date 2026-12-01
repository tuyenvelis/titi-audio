"""Lệnh `titi style …` (gọi từ titi/cli.py): bench (dựng lại data/style/benchmark.json), genres (dựng lại config/genres/*.md),
pick <motif…> (xem gói thể loại khớp)."""
from __future__ import annotations

from ..config import Config
from ..util import TitiError, log


def main(cfg: Config, a) -> None:
    if a.action == "bench":
        from .benchmark import bench
        bench(cfg, reselect=a.reselect, select_only=a.select_only, reanalyze=a.reanalyze, workers=a.workers)
    elif a.action == "genres":
        from .genres import build
        build(cfg)
    elif a.action == "pick":
        from .genres import pick
        g = pick(a.args)
        if not g:
            log("  không khớp gói thể loại nào")
        else:
            log(f"  {g['genre']} ({g['path']}) — khớp {', '.join(g['matched'])}")
    else:
        raise TitiError(f"không rõ lệnh style {a.action}")
