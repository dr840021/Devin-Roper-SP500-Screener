"""
S&P 500 Stock Screener — Streamlit App
"""

import streamlit as st
import pandas as pd
import yfinance as yf
import requests
from io import StringIO
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

st.set_page_config(page_title="S&P 500 Screener", layout="wide")


# ---------------------------------------------------------------
# DATA LAYER (cached)
# ---------------------------------------------------------------

@st.cache_data(ttl=86400)  # Wikipedia list rarely changes — cache a day
def get_sp500_tickers() -> pd.DataFrame:
    url = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                      "AppleWebKit/537.36 (KHTML, like Gecko) "
                      "Chrome/120.0.0.0 Safari/537.36"
    }
    resp = requests.get(url, headers=headers, timeout=10)
    resp.raise_for_status()
    df = pd.read_html(StringIO(resp.text))[0]
    df = df.rename(columns={
        "Symbol": "ticker", "Security": "name",
        "GICS Sector": "sector", "GICS Sub-Industry": "sub_industry",
    })
    df["ticker"] = df["ticker"].str.replace(".", "-", regex=False)
    return df[["ticker", "name", "sector", "sub_industry"]]


def fetch_stock_data(ticker: str) -> dict | None:
    try:
        info = yf.Ticker(ticker).info
        if not info or "currentPrice" not in info:
            return None
        return {
            "ticker": ticker,
            "price": info.get("currentPrice"),
            "market_cap": info.get("marketCap"),
            "pe_ratio": info.get("trailingPE"),
            "forward_pe": info.get("forwardPE"),
            "peg_ratio": info.get("pegRatio"),
            "dividend_yield": info.get("dividendYield", 0) or 0,
            "profit_margin": info.get("profitMargins", 0) or 0,
            "operating_margin": info.get("operatingMargins", 0) or 0,
            "debt_to_equity": info.get("debtToEquity"),
            "roe": info.get("returnOnEquity", 0) or 0,
            "roa": info.get("returnOnAssets", 0) or 0,
            "revenue_growth": info.get("revenueGrowth", 0) or 0,
            "earnings_growth": info.get("earningsGrowth", 0) or 0,
            "52w_high": info.get("fiftyTwoWeekHigh"),
            "52w_low": info.get("fiftyTwoWeekLow"),
            "beta": info.get("beta"),
            "analyst_target": info.get("targetMeanPrice"),
        }
    except Exception:
        return None


@st.cache_data(ttl=3600, show_spinner=False)  # cache fundamentals for an hour
def build_fundamentals(tickers_df: pd.DataFrame, max_workers: int) -> pd.DataFrame:
    tickers = tickers_df["ticker"].tolist()
    rows = []
    progress = st.progress(0.0, text="Fetching fundamentals...")
    completed = 0
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {pool.submit(fetch_stock_data, t): t for t in tickers}
        for fut in as_completed(futures):
            completed += 1
            data = fut.result()
            if data:
                rows.append(data)
            progress.progress(
                completed / len(tickers),
                text=f"Fetching fundamentals... {completed}/{len(tickers)}"
            )
    progress.empty()
    return pd.DataFrame(rows).merge(tickers_df, on="ticker", how="left")


@st.cache_data(ttl=3600, show_spinner="Fetching price history...")
def fetch_price_history(tickers: tuple, period: str) -> pd.DataFrame:
    # tuple arg makes the cache key hashable
    raw = yf.download(list(tickers), period=period, group_by="ticker",
                      auto_adjust=True, progress=False, threads=True)
    records = []
    for t in tickers:
        try:
            sub = raw[t][["Close", "Volume"]].reset_index()
            sub["ticker"] = t
            sub = sub.rename(columns={
                "Date": "date", "Close": "close", "Volume": "volume"})
            records.append(sub)
        except (KeyError, AttributeError):
            continue
    return pd.concat(records, ignore_index=True)[
        ["ticker", "date", "close", "volume"]]


# ---------------------------------------------------------------
# SCREENING LOGIC
# ---------------------------------------------------------------

def apply_filters(df: pd.DataFrame, f: dict) -> pd.DataFrame:
    out = df.copy()
    out = out[out["pe_ratio"].between(0, f["max_pe"])]
    out = out[out["dividend_yield"] >= f["min_div"]]
    out = out[out["market_cap"] >= f["min_mcap"]]
    out = out[(out["debt_to_equity"].isna()) |
              (out["debt_to_equity"] <= f["max_de"])]
    out = out[out["profit_margin"] >= f["min_pm"]]
    # Affordability: keep only stocks where you can buy at least 1 whole share
    out = out[out["price"] <= f["capital"]]
    return out


