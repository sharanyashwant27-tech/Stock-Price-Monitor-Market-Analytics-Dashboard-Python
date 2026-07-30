"""Telegram notification helper for price alerts."""

from __future__ import annotations

import httpx
from loguru import logger

from config.settings import get_settings


class TelegramService:
    """Send alert messages via the Telegram Bot API when configured."""

    def __init__(self) -> None:
        self.settings = get_settings()

    def send_alert(
        self,
        chat_id: str,
        text: str,
    ) -> tuple[bool, str]:
        if not self.settings.alert_telegram_enabled:
            logger.info(
                "Telegram disabled — alert logged only | chat_id={} | text={}",
                chat_id,
                text,
            )
            return True, "Telegram disabled; alert logged successfully"

        token = self.settings.telegram_bot_token.strip()
        if not token:
            msg = "TELEGRAM_BOT_TOKEN not configured"
            logger.warning(msg)
            return False, msg

        target = (chat_id or self.settings.telegram_default_chat_id or "").strip()
        if not target:
            msg = "Telegram chat_id not provided"
            logger.warning(msg)
            return False, msg

        url = f"https://api.telegram.org/bot{token}/sendMessage"
        payload = {
            "chat_id": target,
            "text": text,
            "disable_web_page_preview": True,
        }

        try:
            with httpx.Client(timeout=30.0) as client:
                response = client.post(url, json=payload)
            if response.status_code >= 400:
                detail = response.text
                logger.warning("Telegram API error {}: {}", response.status_code, detail)
                return False, f"Telegram API {response.status_code}: {detail}"

            data = response.json()
            if not data.get("ok"):
                detail = str(data)
                logger.warning("Telegram send failed: {}", detail)
                return False, detail

            logger.info("Telegram alert sent to chat_id={}", target)
            return True, "Telegram message sent successfully"
        except Exception as exc:  # noqa: BLE001
            logger.exception("Failed to send Telegram message to {}: {}", target, exc)
            return False, str(exc)
