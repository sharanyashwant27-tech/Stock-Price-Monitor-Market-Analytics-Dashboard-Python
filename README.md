# Stock Price Monitor & Market Analytics Dashboard

Professional stock monitoring stack with a **FastAPI** REST backend, **Streamlit** dashboard on **localhost:8906**, **SQLite** + **SQLAlchemy**, live market data (default **yfinance**, optional paid APIs), technical indicators, portfolio tracking, price alerts, and report exports.

## Sample workflow

```
Open dashboard (Quick Start)
        ↓
Search "AAPL"
        ↓
Fetch stock data
        ↓
Display Price · Chart · Indicators
        ↓
Add to Watchlist
        ↓
Create Alert (Email)
        ↓
Run alert check → Receive Email
```

The **Quick Start** page walks through this path. For real email delivery set `ALERT_EMAIL_ENABLED=true` and SMTP credentials in `.env`.

## Features

- Dashboard: live prices, search, watchlist, volume, market cap, P/E, dividend yield
- Real-time monitoring: 30s auto-refresh, live ticker, multi-stock comparison, indices, FX conversion
- Technical analysis (`ta`): SMA, EMA, RSI, MACD, Bollinger, VWAP, Stochastic, ATR
- Plotly charts: Candlestick, Line, Scatter, Volume, Moving Average, Bollinger Bands (+ RSI/MACD panels)
- AI Price Prediction: ensemble Ridge + Random Forest + Gradient Boosting forecast with confidence band
- LSTM Forecasting: sequence model on historical closes with recursive multi-day path and training curve
- Alerts: price above/below, % change, RSI overbought/oversold, volume spike
- Notifications: Email, Telegram, Desktop (dashboard toast)
- Portfolio tracker: holdings, P/L, daily gain/loss, allocation, total value
- Portfolio Optimization: Markowitz mean-variance (max Sharpe / min volatility / target return) with efficient frontier
- Risk Analysis: historical VaR/CVaR, max drawdown, beta vs benchmark, Sharpe/Sortino, rolling volatility
- Correlation & Sectors: return correlation matrix heatmap plus sector heatmap/treemap
- Insider Trading: Form 4–style insider transactions, ownership mix, institutional holders, and roster
- Options Chain: calls/puts by expiration, open interest, put/call ratios, and IV smile
- Dark Mode: sidebar toggle for a slate/teal night theme (Plotly charts adapt automatically)
- News: headlines, sentiment score, AI summary
- History periods: 1D / 5D / 1M / 3M / 6M / 1Y / 5Y
- Reports: daily / weekly / monthly (+ portfolio/watchlist/market) → PDF / Excel / CSV

## Architecture

```
stock-price-monitor/
├── app.py                 # FastAPI entrypoint
├── Dockerfile             # Python 3.12 image (API + dashboard)
├── docker-compose.yml
├── .dockerignore
├── requirements.txt
├── README.md
├── config/settings.py
├── database/              # SQLAlchemy engine, models, repositories, seed
├── api/                   # stock / portfolio / alert / report routers
├── services/              # stock, providers/, indicators, alerts, scheduler
├── dashboard/             # Streamlit pages (home, watchlist, portfolio, ...)
├── charts/                # Plotly: candlestick, line, scatter, volume, MA, BB
├── reports/               # report_generator.py
├── scripts/start.sh       # Container entrypoint
├── utils/                 # logger + helpers
├── tests/
└── data/
```

## Requirements

- Python 3.12+
- pip

## Quick start (Windows)

```powershell
cd "Stock Price Monitor & Market Analytics Dashboard Python"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

Start both services:

```powershell
.\scripts\start.ps1
```

Or start them separately:

```powershell
# Terminal 1 — API
python -m uvicorn app:app --host 0.0.0.0 --port 8907 --reload

