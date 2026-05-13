# S&P 500 Stock Screener

A Streamlit web app that scans the S&P 500, filters stocks by fundamental criteria (P/E, dividend yield, market cap, debt/equity, profit margin), ranks the survivors by a composite score, and lets you download the results as CSV for further analysis in Tableau or Excel.

**Live app:** _add your Streamlit URL here once deployed_

---

## What it does

1. Scrapes the current S&P 500 constituent list from Wikipedia
2. Pulls fundamentals for each ticker from Yahoo Finance (in parallel — fast)
3. Applies user-configurable filters
4. Ranks candidates with a composite score weighted toward low P/E, high profit margin, and high ROE
5. Pulls 1 year (configurable) of daily price history for the survivors
6. Displays results in sortable tables, a sector summary, and price-history line charts
7. Exports everything as CSV

## Filters

| Filter | What it does |
| --- | --- |
| Max P/E ratio | Excludes overvalued names (and negative-earnings companies) |
| Min dividend yield | Set above 0 if you want income-paying stocks only |
| Min market cap | Excludes smaller, more volatile names |
| Max debt/equity | Excludes overleveraged balance sheets |
| Min profit margin | Excludes unprofitable or thin-margin businesses |

## Tech stack

- **Streamlit** — UI and deployment
- **yfinance** — Yahoo Finance data
- **pandas** — data manipulation
- **requests + lxml** — Wikipedia scraping
- **concurrent.futures** — parallel ticker fetching

## Run locally

```bash
git clone https://github.com/YOUR-USERNAME/sp500-screener.git
cd sp500-screener
pip install -r requirements.txt
streamlit run app.py
```

Opens at `http://localhost:8501`.

## Deploy on Streamlit Community Cloud

1. Fork or push this repo to your own GitHub account (must be public for free-tier deployment).
2. Go to [share.streamlit.io](https://share.streamlit.io) and sign in with GitHub.
3. Click **Create app** → **Deploy a public app from GitHub**.
4. Repository: your fork. Branch: `main`. Main file path: `app.py`.
5. Click **Deploy**. First build takes 2–5 minutes.

## Known limitations

- **Yahoo rate limiting.** Streamlit Cloud's shared IPs sometimes get throttled by Yahoo. If you see empty results or errors, lower the **Parallel workers** slider to 5–10 and re-run.
- **Free-tier sleep.** Streamlit Community Cloud apps sleep after ~7 days of inactivity. First visitor wakes them up (~30 seconds).
- **Data delay.** Yahoo Finance quotes are delayed ~15 minutes for most US equities on the free tier. This is a data-source limitation, not a code one.

## Disclaimer

Educational tool only. **Not investment advice.** Data is sourced from Yahoo Finance via `yfinance`, which is an unofficial wrapper and can break without notice. Always verify numbers against an authoritative source before making any financial decision.

## Author

Devin [Last Name]
