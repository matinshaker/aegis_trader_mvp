from fastapi import APIRouter
from app.services.health import get_health_status

router = APIRouter(tags=["system"])

@router.get("/health")
def health():
    return get_health_status()