# Terminal 2 — Dashboard (port 8906)
python -m streamlit run streamlit_app.py --server.port 8906 --server.address 0.0.0.0
```

| Service   | URL                                      |
|-----------|------------------------------------------|
| Dashboard | http://127.0.0.1:8906                    |
| API       | http://127.0.0.1:8907                    |
| OpenAPI   | http://127.0.0.1:8907/docs               |
| Health    | http://127.0.0.1:8907/health             |

## Configuration

Copy `.env.example` to `.env`. Important variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `API_PORT` | `8907` | FastAPI port |
| `DASHBOARD_PORT` | `8906` | Streamlit port |
| `DATABASE_URL` | `sqlite:///./data/stock_monitor.db` | SQLAlchemy URL |
| `PRICE_REFRESH_INTERVAL` | `300` | Seconds between watchlist price jobs |
| `ALERT_CHECK_INTERVAL` | `60` | Seconds between alert checks |
| `ALERT_EMAIL_ENABLED` | `false` | Set `true` to send SMTP emails |
| `SMTP_HOST` / `SMTP_USER` / `SMTP_PASSWORD` | — | SMTP settings for alerts |
| `ALERT_TELEGRAM_ENABLED` | `false` | Set `true` to send Telegram messages |
| `TELEGRAM_BOT_TOKEN` | — | Bot token from @BotFather |
| `TELEGRAM_DEFAULT_CHAT_ID` | — | Fallback chat id |
| `MARKET_DATA_PROVIDER` | `yfinance` | `yfinance` \| `alpha_vantage` \| `finnhub` \| `twelve_data` \| `polygon` \| `iex` |
| `ALPHA_VANTAGE_API_KEY` | — | Optional Alpha Vantage key |
| `FINNHUB_API_KEY` | — | Optional Finnhub key |
| `TWELVE_DATA_API_KEY` | — | Optional Twelve Data key |
| `POLYGON_API_KEY` | — | Optional Polygon.io key |
| `IEX_CLOUD_API_KEY` | — | Optional IEX Cloud key |

### Market data providers

| Provider | Env value | API key |
|----------|-----------|---------|
| Yahoo Finance (`yfinance`) | `yfinance` | Not required (default) |
| Alpha Vantage | `alpha_vantage` | `ALPHA_VANTAGE_API_KEY` |
| Finnhub | `finnhub` | `FINNHUB_API_KEY` |
| Twelve Data | `twelve_data` | `TWELVE_DATA_API_KEY` |
| Polygon.io | `polygon` | `POLYGON_API_KEY` |
| IEX Cloud | `iex` | `IEX_CLOUD_API_KEY` |

If an optional provider is selected but its key is missing, the app falls back to **yfinance**. Quote failures on paid providers also fall back to yfinance when possible. History/FX use yfinance when the active provider does not support them.

Check status: `GET /api/v1/providers/status`

When email/Telegram delivery is disabled, triggered alerts are still logged and stored.

## Database schema

| Table | Columns |
|-------|---------|
| `watchlist` | id, symbol, company_name, created_at |
| `portfolio` | id, symbol, quantity, buy_price, purchase_date |
| `alerts` | id, symbol, condition, target_price, email, status |
| `price_history` | id, symbol, price, volume, datetime |

`alerts` also stores optional notification/threshold fields used by Email, Telegram, Desktop, RSI, and volume alerts.

## Sample data

On first API startup the database is seeded with sample watchlist symbols (AAPL, MSFT, GOOGL, …), portfolio holdings, and example price alerts.

