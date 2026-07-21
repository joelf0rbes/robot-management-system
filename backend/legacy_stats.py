# backend/legacy_stats.py
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

router = APIRouter()

MISSION_RULES = {
    1: ("recon", 10),
    2: ("transport", 5),
}
MAX_SCORE = 100


class MissionStatsRequest(BaseModel):
    type: int = Field(..., description="Mission type (1 for recon, 2 for transport)")
    dist: float = Field(..., gt=0, description="Distance traveled")
    batt: float = Field(..., gt=0, description="Battery percentage used")
    payload_weight: float = Field(0, ge=0, description="Payload weight (optional)")


def _compute_base_score(distance: float, battery: float, multiplier: float) -> float:
    """Calculate the base score based on distance, battery, and multiplier."""
    return (distance * multiplier) / battery


def _cap_score(score: float, max_score: float = MAX_SCORE) -> float:
    """Cap the score at the maximum allowed value."""
    return min(score, max_score)


@router.post("/api/mission_stats")
def calc_stats(data: MissionStatsRequest):
    """
    Calculate mission statistics based on the provided data.
    """
    mission = MISSION_RULES.get(data.type)
    if mission is None:
        raise HTTPException(status_code=400, detail="Invalid mission type")

    status, multiplier = mission
    score = _compute_base_score(data.dist, data.batt, multiplier)

    if status == "transport" and data.payload_weight > 50:
        score -= data.payload_weight * 0.1

    score = _cap_score(score)

    query = f"INSERT INTO stats (mission, score) VALUES ('{status}', {score})"
    logger.info(f"[DB LOG] {query}")

    return {"status": "success", "mission": status, "final_score": round(score, 2)}
