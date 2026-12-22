import numpy as np
import pandas as pd
from config import SECTORS, LOWER_IS_BETTER

def pct_return(series, periods):
    s = pd.to_numeric(series, errors="coerce")
    return (s / s.shift(periods) - 1.0) * 100.0

def sector_returns(sector_prices):
    if sector_prices.empty:
        return pd.DataFrame()
    df = sector_prices.copy()
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values(["sector", "date"])
    rows = []
    for sector, g in df.groupby("sector"):
        g = g.sort_values("date").dropna(subset=["close"])
        if g.empty:
            continue
        row = {"sector": sector, "latest_date": g["date"].max(),
               "latest_close": g.iloc[-1]["close"]}
        for label, weeks in [("1w", 1), ("4w", 4), ("13w", 13), ("26w", 26)]:
            series = pct_return(g["close"], weeks)
            row[label] = series.iloc[-1] if len(g) > weeks else np.nan
            if label == "4w":
                row["rs_4w_previous"] = series.iloc[-5] if len(g) > 8 else np.nan
        rows.append(row)
    return pd.DataFrame(rows)

def benchmark_returns(sector_prices):
    if sector_prices.empty:
        return {}
    # NEPSE benchmark can be stored as sector='NEPSE'.
    g = sector_prices[sector_prices["sector"].str.upper() == "NEPSE"].sort_values("date")
    if g.empty:
        return {}
    result = {}
    for label, weeks in [("1w", 1), ("4w", 4), ("13w", 13), ("26w", 26)]:
        series = pct_return(g["close"], weeks)
        result[label] = series.iloc[-1] if len(g) > weeks else np.nan
        if label == "4w":
            result["rs_4w_previous"] = series.iloc[-5] if len(g) > 8 else np.nan
    return result

def add_relative_strength(returns, benchmark):
    if returns.empty:
        return returns
    out = returns.copy()
    for label in ["1w", "4w", "13w", "26w"]:
        out[f"rs_{label}"] = out[label] - benchmark.get(label, np.nan)
    previous_benchmark = benchmark.get("rs_4w_previous", np.nan)
    out["rs_momentum"] = (out["rs_4w_previous"] - previous_benchmark)
    return out

def turnover_metrics(stock_prices):
    if stock_prices.empty:
        return pd.DataFrame(columns=["sector", "turnover_share", "turnover_shift"])
    df = stock_prices.copy()
    df["date"] = pd.to_datetime(df["date"])
    df["turnover"] = pd.to_numeric(df["turnover"], errors="coerce").fillna(0)
    latest = df["date"].max()
    recent_start = latest - pd.Timedelta(weeks=4)
    prior_start = latest - pd.Timedelta(weeks=17)
    recent = df[df["date"] > recent_start].groupby("sector")["turnover"].sum()
    prior = df[(df["date"] > prior_start) & (df["date"] <= recent_start)].groupby("sector")["turnover"].sum()
    all_recent = recent.sum()
    recent_share = (recent / all_recent * 100) if all_recent else recent * np.nan
    prior_total = prior.sum()
    prior_share = (prior / prior_total * 100) if prior_total else prior * np.nan
    sectors = sorted(set(recent.index).union(prior.index))
    rows = []
    for s in sectors:
        rows.append({"sector": s,
                     "turnover_share": recent_share.get(s, np.nan),
                     "turnover_shift": recent_share.get(s, np.nan) - prior_share.get(s, np.nan)})
    return pd.DataFrame(rows)

def breadth_metrics(stock_prices):
    if stock_prices.empty:
        return pd.DataFrame(columns=["sector", "advancing_pct", "above_50wma_pct", "eligible_stocks"])
    df = stock_prices.copy()
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values(["symbol", "date"])
    latest = df["date"].max()
    rows = []
    for sector, g in df.groupby("sector"):
        adv, above, eligible = 0, 0, 0
        for _, s in g.groupby("symbol"):
            s = s.sort_values("date").dropna(subset=["close"])
            if len(s) < 2:
                continue
            eligible += 1
            if s.iloc[-1]["close"] > s.iloc[-2]["close"]:
                adv += 1
            if len(s) >= 50 and s["close"].tail(50).mean() < s.iloc[-1]["close"]:
                above += 1
        rows.append({"sector": sector,
                     "advancing_pct": adv / eligible * 100 if eligible else np.nan,
                     "above_50wma_pct": above / eligible * 100 if eligible else np.nan,
                     "eligible_stocks": eligible})
    return pd.DataFrame(rows)

def percentile_score(series, reverse=False):
    x = pd.to_numeric(series, errors="coerce")
    valid = x.dropna()
    if len(valid) <= 1:
        return pd.Series(np.where(x.notna(), 50.0, np.nan), index=series.index)
    ranks = x.rank(pct=True, method="average") * 100
    return 100 - ranks if reverse else ranks

def technical_scores(df):
    out = df.copy()
    # Cross-sectional percentile ranks. Each input is compared across sectors.
    components = [
        ("rs_4w", 10, False),
        ("rs_13w", 10, False),
        ("rs_momentum", 5, False),
        ("trend_score", 5, False),
        ("breadth_score", 5, False),
        ("rsi_score", 5, False),
    ]
    total = pd.Series(0.0, index=out.index)
    weight_used = pd.Series(0.0, index=out.index)
    for col, weight, reverse in components:
        if col not in out:
            continue
        score = percentile_score(out[col], reverse)
        total += (score.fillna(0) / 100.0) * weight
        weight_used += score.notna().astype(float) * weight
    # Rescale available components to the 40-point technical bucket.
    out["technical_score"] = total / weight_used.replace(0, np.nan) * 40
    return out

