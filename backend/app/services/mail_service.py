"""E-posta gönderimi. SMTP ayarı yoksa geliştirme ortamında kod sunucu penceresine yazılır."""

from __future__ import annotations

from email.message import EmailMessage
import logging
import smtplib
import ssl

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def send_password_reset_code(email: str, full_name: str, code: str) -> None:
    """Parola sıfırlama kodunu gönderir; hata olursa isteği bozmaz, günlüğe yazar."""
    settings = get_settings()
    if not settings.smtp_host:
        if settings.app_env == "development":
            print(f"\n  PAROLA YENİLEME KODU ({email}): {code}\n", flush=True)
        else:
            logger.error("SMTP ayarı yok, parola sıfırlama e-postası gönderilemedi.")
        return

    message = EmailMessage()
    message["Subject"] = "Pazarist parola yenileme kodun"
    message["From"] = settings.mail_from or settings.smtp_user
    message["To"] = email
    message.set_content(
        f"Merhaba {full_name},\n\nParola yenileme kodun: {code}\n\n"
        "Kod 15 dakika geçerli. Bu isteği sen yapmadıysan bu e-postayı yok sayabilirsin.\n\nPazarist"
    )
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
            smtp.starttls(context=ssl.create_default_context())
            if settings.smtp_user:
                smtp.login(settings.smtp_user, settings.smtp_password)
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException):
        logger.exception("Parola sıfırlama e-postası gönderilemedi.")
