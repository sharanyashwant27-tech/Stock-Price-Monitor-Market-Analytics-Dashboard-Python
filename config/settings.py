"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

from config import APP_VERSION

__all__ = ["APP_VERSION", "Settings", "get_settings", "BASE_DIR"]

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Central application settings."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Stock Price Monitor"
    app_env: str = "development"
    debug: bool = True
    api_host: str = "0.0.0.0"
    api_port: int = 8907
    dashboard_port: int = 8906

    database_url: str = f"sqlite:///{BASE_DIR / 'data' / 'stock_monitor.db'}"

    price_refresh_interval: int = 300
    alert_check_interval: int = 60

    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "noreply@stockmonitor.local"
    alert_email_enabled: bool = False
    default_alert_email: str = "alerts@example.com"

    # Telegram alerts (BotFather token + chat id)
    alert_telegram_enabled: bool = False
    telegram_bot_token: str = ""
    telegram_default_chat_id: str = ""

    cors_origins: str = "*"

    log_level: str = "INFO"
    log_file: str = "logs/app.log"

    # Market data provider: yfinance (default, no key) or optional paid APIs
    market_data_provider: str = "yfinance"
    alpha_vantage_api_key: str = ""
    finnhub_api_key: str = ""
    twelve_data_api_key: str = ""
    polygon_api_key: str = ""
    iex_cloud_api_key: str = ""
    iex_cloud_base_url: str = "https://cloud.iexapis.com/stable"

    @property
    def cors_origin_list(self) -> list[str]:
        if self.cors_origins.strip() == "*":
            return ["*"]
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def exports_dir(self) -> Path:
        path = BASE_DIR / "exports"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def data_dir(self) -> Path:
        path = BASE_DIR / "data"
        path.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    settings = Settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    (BASE_DIR / "logs").mkdir(parents=True, exist_ok=True)
    settings.exports_dir.mkdir(parents=True, exist_ok=True)
    return settings
