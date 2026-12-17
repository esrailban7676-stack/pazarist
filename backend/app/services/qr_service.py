"""Saf Python QR Kod (ISO/IEC 18004) matris üreticisi, Pillow 11.0.0 afiş oluşturucu ve QR tarama analitiği."""

from __future__ import annotations

from functools import lru_cache
from html import escape
from io import BytesIO
from pathlib import Path
from typing import Literal

from PIL import Image, ImageDraw, ImageFont
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models.engagement import QrScanEvent
from app.models.store import Store

QrTarget = Literal["vitrin", "arka_raf"]
QrFormat = Literal["png", "svg"]
QrMode = Literal["poster", "qr"]
QrSource = Literal["qr_vitrin", "qr_arka_raf"]

# ISO/IEC 18004 Versiyon 1..10, Hata Düzeltme Seviyesi M (EC Level M)
# (total_codewords, ec_per_block, g1_blocks, g1_data_cw, g2_blocks, g2_data_cw, alignment_centers)
_VERSION_M_SPECS: dict[int, tuple[int, int, int, int, int, int, tuple[int, ...]]] = {
    1: (26, 10, 1, 16, 0, 0, ()),
    2: (44, 16, 1, 28, 0, 0, (6, 18)),
    3: (70, 26, 1, 44, 0, 0, (6, 22)),
    4: (100, 18, 2, 32, 0, 0, (6, 26)),
    5: (134, 24, 2, 43, 0, 0, (6, 30)),
    6: (172, 16, 4, 27, 0, 0, (6, 34)),
    7: (196, 18, 4, 31, 0, 0, (6, 22, 38)),
    8: (242, 22, 2, 38, 2, 39, (6, 24, 42)),
    9: (292, 22, 3, 36, 2, 37, (6, 26, 46)),
    10: (346, 26, 4, 43, 1, 44, (6, 28, 50)),
}

_FORMAT_INFO_M: list[int] = [
    0x5412, 0x5125, 0x5E7C, 0x5B4B, 0x45F9, 0x40CE, 0x4F97, 0x4AA0,
]

_VERSION_INFO_BITS: dict[int, int] = {
    7: 0x07C94,
    8: 0x085BC,
    9: 0x09A99,
    10: 0x0A4D3,
}


def _gf_mul(x: int, y: int) -> int:
    """GF(256) çarpımı (indirgenemez polinom 0x11D)."""
    r = 0
    while y:
        if y & 1:
            r ^= x
        y >>= 1
        x <<= 1
        if x & 0x100:
            x ^= 0x11D
    return r


@lru_cache(maxsize=16)
def _rs_generator(degree: int) -> tuple[int, ...]:
    poly = [1]
    root = 1
    for _ in range(degree):
        next_poly = [0] * (len(poly) + 1)
        for i, coeff in enumerate(poly):
            next_poly[i] ^= coeff
            next_poly[i + 1] ^= _gf_mul(coeff, root)
        poly = next_poly
        root = _gf_mul(root, 2)
    return tuple(poly)


def _rs_remainder(data: list[int], ec_len: int) -> list[int]:
    gen = _rs_generator(ec_len)
    res = list(data) + [0] * ec_len
    for i in range(len(data)):
        factor = res[i]
        if factor != 0:
            for j in range(1, len(gen)):
                res[i + j] ^= _gf_mul(gen[j], factor)
    return res[len(data):]


