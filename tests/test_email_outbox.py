"""Email outbox unit tests."""

from __future__ import annotations

from services.email_service import EmailService


def test_log_mode_writes_local_outbox(tmp_path, monkeypatch):
    service = EmailService()
    monkeypatch.setattr(service.settings, "alert_email_enabled", False)
    monkeypatch.setattr(service, "outbox_dir", tmp_path)
    ok, detail = service.send_alert_email(
        "user@example.com",
        "[Stock Alert] AAPL above",
        "Alert triggered for AAPL.\nCurrent price: 100\n",
    )
    assert ok is True
    assert "local inbox" in detail.lower() or "alert_" in detail
    latest = tmp_path / "latest.txt"
    assert latest.exists()
    text = latest.read_text(encoding="utf-8")
    assert "AAPL" in text
    assert "user@example.com" in text
    item = service.latest_outbox()
    assert item is not None
    assert "AAPL" in item["body"]
