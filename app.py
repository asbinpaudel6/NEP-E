from __future__ import annotations

from datetime import datetime
from pathlib import Path
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from streamlit_autorefresh import st_autorefresh

from config import DB_PATH, SECTORS
from src.data import read_upload, validate_table, save_table, load_sample_or_db, load_table
from src.analytics import build_rotation_table
from src.live_data import fetch_snapshot

st.set_page_config(page_title="NEPSE Sector Intelligence Pro", page_icon="📈", layout="wide", initial_sidebar_state="expanded")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@500;600;700;800&display=swap');
html, body, [class*="css"] {font-family:'DM Sans',sans-serif;}
.stApp {background:linear-gradient(135deg,#07111f 0%,#0b1424 55%,#101a2b 100%);color:#e7eef8;}
[data-testid="stSidebar"] {background:#091321;border-right:1px solid #1e3148;}
.block-container {padding-top:1.35rem;padding-bottom:2.5rem;max-width:1600px;}
h1,h2,h3 {font-family:'Manrope',sans-serif;letter-spacing:-.025em;color:#f4f7fb;}
.hero {padding:1.25rem 1.4rem;border:1px solid #243850;border-radius:18px;background:linear-gradient(110deg,rgba(20,43,68,.96),rgba(13,28,47,.92));margin-bottom:1.1rem;}
.hero-kicker {font-size:.72rem;letter-spacing:.16em;text-transform:uppercase;color:#7dd3fc;font-weight:700;}
.hero-title {font-family:'Manrope';font-size:1.8rem;font-weight:800;color:#f8fafc;margin:.25rem 0;}
.hero-sub {color:#a9bad0;font-size:.9rem;}
.metric-card {border:1px solid #243850;background:linear-gradient(145deg,#14263a,#0d1b2c);border-radius:14px;padding:15px 17px;min-height:112px;}
.metric-label {color:#9fb1c7;font-size:.75rem;font-weight:600;text-transform:uppercase;letter-spacing:.07em;}
.metric-value {color:#f8fafc;font-family:'Manrope';font-size:1.65rem;font-weight:800;margin-top:6px;}
.metric-note {font-size:.78rem;color:#9fb1c7;margin-top:2px;}
.section-note {color:#91a6bf;font-size:.82rem;}
div[data-testid="stDataFrame"] {border:1px solid #243850;border-radius:12px;overflow:hidden;}
.stTabs [data-baseweb="tab-list"] {gap:8px;}
.stTabs [data-baseweb="tab"] {background:#14263a;border-radius:9px 9px 0 0;padding:9px 15px;color:#dce8f5;}
.stButton>button, .stDownloadButton>button {border-radius:9px;border:1px solid #315273;background:#16324e;color:#eaf4ff;font-weight:600;}
.stButton>button:hover,.stDownloadButton>button:hover {border-color:#38bdf8;color:#fff;}
[data-testid="stMetric"] {background:#13263a;border:1px solid #263d56;padding:12px 14px;border-radius:12px;}
[data-testid="stMetricLabel"] {color:#9fb1c7;}
[data-testid="stMetricValue"] {color:#f8fafc;}
hr {border-color:#243850;}
.small-muted {font-size:.76rem;color:#91a6bf;}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="hero">
  <div class="hero-kicker">Nepal Equity Market · Research Terminal</div>
  <div class="hero-title">NEPSE Sector Intelligence <span style="color:#38bdf8">PRO</span></div>
  <div class="hero-sub">Market monitoring · sector rotation · relative strength · company research</div>
</div>
""", unsafe_allow_html=True)

@st.cache_data(ttl=60, show_spinner=False)
def get_live_snapshot(cache_key: int):
    return fetch_snapshot()


with st.sidebar:
    st.markdown("### 📈 Research Terminal")
    page = st.radio("Workspace", ["Market overview", "Live market", "Sector rotation", "Sector deep dive", "Company explorer", "Fundamentals", "Data management", "Methodology"], label_visibility="collapsed")
    st.divider()
    st.caption("DATA CONTROLS")
    refresh_seconds = st.selectbox("Snapshot refresh cache", [60, 180, 300, 600], index=2, format_func=lambda x: f"{x//60} minute(s)")
    if st.button("↻ Fetch latest snapshot", use_container_width=True):
        get_live_snapshot.clear()
        st.rerun()
    st.caption("Auto-refresh affects the public snapshot only. Provider-side updates may be less frequent.")

st_autorefresh(interval=refresh_seconds * 1000, key="nepse_auto_refresh")

@st.cache_data(ttl=60, show_spinner=False)
def get_table(table):
    db = load_table(table, DB_PATH)
    if not db.empty:
        return db, "Local database"
    sample_path = Path("data/sample") / f"{table}.csv"
    if sample_path.exists():
        return pd.read_csv(sample_path), "DEMO SAMPLE DATA"
    return pd.DataFrame(), "Not loaded"

snapshot = get_live_snapshot(refresh_seconds)
stocks_live = snapshot.get("stocks_df", pd.DataFrame())
indices_live = snapshot.get("indices_df", pd.DataFrame())
sector_prices, sector_source = get_table("sector_prices")
stock_prices, stock_source = get_table("stock_prices")
fundamentals, fund_source = get_table("fundamentals")
macro_scores, macro_source = get_table("macro_sector_scores")
macro, macro_source = get_table("macro")

for df, col in [(sector_prices,"date"),(stock_prices,"date"),(fundamentals,"report_date")]:
    if not df.empty and col in df:
        df[col] = pd.to_datetime(df[col], errors="coerce")
rotation = build_rotation_table(sector_prices, stock_prices, fundamentals, macro_scores) if not sector_prices.empty else pd.DataFrame()


def metric_card(label, value, note=""):
    st.markdown(f'<div class="metric-card"><div class="metric-label">{label}</div><div class="metric-value">{value}</div><div class="metric-note">{note}</div></div>', unsafe_allow_html=True)


def money(value):
    if pd.isna(value): return "—"
    value = float(value)
    if abs(value) >= 1e9: return f"Rs {value/1e9:.2f}B"
    if abs(value) >= 1e6: return f"Rs {value/1e6:.2f}M"
    return f"Rs {value:,.0f}"


def pct(value):
    return "—" if pd.isna(value) else f"{float(value):+.2f}%"


def source_notice():
    st.caption("Free community data mirror · not an official NEPSE product · the upstream project schedules market snapshots about every 30 minutes on weekdays. Verify important figures independently.")

def add_technical_indicators(frame):
    """Return a dated price frame with common technical indicators."""
    if frame.empty or "close" not in frame or "date" not in frame:
        return pd.DataFrame()
    x = frame.copy()
    x["date"] = pd.to_datetime(x["date"], errors="coerce")
    x["close"] = pd.to_numeric(x["close"], errors="coerce")
    x = x.dropna(subset=["date", "close"]).sort_values("date")
    x["SMA 20"] = x["close"].rolling(20, min_periods=5).mean()
    x["SMA 50"] = x["close"].rolling(50, min_periods=10).mean()
    delta = x["close"].diff()
    gain = delta.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    rs = gain / loss.replace(0, float("nan"))
    x["RSI 14"] = 100 - (100 / (1 + rs))
    ema12 = x["close"].ewm(span=12, adjust=False).mean()
    ema26 = x["close"].ewm(span=26, adjust=False).mean()
    x["MACD"] = ema12 - ema26
    x["MACD signal"] = x["MACD"].ewm(span=9, adjust=False).mean()
    return x


def style_plot(fig, height=430):
    fig.update_layout(template="plotly_dark", height=height, margin=dict(l=12, r=12, t=45, b=12),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(8,18,31,.35)",
                      font=dict(family="DM Sans", color="#dce8f5"), legend=dict(orientation="h", y=1.08))
    fig.update_xaxes(gridcolor="rgba(148,163,184,.12)")
    fig.update_yaxes(gridcolor="rgba(148,163,184,.12)")
    return fig


if page == "Market overview":
    st.subheader("Market overview")
    if stocks_live.empty and indices_live.empty:
        st.error("The free market feed could not be reached or returned no usable rows. Check your internet connection or open Live market for source diagnostics.")
    else:
        summary = snapshot.get("summary") or {}
        if isinstance(summary, dict):
            summary = summary.get("data", summary)
        total_turnover = next((v for k,v in summary.items() if str(k).lower() in {"turnover","total_turnover","totalturnover"}), None) if isinstance(summary,dict) else None
        total_trades = next((v for k,v in summary.items() if str(k).lower() in {"trades","total_trades","totaltransactions"}), None) if isinstance(summary,dict) else None
        adv = int((stocks_live["percent_change"] > 0).sum()) if "percent_change" in stocks_live else 0
        dec = int((stocks_live["percent_change"] < 0).sum()) if "percent_change" in stocks_live else 0
        unchanged = int((stocks_live["percent_change"] == 0).sum()) if "percent_change" in stocks_live else 0
        cols = st.columns(4)
        cols[0].metric("Securities in feed", f"{len(stocks_live):,}")
        cols[1].metric("Advancing", f"{adv:,}")
        cols[2].metric("Declining", f"{dec:,}")
        cols[3].metric("Unchanged", f"{unchanged:,}")
        if total_turnover is not None or total_trades is not None:
            c1,c2=st.columns(2)
            c1.metric("Reported turnover", money(pd.to_numeric(total_turnover,errors="coerce")))
            c2.metric("Reported trades", f"{int(pd.to_numeric(total_trades,errors='coerce')):,}" if pd.notna(pd.to_numeric(total_trades,errors='coerce')) else "—")
        st.markdown("#### Market indices")
        if not indices_live.empty:
            st.dataframe(indices_live, use_container_width=True, hide_index=True)
        st.markdown("#### Market breadth")
        if adv+dec+unchanged:
            fig = go.Figure(go.Pie(labels=["Advancing","Declining","Unchanged"], values=[adv,dec,unchanged], hole=.68, textinfo="label+percent"))
            fig.update_layout(template="plotly_dark", height=300, margin=dict(l=10,r=10,t=20,b=10), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", showlegend=False)
            st.plotly_chart(fig, use_container_width=True)
        if not stocks_live.empty:
            g1,g2=st.columns(2)
            movers=stocks_live.dropna(subset=["percent_change"]).copy()
            with g1:
                st.markdown("#### Top gainers")
                st.dataframe(movers.sort_values("percent_change",ascending=False).head(10)[[c for c in ["symbol","company","ltp","percent_change","volume"] if c in movers]], use_container_width=True, hide_index=True)
            with g2:
                st.markdown("#### Top decliners")
                st.dataframe(movers.sort_values("percent_change").head(10)[[c for c in ["symbol","company","ltp","percent_change","volume"] if c in movers]], use_container_width=True, hide_index=True)
    source_notice()
    st.info(f"Historical sector rotation source: **{sector_source}**. Live snapshots do not automatically create the weekly historical series required for longer-term rotation analysis.")

elif page == "Live market":
    st.subheader("Live market monitor")
    source_notice()
    status = snapshot.get("status")
    if status:
        st.json(status, expanded=False)
    if stocks_live.empty:
        st.warning("No stock rows received from the public feed.")
    else:
        search = st.text_input("Search symbol or company", placeholder="e.g. NABIL")
        sectors = ["All"] + sorted(stocks_live["sector"].fillna("Unmapped").astype(str).unique().tolist())
        sector_filter = st.selectbox("Sector filter", sectors)
        view=stocks_live.copy()
        if search:
            view=view[view["symbol"].str.contains(search,case=False,na=False) | view["company"].astype(str).str.contains(search,case=False,na=False)]
        if sector_filter!="All": view=view[view["sector"]==sector_filter]
        sort_col=st.selectbox("Sort by", ["turnover","percent_change","volume","ltp","symbol"], index=0)
        if sort_col in view: view=view.sort_values(sort_col,ascending=(sort_col!="percent_change"),na_position="last")
        display_cols=[c for c in ["symbol","company","sector","ltp","previous_close","change","percent_change","high","low","volume","turnover","trades","market_cap","last_updated"] if c in view]
        st.caption(f"Showing {len(view):,} of {len(stocks_live):,} securities in the feed.")
        st.dataframe(view[display_cols], use_container_width=True, hide_index=True, height=620,
                     column_config={"turnover":st.column_config.NumberColumn(format="Rs %.2f"),"ltp":st.column_config.NumberColumn(format="Rs %.2f"),"percent_change":st.column_config.NumberColumn(format="%.2f%%")})
        st.download_button("Download current snapshot CSV", view[display_cols].to_csv(index=False).encode("utf-8"), "nepse_live_snapshot.csv", "text/csv")
    with st.expander("Feed diagnostics"):
        st.write("Provider:",snapshot.get("provider"))
        st.write("Client fetched at (UTC):",snapshot.get("fetched_at"))
        st.json(snapshot.get("errors",{}))
        st.markdown("Provider project: [YONEPSE public JSON feed](https://github.com/Shubhamnpk/yonepse).")

elif page == "Sector rotation":
    st.subheader("Sector rotation intelligence")
    if rotation.empty:
        st.warning("Import historical weekly sector and stock observations to calculate sector rotation.")
    else:
        if sector_source == "DEMO SAMPLE DATA" or stock_source == "DEMO SAMPLE DATA":
            st.warning("DEMO MODE: one or more datasets are synthetic sample data. Do not interpret rankings as actual market signals.")
        st.caption("Composite research score: technical 40 · fundamentals 30 · macro 20 · participation 10. Review score coverage before comparing sectors.")
        cols=[c for c in ["sector","total_score","status","technical_score","fundamental_score","macro_score","participation_score","rs_4w","rs_13w","rs_26w","turnover_share","score_coverage"] if c in rotation]
        st.dataframe(rotation[cols].round(2),use_container_width=True,hide_index=True)
        valid=rotation.dropna(subset=["total_score"])
        if not valid.empty:
            fig=px.bar(valid.sort_values("total_score"),x="total_score",y="sector",orientation="h",color="total_score",color_continuous_scale="Tealgrn",title="Sector composite research score")
            fig.update_layout(template="plotly_dark",paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",height=520)
            st.plotly_chart(fig,use_container_width=True)
        st.download_button("Export sector ranking",rotation[cols].to_csv(index=False).encode(),"sector_rotation.csv","text/csv")
    st.info("Live market snapshots and weekly sector rotation are separate: the rotation engine needs a consistent historical weekly dataset. Do not treat a single live snapshot as historical performance.")

elif page == "Sector deep dive":
    st.subheader("Sector research workspace")
    st.caption("Dedicated sector pages combine market snapshot, historical trend, participation and sector-specific fundamentals.")
    sector_names = sorted(set(SECTORS) | (set(sector_prices["sector"].dropna().astype(str)) if "sector" in sector_prices else set()) | (set(stocks_live["sector"].dropna().astype(str)) if "sector" in stocks_live else set()))
    selected_sector = st.selectbox("Select sector workspace", sector_names)
    live_sector = stocks_live[stocks_live.get("sector", pd.Series(index=stocks_live.index, dtype=str)).astype(str) == selected_sector].copy() if not stocks_live.empty else pd.DataFrame()
    hist_sector = sector_prices[sector_prices.get("sector", pd.Series(index=sector_prices.index, dtype=str)).astype(str) == selected_sector].copy() if not sector_prices.empty else pd.DataFrame()
    if not hist_sector.empty:
        hist_sector["date"] = pd.to_datetime(hist_sector["date"], errors="coerce")
        hist_sector["close"] = pd.to_numeric(hist_sector["close"], errors="coerce")
    latest_close = hist_sector.dropna(subset=["close"]).sort_values("date")["close"].iloc[-1] if not hist_sector.empty and hist_sector["close"].notna().any() else float("nan")
    prev_close = hist_sector.dropna(subset=["close"]).sort_values("date")["close"].iloc[-2] if not hist_sector.empty and hist_sector["close"].notna().sum() > 1 else float("nan")
    sector_change = ((latest_close / prev_close) - 1) * 100 if pd.notna(latest_close) and pd.notna(prev_close) and prev_close else float("nan")
    m1,m2,m3,m4=st.columns(4)
    m1.metric("Companies in live feed", f"{len(live_sector):,}")
    m2.metric("Sector index / latest close", f"{latest_close:,.2f}" if pd.notna(latest_close) else "—")
    m3.metric("Latest historical change", pct(sector_change))
    m4.metric("Historical observations", f"{len(hist_sector):,}")
    tab1,tab2,tab3,tab4=st.tabs(["Performance", "Constituents", "Fundamentals", "Technical view"])
    with tab1:
        if not hist_sector.empty and hist_sector["close"].notna().any():
            ordered=hist_sector.sort_values("date")
            fig=go.Figure(go.Scatter(x=ordered["date"], y=ordered["close"], mode="lines", name=selected_sector, line=dict(width=3, color="#38bdf8"), fill="tozeroy", fillcolor="rgba(56,189,248,.10)"))
            st.plotly_chart(style_plot(fig,390),use_container_width=True)
            if "turnover" in hist_sector:
                t=ordered.copy(); t["turnover"]=pd.to_numeric(t["turnover"],errors="coerce")
                fig2=px.bar(t,x="date",y="turnover",title="Sector turnover history",color_discrete_sequence=["#a78bfa"])
                st.plotly_chart(style_plot(fig2,280),use_container_width=True)
        else: st.info("No historical sector-index observations are available yet. Import dated sector_prices data in Data management.")
    with tab2:
        if not live_sector.empty:
            cols=[c for c in ["symbol","company","ltp","percent_change","volume","turnover","market_cap"] if c in live_sector]
            st.dataframe(live_sector[cols].sort_values("turnover",ascending=False,na_position="last"),use_container_width=True,hide_index=True)
            st.caption("Constituents follow the sector labels supplied by the free feed; verify classification before relying on peer comparisons.")
        else: st.info("No live constituents are currently mapped to this sector in the public feed.")
    with tab3:
        f=fundamentals[fundamentals.get("sector",pd.Series(index=fundamentals.index,dtype=str)).astype(str)==selected_sector].copy() if not fundamentals.empty else pd.DataFrame()
        if f.empty: st.info("No company fundamentals uploaded for this sector. Upload dated reports in Data management.")
        else:
            if fund_source=="DEMO SAMPLE DATA": st.warning("Synthetic demonstration figures detected. Do not use these as real company fundamentals.")
            preferred=[c for c in ["symbol","company","report_date","eps","roe","pe","pb","npl","nim","car","revenue_growth","debt_equity","operating_margin","premium_growth","claims_ratio","solvency","occupancy","generation_growth","nav","nav_return"] if c in f]
            st.dataframe(f[preferred].sort_values("report_date",ascending=False),use_container_width=True,hide_index=True)
            st.download_button("Export sector fundamentals",f.to_csv(index=False).encode(),f"{selected_sector.lower().replace(' ','_')}_fundamentals.csv","text/csv")
    with tab4:
        st.markdown("Technical indicators require a consistent historical price series. A single live snapshot is insufficient for reliable RSI or MACD.")
        if not stock_prices.empty and {"symbol","date","close"}.issubset(stock_prices.columns):
            sector_history=stock_prices[stock_prices.get("sector",pd.Series(index=stock_prices.index,dtype=str)).astype(str)==selected_sector] if "sector" in stock_prices else pd.DataFrame()
            symbols=sorted(sector_history["symbol"].dropna().astype(str).unique()) if not sector_history.empty else []
            if symbols:
                sym=st.selectbox("Constituent for technical analysis",symbols,key="sector_tech_symbol")
                tech=add_technical_indicators(sector_history[sector_history["symbol"].astype(str)==sym])
                if not tech.empty:
                    fig=go.Figure()
                    fig.add_trace(go.Scatter(x=tech["date"],y=tech["close"],name="Close",line=dict(color="#e2e8f0",width=2)))
                    fig.add_trace(go.Scatter(x=tech["date"],y=tech["SMA 20"],name="SMA 20",line=dict(color="#38bdf8")))
                    fig.add_trace(go.Scatter(x=tech["date"],y=tech["SMA 50"],name="SMA 50",line=dict(color="#f59e0b")))
                    st.plotly_chart(style_plot(fig,360),use_container_width=True)
                    rsi=tech.dropna(subset=["RSI 14"])
                    if not rsi.empty:
                        st.metric("Latest RSI (14)",f"{rsi.iloc[-1]['RSI 14']:.1f}")
                        fig_r=go.Figure(go.Scatter(x=tech["date"],y=tech["RSI 14"],name="RSI 14",line=dict(color="#c084fc")))
                        fig_r.add_hline(y=70,line_dash="dash",line_color="#fb7185"); fig_r.add_hline(y=30,line_dash="dash",line_color="#34d399")
                        st.plotly_chart(style_plot(fig_r,250),use_container_width=True)
                else: st.info("Not enough valid price observations to calculate indicators.")
            else: st.info("No historical company prices mapped to this sector.")
        else: st.info("Import stock_prices with date, symbol and close columns to enable the technical view.")

elif page == "Company explorer":
    st.subheader("Company explorer")
    if stocks_live.empty:
        st.warning("The live company snapshot is unavailable. Try refreshing or check the feed diagnostics.")
    else:
        options=stocks_live["symbol"].dropna().astype(str).sort_values().unique().tolist()
        chosen=st.selectbox("Choose listed security",options)
        row=stocks_live[stocks_live["symbol"].astype(str)==chosen].iloc[0]
        a,b,c,d=st.columns(4)
        a.metric("Last traded price",f"Rs {row['ltp']:,.2f}" if pd.notna(row["ltp"]) else "—")
        b.metric("Change",pct(row["percent_change"]))
        c.metric("Volume",f"{row['volume']:,.0f}" if pd.notna(row["volume"]) else "—")
        d.metric("Turnover",money(row["turnover"]))
        st.write("**Company:**",row["company"])
        st.write("**Sector mapping:**",row["sector"])
        st.json(row.to_dict(),expanded=True)
        st.markdown("### Historical price & technical analysis")
        history=stock_prices[stock_prices["symbol"].astype(str)==chosen].copy() if not stock_prices.empty and "symbol" in stock_prices else pd.DataFrame()
        if not history.empty and {"date","open","high","low","close"}.issubset(history.columns):
            history["date"]=pd.to_datetime(history["date"],errors="coerce")
            for col in ["open","high","low","close"]: history[col]=pd.to_numeric(history[col],errors="coerce")
            history=history.dropna(subset=["date","open","high","low","close"]).sort_values("date")
            fig=go.Figure(go.Candlestick(x=history["date"],open=history["open"],high=history["high"],low=history["low"],close=history["close"],name=chosen))
            st.plotly_chart(style_plot(fig,520),use_container_width=True)
        elif not history.empty and {"date","close"}.issubset(history.columns):
            st.info("Your imported history has closing prices but not complete OHLC fields. Showing a price/indicator chart instead of inventing candlesticks.")
            tech=add_technical_indicators(history)
            fig=go.Figure()
            fig.add_trace(go.Scatter(x=tech["date"],y=tech["close"],name="Close",line=dict(color="#e2e8f0",width=2)))
            fig.add_trace(go.Scatter(x=tech["date"],y=tech["SMA 20"],name="SMA 20",line=dict(color="#38bdf8")))
            fig.add_trace(go.Scatter(x=tech["date"],y=tech["SMA 50"],name="SMA 50",line=dict(color="#f59e0b")))
            st.plotly_chart(style_plot(fig,380),use_container_width=True)
            if not tech["RSI 14"].dropna().empty: st.metric("RSI (14)",f"{tech['RSI 14'].dropna().iloc[-1]:.1f}")
        else:
            st.info("Candlestick history needs imported daily OHLC data (date, symbol, open, high, low, close). The free snapshot is not a complete historical candle feed.")
        frow=fundamentals[fundamentals["symbol"].astype(str)==chosen].sort_values("report_date",ascending=False) if not fundamentals.empty and "symbol" in fundamentals else pd.DataFrame()
        st.markdown("### Latest available fundamentals")
        if not frow.empty:
            latest_f=frow.iloc[0]
            fcols=st.columns(4)
            for col,label,key in zip(fcols,["EPS","ROE","P/E","P/B"],["eps","roe","pe","pb"]):
                col.metric(label, f"{latest_f[key]:,.2f}" if key in latest_f and pd.notna(latest_f[key]) else "—")
            st.dataframe(frow,use_container_width=True,hide_index=True)
        else: st.caption("No dated fundamental record is available for this company.")
        st.caption("The public snapshot may not include a full historical OHLC series or all fundamental fields.")

elif page == "Fundamentals":
    st.subheader("Company fundamentals")
    if fundamentals.empty:
        st.warning("No fundamentals have been imported yet. Use Data management to upload a dated fundamentals CSV or Excel file.")
    else:
        if fund_source=="DEMO SAMPLE DATA": st.warning("DEMO MODE: displayed financial figures are synthetic.")
        sectors=["All"]+sorted(fundamentals["sector"].dropna().unique().tolist())
        selected=st.selectbox("Sector",sectors)
        view=fundamentals.copy()
        if selected!="All":view=view[view["sector"]==selected]
        st.dataframe(view.sort_values("report_date",ascending=False),use_container_width=True,hide_index=True)
        st.download_button("Download fundamentals",view.to_csv(index=False).encode(),"company_fundamentals.csv","text/csv")

elif page == "Data management":
    st.subheader("Historical data centre")
    st.markdown("Upload weekly historical datasets for the sector rotation engine. The live market feed is fetched separately and does not overwrite your research history.")
    specs=[
        ("sector_prices","Sector index history","date, sector, close, turnover"),
        ("stock_prices","Individual company price history","date, symbol, company, sector, close, turnover, shares_traded"),
        ("fundamentals","Company fundamentals","report_date, symbol, company, sector, eps, roe, npl, nim, car, pb, pe, revenue_growth, debt_equity, operating_margin, premium_growth, claims_ratio, solvency, occupancy, generation_growth, recovery_rate, cost_of_funds, nav, nav_return, discount_premium, expense_ratio, inventory_turnover"),
        ("macro","Macroeconomic indicators","date, policy_rate, deposit_rate, lending_rate, interbank_rate, deposit_growth, credit_growth, inflation, remittance_growth, fx_reserves, capital_expenditure"),
        ("macro_sector_scores","Sector macro scores (0–100)","date, sector, macro_score, notes"),
    ]
    for table,label,schema in specs:
        with st.expander(label,expanded=(table=="sector_prices")):
            st.caption("Required columns: "+schema)
            upload=st.file_uploader(f"Upload {label} CSV or Excel",type=["csv","xlsx"],key=f"upload_{table}")
            if upload:
                try:
                    parsed=validate_table(read_upload(upload),table)
                    st.dataframe(parsed.head(8),use_container_width=True,hide_index=True)
                    if st.button(f"Append {len(parsed)} rows",key=f"append_{table}"):
                        save_table(parsed,table,DB_PATH)
                        get_table.clear()
                        st.success("Imported. Note: avoid duplicate date/company records; clean duplicates before analysis.")
                        st.rerun()
                except Exception as exc: st.error(str(exc))
    st.markdown("#### Current dataset status")
    status_rows=[]
    for table,src in [("sector_prices",sector_source),("stock_prices",stock_source),("fundamentals",fund_source),("macro",macro_source),("macro_sector_scores",macro_source)]:
        frame,_=get_table(table)
        datecol="report_date" if table=="fundamentals" else "date"
        latest=pd.to_datetime(frame[datecol],errors="coerce").max() if not frame.empty and datecol in frame else pd.NaT
        status_rows.append({"Dataset":table,"Source":src,"Rows":len(frame),"Latest observation":latest.date().isoformat() if pd.notna(latest) else "—"})
    st.dataframe(pd.DataFrame(status_rows),use_container_width=True,hide_index=True)

else:
    st.subheader("Methodology, sources & limitations")
    st.markdown("""
### Free market snapshot source
- YONEPSE publishes a community-maintained static JSON feed sourced from NEPSE and other public sources.
- Its repository documents scheduled market-data updates approximately every 30 minutes during its stated weekday window.
- This is not an official NEPSE service and is not guaranteed to be real-time, complete, or continuously available.
- The app displays the data as a public snapshot and never labels it as exchange-certified live data.

### Sector rotation methodology
- Technical: up to 40 points
- Fundamentals: up to 30 points
- Macro suitability: up to 20 points
- Participation: up to 10 points
- Relative strength is measured against the NEPSE benchmark using the uploaded historical series.
- Long-horizon breadth requires weekly company price observations; the current calculation is only as meaningful as the frequency and completeness of the uploaded data.

### Important safeguards
- Sample files are synthetic demonstrations, not real market history.
- Verify company-sector mapping and all market values against the exchange or a trusted provider.
- Fundamental reports must be point-in-time and use consistent fiscal-period definitions.
- Turnover share is activity, not proof of net fund inflow.
- This dashboard is a research and learning tool, not a buy/sell signal or a guarantee of returns.
""")
    st.markdown("**Source references:** [YONEPSE repository and update schedule](https://github.com/Shubhamnpk/yonepse) · [NEPSE official website](https://www.nepalstock.com.np/)")
    st.markdown("**Original data framework:** your existing weekly sector-rotation CSV/Excel + SQLite workflow remains available in Data management.")

st.sidebar.divider()
st.sidebar.caption("NEPSE Sector Intelligence Pro · Free-source edition")
st.markdown("""<div class="app-footer">Made with ❤️ by: <b>Asbin Paudel</b> <span>(Trader/Invester/Enthugiast)</span></div>
<style>.app-footer{margin-top:2.8rem;padding:1.15rem 0 .5rem;border-top:1px solid #243850;text-align:center;color:#a9bad0;font-size:.88rem;letter-spacing:.01em}.app-footer b{color:#f8fafc}.app-footer span{color:#7dd3fc}</style>""",unsafe_allow_html=True)
