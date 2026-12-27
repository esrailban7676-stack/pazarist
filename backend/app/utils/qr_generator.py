"""Saf Python QR kod matris üreticisi (ISO/IEC 18004, Byte Mode, EC-M) ve PNG/SVG Vitrin Afişi oluşturucu."""

from __future__ import annotations

import html
from io import BytesIO
from typing import Literal

from PIL import Image, ImageDraw, ImageFont

# GF(256) log ve exp tabloları (polinom 0x11D)
_GF_EXP = [0] * 512
_GF_LOG = [0] * 256


def _init_gf() -> None:
    x = 1
    for i in range(255):
        _GF_EXP[i] = x
        _GF_LOG[x] = i
        x <<= 1
        if x & 0x100:
            x ^= 0x11D
    for i in range(255, 512):
        _GF_EXP[i] = _GF_EXP[i - 255]


_init_gf()


def _gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def _rs_generator_poly(degree: int) -> list[int]:
    poly = [1]
    for i in range(degree):
        next_poly = [0] * (len(poly) + 1)
        factor = _GF_EXP[i]
        for j, coef in enumerate(poly):
            next_poly[j] ^= coef
            next_poly[j + 1] ^= _gf_mul(coef, factor)
        poly = next_poly
    return poly


def _rs_remainder(data: list[int], ec_count: int) -> list[int]:
    gen = _rs_generator_poly(ec_count)
    res = list(data) + [0] * ec_count
    for i in range(len(data)):
        coef = res[i]
        if coef != 0:
            for j in range(1, len(gen)):
                res[i + j] ^= _gf_mul(gen[j], coef)
    return res[len(data) :]


# Version 1..10 (EC Level M) kapasite ve blok tanımları:
# (total_data_codewords, ec_per_block, group1_blocks, group1_data, group2_blocks, group2_data)
_EC_M_SPECS: dict[int, tuple[int, int, int, int, int, int]] = {
    1: (16, 10, 1, 16, 0, 0),
    2: (28, 16, 1, 28, 0, 0),
    3: (44, 26, 1, 44, 0, 0),
    4: (64, 18, 2, 32, 0, 0),
    5: (86, 24, 2, 43, 0, 0),
    6: (108, 16, 4, 27, 0, 0),
    7: (124, 18, 4, 31, 0, 0),
    8: (154, 22, 2, 38, 2, 39),
    9: (182, 22, 3, 36, 2, 37),
    10: (216, 26, 4, 43, 1, 44),
}

_ALIGNMENT_POSITIONS: dict[int, list[int]] = {
    1: [],
    2: [6, 18],
    3: [6, 22],
    4: [6, 26],
    5: [6, 30],
    6: [6, 34],
    7: [6, 22, 38],
    8: [6, 24, 42],
    9: [6, 26, 46],
    10: [6, 28, 50],
}


def _select_version(byte_len: int) -> int:
    for version in range(1, 11):
        total_data = _EC_M_SPECS[version][0]
        # Byte mode header: 4 bit mode + (8 bit for v1..9, 16 bit for v10+) + 4 bit terminator
        cc_bits = 8 if version <= 9 else 16
        max_bytes = (total_data * 8 - 4 - cc_bits) // 8
        if byte_len <= max_bytes:
            return version
    raise ValueError("QR kod içeriği maksimum uzunluğu aşıyor.")


def _encode_data_codewords(payload_bytes: bytes, version: int) -> list[int]:
    total_data = _EC_M_SPECS[version][0]
    cc_bits = 8 if version <= 9 else 16
    bits: list[int] = []

    def push(val: int, length: int) -> None:
        for i in range(length - 1, -1, -1):
            bits.append((val >> i) & 1)

    push(0b0100, 4)  # Byte mode
    push(len(payload_bytes), cc_bits)
    for b in payload_bytes:
        push(b, 8)

    capacity_bits = total_data * 8
    terminator = min(4, capacity_bits - len(bits))
    push(0, terminator)
    while len(bits) % 8 != 0:
        bits.append(0)

    codewords = [
        sum(bits[i + j] << (7 - j) for j in range(8))
        for i in range(0, len(bits), 8)
    ]
    pad_bytes = (0xEC, 0x11)
    idx = 0
    while len(codewords) < total_data:
        codewords.append(pad_bytes[idx % 2])
        idx += 1
    return codewords


