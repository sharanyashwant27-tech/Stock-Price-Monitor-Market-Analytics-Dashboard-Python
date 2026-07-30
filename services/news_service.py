"""Company news, lexicon sentiment scoring, and extractive AI-style summary."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import yfinance as yf
from loguru import logger

from utils.helpers import ExternalServiceError


POSITIVE = {
    "beat",
    "beats",
    "surge",
    "surges",
    "rally",
    "rallies",
    "gain",
    "gains",
    "growth",
    "record",
    "profit",
    "profits",
    "upgrade",
    "upgrades",
    "bullish",
    "strong",
    "outperform",
    "breakthrough",
    "soar",
    "soars",
    "jump",
    "jumps",
}
NEGATIVE = {
    "miss",
    "misses",
    "fall",
    "falls",
    "drop",
    "drops",
    "loss",
    "losses",
    "cut",
    "cuts",
    "downgrade",
    "downgrades",
    "bearish",
    "weak",
    "lawsuit",
    "probe",
    "fraud",
    "decline",
    "declines",
    "plunge",
    "plunges",
    "warning",
    "layoff",
    "layoffs",
}


def score_sentiment(text: str) -> tuple[float, str]:
    """Return score in [-1, 1] and label from a lightweight lexicon."""
    tokens = [t.strip(".,!?;:()[]\"'").lower() for t in text.split()]
    if not tokens:
        return 0.0, "neutral"
    pos = sum(1 for t in tokens if t in POSITIVE)
    neg = sum(1 for t in tokens if t in NEGATIVE)
    total = pos + neg
    if total == 0:
        return 0.0, "neutral"
    score = (pos - neg) / total
    if score >= 0.25:
        label = "positive"
    elif score <= -0.25:
        label = "negative"
    else:
        label = "neutral"
    return round(score, 3), label


def _extractive_summary(articles: list[dict[str, Any]], ticker: str | None) -> str:
    if not articles:
        return "No recent headlines available for summary."
    labels = [a["sentiment_label"] for a in articles]
    pos = labels.count("positive")
    neg = labels.count("negative")
    neu = labels.count("neutral")
    top = articles[0]["title"]
    tone = "mixed"
    if pos > neg and pos > neu:
        tone = "constructive / positive"
    elif neg > pos and neg > neu:
        tone = "cautious / negative"
    subject = ticker or "the market"
    return (
        f"AI Summary for {subject}: Recent coverage skews {tone} "
        f"({pos} positive, {neu} neutral, {neg} negative across {len(articles)} headlines). "
        f"Lead headline: “{top}”."
    )


class NewsService:
    def get_news(self, ticker: str | None = None, limit: int = 12) -> dict[str, Any]:
        symbol = ticker.strip().upper() if ticker else None
        articles: list[dict[str, Any]] = []
        try:
            if symbol:
                raw = yf.Ticker(symbol).news or []
            else:
                # Broad market headlines via major tickers
                raw = []
                for t in ("AAPL", "MSFT", "^GSPC"):
                    try:
                        raw.extend(yf.Ticker(t).news or [])
                    except Exception:  # noqa: BLE001
                        continue
        except Exception as exc:  # noqa: BLE001
            logger.exception("News fetch failed: {}", exc)
            raise ExternalServiceError(f"Failed to fetch news: {exc}") from exc

        seen: set[str] = set()
        for item in raw:
            # yfinance news shape varies by version
            content = item.get("content") if isinstance(item.get("content"), dict) else {}
            title = (
                item.get("title")
                or content.get("title")
                or item.get("headline")
                or ""
            )
            if not title or title in seen:
                continue
            seen.add(title)
            link = item.get("link") or item.get("url")
            click = content.get("clickThroughUrl")
            if not link and isinstance(click, dict):
                link = click.get("url")
            canonical = content.get("canonicalUrl")
            if not link and isinstance(canonical, dict):
                link = canonical.get("url")

            publisher = item.get("publisher")
            provider = content.get("provider")
            if not publisher and isinstance(provider, dict):
                publisher = provider.get("displayName")
            published = item.get("providerPublishTime") or content.get("pubDate")
            published_at = None
            if isinstance(published, (int, float)):
                published_at = datetime.fromtimestamp(published, tz=timezone.utc)
            elif isinstance(published, str):
                try:
                    published_at = datetime.fromisoformat(published.replace("Z", "+00:00"))
                except ValueError:
                    published_at = None

            score, label = score_sentiment(title)
            articles.append(
                {
                    "ticker": symbol,
                    "title": title,
                    "publisher": publisher,
                    "link": link,
                    "published_at": published_at,
                    "sentiment_score": score,
                    "sentiment_label": label,
                    "summary": title,
                }
            )
            if len(articles) >= limit:
                break

        avg = (
            round(sum(a["sentiment_score"] for a in articles) / len(articles), 3)
            if articles
            else 0.0
        )
        return {
            "ticker": symbol,
            "articles": articles,
            "ai_summary": _extractive_summary(articles, symbol),
            "average_sentiment": avg,
            "fetched_at": datetime.now(timezone.utc),
        }
