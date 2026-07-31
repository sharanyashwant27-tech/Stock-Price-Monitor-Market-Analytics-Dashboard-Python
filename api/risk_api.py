"""Risk analysis API routes."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from api.deps import get_database
from api.schemas_risk import RiskAnalyzeRequest, RiskAnalyzeResponse
from services.risk_service import RiskAnalysisService

router = APIRouter(prefix="/risk", tags=["risk"])


@router.post("/analyze", response_model=RiskAnalyzeResponse)
def analyze_risk(
    payload: RiskAnalyzeRequest,
    db: Session = Depends(get_database),
) -> RiskAnalyzeResponse:
    """Historical risk analytics (VaR, CVaR, drawdown, beta, Sharpe/Sortino)."""
    data = RiskAnalysisService(db).analyze(
        tickers=payload.tickers,
        use_holdings=payload.use_holdings,
        period=payload.period,
        confidence=payload.confidence,
        risk_free_rate=payload.risk_free_rate,
        benchmark=payload.benchmark,
        weights=payload.weights,
    )
    return RiskAnalyzeResponse(**data)
