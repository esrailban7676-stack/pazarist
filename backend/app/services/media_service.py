"""Güvenli görsel yükleme, magic bytes doğrulama, EXIF temizleme ve Pillow 11.0.0 WebP optimizasyonu."""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
import uuid

from fastapi import HTTPException, UploadFile, status
from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.config import get_settings

# Decompression bomb saldırılarına karşı piksel tavanı (25 MP)
Image.MAX_IMAGE_PIXELS = 25_000_000

ALLOWED_IMAGE_EXTENSIONS: frozenset[str] = frozenset({".jpg", ".jpeg", ".png", ".webp"})
ALLOWED_IMAGE_MIME_TYPES: frozenset[str] = frozenset({"image/jpeg", "image/png", "image/webp"})

# Çift uzantı (ör. shell.php.jpg) ve tehlikeli dosya türlerini kesin olarak engelle
FORBIDDEN_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".php",
        ".phtml",
        ".phar",
        ".exe",
        ".dll",
        ".bat",
        ".cmd",
        ".sh",
        ".ps1",
        ".js",
        ".mjs",
        ".cjs",
        ".html",
        ".htm",
        ".xhtml",
        ".svg",
        ".xml",
        ".py",
        ".rb",
        ".pl",
        ".jar",
        ".msi",
        ".com",
        ".scr",
        ".vbs",
        ".zip",
        ".tar",
        ".gz",
        ".rar",
    }
)

# Pillow yalnızca bu çözücüleri dener; PSD, FPX gibi açığı çıkan biçimlere hiç girmez
ALLOWED_PILLOW_FORMATS: tuple[str, ...] = ("JPEG", "PNG", "WEBP")

PILLOW_FORMAT_TO_MIME: dict[str, str] = {
    "JPEG": "image/jpeg",
    "PNG": "image/png",
    "WEBP": "image/webp",
}

# Responsive ön yüz kartları için hedef WebP boyutları (uzun kenar tavanı ve kalite)
IMAGE_VARIANTS: tuple[tuple[str, int, int], ...] = (
    ("thumb", 320, 80),
    ("card", 640, 82),
    ("detail", 1200, 85),
)


@dataclass(slots=True)
class SavedImageVariants:
    """Disk üzerinde oluşturulan çok boyutlu WebP görsel URL'leri."""

    thumb_url: str
    card_url: str
    detail_url: str
    file_uuid: str


def detect_image_magic_type(data: bytes) -> str | None:
    """Dosyanın ilk baytlarını (magic bytes) inceleyerek gerçek görsel MIME tipini belirler."""
    if len(data) < 12:
        return None
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def _validate_filename_and_extension(filename: str | None) -> None:
    if not filename or not filename.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Yüklenen dosyanın geçerli bir adı bulunmuyor. JPEG, PNG veya WebP bir görsel seç.",
        )

    safe_name = Path(filename).name.strip()
    if not safe_name or "\x00" in safe_name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Dosya adı geçersiz karakterler içeriyor. Görselini yeniden adlandırıp yükle.",
        )

    suffixes = [s.lower() for s in Path(safe_name).suffixes]
    if not suffixes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Desteklenmeyen dosya formatı. Yalnızca .jpg, .jpeg, .png veya .webp görseller yükleyebilirsin.",
        )

    for ext in suffixes:
        if ext in FORBIDDEN_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Güvenlik nedeniyle '{ext}' uzantılı dosyalar kabul edilmez. "
                    "Yalnızca JPEG, PNG veya WebP formatında ürün görseli yükle."
                ),
            )

    final_ext = suffixes[-1]
    if final_ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Desteklenmeyen dosya uzantısı ('{final_ext}'). "
                "Yalnızca JPEG (.jpg, .jpeg), PNG (.png) veya WebP (.webp) formatları desteklenir."
            ),
        )


