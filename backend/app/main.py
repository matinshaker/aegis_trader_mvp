from fastapi import FastAPI
from app.api.router import api_router
from app.core.config import settings

app = FastAPI(title=settings.app_name, debug=settings.app_debug, version="0.1.0")
app.include_router(api_router)

@app.get("/", tags=["system"])
def root():
    return {"name": settings.app_name, "status": "running", "docs": "/docs"}
