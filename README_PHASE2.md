# Aegis Trader — Phase 2

Adds FastAPI, PostgreSQL, Redis and Docker Compose.

```bash
cp .env.example .env
docker compose up -d --build
docker compose ps
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/api/v1/market/price
```

Swagger: `http://SERVER_IP:8000/docs`

Do not add real exchange API keys yet.
