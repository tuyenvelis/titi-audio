"""CHỌN THỜI ĐẠI ở G0, TRƯỚC Việt hóa (chủ kênh 03/12/2026 sau p004; docs/ADAPT.md §Thời đại).

Một lượt model (vai localize) lập BẢNG ĐẠO CỤ cốt truyện của nguồn (vũ khí, phương tiện, thể chế – quyền lực, luật – trừng phạt,
tiền, nghề, quan niệm, đi lại – liên lạc, tình huống then chốt) kèm tương đương HIỆN ĐẠI VIỆT NAM ("không có" nếu không hợp lý)
và cách nói cổ trang Việt. CODE quyết thời đại (`decide`):
- đạo cụ THEN CHỐT "không có" tương đương → GIỮ CỔ TRANG;
- điểm Việt hóa bước tìm nguồn ≤ adapt.yaml → era.low_viet_hoa → nghiêng cổ trang: đạo cụ NÀO "không có" cũng giữ cổ trang;
- còn lại → hiện đại; cốt truyện đổi theo bảng tương đương (không giữ đạo cụ cổ trong vỏ hiện đại).
Kết quả: adapt/era.json → bảng Việt hóa: loc["era"], loc["era_reason"], loc["props"] (mỗi đạo cụ một cách nói "vn" theo thời đại).
"""
from __future__ import annotations

from ..util import log, nfc, read_json
from .common import Ctx, acfg, tpl

MODERN, ANCIENT = "hiện_đại", "cổ_trang"
NONE_WORDS = {"không có", "không", "none", "-", ""}


def settings() -> dict:
    return acfg().get("era") or {}


def is_none(x) -> bool:
    return nfc(str(x or "")).strip().lower().rstrip(".") in NONE_WORDS


def is_ancient(loc: dict | None) -> bool:
    return str((loc or {}).get("era") or MODERN) == ANCIENT


def viet_hoa_score(ctx: Ctx) -> int | None:
    """Điểm "dễ Việt hóa" (1–5) bước tìm nguồn chấm cho truyện này (data/discover/<ngày>.json → top[].gate.viet_hoa, báo cáo mới
    nhất có bvid của truyện). Không có → None."""
    from ..discover import data_dir
    bvid = str((read_json(ctx.st.p("scout.json"), default={}) or {}).get("bvid") or "").lower()
    if not bvid:
        return None
    for f in sorted(data_dir().glob("20*.json"), reverse=True):
        rep = read_json(f, default={}) or {}
        for v in rep.get("top") or []:
            if str(v.get("bvid") or "").lower() == bvid and (v.get("gate") or {}).get("viet_hoa") is not None:
                return int(v["gate"]["viet_hoa"])
    return None


def decide(props: list[dict], viet_hoa: int | None, low: int = 2) -> tuple[str, str]:
    """Luật chọn thời đại (code). → (thời đại, lý do)."""
    def names(ps):
        return "; ".join(f"{p.get('src')} ({p.get('kind')})" for p in ps[:8]) + ("…" if len(ps) > 8 else "")
    key_none = [p for p in props if p.get("then_chot") and is_none(p.get("hien_dai"))]
    any_none = [p for p in props if is_none(p.get("hien_dai"))]
    lowv = viet_hoa is not None and viet_hoa <= low
    if key_none:
        return ANCIENT, f"đạo cụ then chốt không có tương đương hiện đại Việt Nam hợp lý: {names(key_none)}"
    if lowv and any_none:
        return ANCIENT, (f"điểm Việt hóa {viet_hoa} ≤ {low} → nghiêng giữ cổ trang; còn đạo cụ không có tương đương hiện đại: "
                         f"{names(any_none)}")
    why = ("mọi đạo cụ có tương đương hiện đại Việt Nam hợp lý" if not any_none else
           f"mọi đạo cụ then chốt có tương đương hiện đại (đạo cụ phụ không có tương đương thì bỏ / kể lại: {names(any_none)})")
    if lowv:
        why += f"; điểm Việt hóa {viet_hoa} ≤ {low} nhưng bảng tương đương chứng minh chuyển được"
    return MODERN, why


ANCIENT_MONEY = "chỉ / cây vàng (khoản lẻ: đồng) — số đúng bảng tiền"   # luật đơn vị tiền của kênh (docs/RULES.md)


def prop_vn(p: dict, era: str) -> str:
    """Cách nói của một đạo cụ theo thời đại. Tiền thời cổ luôn theo luật đơn vị tiền của kênh (không lạng / nén / văn — model
    hay ghi "lạng bạc, nén vàng" ở cột cổ trang)."""
    if era == ANCIENT and p.get("kind") == "tiền":
        return ANCIENT_MONEY
    vn = p.get("co_trang") if era == ANCIENT else p.get("hien_dai")
    return "" if is_none(vn) else nfc(str(vn)).strip()


