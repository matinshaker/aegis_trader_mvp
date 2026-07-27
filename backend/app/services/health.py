from redis import Redis
from app.core.config import settings
from app.database.session import database_is_ready

def get_health_status():
    try:
        database_ok = database_is_ready()
    except Exception:
        database_ok = False
    try:
        redis_ok = bool(Redis.from_url(settings.redis_url).ping())
    except Exception:
        redis_ok = False
    return {
        "status": "healthy" if database_ok and redis_ok else "degraded",
        "services": {"api": True, "database": database_ok, "redis": redis_ok},
    }