def _interleave_blocks(data_cw: list[int], version: int) -> list[int]:
    _, ec_len, g1_cnt, g1_len, g2_cnt, g2_len = _EC_M_SPECS[version]
    data_blocks: list[list[int]] = []
    ec_blocks: list[list[int]] = []
    offset = 0
    for _ in range(g1_cnt):
        blk = data_cw[offset : offset + g1_len]
        data_blocks.append(blk)
        ec_blocks.append(_rs_remainder(blk, ec_len))
        offset += g1_len
    for _ in range(g2_cnt):
        blk = data_cw[offset : offset + g2_len]
        data_blocks.append(blk)
        ec_blocks.append(_rs_remainder(blk, ec_len))
        offset += g2_len

    result: list[int] = []
    max_data = max(len(b) for b in data_blocks)
    for i in range(max_data):
        for blk in data_blocks:
            if i < len(blk):
                result.append(blk[i])
    for i in range(ec_len):
        for blk in ec_blocks:
            result.append(blk[i])
    return result


def _build_matrix(version: int, final_cw: list[int]) -> list[list[int]]:
    size = version * 4 + 17
    matrix: list[list[int | None]] = [[None] * size for _ in range(size)]
    reserved = [[False] * size for _ in range(size)]

    def set_mod(r: int, c: int, val: int, is_func: bool = True) -> None:
        if 0 <= r < size and 0 <= c < size:
            matrix[r][c] = val
            if is_func:
                reserved[r][c] = True

    def place_finder(top: int, left: int) -> None:
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                r, c = top + dr, left + dc
                if 0 <= r < size and 0 <= c < size:
                    in_outer = 0 <= dr <= 6 and 0 <= dc <= 6
                    on_border = dr in (0, 6) or dc in (0, 6)
                    in_inner = 2 <= dr <= 4 and 2 <= dc <= 4
                    val = 1 if (in_outer and (on_border or in_inner)) else 0
                    set_mod(r, c, val, True)

    place_finder(0, 0)
    place_finder(0, size - 7)
    place_finder(size - 7, 0)

    # Alignment patterns
    centers = _ALIGNMENT_POSITIONS[version]
    for cy in centers:
        for cx in centers:
            if (cy <= 8 and cx <= 8) or (cy <= 8 and cx >= size - 9) or (cy >= size - 9 and cx <= 8):
                continue
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    val = 1 if (abs(dr) == 2 or abs(dc) == 2 or (dr == 0 and dc == 0)) else 0
                    set_mod(cy + dr, cx + dc, val, True)

    # Timing patterns
    for i in range(8, size - 8):
        val = 1 if i % 2 == 0 else 0
        if not reserved[6][i]:
            set_mod(6, i, val, True)
        if not reserved[i][6]:
            set_mod(i, 6, val, True)

    # Dark module & format info placeholders
    set_mod(size - 8, 8, 1, True)
    for i in range(9):
        if not reserved[8][i]:
            set_mod(8, i, 0, True)
        if not reserved[i][8]:
            set_mod(i, 8, 0, True)
    for i in range(size - 8, size):
        if not reserved[8][i]:
            set_mod(8, i, 0, True)
    for i in range(size - 7, size):
        if not reserved[i][8]:
            set_mod(i, 8, 0, True)

    # Version info (v7+)
    if version >= 7:
        v_bits = version << 12
        rem = v_bits
        for i in range(17, 11, -1):
            if (rem >> i) & 1:
                rem ^= 0x1F25 << (i - 12)
        v_info = v_bits | rem
        for i in range(18):
            bit = (v_info >> i) & 1
            r = i // 3
            c = size - 11 + (i % 3)
            set_mod(r, c, bit, True)
            set_mod(c, r, bit, True)

    # Place data bits
    bit_stream: list[int] = []
    for cw in final_cw:
        for b in range(7, -1, -1):
            bit_stream.append((cw >> b) & 1)

    bit_idx = 0
    upward = True
    col = size - 1
    while col > 0:
        if col == 6:
            col -= 1
        rows = range(size - 1, -1, -1) if upward else range(size)
        for r in rows:
            for dc in (0, -1):
                c = col + dc
                if not reserved[r][c]:
                    val = bit_stream[bit_idx] if bit_idx < len(bit_stream) else 0
                    bit_idx += 1
                    matrix[r][c] = val
        upward = not upward
        col -= 2

    # Evaluate mask 0..7 and pick lowest penalty
    best_matrix: list[list[int]] = []
    best_penalty = 10**9

    for mask_id in range(8):
        cand = [
            [
                (matrix[r][c] or 0) ^ (1 if (not reserved[r][c] and _mask_bit(mask_id, r, c)) else 0)
                for c in range(size)
            ]
            for r in range(size)
        ]
        _apply_format_info(cand, mask_id)
        penalty = _compute_penalty(cand)
        if penalty < best_penalty:
            best_penalty = penalty
            best_matrix = cand

    return best_matrix