def _validate_declared_content_type(content_type: str | None) -> None:
    if not content_type:
        return
    normalized = content_type.split(";", 1)[0].strip().lower()
    if not normalized or normalized == "application/octet-stream":
        # Tarayıcı/istemci generic tip gönderebilir; gerçek doğrulama magic bytes ile yapılır.
        return
    if normalized not in ALLOWED_IMAGE_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Desteklenmeyen dosya türü ('{normalized}'). "
                "Yalnızca JPEG (image/jpeg), PNG (image/png) veya WebP (image/webp) görseller yükleyebilirsin."
            ),
        )


def _strip_metadata_and_normalize(raw_bytes: bytes, *, expected_mime: str) -> Image.Image:
    """Pillow 11.0.0 ile görseli doğrular, EXIF yönünü uygular ve tüm EXIF/GPS/cihaz verilerini siler."""
    try:
        with Image.open(BytesIO(raw_bytes), formats=ALLOWED_PILLOW_FORMATS) as probe_img:
            detected_format = (probe_img.format or "").upper()
            probe_img.verify()
    except Image.DecompressionBombError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Görsel çözünürlüğü güvenlik sınırını aşıyor. Daha küçük çözünürlüklü bir görsel yükle.",
        ) from exc
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Gönderilen dosya geçerli bir görsel olarak okunamadı. "
                "Bozuk olmayan bir JPEG, PNG veya WebP görseli seç."
            ),
        ) from exc

    pillow_mime = PILLOW_FORMAT_TO_MIME.get(detected_format)
    if pillow_mime is None or pillow_mime != expected_mime:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Dosya içeriği desteklenen bir JPEG, PNG veya WebP görseli ile eşleşmiyor. "
                "Gerçek bir görsel dosyası yükle."
            ),
        )

    try:
        with Image.open(BytesIO(raw_bytes), formats=ALLOWED_PILLOW_FORMATS) as opened:
            opened.load()
            # EXIF oryantasyonunu piksel düzeyinde uygula (dikey telefon fotoğrafları dönmesin)
            transposed = ImageOps.exif_transpose(opened)
            if transposed.width < 1 or transposed.height < 1:
                raise ValueError("Geçersiz görsel boyutları.")

            # Saydamlık varsa RGBA, yoksa RGB moda dönüştür ve yalnızca ham piksel verisini yeni görsele kopyala
            # Bu işlem EXIF, GPS konum, kamera/cihaz ve XMP metadata'sını %100 temizler.
            has_alpha = transposed.mode in ("RGBA", "LA") or (
                transposed.mode == "P" and "transparency" in transposed.info
            )
            target_mode = "RGBA" if has_alpha else "RGB"
            converted = transposed.convert(target_mode)

            clean_image = Image.frombytes(target_mode, converted.size, converted.tobytes())
            return clean_image
    except Image.DecompressionBombError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Görsel çözünürlüğü güvenlik sınırını aşıyor. Daha küçük çözünürlüklü bir görsel yükle.",
        ) from exc
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Görsel işlenirken hata oluştu. Başka bir JPEG, PNG veya WebP dosyası dene.",
        ) from exc


async def _read_and_clean_uploaded_image(upload_file: UploadFile) -> Image.Image:
    """Yüklenen görseli uzantı, boyut, magic bytes ve EXIF temizliği kurallarıyla doğrular."""
    settings = get_settings()
    max_mb = settings.max_upload_size_mb
    max_bytes = max_mb * 1024 * 1024

    _validate_filename_and_extension(upload_file.filename)
    _validate_declared_content_type(upload_file.content_type)

    # Bellek taşmasını önlemek için max_bytes + 1 bayt okuyarak sınırı kontrol et
    raw_bytes = await upload_file.read(max_bytes + 1)
    if not raw_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Boş bir dosya yüklendi. Geçerli bir görsel seç.",
        )
    if len(raw_bytes) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=(
                f"Görsel boyutu izin verilen en fazla {max_mb} MB sınırını aşıyor. "
                f"Lütfen {max_mb} MB veya daha küçük bir JPEG, PNG ya da WebP görseli yükle."
            ),
        )

    detected_mime = detect_image_magic_type(raw_bytes)
    if detected_mime is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Dosya içeriği geçerli bir JPEG, PNG veya WebP görsel imzasına sahip değil. "
                "Sahte uzantılı veya desteklenmeyen dosyalar güvenlik nedeniyle reddedilir."
            ),
        )

    return _strip_metadata_and_normalize(raw_bytes, expected_mime=detected_mime)


