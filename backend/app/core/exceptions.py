"""Merkezi Türkçe hata yakalama ve standart hata yanıtı üreticileri."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.schemas.common import ErrorDetail, ErrorResponse

logger = logging.getLogger("pazarist.exceptions")

HTTP_STATUS_MESSAGES_TR: dict[int, str] = {
    400: "İstek parametreleri geçersiz. Lütfen bilgilerinizi kontrol edip tekrar deneyin.",
    401: "Bu işlem için oturum açmanız gerekiyor.",
    403: "Bu işlemi gerçekleştirmek için yetkiniz bulunmuyor.",
    404: "Aradığınız kayıt veya sayfa bulunamadı.",
    405: "Bu uç nokta için kullanılan HTTP yöntemi desteklenmiyor.",
    409: "İşlem mevcut kayıtla çakışıyor. Lütfen bilgilerinizi kontrol edin.",
    413: "Yüklenen dosya izin verilen boyut sınırını aşıyor.",
    422: "Gönderilen bilgilerde doğrulama hatası var. Lütfen alanları kontrol edin.",
    429: "Çok fazla istek gönderdiniz. Lütfen kısa bir süre sonra tekrar deneyin.",
    500: "Beklenmeyen bir sunucu hatası oluştu. Lütfen daha sonra tekrar deneyin.",
    503: "Servis şu anda geçici olarak kullanılamıyor. Lütfen birazdan tekrar deneyin.",
}


def _translate_validation_error(err: dict[str, Any]) -> ErrorDetail:
    loc_parts = [str(part) for part in err.get("loc", ()) if part not in ("body", "query", "path")]
    field_name = ".".join(loc_parts) if loc_parts else "istek"
    err_type = str(err.get("type", ""))
    ctx = err.get("ctx") or {}

    if err_type == "missing":
        msg = f"'{field_name}' alanı zorunludur."
    elif err_type == "extra_forbidden":
        msg = f"'{field_name}' alanı bu istek için desteklenmiyor."
    elif err_type in ("int_parsing", "int_type"):
        msg = f"'{field_name}' alanı geçerli bir tam sayı olmalıdır."
    elif err_type in ("float_parsing", "decimal_parsing", "decimal_type"):
        msg = f"'{field_name}' alanı geçerli bir sayısal değer olmalıdır."
    elif err_type == "string_too_short":
        min_len = ctx.get("min_length", "")
        msg = f"'{field_name}' alanı en az {min_len} karakter olmalıdır."
    elif err_type == "string_too_long":
        max_len = ctx.get("max_length", "")
        msg = f"'{field_name}' alanı en fazla {max_len} karakter olabilir."
    elif err_type == "greater_than_equal":
        ge = ctx.get("ge", "")
        msg = f"'{field_name}' alanı en az {ge} olmalıdır."
    elif err_type == "greater_than":
        gt = ctx.get("gt", "")
        msg = f"'{field_name}' alanı {gt} değerinden büyük olmalıdır."
    elif err_type == "less_than_equal":
        le = ctx.get("le", "")
        msg = f"'{field_name}' alanı en fazla {le} olabilir."
    elif err_type == "bool_parsing":
        msg = f"'{field_name}' alanı doğru/yanlış (boolean) biçiminde olmalıdır."
    elif err_type == "literal_error":
        expected = ctx.get("expected", "")
        msg = f"'{field_name}' alanı için geçerli değerlerden biri seçilmelidir ({expected})."
    elif err_type == "value_error":
        raw_msg = str(err.get("msg", "")).strip()
        if raw_msg.startswith("Value error, "):
            raw_msg = raw_msg[len("Value error, "):].strip()
        if "email" in raw_msg.lower() or "e-posta" in raw_msg.lower() or field_name == "email":
            msg = (
                raw_msg
                if any(ch in raw_msg for ch in ("ğ", "ü", "ş", "ı", "ö", "ç", "İ", "Ğ", "Ş"))
                or "e-posta" in raw_msg.lower()
                else "Lütfen geçerli bir e-posta adresi girin."
            )
        else:
            msg = raw_msg or f"'{field_name}' alanı geçersiz değer içeriyor."
    else:
        msg = f"'{field_name}' alanı geçersiz biçimde gönderildi."

    return ErrorDetail(field=field_name, message=msg)


def register_exception_handlers(app: FastAPI) -> None:
    """FastAPI uygulamasına tüm merkezi Türkçe hata yakalayıcılarını kaydeder."""

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        details = [_translate_validation_error(err) for err in exc.errors()]
        payload = ErrorResponse(
            error_code="VALIDATION_ERROR",
            message="Gönderilen bilgilerde eksiklik veya format hatası var. Lütfen işaretli alanları kontrol edin.",
            details=details,
        )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=payload.model_dump(),
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        default_msg = HTTP_STATUS_MESSAGES_TR.get(
            exc.status_code,
            "İşlem tamamlanamadı. Lütfen bilgilerinizi kontrol edip tekrar deneyin.",
        )
        raw_detail = exc.detail
        if isinstance(raw_detail, str) and raw_detail.strip():
            # FastAPI/Starlette'in standart İngilizce 404/405 metinlerini Türkçe karşılıkla değiştir
            if raw_detail in ("Not Found", "Method Not Allowed"):
                message = default_msg
            else:
                message = raw_detail
        else:
            message = default_msg

        payload = ErrorResponse(
            error_code=f"HTTP_{exc.status_code}",
            message=message,
            details=[],
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=payload.model_dump(),
            headers=exc.headers,
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        logger.exception("Beklenmeyen sunucu hatası: %s %s", request.method, request.url.path)
        payload = ErrorResponse(
            error_code="INTERNAL_SERVER_ERROR",
            message=HTTP_STATUS_MESSAGES_TR[500],
            details=[],
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=payload.model_dump(),
        )
