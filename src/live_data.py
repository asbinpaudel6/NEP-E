"""Free public NEPSE snapshot adapter (third-party static JSON feed).

This is a community-maintained mirror, not an official NEPSE service. The
provider currently documents scheduled refreshes approximately every 30 min
on market days. Treat it as delayed/indicative and always display timestamps.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests
import pandas as pd

BASE = "https://shubhamnpk.github.io/yonepse/data"
URLS = {
    "stocks": f"{BASE}/nepse_data.json",
    "indices": f"{BASE}/market/indices.json",
    "sector_indices": f"{BASE}/market/sector_indices.json",
    "summary": f"{BASE}/market/summary.json",
    "status": f"{BASE}/market/status.json",
    "sectors": f"{BASE}/other/sector_codes.json",
    "securities": f"{BASE}/other/securities.json",
    "disclosures": f"{BASE}/notify/disclosures.json",
    "notices": f"{BASE}/notify/notices.json",
}

HEADERS = {"User-Agent": "NEPSE-Sector-Intelligence/2.0 (educational dashboard)"}


def fetch_json(key: str, timeout: int = 15) -> Any:
    response = requests.get(URLS[key], headers=HEADERS, timeout=timeout)
    response.raise_for_status()
    return response.json()


def _records(payload: Any) -> list[dict]:
    if isinstance(payload, list):
        return [x for x in payload if isinstance(x, dict)]
    if isinstance(payload, dict):
        for key in ("data", "results", "items", "records", "rows"):
            value = payload.get(key)
            if isinstance(value, list):
                return [x for x in value if isinstance(x, dict)]
        # Some static feeds use a symbol-keyed object.
        if payload and all(isinstance(v, dict) for v in payload.values()):
            return [dict(v, **({"symbol": k} if "symbol" not in v else {})) for k, v in payload.items()]
    return []


def _pick(row: dict, *keys, default=None):
    lower = {str(k).lower(): v for k, v in row.items()}
    for key in keys:
        if key.lower() in lower and lower[key.lower()] is not None:
            return lower[key.lower()]
    return default


def normalize_stocks(payload: Any) -> pd.DataFrame:
    rows = []
    for r in _records(payload):
        symbol = _pick(r, "symbol", "ticker", "stock_symbol", "security_symbol")
        if not symbol:
            continue
        rows.append({
            "symbol": str(symbol),
            "company": _pick(r, "company", "company_name", "name", "security_name", default=str(symbol)),
            "sector": _pick(r, "sector", "sector_name", "industry", default="Unmapped"),
            "ltp": pd.to_numeric(_pick(r, "ltp", "last_traded_price", "close", "last_price"), errors="coerce"),
            "previous_close": pd.to_numeric(_pick(r, "previous_close", "previousclose", "prev_close", "yesterday_close"), errors="coerce"),
            "change": pd.to_numeric(_pick(r, "change", "point_change", "price_change"), errors="coerce"),
            "percent_change": pd.to_numeric(_pick(r, "percent_change", "change_percent", "percentage_change", "per_change"), errors="coerce"),
            "high": pd.to_numeric(_pick(r, "high", "day_high"), errors="coerce"),
            "low": pd.to_numeric(_pick(r, "low", "day_low"), errors="coerce"),
            "volume": pd.to_numeric(_pick(r, "volume", "qty", "quantity", "shares_traded"), errors="coerce"),
            "turnover": pd.to_numeric(_pick(r, "turnover", "amount", "total_turnover"), errors="coerce"),
            "trades": pd.to_numeric(_pick(r, "trades", "total_trades", "transactions"), errors="coerce"),
            "market_cap": pd.to_numeric(_pick(r, "market_cap", "marketcap", "market_capitalization"), errors="coerce"),
            "last_updated": _pick(r, "last_updated", "updated_at", "timestamp", "date"),
        })
    return pd.DataFrame(rows)


def normalize_indices(payload: Any) -> pd.DataFrame:
    rows = []
    for r in _records(payload):
        name = _pick(r, "index", "index_name", "name", "title", "sector")
        value = _pick(r, "current", "value", "close", "index_value", "ltp")
        if name is None or value is None:
            continue
        rows.append({
            "index": str(name),
            "value": pd.to_numeric(value, errors="coerce"),
            "change": pd.to_numeric(_pick(r, "change", "point_change"), errors="coerce"),
            "percent_change": pd.to_numeric(_pick(r, "percent_change", "change_percent", "percentage_change"), errors="coerce"),
            "last_updated": _pick(r, "last_updated", "updated_at", "date"),
        })
    return pd.DataFrame(rows)


def _walk_sector_map(obj: Any, current_sector: str | None = None, out=None):
    """Best-effort parser for symbol-to-sector or sector-to-symbol JSON maps."""
    if out is None:
        out = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            key = str(k)
            if isinstance(v, list):
                for item in v:
                    if isinstance(item, str):
                        out[item.upper()] = current_sector or key
                    elif isinstance(item, dict):
                        sym = _pick(item, "symbol", "ticker", "stock_symbol")
                        sec = _pick(item, "sector", "sector_name", default=current_sector or key)
                        if sym:
                            out[str(sym).upper()] = str(sec)
            elif isinstance(v, dict):
                sym = _pick(v, "symbol", "ticker", "stock_symbol")
                sec = _pick(v, "sector", "sector_name", default=current_sector or key)
                if sym:
                    out[str(sym).upper()] = str(sec)
                else:
                    _walk_sector_map(v, key, out)
    elif isinstance(obj, list):
        for item in obj:
            if isinstance(item, dict):
                sym = _pick(item, "symbol", "ticker", "stock_symbol")
                sec = _pick(item, "sector", "sector_name", "sectorname")
                if sym and sec:
                    out[str(sym).upper()] = str(sec)
    return out


def enrich_sectors(stocks: pd.DataFrame, sector_payload: Any) -> pd.DataFrame:
    if stocks.empty:
        return stocks
    mapping = _walk_sector_map(sector_payload)
    out = stocks.copy()
    if mapping:
        mapped = out["symbol"].astype(str).str.upper().map(mapping)
        out["sector"] = mapped.fillna(out["sector"])
    return out


def fetch_snapshot() -> dict:
    """Fetch independent market feeds concurrently; partial outages are tolerated."""
    result = {"provider": "YONEPSE community static API", "fetched_at": datetime.now(timezone.utc).isoformat(), "errors": {}}
    keys = ("stocks", "indices", "summary", "status", "sectors", "disclosures", "notices")
    with ThreadPoolExecutor(max_workers=len(keys)) as pool:
        jobs = {pool.submit(fetch_json, key, 8): key for key in keys}
        for future in as_completed(jobs):
            key = jobs[future]
            try:
                result[key] = future.result()
            except Exception as exc:
                result[key] = None
                result["errors"][key] = f"{type(exc).__name__}: {exc}"
    if result.get("stocks") is not None:
        result["stocks_df"] = enrich_sectors(normalize_stocks(result["stocks"]), result.get("sectors"))
    else:
        result["stocks_df"] = pd.DataFrame()
    result["indices_df"] = normalize_indices(result.get("indices")) if result.get("indices") is not None else pd.DataFrame()
    return result
