from fastapi import APIRouter, HTTPException
from app.services.market import get_btc_usdt_price

router = APIRouter()

@router.get("/price")
async def price():
    try:
        return {
            "symbol": "BTCUSDT",
            "price": await get_btc_usdt_price(),
            "source": "Binance public market data",
        }
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Market data provider error: {exc}") from exc