def _encode_byte_mode(payload_bytes: bytes) -> tuple[int, list[int]]:
    """Verilen UTF-8 baytlarını en uygun QR Versiyon (1..10, EC=M) kod sözcüklerine dönüştürür."""
    n = len(payload_bytes)
    chosen_version = None
    for ver in range(1, 11):
        _, _, g1_b, g1_d, g2_b, g2_d, _ = _VERSION_M_SPECS[ver]
        total_data_cw = g1_b * g1_d + g2_b * g2_d
        header_bits = 4 + (8 if ver <= 9 else 16)
        capacity_bytes = (total_data_cw * 8 - header_bits) // 8
        if n <= capacity_bytes:
            chosen_version = ver
            break

    if chosen_version is None:
        raise ValueError("QR kod içeriği maksimum uzunluğu aşıyor.")

    _, ec_len, g1_b, g1_d, g2_b, g2_d, _ = _VERSION_M_SPECS[chosen_version]
    total_data_cw = g1_b * g1_d + g2_b * g2_d

    bits: list[int] = []

    def push_bits(val: int, length: int) -> None:
        for shift in range(length - 1, -1, -1):
            bits.append((val >> shift) & 1)

    push_bits(0b0100, 4)  # Byte mode
    push_bits(n, 8 if chosen_version <= 9 else 16)
    for b in payload_bytes:
        push_bits(b, 8)

    max_bits = total_data_cw * 8
    terminator = min(4, max_bits - len(bits))
    push_bits(0, terminator)
    while len(bits) % 8 != 0:
        bits.append(0)

    data_cw: list[int] = []
    for i in range(0, len(bits), 8):
        byte_val = 0
        for b in bits[i : i + 8]:
            byte_val = (byte_val << 1) | b
        data_cw.append(byte_val)

    pad_bytes = (0xEC, 0x11)
    pad_idx = 0
    while len(data_cw) < total_data_cw:
        data_cw.append(pad_bytes[pad_idx % 2])
        pad_idx += 1

    # Bloklara bölme ve Reed-Solomon serpiştirme
    data_blocks: list[list[int]] = []
    ec_blocks: list[list[int]] = []
    offset = 0
    for count, length in ((g1_b, g1_d), (g2_b, g2_d)):
        for _ in range(count):
            blk = data_cw[offset : offset + length]
            offset += length
            data_blocks.append(blk)
            ec_blocks.append(_rs_remainder(blk, ec_len))

    interleaved: list[int] = []
    max_data_len = max(len(b) for b in data_blocks)
    for i in range(max_data_len):
        for blk in data_blocks:
            if i < len(blk):
                interleaved.append(blk[i])
    for i in range(ec_len):
        for ec in ec_blocks:
            interleaved.append(ec[i])

    return chosen_version, interleaved