def _mask_bit(mask_id: int, r: int, c: int) -> bool:
    if mask_id == 0:
        return (r + c) % 2 == 0
    if mask_id == 1:
        return r % 2 == 0
    if mask_id == 2:
        return c % 3 == 0
    if mask_id == 3:
        return (r + c) % 3 == 0
    if mask_id == 4:
        return ((r // 2) + (c // 3)) % 2 == 0
    if mask_id == 5:
        return ((r * c) % 2) + ((r * c) % 3) == 0
    if mask_id == 6:
        return (((r * c) % 2) + ((r * c) % 3)) % 2 == 0
    return (((r + c) % 2) + ((r * c) % 3)) % 2 == 0


def _apply_format_info(mat: list[list[int]], mask_id: int) -> None:
    size = len(mat)
    # EC Level M = 00
    data = (0b00 << 3) | mask_id
    rem = data << 10
    for i in range(14, 9, -1):
        if (rem >> i) & 1:
            rem ^= 0x537 << (i - 10)
    fmt = ((data << 10) | rem) ^ 0x5412

    for i in range(15):
        bit = (fmt >> i) & 1
        if i < 6:
            mat[8][i] = bit
        elif i < 8:
            mat[8][i + 1] = bit
        else:
            mat[8][size - 15 + i] = bit

        if i < 8:
            mat[size - 1 - i][8] = bit
        elif i < 9:
            mat[15 - i][8] = bit
        else:
            mat[14 - i][8] = bit


def _compute_penalty(mat: list[list[int]]) -> int:
    size = len(mat)
    penalty = 0
    for r in range(size):
        run = 1
        for c in range(1, size):
            if mat[r][c] == mat[r][c - 1]:
                run += 1
            else:
                if run >= 5:
                    penalty += 3 + (run - 5)
                run = 1
        if run >= 5:
            penalty += 3 + (run - 5)
    for c in range(size):
        run = 1
        for r in range(1, size):
            if mat[r][c] == mat[r - 1][c]:
                run += 1
            else:
                if run >= 5:
                    penalty += 3 + (run - 5)
                run = 1
        if run >= 5:
            penalty += 3 + (run - 5)
    for r in range(size - 1):
        for c in range(size - 1):
            v = mat[r][c]
            if v == mat[r][c + 1] == mat[r + 1][c] == mat[r + 1][c + 1]:
                penalty += 3
    return penalty


def generate_qr_matrix(data: str) -> list[list[int]]:
    """Verilen metin/URL için QR kod 0/1 modül matrisini üretir."""
    payload = data.encode("utf-8")
    version = _select_version(len(payload))
    data_cw = _encode_data_codewords(payload, version)
    final_cw = _interleave_blocks(data_cw, version)
    return _build_matrix(version, final_cw)


def render_qr_poster_svg(
    *,
    qr_url: str,
    display_path: str,
    store_name: str,
    target: Literal["vitrin", "arka_raf"],
) -> bytes:
    """Yazdırılabilir yüksek kaliteli SVG mağaza vitrin QR afişi üretir."""
    matrix = generate_qr_matrix(qr_url)
    n = len(matrix)
    quiet = 4
    mod_px = 10
    qr_size = (n + quiet * 2) * mod_px
    width = 760
    height = 1040
    qr_x = (width - qr_size) // 2
    qr_y = 280

    headline = (
        "Arka Raftaki Ürünlerimizi Keşfet"
        if target == "arka_raf"
        else "Dijital Vitrinimizi Ziyaret Edin"
    )
    subtitle = (
        "Mağazamızdaki özel ve arka raf ürünlerini görmek için kameranızı okutun"
        if target == "arka_raf"
        else "Tüm ürünlerimizi, stok durumunu ve yerel teslimat seçeneklerini inceleyin"
    )

    rects: list[str] = []
    for r, row in enumerate(matrix):
        for c, val in enumerate(row):
            if val:
                x = qr_x + (c + quiet) * mod_px
                y = qr_y + (r + quiet) * mod_px
                rects.append(f'<rect x="{x}" y="{y}" width="{mod_px}" height="{mod_px}" />')

    safe_store = html.escape(store_name)
    safe_headline = html.escape(headline)
    safe_subtitle = html.escape(subtitle)
    safe_path = html.escape(display_path)
    accent = "#D97706" if target == "arka_raf" else "#1E40AF"

    svg = f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">
  <rect width="{width}" height="{height}" rx="28" fill="#FFFFFF" stroke="#E2E8F0" stroke-width="4" />
  <rect x="24" y="24" width="{width - 48}" height="12" rx="6" fill="{accent}" />
  <text x="{width // 2}" y="96" text-anchor="middle" font-family="Inter, Arial, sans-serif" font-size="22" font-weight="700" fill="{accent}">PAZARİST YEREL ESNAF VİTRİNİ</text>
  <text x="{width // 2}" y="156" text-anchor="middle" font-family="Inter, Arial, sans-serif" font-size="36" font-weight="800" fill="#0F172A">{safe_store}</text>
  <text x="{width // 2}" y="210" text-anchor="middle" font-family="Inter, Arial, sans-serif" font-size="24" font-weight="700" fill="#1E293B">{safe_headline}</text>
  <text x="{width // 2}" y="246" text-anchor="middle" font-family="Inter, Arial, sans-serif" font-size="15" fill="#475569">{safe_subtitle}</text>
  <rect x="{qr_x - 20}" y="{qr_y - 20}" width="{qr_size + 40}" height="{qr_size + 40}" rx="20" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="3" />
  <g fill="#0F172A">
    {''.join(rects)}
  </g>
  <rect x="80" y="{qr_y + qr_size + 65}" width="{width - 160}" height="58" rx="14" fill="#F8FAFC" stroke="#E2E8F0" stroke-width="2" />
  <text x="{width // 2}" y="{qr_y + qr_size + 101}" text-anchor="middle" font-family="monospace" font-size="20" font-weight="700" fill="#0F172A">{safe_path}</text>
  <text x="{width // 2}" y="{height - 48}" text-anchor="middle" font-family="Inter, Arial, sans-serif" font-size="15" fill="#64748B">Telefon kameranızla QR kodu okutarak doğrudan mağazaya ulaşabilirsiniz.</text>
</svg>"""
    return svg.encode("utf-8")


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for candidate in ("arial.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf"):
        try:
            return ImageFont.truetype(candidate, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def render_qr_poster_png(
    *,
    qr_url: str,
    display_path: str,
    store_name: str,
    target: Literal["vitrin", "arka_raf"],
) -> bytes:
    """Pillow 11.0.0 ile yüksek çözünürlüklü yazdırılabilir PNG mağaza vitrin afişi üretir."""
    matrix = generate_qr_matrix(qr_url)
    n = len(matrix)
    quiet = 4
    width = 900
    height = 1200
    mod_px = max(8, 520 // (n + quiet * 2))
    qr_size = (n + quiet * 2) * mod_px
    qr_x = (width - qr_size) // 2
    qr_y = 320

    img = Image.new("RGB", (width, height), "#FFFFFF")
    draw = ImageDraw.Draw(img)

    accent = "#D97706" if target == "arka_raf" else "#1E40AF"
    draw.rounded_rectangle([(12, 12), (width - 12, height - 12)], radius=28, outline="#E2E8F0", width=4)
    draw.rounded_rectangle([(32, 32), (width - 32, 48)], radius=8, fill=accent)

    font_tag = _load_font(22)
    font_title = _load_font(38)
    font_sub = _load_font(25)
    font_body = _load_font(18)
    font_url = _load_font(22)

    headline = (
        "Arka Raftaki Ürünlerimizi Keşfet"
        if target == "arka_raf"
        else "Dijital Vitrinimizi Ziyaret Edin"
    )
    subtitle = (
        "Özel ve arka raf ürünlerimizi incelemek için okutun"
        if target == "arka_raf"
        else "Tüm ürünlerimiz ve stok durumu için QR kodu okutun"
    )

    draw.text((width // 2, 95), "PAZARİST YEREL ESNAF VİTRİNİ", fill=accent, font=font_tag, anchor="mm")
    draw.text((width // 2, 160), store_name[:42], fill="#0F172A", font=font_title, anchor="mm")
    draw.text((width // 2, 222), headline, fill="#1E293B", font=font_sub, anchor="mm")
    draw.text((width // 2, 265), subtitle, fill="#475569", font=font_body, anchor="mm")

    draw.rounded_rectangle(
        [(qr_x - 20, qr_y - 20), (qr_x + qr_size + 20, qr_y + qr_size + 20)],
        radius=20,
        fill="#FFFFFF",
        outline="#CBD5E1",
        width=3,
    )

    for r, row in enumerate(matrix):
        for c, val in enumerate(row):
            if val:
                x0 = qr_x + (c + quiet) * mod_px
                y0 = qr_y + (r + quiet) * mod_px
                draw.rectangle([(x0, y0), (x0 + mod_px - 1, y0 + mod_px - 1)], fill="#0F172A")

    box_y = qr_y + qr_size + 55
    draw.rounded_rectangle(
        [(90, box_y), (width - 90, box_y + 64)],
        radius=14,
        fill="#F8FAFC",
        outline="#E2E8F0",
        width=2,
    )
    draw.text((width // 2, box_y + 32), display_path, fill="#0F172A", font=font_url, anchor="mm")
    draw.text(
        (width // 2, height - 55),
        "Telefon kameranızla QR kodu okutarak doğrudan mağazaya ulaşabilirsiniz.",
        fill="#64748B",
        font=font_body,
        anchor="mm",
    )

    buf = BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()
