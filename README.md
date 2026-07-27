# Aegis Trader MVP

A small, local **paper-trading** dashboard for BTC/USDT.

## Included

- Simple Streamlit UI
- Live Binance public candle data
- 5-minute and 15-minute timeframes
- EMA 9 / EMA 21 + RSI signal engine
- Automatic paper buy/sell once per new candle
- Manual paper buy/sell
- SQLite trade history
- Configurable position size
- Emergency stop
- No real-money execution

## Run

Requires Python 3.11+.

```bash
python -m venv .venv
```

Windows:

```bash
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
streamlit run app.py
```

macOS/Linux:

```bash
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
streamlit run app.py
```

Then open the local address shown by Streamlit, usually:

```text
http://localhost:8501
```

## Important

This MVP is deliberately paper-only. It does not accept exchange API keys and cannot place real orders.

The current “AI Decision” is an explainable rule-based engine, not an LLM. This makes the first version deterministic and testable. An AI model can later score market conditions, but hard risk rules should remain outside the model.

## Strategy

- BUY: EMA 9 crosses above EMA 21 and RSI is between 48 and 68.
- SELL: EMA 9 crosses below EMA 21 or RSI reaches 74.
- HOLD: no confirmed condition.

A 0.1% simulated fee is applied to paper orders.

This strategy is only a technical demonstration and has no claim of profitability.
