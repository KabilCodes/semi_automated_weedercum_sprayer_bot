from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage
from urllib.parse import quote

from app.config import get_settings

logger = logging.getLogger("agriguardian.email")


def send_password_reset_email(recipient_email: str, raw_token: str) -> bool:
    """Deliver a password reset link via SMTP or print to server console in dev.

    Returns True when delivered via development console (SMTP not configured).
    Raises RuntimeError if SMTP is unconfigured in production.
    """
    settings = get_settings()
    reset_url = f"{settings.frontend_base_url.rstrip('/')}/reset-password?token={quote(raw_token)}"

    if not settings.smtp_configured:
        if settings.agriguardian_env == "production":
            raise RuntimeError("SMTP is not configured in production environment.")
        banner = (
            "\n"
            "========================================================================\n"
            "[AgriGuardian DEV] PASSWORD RESET LINK (SMTP not configured)\n"
            f"Recipient : {recipient_email}\n"
            f"Reset URL : {reset_url}\n"
            f"Expires   : {settings.password_reset_expire_minutes} minutes (single use)\n"
            "========================================================================\n"
        )
        print(banner, flush=True)
        logger.warning("Password reset link generated for %s (console delivery)", recipient_email)
        return True

    msg = EmailMessage()
    msg["Subject"] = "AgriGuardian Password Reset Request"
    msg["From"] = settings.smtp_from_email
    msg["To"] = recipient_email
    msg.set_content(
        "A password reset was requested for your AgriGuardian account.\n\n"
        f"Reset link (single-use, valid for {settings.password_reset_expire_minutes} minutes):\n"
        f"{reset_url}\n\n"
        "If you did not request this reset, you can safely ignore this message.\n"
    )

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as server:
        if settings.smtp_use_tls:
            server.starttls()
        if settings.smtp_username:
            server.login(settings.smtp_username, settings.smtp_password)
        server.send_message(msg)
    return False
