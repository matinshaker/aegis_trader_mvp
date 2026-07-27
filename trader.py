from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

import ccxt
import pandas as pd

DB_PATH = Path(__file__).with_name("trader.db")
Action = Literal["BUY", "SELL", "HOLD"]


@dataclass
class Signal:
    action: Action
    confidence: int
    reason: str
    price: float
    rsi: float
    fast_ema: float
    slow_ema: float


class PaperTrader:
    def __init__(self, starting_usdt: float = 500.0) -> None:
        self.starting_usdt = float(starting_usdt)
        self.exchange = ccxt.binance({"enableRateLimit": True})
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(DB_PATH)
        con.row_factory = sqlite3.Row
        return con

    def _init_db(self) -> None:
        with self._connect() as con:
            con.executescript(
                """
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS trades (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    action TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    price REAL NOT NULL,
                    btc_amount REAL NOT NULL,
                    usdt_amount REAL NOT NULL,
                    reason TEXT NOT NULL
                );
                """
            )
            defaults = {
                "usdt_balance": str(self.starting_usdt),
                "btc_balance": "0",
                "running": "0",
                "emergency_stop": "0",
                "timeframe": "15m",
                "risk_percent": "20",
                "last_candle_ts": "",
            }
            for key, value in defaults.items():
                con.execute(
                    "INSERT OR IGNORE INTO settings(key, value) VALUES (?, ?)",
                    (key, value),
                )

    def get_setting(self, key: str) -> str:
        with self._connect() as con:
            row = con.execute(
                "SELECT value FROM settings WHERE key = ?", (key,)
            ).fetchone()
        if row is None:
            raise KeyError(key)
        return str(row["value"])

    def set_setting(self, key: str, value: str | float | int) -> None:
        with self._connect() as con:
            con.execute(
                """
                INSERT INTO settings(key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (key, str(value)),
            )

    def reset(self) -> None:
        with self._connect() as con:
            con.execute("DELETE FROM trades")
            con.execute(
                "UPDATE settings SET value = ? WHERE key = 'usdt_balance'",
                (str(self.starting_usdt),),
            )
            con.execute("UPDATE settings SET value = '0' WHERE key = 'btc_balance'")
            con.execute("UPDATE settings SET value = '0' WHERE key = 'running'")
            con.execute("UPDATE settings SET value = '0' WHERE key = 'emergency_stop'")
            con.execute("UPDATE settings SET value = '' WHERE key = 'last_candle_ts'")

    def fetch_candles(
        self, symbol: str = "BTC/USDT", timeframe: str = "15m", limit: int = 250
    ) -> pd.DataFrame:
        rows = self.exchange.fetch_ohlcv(symbol, timeframe=timeframe, limit=limit)
        df = pd.DataFrame(
            rows, columns=["timestamp", "open", "high", "low", "close", "volume"]
        )
        df["datetime"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
        return df

    @staticmethod
    def _rsi(close: pd.Series, period: int = 14) -> pd.Series:
        delta = close.diff()
        gain = delta.clip(lower=0).ewm(alpha=1 / period, adjust=False).mean()
        loss = (-delta.clip(upper=0)).ewm(alpha=1 / period, adjust=False).mean()
        rs = gain / loss.replace(0, float("nan"))
        return (100 - (100 / (1 + rs))).fillna(50)

    def make_signal(self, df: pd.DataFrame) -> Signal:
        data = df.copy()
        data["ema_fast"] = data["close"].ewm(span=9, adjust=False).mean()
        data["ema_slow"] = data["close"].ewm(span=21, adjust=False).mean()
        data["rsi"] = self._rsi(data["close"])

        last = data.iloc[-1]
        prev = data.iloc[-2]

        bullish_cross = (
            prev["ema_fast"] <= prev["ema_slow"]
            and last["ema_fast"] > last["ema_slow"]
        )
        bearish_cross = (
            prev["ema_fast"] >= prev["ema_slow"]
            and last["ema_fast"] < last["ema_slow"]
        )

        if bullish_cross and 48 <= last["rsi"] <= 68:
            return Signal(
                "BUY",
                78,
                "EMA 9 crossed above EMA 21 and momentum is not overbought.",
                float(last["close"]),
                float(last["rsi"]),
                float(last["ema_fast"]),
                float(last["ema_slow"]),
            )

        if bearish_cross or last["rsi"] >= 74:
            reason = (
                "EMA 9 crossed below EMA 21."
                if bearish_cross
                else "RSI is high; paper position protection triggered."
            )
            return Signal(
                "SELL",
                76,
                reason,
                float(last["close"]),
                float(last["rsi"]),
                float(last["ema_fast"]),
                float(last["ema_slow"]),
            )

        trend = "bullish" if last["ema_fast"] > last["ema_slow"] else "bearish"
        return Signal(
            "HOLD",
            60,
            f"No confirmed entry or exit. Current short-term trend is {trend}.",
            float(last["close"]),
            float(last["rsi"]),
            float(last["ema_fast"]),
            float(last["ema_slow"]),
        )

    def balances(self) -> tuple[float, float]:
        return (
            float(self.get_setting("usdt_balance")),
            float(self.get_setting("btc_balance")),
        )

    def portfolio_value(self, price: float) -> float:
        usdt, btc = self.balances()
        return usdt + (btc * price)

    def execute_paper(
        self,
        signal: Signal,
        symbol: str = "BTC/USDT",
        fee_rate: float = 0.001,
    ) -> str:
        if self.get_setting("emergency_stop") == "1":
            return "Emergency stop is active."

        usdt, btc = self.balances()
        risk_percent = float(self.get_setting("risk_percent")) / 100

        if signal.action == "BUY":
            if btc > 0.000001:
                return "A BTC position is already open."
            spend = usdt * risk_percent
            if spend < 10:
                return "Not enough paper USDT for the minimum simulated order."
            fee = spend * fee_rate
            btc_bought = (spend - fee) / signal.price
            self.set_setting("usdt_balance", usdt - spend)
            self.set_setting("btc_balance", btc + btc_bought)
            self._record_trade(
                "BUY", symbol, signal.price, btc_bought, spend, signal.reason
            )
            return f"Paper BUY executed: {btc_bought:.8f} BTC."

        if signal.action == "SELL":
            if btc <= 0.000001:
                return "There is no BTC position to sell."
            gross = btc * signal.price
            fee = gross * fee_rate
            received = gross - fee
            self.set_setting("usdt_balance", usdt + received)
            self.set_setting("btc_balance", 0)
            self._record_trade(
                "SELL", symbol, signal.price, btc, received, signal.reason
            )
            return f"Paper SELL executed: {btc:.8f} BTC."

        return "No trade executed."

    def _record_trade(
        self,
        action: str,
        symbol: str,
        price: float,
        btc_amount: float,
        usdt_amount: float,
        reason: str,
    ) -> None:
        with self._connect() as con:
            con.execute(
                """
                INSERT INTO trades(
                    created_at, action, symbol, price,
                    btc_amount, usdt_amount, reason
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    datetime.now(timezone.utc).isoformat(),
                    action,
                    symbol,
                    price,
                    btc_amount,
                    usdt_amount,
                    reason,
                ),
            )

    def trade_history(self) -> pd.DataFrame:
        with self._connect() as con:
            df = pd.read_sql_query(
                "SELECT * FROM trades ORDER BY id DESC", con
            )
        return df