## REST API (selected)

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/stocks/search?q=AAPL` | Search tickers |
| GET | `/api/v1/stocks/{ticker}/quote` | Live quote |
| GET | `/api/v1/stocks/{ticker}/history` | History + indicators |
| GET/POST/PATCH/DELETE | `/api/v1/watchlist` | Watchlist CRUD |
| GET | `/api/v1/portfolio/summary` | Portfolio performance |
| POST | `/api/v1/portfolio/optimize` | Mean-variance portfolio optimization |
| POST | `/api/v1/risk/analyze` | Historical risk analysis (VaR, drawdown, beta) |
| POST | `/api/v1/analytics/correlation` | Return correlation matrix |
| POST | `/api/v1/analytics/sector-heatmap` | Sector performance heatmap |
| POST | `/api/v1/portfolio/holdings` | Add holding |
| GET/POST | `/api/v1/alerts` | List / create alerts |
| POST | `/api/v1/alerts/check` | Evaluate alerts now |
| GET | `/api/v1/alerts/delivery-status` | Email/Telegram delivery config flags |
| GET | `/api/v1/market/overview` | Indices & movers |
| GET | `/api/v1/providers/status` | Active data provider + key flags |
| GET | `/api/v1/predict/{ticker}` | AI price forecast (`horizon_days`, `model`) |
| GET | `/api/v1/lstm/{ticker}` | LSTM forecast (`horizon_days`, `lookback`, `epochs`) |
| POST | `/api/v1/reports/generate` | Export CSV / Excel / PDF |

Example report body:

```json
{"report_type": "portfolio", "format": "pdf"}
```

## Tests

```powershell
pytest
```

Indicator, API, portfolio, alert, and report tests run offline with mocked market data where needed.

## Docker

The image runs **FastAPI** and **Streamlit** in one container (`scripts/start.sh`).  
`README.md` is copied into the image at **`/app/README.md`** so docs ship with every build.

### Prerequisites

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (or Docker Engine + Compose v2)
- Optional: copy `.env.example` to `.env` to override settings

```powershell
copy .env.example .env
```

### Build and run

```powershell
docker compose up --build
```

Detached mode:

```powershell
docker compose up --build -d
```

| Service   | URL                           |
|-----------|-------------------------------|
| Dashboard | http://127.0.0.1:8906         |
| API       | http://127.0.0.1:8907         |
| OpenAPI   | http://127.0.0.1:8907/docs    |
| Health    | http://127.0.0.1:8907/health  |

### Verify README inside the image

```powershell
docker compose exec stock-monitor head -n 20 /app/README.md
docker inspect stock-price-monitor:1.0.3 --format "{{ index .Config.Labels \"org.opencontainers.image.documentation\" }}"
```

### Useful commands

```powershell
# Rebuild image only
docker compose build --no-cache

# View logs
docker compose logs -f stock-monitor

# Stop
docker compose down

# Stop and remove named volumes (DB / exports / logs)
docker compose down -v
```

### Image details

| Item | Value |
|------|--------|
| Base image | `python:3.12-slim` |
| Image tags | `stock-price-monitor:1.0.3` |
| README in image | `/app/README.md` |
| Ports | `8906` (dashboard), `8907` (API) |
| Volumes | `stock_data`, `stock_exports`, `stock_logs` |
| Healthcheck | `GET /health` every 30s |
| Default market data | `yfinance` (no API key) |
| Entrypoint | `scripts/start.sh` (CRLF-safe) |

OCI labels (title, version, source, documentation) point at:

`https://github.com/sharanyashwant27-tech/Stock-Price-Monitor-Market-Analytics-Dashboard-Python`

### Build the image without Compose

```powershell
docker build --build-arg APP_VERSION=1.0.3 -t stock-price-monitor:1.0.3 .
docker run --rm -p 8906:8906 -p 8907:8907 --name stock-price-monitor stock-price-monitor:1.0.3
```

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| `pipefail: invalid option name` | Rebuild — Dockerfile strips CRLF from `scripts/start.sh` |
| `No module named 'reports.report_generator'` | Ensure `.dockerignore` keeps `reports/**/*.py` |
| Port already in use | Stop local API/dashboard or change host ports in `docker-compose.yml` |

## Repository

```text
https://github.com/sharanyashwant27-tech/Stock-Price-Monitor-Market-Analytics-Dashboard-Python
```

## Tech stack

| Category | Technology |
| -------- | ---------- |
| Language | Python 3.12+ |
| IDE | Cursor |
| Backend | FastAPI |
| Frontend | Streamlit |
| Charts | Plotly |
| Finance API | yfinance (+ optional Alpha Vantage, Finnhub, Twelve Data, Polygon, IEX) |
| Data Analysis | Pandas, NumPy |
| AI Prediction | scikit-learn (Ridge, Random Forest, Gradient Boosting) |
| Technical Indicators | ta |
| Scheduler | APScheduler |
| Database | SQLite |
| ORM | SQLAlchemy |
| Alerts | Email / Telegram |
| Configuration | Pydantic |
| Logging | Loguru |
| Testing | Pytest |

## License

MIT