async def validate_and_save_product_image(
    *,
    upload_file: UploadFile,
    product_id: int,
) -> SavedImageVariants:
    """Ürün görselini doğrular, EXIF verisini temizler ve UUIDv4 adıyla 3 WebP boyutu üretir."""
    settings = get_settings()
    clean_image = await _read_and_clean_uploaded_image(upload_file)

    file_uuid = uuid.uuid4().hex
    target_dir = settings.upload_path / "products" / str(product_id)
    target_dir.mkdir(parents=True, exist_ok=True)

    written_paths: list[Path] = []
    urls: dict[str, str] = {}

    try:
        for variant_name, max_dim, quality in IMAGE_VARIANTS:
            variant_img = clean_image.copy()
            if variant_img.width > max_dim or variant_img.height > max_dim:
                variant_img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)

            filename = f"{file_uuid}_{variant_name}.webp"
            dest_path = target_dir / filename
            # EXIF ve ICC profili olmadan saf WebP olarak kaydet
            variant_img.save(
                dest_path,
                format="WEBP",
                quality=quality,
                method=4,
            )
            written_paths.append(dest_path)
            urls[variant_name] = f"/uploads/products/{product_id}/{filename}"
    except Exception as exc:
        for path in written_paths:
            path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Görsel optimize edilip kaydedilirken bir hata oluştu. Tekrar dene.",
        ) from exc
    finally:
        clean_image.close()

    return SavedImageVariants(
        thumb_url=urls["thumb"],
        card_url=urls["card"],
        detail_url=urls["detail"],
        file_uuid=file_uuid,
    )


async def validate_and_save_story_image(
    *,
    upload_file: UploadFile,
    store_id: int,
) -> str:
    """Zanaat hikâyesi görselini doğrular, EXIF verisini temizler ve WebP olarak kaydeder."""
    settings = get_settings()
    clean_image = await _read_and_clean_uploaded_image(upload_file)

    file_uuid = uuid.uuid4().hex
    target_dir = settings.upload_path / "stories" / str(store_id)
    target_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{file_uuid}_story.webp"
    dest_path = target_dir / filename

    try:
        if clean_image.width > 960 or clean_image.height > 960:
            clean_image.thumbnail((960, 960), Image.Resampling.LANCZOS)
        clean_image.save(dest_path, format="WEBP", quality=82, method=4)
    except Exception as exc:
        dest_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Hikâye görseli kaydedilirken bir hata oluştu. Tekrar dene.",
        ) from exc
    finally:
        clean_image.close()

    return f"/uploads/stories/{store_id}/{filename}"


def delete_product_image_files(*urls: str) -> None:
    """`/uploads/...` URL'lerine karşılık gelen disk dosyalarını path-traversal korumalı siler."""
    settings = get_settings()
    upload_root = settings.upload_path.resolve()

    for url in urls:
        if not url or not url.startswith("/uploads/"):
            continue
        relative_part = url[len("/uploads/") :].lstrip("/\\")
        if not relative_part:
            continue
        candidate = (upload_root / relative_part).resolve()
        try:
            candidate.relative_to(upload_root)
        except ValueError:
            # Upload klasörü dışına çıkan bir yol asla silinmez
            continue
        if candidate.is_file():
            candidate.unlink(missing_ok=True)
