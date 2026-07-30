"""News schemas."""

from datetime import datetime

from pydantic import BaseModel


class NewsArticle(BaseModel):
    ticker: str | None = None
    title: str
    publisher: str | None = None
    link: str | None = None
    published_at: datetime | None = None
    sentiment_score: float
    sentiment_label: str
    summary: str


class NewsFeedResponse(BaseModel):
    ticker: str | None
    articles: list[NewsArticle]
    ai_summary: str
    average_sentiment: float
    fetched_at: datetime