def build_qr_matrix(text: str) -> list[list[bool]]:
    """Verilen metin için standart ISO/IEC 18004 QR kod bool matrisi üretir."""
    version, codewords = _encode_byte_mode(text.encode("utf-8"))
    size = version * 4 + 17
    matrix: list[list[bool | None]] = [[None] * size for _ in range(size)]
    is_func = [[False] * size for _ in range(size)]

    def set_func(r: int, c: int, val: bool) -> None:
        if 0 <= r < size and 0 <= c < size:
            matrix[r][c] = val
            is_func[r][c] = True

    def place_finder(top: int, left: int) -> None:
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                r, c = top + dr, left + dc
                if 0 <= r < size and 0 <= c < size:
                    if 0 <= dr <= 6 and 0 <= dc <= 6:
                        on = (
                            dr in (0, 6)
                            or dc in (0, 6)
                            or (2 <= dr <= 4 and 2 <= dc <= 4)
                        )
                    else:
                        on = False
                    set_func(r, c, on)

    place_finder(0, 0)
    place_finder(0, size - 7)
    place_finder(size - 7, 0)

    # Timing desenleri
    for i in range(8, size - 8):
        val = (i % 2) == 0
        set_func(6, i, val)
        set_func(i, 6, val)

    # Dark module
    set_func(4 * version + 9, 8, True)

    # Alignment desenleri
    centers = _VERSION_M_SPECS[version][6]
    for r_c in centers:
        for c_c in centers:
            if is_func[r_c][c_c]:
                continue
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    on = max(abs(dr), abs(dc)) != 1
                    set_func(r_c + dr, c_c + dc, on)

    # Format bilgisi alanlarını rezerve et
    for i in range(9):
        if i != 6:
            is_func[8][i] = True
            is_func[i][8] = True
    for i in range(8):
        is_func[8][size - 1 - i] = True
        is_func[size - 1 - i][8] = True

    # Versiyon bilgisi (V >= 7)
    if version >= 7:
        v_bits = _VERSION_INFO_BITS[version]
        for i in range(18):
            bit = bool((v_bits >> i) & 1)
            r = i // 3
            c = size - 11 + (i % 3)
            set_func(r, c, bit)
            set_func(c, r, bit)

    # Veri bitlerini zig-zag yerleştir
    all_bits: list[bool] = []
    for cw in codewords:
        for shift in range(7, -1, -1):
            all_bits.append(bool((cw >> shift) & 1))

    bit_idx = 0
    upward = True
    col = size - 1
    while col > 0:
        if col == 6:
            col -= 1
        rows = range(size - 1, -1, -1) if upward else range(size)
        for row in rows:
            for dc in (0, -1):
                c = col + dc
                if not is_func[row][c]:
                    bit = all_bits[bit_idx] if bit_idx < len(all_bits) else False
                    matrix[row][c] = bit
                    bit_idx += 1
        upward = not upward
        col -= 2

    # En düşük ceza skorlu maskeyi seç (0..7)
    def mask_cond(m: int, r: int, c: int) -> bool:
        if m == 0:
            return (r + c) % 2 == 0
        if m == 1:
            return r % 2 == 0
        if m == 2:
            return c % 3 == 0
        if m == 3:
            return (r + c) % 3 == 0
        if m == 4:
            return ((r // 2) + (c // 3)) % 2 == 0
        if m == 5:
            return ((r * c) % 2 + (r * c) % 3) == 0
        if m == 6:
            return (((r * c) % 2) + ((r * c) % 3)) % 2 == 0
        return (((r + c) % 2) + ((r * c) % 3)) % 2 == 0

    def apply_mask(m: int) -> list[list[bool]]:
        out = [
            [
                (bool(matrix[r][c]) ^ (not is_func[r][c] and mask_cond(m, r, c)))
                for c in range(size)
            ]
            for r in range(size)
        ]
        f_bits = _FORMAT_INFO_M[m]
        for i in range(6):
            val = bool((f_bits >> i) & 1)
            out[8][i] = val
            out[size - 1 - i][8] = val
        out[8][7] = bool((f_bits >> 6) & 1)
        out[size - 7][8] = bool((f_bits >> 6) & 1)
        out[8][8] = bool((f_bits >> 7) & 1)
        out[8][size - 8] = bool((f_bits >> 7) & 1)
        out[7][8] = bool((f_bits >> 8) & 1)
        out[8][size - 7] = bool((f_bits >> 8) & 1)
        for i in range(9, 15):
            val = bool((f_bits >> i) & 1)
            out[14 - i][8] = val
            out[8][size - 15 + i] = val
        return out

    def penalty(grid: list[list[bool]]) -> int:
        score = 0
        for r in range(size):
            run = 1
            for c in range(1, size):
                if grid[r][c] == grid[r][c - 1]:
                    run += 1
                    if run == 5:
                        score += 3
                    elif run > 5:
                        score += 1
                else:
                    run = 1
        for c in range(size):
            run = 1
            for r in range(1, size):
                if grid[r][c] == grid[r - 1][c]:
                    run += 1
                    if run == 5:
                        score += 3
                    elif run > 5:
                        score += 1
                else:
                    run = 1
        return score

    best_grid = apply_mask(0)
    best_score = penalty(best_grid)
    for m in range(1, 8):
        cand = apply_mask(m)
        s = penalty(cand)
        if s < best_score:
            best_score = s
            best_grid = cand
    return best_grid


# ---------------------------------------------------------------------------
# Mağaza QR Afişi ve URL Üretimi
# ---------------------------------------------------------------------------


def build_qr_target_path(slug: str, target: QrTarget) -> str:
    """Mağaza vitrin veya arka raf QR hedef yolunu üretir."""
    if target == "arka_raf":
        return f"/magaza/{slug}?tab=arka_raf&src=qr_arka_raf"
    return f"/magaza/{slug}?src=qr_vitrin"


def build_qr_target_url(slug: str, target: QrTarget, *, base_url: str | None = None) -> str:
    """Tam QR hedef URL'sini oluşturur."""
    path = build_qr_target_path(slug, target)
    if base_url:
        return f"{base_url.rstrip('/')}{path}"
    return path


def _load_font(size: int, *, bold: bool = False) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    """Türkçe karakterleri destekleyen sistem fontunu yükler, yoksa Pillow varsayılanına düşer."""
    candidates = (
        [
            "C:/Windows/Fonts/segoeuib.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
        if bold
        else [
            "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    )
    for path_str in candidates:
        if Path(path_str).exists():
            try:
                return ImageFont.truetype(path_str, size=size)
            except OSError:
                continue
    return ImageFont.load_default(size=size)


def render_qr_svg(
    *,
    store: Store,
    target: QrTarget,
    mode: QrMode,
    target_url: str,
) -> str:
    """Yüksek çözünürlüklü SVG QR kod veya yazdırılabilir vitrin afişi üretir."""
    matrix = build_qr_matrix(target_url)
    n = len(matrix)
    quiet = 4
    total = n + quiet * 2

    rects = []
    for r, row in enumerate(matrix):
        for c, cell in enumerate(row):
            if cell:
                rects.append(f'<rect x="{c + quiet}" y="{r + quiet}" width="1" height="1" fill="#18221F"/>')

    if mode == "qr":
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total} {total}" '
            f'width="512" height="512" role="img" aria-label="{escape(store.name)} QR Kodu">'
            f'<rect width="{total}" height="{total}" fill="#FFFFFF"/>'
            + "".join(rects)
            + "</svg>"
        )

    headline = (
        "Arka Raftaki Ürünlerimizi Keşfet"
        if target == "arka_raf"
        else "Dijital Vitrinimizi Ziyaret Edin"
    )
    subtitle = (
        "Sadece dükkânımıza özel fırsatlar ve sınırlı stoklu arka raf ürünleri burada!"
        if target == "arka_raf"
        else "Güncel ürünlerimizi, stok durumumuzu ve mahalle teslimat seçeneklerimizi inceleyin."
    )
    badge_text = "ARKA RAF QR KÖPRÜSÜ" if target == "arka_raf" else "PAZARİST DİJİTAL VİTRİN"
    accent = "#B45309" if target == "arka_raf" else "#1F6F54"
    location_text = f"{store.neighborhood}, {store.district} / {store.city}"

    qr_size = 440
    qr_x = (800 - qr_size) // 2
    qr_y = 330
    scale = qr_size / total

    scaled_rects = "".join(rects)
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 1080" width="800" height="1080" '
        f'role="img" aria-label="{escape(store.name)} Vitrin QR Afişi">'
        '<rect width="800" height="1080" rx="28" fill="#FAF8F3"/>'
        f'<rect x="28" y="28" width="744" height="1024" rx="22" fill="#FFFFFF" stroke="{accent}" stroke-width="4"/>'
        f'<rect x="230" y="68" width="340" height="44" rx="22" fill="{accent}"/>'
        f'<text x="400" y="96" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" '
        f'font-size="18" font-weight="700" fill="#FFFFFF">{escape(badge_text)}</text>'
        f'<text x="400" y="168" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" '
        f'font-size="38" font-weight="800" fill="#18221F">{escape(store.name)}</text>'
        f'<text x="400" y="210" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" '
        f'font-size="20" fill="#52605B">{escape(location_text)}</text>'
        f'<text x="400" y="274" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" '
        f'font-size="28" font-weight="700" fill="{accent}">{escape(headline)}</text>'
        f'<rect x="{qr_x - 16}" y="{qr_y - 16}" width="{qr_size + 32}" height="{qr_size + 32}" '
        'rx="20" fill="#FFFFFF" stroke="#E2E8E5" stroke-width="3"/>'
        f'<g transform="translate({qr_x},{qr_y}) scale({scale:.4f})">{scaled_rects}</g>'
        f'<text x="400" y="846" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" '
        f'font-size="18" fill="#33413C">{escape(subtitle)}</text>'
        '<text x="400" y="910" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" '
        'font-size="20" font-weight="700" fill="#18221F">Kameranızı okutun ve hemen keşfedin</text>'
        f'<text x="400" y="952" text-anchor="middle" font-family="Consolas, monospace" '
        f'font-size="15" fill="#52605B">{escape(target_url)}</text>'
        '</svg>'
    )


def render_qr_png(
    *,
    store: Store,
    target: QrTarget,
    mode: QrMode,
    target_url: str,
) -> bytes:
    """Pillow 11.0.0 ile yüksek çözünürlüklü PNG QR kod veya yazdırılabilir vitrin afişi üretir."""
    matrix = build_qr_matrix(target_url)
    n = len(matrix)
    quiet = 4
    total = n + quiet * 2

    if mode == "qr":
        cell_px = max(10, 512 // total)
        img_size = total * cell_px
        img = Image.new("RGB", (img_size, img_size), "#FFFFFF")
        draw = ImageDraw.Draw(img)
        for r, row in enumerate(matrix):
            for c, cell in enumerate(row):
                if cell:
                    x0 = (c + quiet) * cell_px
                    y0 = (r + quiet) * cell_px
                    draw.rectangle([x0, y0, x0 + cell_px - 1, y0 + cell_px - 1], fill="#18221F")
        buf = BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()

    width, height = 800, 1080
    img = Image.new("RGB", (width, height), "#FAF8F3")
    draw = ImageDraw.Draw(img)

    accent = "#B45309" if target == "arka_raf" else "#1F6F54"
    badge_text = "ARKA RAF QR KÖPRÜSÜ" if target == "arka_raf" else "PAZARİST DİJİTAL VİTRİN"
    headline = (
        "Arka Raftaki Ürünlerimizi Keşfet"
        if target == "arka_raf"
        else "Dijital Vitrinimizi Ziyaret Edin"
    )
    location_text = f"{store.neighborhood}, {store.district} / {store.city}"

    draw.rounded_rectangle([28, 28, width - 28, height - 28], radius=22, fill="#FFFFFF", outline=accent, width=4)
    draw.rounded_rectangle([230, 68, 570, 112], radius=22, fill=accent)

    font_badge = _load_font(18, bold=True)
    font_title = _load_font(36, bold=True)
    font_sub = _load_font(20, bold=False)
    font_head = _load_font(26, bold=True)
    font_url = _load_font(15, bold=False)

    draw.text((400, 90), badge_text, fill="#FFFFFF", font=font_badge, anchor="mm")
    draw.text((400, 168), store.name[:42], fill="#18221F", font=font_title, anchor="mm")
    draw.text((400, 212), location_text[:60], fill="#52605B", font=font_sub, anchor="mm")
    draw.text((400, 274), headline, fill=accent, font=font_head, anchor="mm")

    qr_box_size = 440
    qr_x0 = (width - qr_box_size) // 2
    qr_y0 = 330
    draw.rounded_rectangle(
        [qr_x0 - 16, qr_y0 - 16, qr_x0 + qr_box_size + 16, qr_y0 + qr_box_size + 16],
        radius=20,
        fill="#FFFFFF",
        outline="#E2E8E5",
        width=3,
    )

    cell_px = qr_box_size // total
    actual_qr = total * cell_px
    offset_x = qr_x0 + (qr_box_size - actual_qr) // 2
    offset_y = qr_y0 + (qr_box_size - actual_qr) // 2
    for r, row in enumerate(matrix):
        for c, cell in enumerate(row):
            if cell:
                x0 = offset_x + (c + quiet) * cell_px
                y0 = offset_y + (r + quiet) * cell_px
                draw.rectangle([x0, y0, x0 + cell_px - 1, y0 + cell_px - 1], fill="#18221F")

    draw.text(
        (400, 854),
        "Kameranızı okutun, dükkânımızın dijital vitrinine anında ulaşın.",
        fill="#33413C",
        font=font_sub,
        anchor="mm",
    )
    draw.text((400, 920), target_url[:80], fill="#52605B", font=font_url, anchor="mm")

    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Gizlilik Dostu QR Tarama Kaydı ve Analitik Özeti
# ---------------------------------------------------------------------------


def record_qr_scan(db: Session, *, store_id: int, source: QrSource) -> None:
    """IP veya kişisel veri tutmadan yalnızca mağaza + QR kaynağını kaydeder."""
    event = QrScanEvent(store_id=store_id, source=source)
    db.add(event)
    db.commit()


def get_qr_scan_counts(db: Session, *, store_id: int) -> tuple[int, int]:
    """Mağazanın vitrin ve arka raf QR tarama sayılarını döndürür."""
    row = db.execute(
        select(
            func.coalesce(
                func.sum(case((QrScanEvent.source == "qr_vitrin", 1), else_=0)), 0
            ),
            func.coalesce(
                func.sum(case((QrScanEvent.source == "qr_arka_raf", 1), else_=0)), 0
            ),
        ).where(QrScanEvent.store_id == store_id)
    ).first()
    if not row:
        return 0, 0
    return int(row[0] or 0), int(row[1] or 0)
