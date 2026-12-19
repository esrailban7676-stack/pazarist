"""Saf Python + Pillow 11.0.0 tabanlı QR kod matrisi ve yazdırılabilir vitrin afişi üreticisi."""

from __future__ import annotations

from html import escape
from io import BytesIO

from PIL import Image, ImageDraw, ImageFont

# ---------------------------------------------------------------------------
# GF(256) ve Reed-Solomon Yardımcıları (QR Code ISO/IEC 18004, ECC Level M)
# ---------------------------------------------------------------------------

_GF_EXP = [0] * 512
_GF_LOG = [0] * 256
_x = 1
for _i in range(255):
    _GF_EXP[_i] = _x
    _GF_LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _GF_EXP[_i] = _GF_EXP[_i - 255]


def _gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def _rs_generator_poly(degree: int) -> list[int]:
    poly = [1]
    for i in range(degree):
        next_poly = [0] * (len(poly) + 1)
        factor = _GF_EXP[i]
        for j, coeff in enumerate(poly):
            next_poly[j] ^= coeff
            next_poly[j + 1] ^= _gf_mul(coeff, factor)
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


# Version -> (total_codewords, ec_per_block, g1_blocks, g1_data, g2_blocks, g2_data, align_centers)
# ECC Level M (yaklaşık %15 hata düzeltme)
_QR_VERSION_SPECS: dict[int, tuple[int, int, int, int, int, int, list[int]]] = {
    1: (26, 10, 1, 16, 0, 0, []),
    2: (44, 16, 1, 28, 0, 0, [6, 18]),
    3: (70, 26, 1, 44, 0, 0, [6, 22]),
    4: (100, 18, 2, 32, 0, 0, [6, 26]),
    5: (134, 24, 2, 43, 0, 0, [6, 30]),
    6: (172, 16, 4, 27, 0, 0, [6, 34]),
    7: (196, 18, 4, 31, 0, 0, [6, 22, 38]),
    8: (242, 22, 2, 38, 2, 39, [6, 24, 42]),
    9: (292, 22, 3, 36, 2, 37, [6, 26, 46]),
    10: (346, 26, 4, 43, 1, 44, [6, 28, 50]),
}


def _select_version(byte_len: int) -> int:
    for ver in range(1, 11):
        _, _, g1_b, g1_d, g2_b, g2_d, _ = _QR_VERSION_SPECS[ver]
        total_data_cw = g1_b * g1_d + g2_b * g2_d
        # Byte mode header: 4 bit mode + (8 or 16 bit len)
        len_bits = 8 if ver <= 9 else 16
        avail_bytes = (total_data_cw * 8 - 4 - len_bits) // 8
        if byte_len <= avail_bytes:
            return ver
    raise ValueError("QR kod için bağlantı uzunluğu desteklenen sınırı aşıyor.")


def _encode_data_codewords(payload_bytes: bytes, version: int) -> list[int]:
    _, ec_per_block, g1_b, g1_d, g2_b, g2_d, _ = _QR_VERSION_SPECS[version]
    total_data_cw = g1_b * g1_d + g2_b * g2_d
    len_bits = 8 if version <= 9 else 16

    bits: list[int] = []

    def _push_bits(val: int, count: int) -> None:
        for shift in range(count - 1, -1, -1):
            bits.append((val >> shift) & 1)

    _push_bits(0b0100, 4)  # Byte mode
    _push_bits(len(payload_bytes), len_bits)
    for b in payload_bytes:
        _push_bits(b, 8)

    # Terminator + byte alignment
    max_bits = total_data_cw * 8
    term_len = min(4, max_bits - len(bits))
    _push_bits(0, term_len)
    while len(bits) % 8 != 0:
        bits.append(0)

    codewords: list[int] = []
    for i in range(0, len(bits), 8):
        byte_val = 0
        for b in bits[i : i + 8]:
            byte_val = (byte_val << 1) | b
        codewords.append(byte_val)

    pad_bytes = [0xEC, 0x11]
    pad_idx = 0
    while len(codewords) < total_data_cw:
        codewords.append(pad_bytes[pad_idx % 2])
        pad_idx += 1

    # Bloklara ayır ve ECC hesapla
    data_blocks: list[list[int]] = []
    ec_blocks: list[list[int]] = []
    offset = 0
    for _ in range(g1_b):
        blk = codewords[offset : offset + g1_d]
        data_blocks.append(blk)
        ec_blocks.append(_rs_remainder(blk, ec_per_block))
        offset += g1_d
    for _ in range(g2_b):
        blk = codewords[offset : offset + g2_d]
        data_blocks.append(blk)
        ec_blocks.append(_rs_remainder(blk, ec_per_block))
        offset += g2_d

    # Interleave data & EC codewords
    interleaved: list[int] = []
    max_data_len = max(len(b) for b in data_blocks)
    for i in range(max_data_len):
        for blk in data_blocks:
            if i < len(blk):
                interleaved.append(blk[i])
    for i in range(ec_per_block):
        for blk in ec_blocks:
            interleaved.append(blk[i])

    return interleaved


