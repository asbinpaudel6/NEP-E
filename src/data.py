from pathlib import Path
import sqlite3
import pandas as pd

TABLE_COLUMNS = {
    "sector_prices": ["date", "sector", "close", "turnover"],
    "stock_prices": ["date", "symbol", "company", "sector", "close", "turnover", "shares_traded"],
    "fundamentals": ["report_date", "symbol", "company", "sector", "eps", "roe", "npl", "nim",
                     "car", "pb", "pe", "revenue_growth", "debt_equity", "operating_margin",
                     "premium_growth", "claims_ratio", "solvency", "occupancy",
                     "generation_growth", "recovery_rate", "cost_of_funds", "nav",
                     "nav_return", "discount_premium", "expense_ratio", "inventory_turnover"],
    "macro": ["date", "policy_rate", "deposit_rate", "lending_rate", "interbank_rate",
              "deposit_growth", "credit_growth", "inflation", "remittance_growth",
              "fx_reserves", "capital_expenditure"],
    "macro_sector_scores": ["date", "sector", "macro_score", "notes"],
}

def read_upload(uploaded_file):
    if uploaded_file is None:
        return None
    name = uploaded_file.name.lower()
    if name.endswith(".csv"):
        return pd.read_csv(uploaded_file)
    if name.endswith(".xlsx") or name.endswith(".xls"):
        return pd.read_excel(uploaded_file)
    raise ValueError("Upload a CSV or Excel file.")

def clean_columns(df):
    out = df.copy()
    out.columns = [str(c).strip().lower().replace(" ", "_") for c in out.columns]
    return out

def validate_table(df, table):
    if df is None:
        raise ValueError("No file was uploaded.")
    df = clean_columns(df)
    required = TABLE_COLUMNS[table]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(missing)}")
    out = df.copy()
    date_col = "report_date" if table == "fundamentals" else "date"
    out[date_col] = pd.to_datetime(out[date_col], errors="coerce")
    if out[date_col].isna().any():
        raise ValueError(f"Some {date_col} values could not be parsed as dates.")
    if "sector" in out.columns:
        out["sector"] = out["sector"].astype(str).str.strip()
    numeric = [c for c in out.columns if c not in
               {"date", "report_date", "sector", "symbol", "company", "notes"}]
    for c in numeric:
        out[c] = pd.to_numeric(out[c], errors="coerce")
    return out

def save_table(df, table, db_path):
    """Append rows and safely add newly supplied optional columns to old DB tables."""
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as conn:
        exists = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
        if exists:
            existing = {row[1] for row in conn.execute(f'PRAGMA table_info("{table}")').fetchall()}
            for col in df.columns:
                if col not in existing:
                    dtype = "REAL" if pd.api.types.is_numeric_dtype(df[col]) else "TEXT"
                    safe_col = str(col).replace('"', '""')
                    conn.execute(f'ALTER TABLE "{table}" ADD COLUMN "{safe_col}" {dtype}')
        df.to_sql(table, conn, if_exists="append", index=False)

def load_table(table, db_path):
    path = Path(db_path)
    if not path.exists():
        return pd.DataFrame()
    with sqlite3.connect(path) as conn:
        try:
            return pd.read_sql_query(f"SELECT * FROM {table}", conn)
        except Exception:
            return pd.DataFrame()

def replace_table(df, table, db_path):
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as conn:
        df.to_sql(table, conn, if_exists="replace", index=False)

def load_sample_or_db(table, db_path, sample_dir="data/sample"):
    db = load_table(table, db_path)
    if not db.empty:
        return db
    p = Path(sample_dir) / f"{table}.csv"
    return pd.read_csv(p) if p.exists() else pd.DataFrame()
