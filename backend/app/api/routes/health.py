
from fastapi import APIRouter

from app.services.health import check_hubeau_availability
from app.services.database_health import check_database_availability

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("/hubeau")
async def check_hubeau():
    return await check_hubeau_availability()


@router.get("/database")
def check_database():
    return check_database_availability()
