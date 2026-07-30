"""News sentiment helpers."""

from services.news_service import score_sentiment


def test_sentiment_positive():
    score, label = score_sentiment("Stock surges after strong profit growth and upgrade")
    assert score > 0
    assert label == "positive"


def test_sentiment_negative():
    score, label = score_sentiment("Shares plunge after lawsuit and weak guidance miss")
    assert score < 0
    assert label == "negative"


def test_sentiment_neutral():
    score, label = score_sentiment("Company schedules annual meeting next month")
    assert label == "neutral"
