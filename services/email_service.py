"""Email notification helper for price alerts."""

from __future__ import annotations

import smtplib
from datetime import datetime, timezone
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

from loguru import logger

from config.settings import BASE_DIR, get_settings


class EmailService:
    """Send alert emails via SMTP when configured; otherwise write to local outbox."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.outbox_dir = BASE_DIR / "exports" / "email_outbox"
        self.outbox_dir.mkdir(parents=True, exist_ok=True)

    def _write_outbox(self, to_email: str, subject: str, body: str, mode: str) -> Path:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        path = self.outbox_dir / f"alert_{stamp}.txt"
        content = (
            f"Mode: {mode}\n"
            f"To: {to_email}\n"
            f"From: {self.settings.smtp_from}\n"
            f"Subject: {subject}\n"
            f"Sent at (UTC): {datetime.now(timezone.utc).isoformat()}\n"
            f"{'-' * 48}\n"
            f"{body}\n"
        )
        path.write_text(content, encoding="utf-8")
        latest = self.outbox_dir / "latest.txt"
        latest.write_text(content, encoding="utf-8")
        return path

    def latest_outbox(self) -> dict | None:
        latest = self.outbox_dir / "latest.txt"
        if not latest.exists():
            return None
        text = latest.read_text(encoding="utf-8")
        return {
            "path": str(latest),
            "body": text,
            "updated_at": datetime.fromtimestamp(
                latest.stat().st_mtime, tz=timezone.utc
            ).isoformat(),
        }

    def send_alert_email(
        self,
        to_email: str,
        subject: str,
        body: str,
    ) -> tuple[bool, str]:
        # Always keep a local copy so Quick Start can show "received" mail
        if not self.settings.alert_email_enabled:
            path = self._write_outbox(to_email, subject, body, mode="log_only")
            logger.info(
                "Email disabled — saved to outbox {} | to={} | subject={}",
                path,
                to_email,
                subject,
            )
            return True, f"Saved to local inbox: {path.name}"

        if not self.settings.smtp_user or not self.settings.smtp_password:
            path = self._write_outbox(to_email, subject, body, mode="missing_smtp")
            msg = f"SMTP credentials missing — saved to local inbox: {path.name}"
            logger.warning(msg)
            return True, msg

        try:
            message = MIMEMultipart()
            message["From"] = self.settings.smtp_from
            message["To"] = to_email
            message["Subject"] = subject
            message.attach(MIMEText(body, "plain"))

            with smtplib.SMTP(self.settings.smtp_host, self.settings.smtp_port, timeout=30) as server:
                server.starttls()
                server.login(self.settings.smtp_user, self.settings.smtp_password)
                server.send_message(message)

            path = self._write_outbox(to_email, subject, body, mode="smtp_sent")
            logger.info("Alert email sent to {} (also saved {})", to_email, path.name)
            return True, "Email sent successfully"
        except Exception as exc:  # noqa: BLE001
            path = self._write_outbox(to_email, subject, body, mode=f"smtp_error:{exc}")
            logger.exception("Failed to send email to {}: {}", to_email, exc)
            return True, f"SMTP failed; saved to local inbox: {path.name}"
