"""Sửa / chèn theo ID CÂU (luật chủ kênh: sai đâu sửa đó).

- id câu = số dòng (1-based) trong bản đang sửa.
- `apply_fixes`: chỉ thay các dòng có id trong `allowed`; code so bản trước/bản sau theo id — dòng ngoài danh sách bị đổi → hủy
  cả lần sửa (LineFixError), không ghép.
- `insert_lines`: chèn dòng MỚI theo vị trí (hook mở đầu, câu treo trước AD_BREAK…), không đổi dòng cũ; kiểm bằng cách bỏ các dòng
  vừa chèn phải ra đúng bản cũ.
"""
from __future__ import annotations


class LineFixError(RuntimeError):
    pass


def apply_fixes(lines: list[str], fixes: dict[int, str], allowed: set[int], may_delete: set[int] | None = None
                ) -> tuple[list[str], dict[int, list[int]]]:
    """fixes: {id: "dòng mới" (có thể nhiều dòng ngăn bằng \\n)}. → (bản mới, {id cũ: [id mới…]}).
    may_delete: id được trả rỗng = xóa (chỉ lời gọi tên đứng một mình, đã gộp vào câu ngay sau)."""
    bad = sorted(i for i in fixes if i not in allowed or not 1 <= i <= len(lines))
    if bad:
        raise LineFixError(f"sửa câu ngoài danh sách lỗi / ngoài phạm vi: {bad} — hủy lần sửa")
    out: list[str] = []
    where: dict[int, list[int]] = {}
    for i, l in enumerate(lines, 1):
        if i in fixes:
            new = [x for x in str(fixes[i]).split("\n") if x.strip()]
            if not new and i in (may_delete or set()):
                where[i] = []
                continue
            if not new:
                raise LineFixError(f"câu {i}: bản sửa rỗng (không được xóa câu) — hủy lần sửa")
            where[i] = list(range(len(out) + 1, len(out) + 1 + len(new)))
            out += new
        else:
            where[i] = [len(out) + 1]
            out.append(l)
    verify_only_changed(lines, out, where, set(fixes))
    return out, where


def verify_only_changed(before: list[str], after: list[str], where: dict[int, list[int]], allowed: set[int]) -> None:
    """So theo id câu: mọi câu ngoài `allowed` phải giữ nguyên từng ký tự."""
    for i, l in enumerate(before, 1):
        if i in allowed:
            continue
        ids = where.get(i) or []
        if len(ids) != 1 or after[ids[0] - 1] != l:
            raise LineFixError(f"câu {i} ngoài danh sách lỗi bị đổi — hủy lần sửa")


def insert_lines(lines: list[str], inserts: dict[int, list[str]]) -> list[str]:
    """inserts: {vị trí: [dòng mới…]} — chèn TRƯỚC dòng có id = vị trí (len+1 = cuối). Dòng cũ không đổi."""
    out: list[tuple[str, bool]] = []          # (dòng, là dòng cũ)
    for i in range(1, len(lines) + 2):
        out += [(x, False) for x in inserts.get(i, [])]
        if i <= len(lines):
            out.append((lines[i - 1], True))
    if [x for x, old in out if old] != lines:
        raise LineFixError("chèn câu làm đổi câu cũ — hủy")
    return [x for x, _ in out]
