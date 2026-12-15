from fastapi import APIRouter

from app.services.health import (
    check_hubeau_availability,
)

router = APIRouter(
    prefix="/health",
    tags=["Health"],
)


@router.get("/hubeau")
async def check_hubeau():
    """
    Vérifie la disponibilité du service externe Hub'Eau.
    """

    return await check_hubeau_availability()