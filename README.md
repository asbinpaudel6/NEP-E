# NEPSE Sector Intelligence Pro — Free-source edition

A Streamlit research dashboard for NEPSE market monitoring and weekly sector-rotation analysis.

## What's new in this upgrade

- Dark, responsive research-terminal interface.
- Free public market snapshot integration using the YONEPSE community static JSON feed.
- Auto-refresh control (1, 3, 5 or 10 minutes) and manual refresh.
- Market breadth, index snapshots, top gainers/decliners, searchable live security table, and company explorer.
- Feed diagnostics and clear separation between current market snapshots and historical weekly sector-rotation analysis.
- Existing CSV/Excel + SQLite workflow and scoring engine retained.
- Export current market snapshot and sector rankings to CSV.

## Important: what “live” means here

The default free provider is the public static JSON feed maintained by the YONEPSE project:

- Repository: https://github.com/Shubhamnpk/yonepse
- Base data endpoint: https://shubhamnpk.github.io/yonepse/data
- The upstream project documents scheduled market-data snapshots approximately every 30 minutes from 9:45 AM to 4:15 PM Nepal time, Monday to Friday.
- The dashboard can refresh its browser-side request more frequently, but it cannot make the upstream provider publish new data sooner.
- It is a community-maintained, unofficial feed. Availability, completeness, and update timing are not guaranteed. Verify important values against NEPSE or another trusted source.

This edition does not claim exchange-certified real-time quotes. The provider may change its schema or stop publishing. Feed diagnostics are available under **Live market → Feed diagnostics**.

## Historical sector rotation is separate

The free snapshot feed provides current market rows and index snapshots. A single snapshot is not enough to calculate 4-week, 13-week, 26-week relative strength or 50-week breadth. Those analytics still require consistent historical weekly observations imported through **Data management**.

Do not interpret the included sample CSVs as real market data. If the app uses sample files because the local database is empty, the sector-rotation page marks this as **DEMO MODE**.

## Install or upgrade on Windows PowerShell

1. Extract the ZIP file.
2. Open PowerShell in the extracted `nepse_sector_intelligence` folder (the folder containing `app.py` and `requirements.txt`).
3. Run:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
streamlit run app.py
```

If you already have a virtual environment, activate it and run only:

```powershell
python -m pip install -r requirements.txt
streamlit run app.py
```

If PowerShell blocks activation, run Streamlit directly:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

## Deploy publicly with Streamlit Community Cloud

1. Push the contents of this folder to a GitHub repository.
2. Open https://share.streamlit.io/ and sign in with GitHub.
3. Choose **Create app**, select the repository and branch, and set the app file path to `app.py` (this project root).
4. Deploy. The app uses the dependencies in `requirements.txt`.

The bundled CSV files are demonstration data only. For a public deployment, do not commit private credentials or confidential datasets. This project currently uses a community-maintained, unofficial public snapshot feed; it is not an exchange-certified real-time data service.

## Data workflow

Templates remain in `data/templates/`:

- `sector_prices_template.csv`
- `stock_prices_template.csv`
- `fundamentals_template.csv`
- `macro_template.csv`
- `macro_sector_scores_template.csv`

Use consistent weekly observations for sector rotation. Include `NEPSE` as the benchmark row in `sector_prices`. Keep sector names consistent across all tables. Avoid duplicate date/company records when importing; this prototype's historical imports append rows.

## Current scoring framework

- Technical: up to 40 points
- Fundamentals: up to 30 points
- Macro suitability: up to 20 points
- Participation: up to 10 points

Cross-sectional percentile scoring is a research heuristic, not a validated prediction model. It needs point-in-time fundamental data, complete historical coverage, sector-specific metric review, transaction-cost-aware backtesting, and independent validation before use in any investment decision.

## Tests

Run from the project directory:

```powershell
$env:PYTHONPATH = "."
python -m pytest -q
```

## Sources and attribution

- YONEPSE public data repository and documented refresh schedule: https://github.com/Shubhamnpk/yonepse
- Official NEPSE website: https://www.nepalstock.com.np/

This dashboard is an independent educational/research project and is not affiliated with NEPSE or the YONEPSE maintainers.
