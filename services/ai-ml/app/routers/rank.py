"""POST /rank — candidate ranking router."""
from __future__ import annotations

from fastapi import APIRouter

from app.config import settings
from app.schemas.models import RankRequest, RankResponse

router = APIRouter(prefix="/rank", tags=["rank"])


@router.post("", response_model=RankResponse)
async def rank(request: RankRequest) -> RankResponse:
    """
    Rank a list of candidates through the three-gate pipeline:
      Gate 1 — safety veto
      Gate 2 — verification gate (must pass before scoring)
      Gate 3 — evidence-tier weighted score

    MOCK mode: returns a fixed single-candidate ranking.
    """
    if settings.greencode_mode == "mock":
        from mock.responses import mock_rank
        return mock_rank(candidates=request.candidates)

    from ranking.ranker import CandidateRanker
    ranker = CandidateRanker(settings=settings)
    return ranker.rank(request.candidates)
