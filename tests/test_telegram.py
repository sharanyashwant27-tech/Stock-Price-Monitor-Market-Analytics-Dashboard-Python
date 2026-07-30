"""Tests for Telegram alert delivery."""

from services.telegram_service import TelegramService


def test_telegram_disabled_logs_only(monkeypatch):
    class FakeSettings:
        alert_telegram_enabled = False
        telegram_bot_token = ""
        telegram_default_chat_id = ""

    monkeypatch.setattr("services.telegram_service.get_settings", lambda: FakeSettings())
    ok, detail = TelegramService().send_alert("123", "hello")
    assert ok is True
    assert "disabled" in detail.lower()


def test_telegram_sends_when_enabled(monkeypatch):
    class FakeSettings:
        alert_telegram_enabled = True
        telegram_bot_token = "TOKEN"
        telegram_default_chat_id = "999"

    class FakeResponse:
        status_code = 200

        def json(self):
            return {"ok": True, "result": {"message_id": 1}}

        @property
        def text(self):
            return "ok"

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, json):
            assert "TOKEN" in url
            assert json["chat_id"] == "123"
            return FakeResponse()

    monkeypatch.setattr("services.telegram_service.get_settings", lambda: FakeSettings())
    monkeypatch.setattr("services.telegram_service.httpx.Client", FakeClient)
    ok, detail = TelegramService().send_alert("123", "price alert")
    assert ok is True
    assert "sent" in detail.lower()