def _place_finder(modules: list[list[int | None]], reserved: list[list[bool]], r: int, c: int) -> None:
    size = len(modules)
    for dr in range(-1, 8):
        for dc in range(-1, 8):
            rr, cc = r + dr, c + dc
            if 0 <= rr < size and 0 <= cc < size:
                if dr in (-1, 7) or dc in (-1, 7):
                    modules[rr][cc] = 0
                elif dr in (0, 6) or dc in (0, 6) or (2 <= dr <= 4 and 2 <= dc <= 4):
                    modules[rr][cc] = 1
                else:
                    modules[rr][cc] = 0
                reserved[rr][cc] = True


def _place_alignment(modules: list[list[int | None]], reserved: list[list[bool]], r: int, c: int) -> None:
    for dr in range(-2, 3):
        for dc in range(-2, 3):
            rr, cc = r + dr, c + dc
            if abs(dr) == 2 or abs(dc) == 2 or (dr == 0 and dc == 0):
                modules[rr][cc] = 1
            else:
                modules[rr][cc] = 0
            reserved[rr][cc] = True


def _format_bits(mask_id: int) -> int:
    # ECC Level M = 00
    data = (0b00 << 3) | mask_id
    rem = data << 10
    gen = 0b10100110111
    for i in range(14, 9, -1):
        if rem & (1 << i):
            rem ^= gen << (i - 10)
    return ((data << 10) | rem) ^ 0b101010000010010


def _version_bits(version: int) -> int:
    rem = version << 12
    gen = 0b1111100100101
    for i in range(17, 11, -1):
        if rem & (1 << i):
            rem ^= gen << (i - 12)
    return (version << 12) | rem


def _apply_format_and_version(modules: list[list[int | None]], version: int, mask_id: int) -> None:
    size = len(modules)
    fmt = _format_bits(mask_id)
    for i in range(15):
        bit = (fmt >> i) & 1
        # Sol üst çevresi
        if i < 6:
            modules[8][i] = bit
        elif i < 8:
            modules[8][i + 1] = bit
        else:
            modules[14 - i][8] = bit

        # Sağ üst ve sol alt
        if i < 8:
            modules[size - 1 - i][8] = bit
        else:
            modules[8][size - 15 + i] = bit

    if version >= 7:
        vbits = _version_bits(version)
        for i in range(18):
            bit = (vbits >> i) & 1
            r = i // 3
            c = size - 11 + (i % 3)
            modules[r][c] = bit
            modules[c][r] = bit


def _penalty_score(grid: list[list[int]]) -> int:
    size = len(grid)
    score = 0
    for r in range(size):
        run_color = grid[r][0]
        run_len = 1
        for c in range(1, size):
            if grid[r][c] == run_color:
                run_len += 1
            else:
                if run_len >= 5:
                    score += 3 + (run_len - 5)
                run_color = grid[r][c]
                run_len = 1
        if run_len >= 5:
            score += 3 + (run_len - 5)
    for c in range(size):
        run_color = grid[0][c]
        run_len = 1
        for r in range(1, size):
            if grid[r][c] == run_color:
                run_len += 1
            else:
                if run_len >= 5:
                    score += 3 + (run_len - 5)
                run_color = grid[r][c]
                run_len = 1
        if run_len >= 5:
            score += 3 + (run_len - 5)
    for r in range(size - 1):
        for c in range(size - 1):
            v = grid[r][c]
            if v == grid[r][c + 1] == grid[r + 1][c] == grid[r + 1][c + 1]:
                score += 3
    return score


