from __future__ import annotations

import os
from datetime import datetime, timezone

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from streamlit_autorefresh import st_autorefresh

from trader import PaperTrader

load_dotenv()

st.set_page_config(
    page_title="Aegis Trader",
    page_icon="🤖",
    layout="wide",
)

STARTING_USDT = float(os.getenv("STARTING_USDT", "500"))
SYMBOL = os.getenv("SYMBOL", "BTC/USDT")

trader = PaperTrader(starting_usdt=STARTING_USDT)

st.markdown(
    """
    <style>
      .block-container {max-width: 1050px; padding-top: 1.4rem;}
      div[data-testid="stMetric"] {
        border: 1px solid rgba(128,128,128,.22);
        padding: 16px;
        border-radius: 16px;
      }
      .status-box {
        padding: 16px 18px;
        border: 1px solid rgba(128,128,128,.22);
        border-radius: 16px;
        margin-bottom: 14px;
      }
      .small-note {opacity: .72; font-size: .9rem;}
    </style>
    """,
    unsafe_allow_html=True,
)

running = trader.get_setting("running") == "1"
emergency = trader.get_setting("emergency_stop") == "1"
timeframe = trader.get_setting("timeframe")
risk_percent = int(float(trader.get_setting("risk_percent")))

if running and not emergency:
    st_autorefresh(interval=15_000, key="market_refresh")

header_left, header_right = st.columns([3, 1])
with header_left:
    st.title("Aegis Trader")
    st.caption("Simple BTC paper-trading dashboard")
with header_right:
    status = "🟢 Running" if running and not emergency else "🟡 Paused"
    if emergency:
        status = "🔴 Emergency Stop"
    st.markdown(f"### {status}")

try:
    candles = trader.fetch_candles(SYMBOL, timeframe)
    signal = trader.make_signal(candles)
    current_price = signal.price
except Exception as exc:
    st.error(f"Could not load Binance market data: {exc}")
    st.stop()

usdt, btc = trader.balances()
portfolio = trader.portfolio_value(current_price)
profit = portfolio - STARTING_USDT
profit_pct = (profit / STARTING_USDT * 100) if STARTING_USDT else 0

m1, m2, m3, m4 = st.columns(4)
m1.metric("Portfolio", f"${portfolio:,.2f}", f"{profit_pct:+.2f}%")
m2.metric("BTC Price", f"${current_price:,.2f}")
m3.metric("USDT", f"${usdt:,.2f}")
m4.metric("BTC", f"{btc:.8f}")

st.markdown("---")

decision_col, control_col = st.columns([1.45, 1])

with decision_col:
    action_icon = {"BUY": "🟢", "SELL": "🔴", "HOLD": "🟡"}[signal.action]
    st.subheader("AI Decision")
    st.markdown(
        f"""
        <div class="status-box">
          <h1 style="margin:0">{action_icon} {signal.action}</h1>
          <p><strong>Confidence:</strong> {signal.confidence}%</p>
          <p>{signal.reason}</p>
          <span class="small-note">
            RSI {signal.rsi:.1f} · EMA9 {signal.fast_ema:,.2f} · EMA21 {signal.slow_ema:,.2f}
          </span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    chart_df = candles.set_index("datetime")[["close"]].tail(80)
    st.line_chart(chart_df, height=260)

with control_col:
    st.subheader("Controls")

    tf = st.segmented_control(
        "Timeframe",
        options=["5m", "15m"],
        default=timeframe,
        selection_mode="single",
    )
    if tf and tf != timeframe:
        trader.set_setting("timeframe", tf)
        st.rerun()

    new_risk = st.slider(
        "Paper amount per trade",
        min_value=5,
        max_value=100,
        value=risk_percent,
        step=5,
        format="%d%%",
    )
    if new_risk != risk_percent:
        trader.set_setting("risk_percent", new_risk)

    c1, c2 = st.columns(2)
    with c1:
        if st.button("▶ Start", use_container_width=True, disabled=emergency):
            trader.set_setting("running", 1)
            st.rerun()
    with c2:
        if st.button("⏸ Pause", use_container_width=True):
            trader.set_setting("running", 0)
            st.rerun()

    if emergency:
        if st.button("Unlock Emergency Stop", use_container_width=True):
            trader.set_setting("emergency_stop", 0)
            st.rerun()
    else:
        if st.button("🚨 Emergency Stop", type="primary", use_container_width=True):
            trader.set_setting("running", 0)
            trader.set_setting("emergency_stop", 1)
            st.rerun()

    st.caption("Emergency Stop prevents every simulated order.")

    st.markdown("#### Manual paper action")
    b1, b2 = st.columns(2)
    with b1:
        if st.button("Paper Buy", use_container_width=True, disabled=emergency):
            manual = signal
            manual.action = "BUY"
            manual.reason = "Manual paper buy from dashboard."
            st.info(trader.execute_paper(manual, SYMBOL))
            st.rerun()
    with b2:
        if st.button("Paper Sell", use_container_width=True, disabled=emergency):
            manual = signal
            manual.action = "SELL"
            manual.reason = "Manual paper sell from dashboard."
            st.info(trader.execute_paper(manual, SYMBOL))
            st.rerun()

    if running and not emergency:
        candle_ts = str(int(candles.iloc[-1]["timestamp"]))
        last_processed = trader.get_setting("last_candle_ts")
        if candle_ts != last_processed:
            result = trader.execute_paper(signal, SYMBOL)
            trader.set_setting("last_candle_ts", candle_ts)
            if signal.action != "HOLD":
                st.toast(result)

st.markdown("---")
st.subheader("Trade History")
history = trader.trade_history()

if history.empty:
    st.info("No paper trades yet.")
else:
    display = history[
        ["created_at", "action", "price", "btc_amount", "usdt_amount", "reason"]
    ].copy()
    display["created_at"] = pd.to_datetime(display["created_at"]).dt.strftime(
        "%Y-%m-%d %H:%M UTC"
    )
    display["price"] = display["price"].map(lambda x: f"${x:,.2f}")
    display["usdt_amount"] = display["usdt_amount"].map(lambda x: f"${x:,.2f}")
    display["btc_amount"] = display["btc_amount"].map(lambda x: f"{x:.8f}")
    st.dataframe(display, use_container_width=True, hide_index=True)

with st.expander("Danger zone"):
    st.warning("Reset deletes the local paper-trading history and restores the starting balance.")
    confirm = st.checkbox("I understand")
    if st.button("Reset paper account", disabled=not confirm):
        trader.reset()
        st.rerun()

st.caption(
    f"Paper trading only · {SYMBOL} · Updated "
    f"{datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}"
)