def with_vn(props: list[dict], era: str) -> list[dict]:
    """Mỗi đạo cụ một cách nói duy nhất theo thời đại đã chọn ("vn"): hiện đại = tương đương hiện đại ("không có" → rỗng: bỏ, kể
    lại bằng tình tiết hiện đại cùng vai trò); cổ trang = cách nói cổ trang Việt."""
    return [{**p, "vn": prop_vn(p, era)} for p in props]


def run_era(ctx: Ctx, sents: list[dict], al: dict) -> dict:
    """Bảng đạo cụ + thời đại → adapt/era.json (lượt model có cache theo băm prompt)."""
    E = settings()
    kinds = list(E.get("kinds") or [])
    vh = viet_hoa_score(ctx)
    ent_rows = "\n".join(f"{e['id']} · {e['canon']} · {e['type']} · {e.get('role', '')}" for e in al["entities"]
                         if e["type"] != "không_phải_tên")
    src_rows = "\n".join(f"{s['n']} · {s['zh']}" for s in sents)

    def val(d):
        ps = d.get("props")
        assert isinstance(ps, list) and ps, "thiếu props"
        for p in ps:
            assert p.get("kind") in kinds, f"kind '{p.get('kind')}' ngoài tập đóng"
            assert str(p.get("src") or "").strip(), "đạo cụ thiếu src"
            assert isinstance(p.get("then_chot"), bool), f"{p.get('src')}: then_chot phải true|false"
            assert str(p.get("hien_dai") or "").strip(), f"{p.get('src')}: thiếu hien_dai (ghi 'không có' nếu không có)"
            assert str(p.get("co_trang") or "").strip(), f"{p.get('src')}: thiếu co_trang"
    log("G0 · chọn thời đại: bảng đạo cụ (một lượt model mạnh)")
    d = ctx.llm(tpl("adapt_era", VIET_HOA=str(vh) if vh is not None else "(không có)", ENTITIES=ent_rows, SOURCE=src_rows,
                    KINDS=", ".join(kinds)), role="localize", step="G0.era", as_json=True, validate=val)
    props = [{"kind": p["kind"], "src": nfc(str(p["src"])).strip(),
              "lines": [int(x) for x in p.get("lines") or [] if str(x).strip().isdigit()][:8],
              "then_chot": bool(p["then_chot"]), "hien_dai": nfc(str(p["hien_dai"])).strip(),
              "co_trang": nfc(str(p["co_trang"])).strip(), "ly_do": nfc(str(p.get("ly_do") or "")).strip()} for p in d["props"]]
    era, why = decide(props, vh, int(E.get("low_viet_hoa", 2)))
    out = {"era": era, "reason": why, "viet_hoa": vh, "source_era": str(d.get("nguon_thoi_dai") or ""), "props": with_vn(props, era)}
    ctx.write("era.json", out)
    log(f"  → thời đại: {era} · {why}")
    return out


def era_text(loc: dict | None) -> str:
    """Thời đại bằng lời cho prompt (tiêu đề, SEO, thumbnail). Chuỗi cổ trang có chữ "cổ" (hooks.address_problems dựa vào đó)."""
    return ("cổ trang Việt Nam chung chung (vua, quan, tướng, chỉ / cây vàng; không tập đoàn, chủ tịch, hào môn, tổng tài, địa danh hiện đại)"
            if is_ancient(loc) else "Việt Nam hiện đại")


def era_block(loc: dict, *, vi_only: bool = False) -> str:
    """Mục THỜI ĐẠI cho các lượt dịch / viết lại / kiểm: thời đại + luật + bảng tương đương đạo cụ (chỉ dùng tương đương trong bảng)."""
    era = loc.get("era") or MODERN
    props = loc.get("props") or []
    head = ("THỜI ĐẠI: CỔ TRANG VIỆT chung chung (vua, hoàng tử, quan, tướng, quân lính, ngựa, kiếm, chỉ / cây vàng… được dùng; KHÔNG tên "
            "triều đại / địa danh / thể chế Trung Quốc; TUYỆT ĐỐI không tập đoàn, chủ tịch, công an, điện thoại, xe, địa danh hiện "
            "đại như Hà Nội / Tây Hồ / Sa Pa)." if era == ANCIENT else
            "THỜI ĐẠI: VIỆT NAM HIỆN ĐẠI (mọi chi tiết phải xảy ra được ở Việt Nam hôm nay; không đạo cụ cổ: kiếm, giáp, ngựa chiến, "
            "quân, thành trì, thánh chỉ, xử trảm…).")
    if not props:
        return head
    rows = []
    for p in props:
        vn = (ANCIENT_MONEY if era == ANCIENT and p.get("kind") == "tiền" else p.get("vn")) or             ("(không có — bỏ, kể lại bằng tình tiết hiện đại cùng vai trò)" if era == MODERN else p.get("co_trang", ""))
        rows.append(f"- {p.get('kind')}: {vn}" if vi_only else f"- {p.get('kind')}: {p.get('src')} → {vn}")
    return head + "\nĐẠO CỤ (chỉ dùng đúng tương đương này):\n" + "\n".join(rows)