def generate_qr_matrix(text: str) -> list[list[bool]]:
    """Verilen metin/URL için standart ISO/IEC 18004 QR kod matrisi üretir."""
    payload = text.encode("utf-8")
    version = _select_version(len(payload))
    size = 17 + 4 * version
    codewords = _encode_data_codewords(payload, version)

    modules: list[list[int | None]] = [[None] * size for _ in range(size)]
    reserved: list[list[bool]] = [[False] * size for _ in range(size)]

    _place_finder(modules, reserved, 0, 0)
    _place_finder(modules, reserved, 0, size - 7)
    _place_finder(modules, reserved, size - 7, 0)

    # Timing patterns
    for i in range(8, size - 8):
        bit = 1 if i % 2 == 0 else 0
        modules[6][i] = bit
        modules[i][6] = bit
        reserved[6][i] = True
        reserved[i][6] = True

    # Dark module
    modules[size - 8][8] = 1
    reserved[size - 8][8] = True

    # Alignment patterns
    centers = _QR_VERSION_SPECS[version][6]
    for r in centers:
        for c in centers:
            if reserved[r][c]:
                continue
            _place_alignment(modules, reserved, r, c)

    # Reserve format & version info areas
    for i in range(9):
        reserved[8][i] = True
        reserved[i][8] = True
    for i in range(8):
        reserved[8][size - 1 - i] = True
        reserved[size - 1 - i][8] = True
    if version >= 7:
        for i in range(6):
            for j in range(3):
                reserved[i][size - 11 + j] = True
                reserved[size - 11 + j][i] = True

    # Bit stream placement (zig-zag)
    data_bits: list[int] = []
    for cw in codewords:
        for s in range(7, -1, -1):
            data_bits.append((cw >> s) & 1)

    bit_idx = 0
    col = size - 1
    upward = True
    while col > 0:
        if col == 6:
            col -= 1
        row_range = range(size - 1, -1, -1) if upward else range(size)
        for row in row_range:
            for dc in (0, -1):
                cc = col + dc
                if not reserved[row][cc]:
                    bit = data_bits[bit_idx] if bit_idx < len(data_bits) else 0
                    modules[row][cc] = bit
                    bit_idx += 1
        upward = not upward
        col -= 2

    # Evaluate 8 masks and pick lowest penalty
    best_grid: list[list[int]] | None = None
    best_score = 10**9
    for mask_id in range(8):
        candidate: list[list[int]] = [[0] * size for _ in range(size)]
        for r in range(size):
            for c in range(size):
                val = modules[r][c] or 0
                if not reserved[r][c]:
                    if mask_id == 0:
                        cond = (r + c) % 2 == 0
                    elif mask_id == 1:
                        cond = r % 2 == 0
                    elif mask_id == 2:
                        cond = c % 3 == 0
                    elif mask_id == 3:
                        cond = (r + c) % 3 == 0
                    elif mask_id == 4:
                        cond = (r // 2 + c // 3) % 2 == 0
                    elif mask_id == 5:
                        cond = ((r * c) % 2) + ((r * c) % 3) == 0
                    elif mask_id == 6:
                        cond = (((r * c) % 2) + ((r * c) % 3)) % 2 == 0
                    else:
                        cond = (((r + c) % 2) + ((r * c) % 3)) % 2 == 0
                    if cond:
                        val ^= 1
                candidate[r][c] = val
        # Temporarily place format info on candidate
        fmt_grid: list[list[int | None]] = [list(row) for row in candidate]
        _apply_format_and_version(fmt_grid, version, mask_id)
        final_cand = [[int(cell or 0) for cell in row] for row in fmt_grid]
        score = _penalty_score(final_cand)
        if score < best_score:
            best_score = score
            best_grid = final_cand

    assert best_grid is not None
    return [[bool(cell) for cell in row] for row in best_grid]


# ---------------------------------------------------------------------------
# Yazdırılabilir Vitrin / Arka Raf QR Afişi Üretimi (PNG & SVG)
# ---------------------------------------------------------------------------


def render_qr_poster_svg(
    *,
    store_name: str,
    target_url: str,
    headline: str,
    subtitle: str,
) -> bytes:
    """Yazdırılabilir yüksek kontrastlı SVG vitrin afişi üretir."""
    matrix = generate_qr_matrix(target_url)
    n = len(matrix)
    quiet = 4
    cell = 10
    qr_px = (n + 2 * quiet) * cell
    width = 640
    height = 840
    qr_x = (width - qr_px) // 2
    qr_y = 220

    rects: list[str] = []
    for r, row in enumerate(matrix):
        for c, dark in enumerate(row):
            if dark:
                x = qr_x + (c + quiet) * cell
                y = qr_y + (r + quiet) * cell
                rects.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" fill="#0f172a"/>')

    safe_store = escape(store_name[:48])
    safe_headline = escape(headline[:56])
    safe_subtitle = escape(subtitle[:90])
    safe_url = escape(target_url[:90])

    svg = f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">
  <rect width="{width}" height="{height}" rx="28" fill="#ffffff" stroke="#e2e8f0" stroke-width="4"/>
  <rect x="24" y="24" width="{width - 48}" height="128" rx="18" fill="#0f172a"/>
  <text x="{width // 2}" y="78" text-anchor="middle" font-family="Arial, sans-serif" font-size="28" font-weight="700" fill="#ffffff">{safe_store}</text>
  <text x="{width // 2}" y="118" text-anchor="middle" font-family="Arial, sans-serif" font-size="18" font-weight="600" fill="#f97316">PAZARIST DIJITAL VITRIN</text>
  <text x="{width // 2}" y="186" text-anchor="middle" font-family="Arial, sans-serif" font-size="22" font-weight="700" fill="#0f172a">{safe_headline}</text>
  <rect x="{qr_x - 12}" y="{qr_y - 12}" width="{qr_px + 24}" height="{qr_px + 24}" rx="18" fill="#ffffff" stroke="#cbd5e1" stroke-width="2"/>
  {''.join(rects)}
  <text x="{width // 2}" y="{qr_y + qr_px + 54}" text-anchor="middle" font-family="Arial, sans-serif" font-size="16" font-weight="500" fill="#334155">{safe_subtitle}</text>
  <text x="{width // 2}" y="{qr_y + qr_px + 88}" text-anchor="middle" font-family="monospace" font-size="12" fill="#64748b">{safe_url}</text>
</svg>
"""
    return svg.encode("utf-8")


def render_qr_poster_png(
    *,
    store_name: str,
    target_url: str,
    headline: str,
    subtitle: str,
) -> bytes:
    """Pillow 11.0.0 ile yüksek çözünürlüklü (800x1040) yazdırılabilir PNG vitrin afişi üretir."""
    matrix = generate_qr_matrix(target_url)
    n = len(matrix)
    width, height = 800, 1040
    img = Image.new("RGB", (width, height), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)

    # Dış çerçeve ve üst banner
    draw.rounded_rectangle([(16, 16), (width - 16, height - 16)], radius=24, outline=(226, 232, 240), width=4)
    draw.rounded_rectangle([(32, 32), (width - 32, 184)], radius=18, fill=(15, 23, 42))

    font_title = ImageFont.load_default(size=32)
    font_brand = ImageFont.load_default(size=18)
    font_head = ImageFont.load_default(size=24)
    font_sub = ImageFont.load_default(size=18)
    font_url = ImageFont.load_default(size=14)

    draw.text((width // 2, 86), store_name[:40], fill=(255, 255, 255), font=font_title, anchor="mm")
    draw.text((width // 2, 138), "PAZARIST DIJITAL VITRIN", fill=(249, 115, 22), font=font_brand, anchor="mm")
    draw.text((width // 2, 228), headline[:48], fill=(15, 23, 42), font=font_head, anchor="mm")

    # QR kod alanı
    quiet = 4
    total_modules = n + 2 * quiet
    cell = max(10, 520 // total_modules)
    qr_px = total_modules * cell
    qr_x = (width - qr_px) // 2
    qr_y = 270

    draw.rounded_rectangle(
        [(qr_x - 14, qr_y - 14), (qr_x + qr_px + 14, qr_y + qr_px + 14)],
        radius=16,
        fill=(255, 255, 255),
        outline=(203, 213, 225),
        width=3,
    )

    for r, row in enumerate(matrix):
        for c, dark in enumerate(row):
            if dark:
                x0 = qr_x + (c + quiet) * cell
                y0 = qr_y + (r + quiet) * cell
                draw.rectangle([(x0, y0), (x0 + cell - 1, y0 + cell - 1)], fill=(15, 23, 42))

    footer_y = qr_y + qr_px + 54
    draw.text((width // 2, footer_y), subtitle[:64], fill=(51, 65, 85), font=font_sub, anchor="mm")
    draw.text((width // 2, footer_y + 38), target_url[:76], fill=(100, 116, 139), font=font_url, anchor="mm")

    buf = BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()