def rank_candidates(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    r = df.copy()
    r["score"] = (
        (1 / r["pe_ratio"].clip(lower=0.1)) * 30
        + r["profit_margin"] * 100 * 0.4
        + r["roe"] * 100 * 0.3
    )
    r["rank"] = r["score"].rank(ascending=False, method="dense").astype(int)
    return r.sort_values("score", ascending=False)


# ---------------------------------------------------------------
# UI
# ---------------------------------------------------------------

st.title("S&P 500 Stock Screener")
st.caption("Educational tool only. Not investment advice. "
           "Data via Yahoo Finance (yfinance).")

with st.sidebar:
    st.header("Universe")
    limit = st.slider("Number of tickers to scan", 10, 503, 50,
                      help="Start small to test. 503 = full S&P 500.")
    max_workers = st.slider("Parallel workers", 5, 30, 20)
    period = st.selectbox("Price history window",
                          ["1mo", "3mo", "6mo", "1y", "2y", "5y"], index=3)

    st.header("Filters")
    capital = st.number_input("Starting capital ($)", value=10000.0,
                              min_value=1.0, step=500.0,
                              help="Stocks priced above this are excluded "
                                   "(you couldn't afford a whole share).")
    max_pe = st.number_input("Max P/E ratio", value=30.0, step=1.0)
    min_div = st.number_input("Min dividend yield", value=0.0, step=0.01,
                              format="%.3f")
    min_mcap_b = st.number_input("Min market cap (billions $)", value=10.0)
    max_de = st.number_input("Max debt/equity", value=200.0)
    min_pm = st.number_input("Min profit margin", value=0.05, step=0.01,
                             format="%.3f")

    run = st.button("Run screener", type="primary", use_container_width=True)

if not run:
    st.info("Set your filters in the sidebar and click **Run screener**.")
    st.stop()

# --- Pipeline ---
sp500 = get_sp500_tickers().head(limit)
fundamentals = build_fundamentals(sp500, max_workers)

filters = {
    "max_pe": max_pe, "min_div": min_div,
    "min_mcap": min_mcap_b * 1e9, "max_de": max_de, "min_pm": min_pm,
    "capital": capital,
}
filtered = apply_filters(fundamentals, filters)
ranked = rank_candidates(filtered)

# Add affordability columns based on starting capital
if not ranked.empty:
    ranked["shares_affordable"] = (capital // ranked["price"]).astype(int)
    ranked["total_cost"] = (ranked["shares_affordable"] * ranked["price"]).round(2)

# --- Output ---
c1, c2, c3 = st.columns(3)
c1.metric("Scanned", len(fundamentals))
c2.metric("Passed filters", len(ranked))
c3.metric("Sectors represented",
          ranked["sector"].nunique() if not ranked.empty else 0)

if ranked.empty:
    st.warning("No stocks passed your filters. Try loosening criteria.")
    st.stop()

tab1, tab2, tab3, tab4 = st.tabs(
    ["Top candidates", "All results", "Sector summary", "Price history"])

with tab1:
    st.subheader("Top 10 by score")
    cols = ["rank", "ticker", "name", "sector", "price",
            "shares_affordable", "total_cost",
            "pe_ratio", "profit_margin", "roe", "score"]
    st.dataframe(ranked[cols].head(10), use_container_width=True,
                 hide_index=True)

with tab2:
    st.dataframe(ranked, use_container_width=True, hide_index=True)
    st.download_button("Download screener_results.csv",
                       ranked.to_csv(index=False),
                       file_name="screener_results.csv", mime="text/csv")

with tab3:
    sector_summary = (
        ranked.groupby("sector").agg(
            company_count=("ticker", "count"),
            avg_pe=("pe_ratio", "mean"),
            avg_profit_margin=("profit_margin", "mean"),
            avg_roe=("roe", "mean"),
            avg_dividend_yield=("dividend_yield", "mean"),
            total_market_cap=("market_cap", "sum"),
        ).round(4).reset_index().sort_values("avg_roe", ascending=False)
    )
    st.dataframe(sector_summary, use_container_width=True, hide_index=True)
    st.download_button("Download sector_summary.csv",
                       sector_summary.to_csv(index=False),
                       file_name="sector_summary.csv", mime="text/csv")

with tab4:
    history = fetch_price_history(tuple(ranked["ticker"].tolist()), period)
    pick = st.multiselect("Pick tickers to chart",
                          ranked["ticker"].tolist(),
                          default=ranked["ticker"].head(5).tolist())
    if pick:
        chart_df = (history[history["ticker"].isin(pick)]
                    .pivot(index="date", columns="ticker", values="close"))
        st.line_chart(chart_df)
    st.download_button("Download price_history.csv",
                       history.to_csv(index=False),
                       file_name="price_history.csv", mime="text/csv")