def fundamental_sector_scores(fundamentals):
    if fundamentals.empty:
        return pd.DataFrame(columns=["sector", "fundamental_score"])
    df = fundamentals.copy()
    df["report_date"] = pd.to_datetime(df["report_date"])
    # Latest available record per company, avoiding repeated older reports.
    df = df.sort_values("report_date").groupby("symbol", as_index=False).tail(1)
    metric_cols = [c for c in ["eps", "roe", "npl", "nim", "car", "pb", "pe",
        "revenue_growth", "debt_equity", "operating_margin", "premium_growth",
        "claims_ratio", "solvency", "occupancy", "generation_growth",
        "recovery_rate", "cost_of_funds", "nav_return", "expense_ratio",
        "inventory_turnover"] if c in df.columns]
    if not metric_cols:
        return pd.DataFrame(columns=["sector", "fundamental_score"])
    scores = []
    for sector, g in df.groupby("sector"):
        metric_scores = []
        for col in metric_cols:
            vals = pd.to_numeric(g[col], errors="coerce")
            if vals.notna().sum() >= 2:
                metric_scores.append(percentile_score(vals, col in LOWER_IS_BETTER).mean())
        scores.append({"sector": sector,
                       "fundamental_score": np.mean(metric_scores) if metric_scores else np.nan})
    return pd.DataFrame(scores)

def build_rotation_table(sector_prices, stock_prices, fundamentals, macro_sector_scores=None):
    ret = sector_returns(sector_prices)
    if ret.empty:
        return ret
    bench = benchmark_returns(sector_prices)
    ret = add_relative_strength(ret, bench)
    # Use 10/20/40-week trend and RSI if enough index history is available.
    trend_rows, rsi_rows = [], []
    for sector, g in sector_prices.groupby("sector"):
        if str(sector).upper() == "NEPSE":
            continue
        g = g.sort_values("date")
        c = pd.to_numeric(g["close"], errors="coerce").dropna()
        trend = 0
        if len(c) >= 40:
            trend = int(c.iloc[-1] > c.tail(10).mean()) + int(c.iloc[-1] > c.tail(20).mean()) + int(c.iloc[-1] > c.tail(40).mean())
        elif len(c) >= 10:
            trend = int(c.iloc[-1] > c.tail(min(10, len(c))).mean())
        delta = c.diff()
        gain = delta.clip(lower=0).rolling(14).mean()
        loss = -delta.clip(upper=0).rolling(14).mean()
        rs = gain / loss.replace(0, np.nan)
        rsi = 100 - 100 / (1 + rs)
        rsi_value = rsi.iloc[-1] if len(rsi) and pd.notna(rsi.iloc[-1]) else np.nan
        trend_rows.append({"sector": sector, "trend_score": trend / 3 * 100})
        rsi_rows.append({"sector": sector, "rsi_score": rsi_value})
    out = ret.merge(pd.DataFrame(trend_rows), on="sector", how="left")
    out = out.merge(pd.DataFrame(rsi_rows), on="sector", how="left")
    breadth = breadth_metrics(stock_prices)
    if not breadth.empty:
        breadth["breadth_score"] = (breadth["advancing_pct"] * 0.5 + breadth["above_50wma_pct"] * 0.5)
        out = out.merge(breadth[["sector", "breadth_score", "advancing_pct", "above_50wma_pct", "eligible_stocks"]], on="sector", how="left")
    flow = turnover_metrics(stock_prices)
    if not flow.empty:
        out = out.merge(flow, on="sector", how="left")
    out = technical_scores(out)
    fund = fundamental_sector_scores(fundamentals)
    if not fund.empty:
        out = out.merge(fund, on="sector", how="left")
    else:
        out["fundamental_score"] = np.nan
    if macro_sector_scores is not None and not macro_sector_scores.empty:
        m = macro_sector_scores.copy()
        m["date"] = pd.to_datetime(m["date"])
        latest = m.sort_values("date").groupby("sector", as_index=False).tail(1)
        out = out.merge(latest[["sector", "macro_score"]], on="sector", how="left")
    else:
        out["macro_score"] = np.nan
    # Participation score from turnover share and its change.
    if "turnover_share" in out:
        a = percentile_score(out["turnover_share"])
        b = percentile_score(out["turnover_shift"])
        out["participation_score"] = ((a.fillna(0) + b.fillna(0)) / 2) * 0.10
    else:
        out["participation_score"] = np.nan
    # Components are already scaled to their weighted contributions.
    # Technical score max=40; fundamental and macro inputs are 0-100 then weighted.
    out["fundamental_component"] = out["fundamental_score"] * 0.30
    out["macro_component"] = out["macro_score"] * 0.20
    out["total_score"] = out[["technical_score", "fundamental_component",
                              "macro_component", "participation_score"]].sum(axis=1, min_count=1)
    out["score_coverage"] = out[["technical_score", "fundamental_component",
                                 "macro_component", "participation_score"]].notna().sum(axis=1)
    out["status"] = np.select(
        [out["total_score"] >= 80, out["total_score"] >= 65,
         out["total_score"] >= 50, out["total_score"] >= 35],
        ["Strong candidate", "Positive", "Neutral / developing", "Weakening"],
        default="Lagging"
    )
    return out.sort_values("total_score", ascending=False, na_position="last")
