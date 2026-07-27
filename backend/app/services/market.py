from decimal import Decimal
import httpx

URL = "https://api.binance.com/api/v3/ticker/price"

async def get_btc_usdt_price():
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.get(URL, params={"symbol": "BTCUSDT"})
        response.raise_for_status()
        return format(Decimal(response.json()["price"]), "f")
