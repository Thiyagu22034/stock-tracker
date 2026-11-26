import streamlit as st
import pandas as pd
import yfinance as yf
from supabase import create_client, Client

st.set_page_config(
    page_title="GrowwStyle • Stock Tracker",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ==========================================
# CUSTOM FINTECH / GROWW-STYLE CSS
# ==========================================
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
    html, body, [class*="css"] {
        font-family: 'Inter', sans-serif;
    }

    /* Top Brand Banner */
    .brand-header {
        background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%);
        border-left: 5px solid #00D09C;
        padding: 18px 22px;
        border-radius: 14px;
        margin-bottom: 20px;
        color: #ffffff;
        box-shadow: 0 4px 14px rgba(0, 0, 0, 0.12);
    }
    .brand-header h1 {
        margin: 0;
        font-size: 1.55rem;
        font-weight: 700;
        color: #ffffff;
    }
    .brand-header p {
        margin: 4px 0 0 0;
        font-size: 0.88rem;
        color: #94a3b8;
    }

    /* KPI Summary Cards */
    .kpi-card {
        background: var(--secondary-background-color);
        border: 1px solid rgba(148, 163, 184, 0.2);
        border-top: 3px solid #00D09C;
        border-radius: 12px;
        padding: 14px 16px;
        box-shadow: 0 2px 8px rgba(0,0,0,0.04);
        margin-bottom: 10px;
    }
    .kpi-card.red {
        border-top-color: #EB5B3C;
    }
    .kpi-label {
        font-size: 0.78rem;
        text-transform: uppercase;
        letter-spacing: 0.04em;
        opacity: 0.75;
        font-weight: 600;
    }
    .kpi-value {
        font-size: 1.35rem;
        font-weight: 700;
        margin-top: 4px;
    }
    .kpi-sub {
        font-size: 0.8rem;
        margin-top: 2px;
        font-weight: 500;
    }
    .green-text { color: #00D09C !important; }
    .red-text { color: #EB5B3C !important; }

    /* Pills & Badges */
    .badge-buy {
        background-color: rgba(0, 208, 156, 0.16);
        color: #00D09C;
        padding: 3px 10px;
        border-radius: 999px;
        font-size: 0.75rem;
        font-weight: 700;
    }
    .badge-sell {
        background-color: rgba(235, 91, 60, 0.16);
        color: #EB5B3C;
        padding: 3px 10px;
        border-radius: 999px;
        font-size: 0.75rem;
        font-weight: 700;
    }

    /* Low-High Visual Range Bar */
    .range-box {
        background: var(--secondary-background-color);
        border: 1px solid rgba(148, 163, 184, 0.2);
        border-radius: 12px;
        padding: 12px 16px;
        margin-bottom: 10px;
    }
    .range-labels {
        display: flex;
        justify-content: space-between;
        font-size: 0.82rem;
        font-weight: 600;
        margin-bottom: 6px;
    }
    .range-track {
        position: relative;
        height: 8px;
        background: rgba(148, 163, 184, 0.25);
        border-radius: 999px;
    }
    .range-fill {
        height: 8px;
        background: linear-gradient(90deg, #EB5B3C, #00D09C);
        border-radius: 999px;
    }
    .range-dot {
        position: absolute;
        top: -4px;
        width: 16px;
        height: 16px;
        background: #00D09C;
        border: 2px solid #ffffff;
        border-radius: 50%;
        transform: translateX(-50%);
        box-shadow: 0 0 6px rgba(0,0,0,0.35);
    }

    /* Primary Buttons */
    div.stButton > button[kind="primary"],
    div[data-testid="stFormSubmitButton"] > button {
        background-color: #00D09C !important;
        color: #0f172a !important;
        font-weight: 700 !important;
        border: none !important;
        border-radius: 10px !important;
        padding: 0.5rem 1rem !important;
    }
    div.stButton > button[kind="primary"]:hover,
    div[data-testid="stFormSubmitButton"] > button:hover {
        background-color: #00b889 !important;
        color: #0f172a !important;
    }

    /* Secondary / Icon Buttons */
    div.stButton > button {
        border-radius: 10px !important;
        font-weight: 600 !important;
    }
</style>
""", unsafe_allow_html=True)

# ==========================================
# SUPABASE CONNECTION & HELPERS
# ==========================================
@st.cache_resource
def init_connection() -> Client:
    url = st.secrets["SUPABASE_URL"]
    key = st.secrets["SUPABASE_KEY"]
    return create_client(url, key)

supabase = init_connection()

def load_transactions(deleted_only=False):
    res = (
        supabase.table("transactions")
        .select("*")
        .eq("is_deleted", deleted_only)
        .order("created_at", desc=False)
        .execute()
    )
    df = pd.DataFrame(res.data)
    if df.empty:
        return pd.DataFrame(columns=[
            "id", "company_name", "symbol", "tx_type",
            "qty", "price_per_stock", "total_amount", "brokerage", "created_at", "is_deleted"
        ])
    for col in ["qty", "price_per_stock", "total_amount", "brokerage"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)
    return df

def add_transaction(company, symbol, tx_type, qty, price, total_amt, brokerage):
    supabase.table("transactions").insert({
        "company_name": company.strip().upper(),
        "symbol": symbol.strip().upper() if symbol else "",
        "tx_type": tx_type,
        "qty": float(qty),
        "price_per_stock": float(price),
        "total_amount": float(total_amt),
        "brokerage": float(brokerage),
        "is_deleted": False,
    }).execute()

def update_transaction(tx_id, company, symbol, tx_type, qty, price, total_amt):
    brokerage = round(total_amt - (qty * price), 2) if tx_type == "BUY" else round((qty * price) - total_amt, 2)
    supabase.table("transactions").update({
        "company_name": company.strip().upper(),
        "symbol": symbol.strip().upper() if symbol else "",
        "tx_type": tx_type,
        "qty": float(qty),
        "price_per_stock": float(price),
        "total_amount": float(total_amt),
        "brokerage": float(brokerage),
    }).eq("id", tx_id).execute()

def soft_delete_transaction(tx_id):
    supabase.table("transactions").update({"is_deleted": True}).eq("id", tx_id).execute()

def soft_delete_company(company_name, tx_type=None):
    query = supabase.table("transactions").update({"is_deleted": True}).eq("company_name", company_name)
    if tx_type:
        query = query.eq("tx_type", tx_type)
    query.execute()

def restore_transaction(tx_id):
    supabase.table("transactions").update({"is_deleted": False}).eq("id", tx_id).execute()

def permanent_delete_transaction(tx_id):
    supabase.table("transactions").delete().eq("id", tx_id).execute()

def permanent_delete_all_trash():
    supabase.table("transactions").delete().eq("is_deleted", True).execute()

# ==========================================
# MARKET DATA HELPER (yfinance + Auto Ticker Search)
# ==========================================
@st.cache_data(ttl=300, show_spinner=False)
def _cached_yf_history(ticker_symbol: str):
    ticker = yf.Ticker(ticker_symbol)
    for period in ["max", "5y", "1y"]:
        hist = ticker.history(period=period)
        if not hist.empty:
            return hist
    return pd.DataFrame()

def resolve_indian_ticker(query: str) -> str:
    q = query.strip().upper()
    if q.endswith(".NS") or q.endswith(".BO"):
        return q
    try:
        search = yf.Search(q, max_results=5)
        quotes = getattr(search, "quotes", None) or []
        for item in quotes:
            sym = item.get("symbol", "")
            if sym.endswith(".NS") or sym.endswith(".BO"):
                return sym
    except Exception:
        pass
    return f"{q}.NS"

def fetch_stock_stats(symbol: str):
    if not symbol or not symbol.strip():
        return None

    raw = symbol.strip().upper()
    candidates = [resolve_indian_ticker(raw)]
    if not (raw.endswith(".NS") or raw.endswith(".BO")):
        candidates.extend([f"{raw}.NS", f"{raw}.BO", raw])

    hist_max = pd.DataFrame()
    used_symbol = candidates[0]

    for sym in dict.fromkeys(candidates):
        try:
            df_hist = _cached_yf_history(sym)
            if not df_hist.empty:
                hist_max = df_hist
                used_symbol = sym
                break
        except Exception:
            continue

    if hist_max.empty:
        return None

    current_price = float(hist_max["Close"].iloc[-1])

    def get_hl(df_slice):
        if df_slice.empty:
            return (None, None)
        return (round(float(df_slice["Low"].min()), 2), round(float(df_slice["High"].max()), 2))

    now = hist_max.index[-1]
    return {
        "symbol": used_symbol,
        "current": round(current_price, 2),
        "Overall": get_hl(hist_max),
        "1M": get_hl(hist_max[hist_max.index >= now - pd.DateOffset(months=1)]),
        "3M": get_hl(hist_max[hist_max.index >= now - pd.DateOffset(months=3)]),
        "6M": get_hl(hist_max[hist_max.index >= now - pd.DateOffset(months=6)]),
        "1Y": get_hl(hist_max[hist_max.index >= now - pd.DateOffset(years=1)]),
    }

# ==========================================
# UI COMPONENT HELPERS
# ==========================================
def render_kpi(col, label, value, sub="", is_negative=False):
    card_cls = "kpi-card red" if is_negative else "kpi-card"
    val_cls = "red-text" if is_negative else ""
    col.markdown(f"""
        <div class="{card_cls}">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value {val_cls}">{value}</div>
            <div class="kpi-sub">{sub}</div>
        </div>
    """, unsafe_allow_html=True)

def render_range_bar(label, low, high, current):
    if low is None or high is None or high <= low:
        pct = 50.0
    else:
        pct = min(max(((current - low) / (high - low)) * 100, 0.0), 100.0)
    st.markdown(f"""
        <div class="range-box">
            <div class="range-labels">
                <span>📉 {label} Low: ₹{low:,.2f}</span>
                <span class="green-text">{label}</span>
                <span>📈 {label} High: ₹{high:,.2f}</span>
            </div>
            <div class="range-track">
                <div class="range-fill" style="width: {pct:.1f}%;"></div>
                <div class="range-dot" style="left: {pct:.1f}%;"></div>
            </div>
        </div>
    """, unsafe_allow_html=True)

# ==========================================
# SIDEBAR NAVIGATION
# ==========================================
st.sidebar.markdown("""
    <div style="padding: 10px 0 18px 0;">
        <span style="background:#00D09C; color:#0f172a; font-weight:800; padding:4px 10px; border-radius:8px; font-size:0.85rem;">
            📈 PORTFOLIO PRO
        </span>
    </div>
""", unsafe_allow_html=True)

menu = st.sidebar.radio(
    "MENU",
    ["Buying", "Selling", "Review Stock", "Search", "Deleting Area"]
)

df = load_transactions(deleted_only=False)

# ==========================================
# 1. BUYING MENU
# ==========================================
if menu == "Buying":
    st.markdown("""
        <div class="brand-header">
            <h1>🛒 Buying Portfolio</h1>
            <p>Track stock purchases, auto-averaged buy prices, and brokerage charges</p>
        </div>
    """, unsafe_allow_html=True)

    with st.expander("➕ Add New Buy Order", expanded=False):
        with st.form("buy_form", clear_on_submit=True):
            c1, c2 = st.columns(2)
            company = c1.text_input("Company Name (e.g., MEESHO, TCS)")
            symbol = c2.text_input("NSE Symbol (optional, e.g., TCS.NS)")
            c3, c4, c5 = st.columns(3)
            qty = c3.number_input("How Many Stocks (Qty)", min_value=0.01, step=1.0, value=1.0)
            price = c4.number_input("Price per Stock (₹)", min_value=0.01, step=1.0, value=100.0)
            total_spent = c5.number_input("Total Amount Spent (₹)", min_value=0.01, step=1.0, value=100.0)

            if st.form_submit_button("Save Buy Order", use_container_width=True):
                if not company.strip():
                    st.error("Please enter a company name.")
                else:
                    brokerage = round(total_spent - (qty * price), 2)
                    add_transaction(company, symbol, "BUY", qty, price, total_spent, brokerage)
                    st.success(f"Added {qty:g} shares of {company.upper()} • Brokerage: ₹{brokerage:,.2f}")
                    st.rerun()

    buys = df[df["tx_type"] == "BUY"]
    if buys.empty:
        st.info("No buying records yet. Tap **➕ Add New Buy Order** above to add your first stock.")
    else:
        # Top KPI Summary Strip
        k1, k2, k3, k4 = st.columns(4)
        render_kpi(k1, "Total Invested", f"₹{buys['total_amount'].sum():,.2f}")
        render_kpi(k2, "Total Shares Bought", f"{buys['qty'].sum():g}")
        render_kpi(k3, "Total Brokerage", f"₹{buys['brokerage'].sum():,.2f}")
        render_kpi(k4, "Companies", f"{buys['company_name'].nunique()}")

        st.markdown("### 📋 Holdings Summary")
        summary = buys.groupby("company_name", as_index=False).agg(
            Total_Qty=("qty", "sum"),
            Total_Spent=("total_amount", "sum"),
            Total_Brokerage=("brokerage", "sum"),
        )
        summary["Avg_Price"] = (summary["Total_Spent"] / summary["Total_Qty"]).round(2)

        # Company Rows with Side Edit/Delete Icons
        for _, row in summary.iterrows():
            co = row["company_name"]
            with st.container(border=True):
                c1, c2, c3, c4, c5, c6 = st.columns([2.2, 1, 1.2, 1.4, 1.3, 1.2])
                c1.markdown(f"**{co}**  \n<span class='badge-buy'>BUY</span>", unsafe_allow_html=True)
                c2.markdown(f"**Qty**  \n{row['Total_Qty']:g}")
                c3.markdown(f"**Avg Price**  \n₹{row['Avg_Price']:,.2f}")
                c4.markdown(f"**Total Spent**  \n₹{row['Total_Spent']:,.2f}")
                c5.markdown(f"**Brokerage**  \n₹{row['Total_Brokerage']:,.2f}")

                b_edit, b_del = c6.columns(2)
                if b_edit.button("✏️", key=f"edit_buy_co_{co}", help=f"Edit {co}"):
                    st.session_state["editing_buy_co"] = co
                if b_del.button("🗑️", key=f"del_buy_co_{co}", help=f"Move {co} to Deleting Area"):
                    soft_delete_company(co, tx_type="BUY")
                    st.session_state.pop("editing_buy_co", None)
                    st.rerun()

        # Inline Edit Drawer
        if st.session_state.get("editing_buy_co") in summary["company_name"].values:
            edit_co = st.session_state["editing_buy_co"]
            with st.container(border=True):
                st.subheader(f"✏️ Edit Buy Entries — {edit_co}")
                co_rows = buys[buys["company_name"] == edit_co].sort_values("created_at", ascending=False)
                tx_map = {
                    f"ID {r['id']} | Qty: {r['qty']:g} | Price: ₹{r['price_per_stock']} | Total: ₹{r['total_amount']}": r
                    for _, r in co_rows.iterrows()
                }
                chosen = st.selectbox("Select Entry to Edit", list(tx_map.keys()), key="buy_inline_pick")
                r = tx_map[chosen]

                with st.form("inline_edit_buy_form"):
                    ec1, ec2 = st.columns(2)
                    e_company = ec1.text_input("Company Name", value=r["company_name"])
                    e_symbol = ec2.text_input("NSE Symbol", value=r["symbol"] or "")
                    ec3, ec4, ec5 = st.columns(3)
                    e_qty = ec3.number_input("Qty", min_value=0.01, step=1.0, value=float(r["qty"]))
                    e_price = ec4.number_input("Price per Stock (₹)", min_value=0.01, step=1.0, value=float(r["price_per_stock"]))
                    e_total = ec5.number_input("Total Amount Spent (₹)", min_value=0.01, step=1.0, value=float(r["total_amount"]))

                    fc1, fc2 = st.columns(2)
                    if fc1.form_submit_button("💾 Save Changes", use_container_width=True):
                        update_transaction(r["id"], e_company, e_symbol, "BUY", e_qty, e_price, e_total)
                        st.session_state.pop("editing_buy_co", None)
                        st.rerun()
                    if fc2.form_submit_button("Cancel", use_container_width=True):
                        st.session_state.pop("editing_buy_co", None)
                        st.rerun()

        st.divider()
        st.subheader("📜 Company Buy & Sell History")
        selected_co = st.selectbox("Select Company", summary["company_name"].tolist())

        co_buys = buys[buys["company_name"] == selected_co].sort_values("created_at")
        st.markdown(f"**Buying History for {selected_co}** (Oldest → Latest)")
        for idx, (_, r) in enumerate(co_buys.iterrows(), start=1):
            with st.container(border=True):
                hc1, hc2 = st.columns([6, 1])
                hc1.markdown(
                    f"**#{idx}** • 📅 `{str(r['created_at'])[:10]}` | Qty: **{r['qty']:g}** | "
                    f"Price: **₹{r['price_per_stock']:,.2f}** | Total Spent: **₹{r['total_amount']:,.2f}** | "
                    f"Brokerage: ₹{r['brokerage']:,.2f}"
                )
                if hc2.button("🗑️", key=f"del_buy_tx_{r['id']}", help="Move this entry to Deleting Area"):
                    soft_delete_transaction(r["id"])
                    st.rerun()

        co_sells = df[(df["company_name"] == selected_co) & (df["tx_type"] == "SELL")].sort_values("created_at")
        if not co_sells.empty:
            last_s = co_sells.iloc[-1]
            st.markdown(f"**Last Sell for {selected_co}**")
            with st.container(border=True):
                st.markdown(
                    f"<span class='badge-sell'>LAST SELL</span> • 📅 `{str(last_s['created_at'])[:10]}` | "
                    f"Qty: **{last_s['qty']:g}** | Sell Price: **₹{last_s['price_per_stock']:,.2f}** | "
                    f"Received: **₹{last_s['total_amount']:,.2f}** | Brokerage: ₹{last_s['brokerage']:,.2f}",
                    unsafe_allow_html=True,
                )

# ==========================================
# 2. SELLING MENU
# ==========================================
elif menu == "Selling":
    st.markdown("""
        <div class="brand-header" style="border-left-color: #EB5B3C;">
            <h1>💰 Selling Ledger</h1>
            <p>Record sold shares, net received amounts, and selling brokerage</p>
        </div>
    """, unsafe_allow_html=True)

    with st.expander("➕ Add New Sell Order", expanded=False):
        with st.form("sell_form", clear_on_submit=True):
            c1, c2 = st.columns(2)
            company = c1.text_input("Company Name (e.g., MEESHO, TCS)")
            symbol = c2.text_input("NSE Symbol (optional, e.g., TCS.NS)")
            c3, c4, c5 = st.columns(3)
            qty = c3.number_input("How Many Stocks Sold", min_value=0.01, step=1.0, value=1.0)
            sell_price = c4.number_input("Sell Price per Stock (₹)", min_value=0.01, step=1.0, value=100.0)
            total_got = c5.number_input("Total Amount Received (₹)", min_value=0.01, step=1.0, value=100.0)

            if st.form_submit_button("Save Sell Order", use_container_width=True):
                if not company.strip():
                    st.error("Please enter a company name.")
                else:
                    brokerage = round((qty * sell_price) - total_got, 2)
                    add_transaction(company, symbol, "SELL", qty, sell_price, total_got, brokerage)
                    st.success(f"Recorded sale of {qty:g} shares of {company.upper()} • Brokerage: ₹{brokerage:,.2f}")
                    st.rerun()

    sells = df[df["tx_type"] == "SELL"]
    if sells.empty:
        st.info("No selling records yet. Tap **➕ Add New Sell Order** above to record a sale.")
    else:
        # Top KPI Summary Strip
        k1, k2, k3, k4 = st.columns(4)
        render_kpi(k1, "Total Amount Received", f"₹{sells['total_amount'].sum():,.2f}")
        render_kpi(k2, "Total Shares Sold", f"{sells['qty'].sum():g}")
        render_kpi(k3, "Sell Brokerage", f"₹{sells['brokerage'].sum():,.2f}", is_negative=True)
        render_kpi(k4, "Companies Sold", f"{sells['company_name'].nunique()}")

        st.markdown("### 📋 Sold Stocks Summary")
        summary = sells.groupby("company_name", as_index=False).agg(
            Qty_Sold=("qty", "sum"),
            Total_Received=("total_amount", "sum"),
            Total_Brokerage=("brokerage", "sum"),
        )
        summary["Avg_Sell_Price"] = (summary["Total_Received"] / summary["Qty_Sold"]).round(2)

        for _, row in summary.iterrows():
            co = row["company_name"]
            with st.container(border=True):
                c1, c2, c3, c4, c5, c6 = st.columns([2.2, 1, 1.2, 1.4, 1.3, 1.2])
                c1.markdown(f"**{co}**  \n<span class='badge-sell'>SELL</span>", unsafe_allow_html=True)
                c2.markdown(f"**Qty Sold**  \n{row['Qty_Sold']:g}")
                c3.markdown(f"**Avg Sell**  \n₹{row['Avg_Sell_Price']:,.2f}")
                c4.markdown(f"**Received**  \n₹{row['Total_Received']:,.2f}")
                c5.markdown(f"**Brokerage**  \n₹{row['Total_Brokerage']:,.2f}")

                b_edit, b_del = c6.columns(2)
                if b_edit.button("✏️", key=f"edit_sell_co_{co}", help=f"Edit {co}"):
                    st.session_state["editing_sell_co"] = co
                if b_del.button("🗑️", key=f"del_sell_co_{co}", help=f"Move {co} to Deleting Area"):
                    soft_delete_company(co, tx_type="SELL")
                    st.session_state.pop("editing_sell_co", None)
                    st.rerun()

        if st.session_state.get("editing_sell_co") in summary["company_name"].values:
            edit_co = st.session_state["editing_sell_co"]
            with st.container(border=True):
                st.subheader(f"✏️ Edit Sell Entries — {edit_co}")
                co_rows = sells[sells["company_name"] == edit_co].sort_values("created_at", ascending=False)
                tx_map = {
                    f"ID {r['id']} | Qty: {r['qty']:g} | Price: ₹{r['price_per_stock']} | Received: ₹{r['total_amount']}": r
                    for _, r in co_rows.iterrows()
                }
                chosen = st.selectbox("Select Entry to Edit", list(tx_map.keys()), key="sell_inline_pick")
                r = tx_map[chosen]

                with st.form("inline_edit_sell_form"):
                    ec1, ec2 = st.columns(2)
                    e_company = ec1.text_input("Company Name", value=r["company_name"])
                    e_symbol = ec2.text_input("NSE Symbol", value=r["symbol"] or "")
                    ec3, ec4, ec5 = st.columns(3)
                    e_qty = ec3.number_input("Qty Sold", min_value=0.01, step=1.0, value=float(r["qty"]))
                    e_price = ec4.number_input("Sell Price per Stock (₹)", min_value=0.01, step=1.0, value=float(r["price_per_stock"]))
                    e_total = ec5.number_input("Total Amount Received (₹)", min_value=0.01, step=1.0, value=float(r["total_amount"]))

                    fc1, fc2 = st.columns(2)
                    if fc1.form_submit_button("💾 Save Changes", use_container_width=True):
                        update_transaction(r["id"], e_company, e_symbol, "SELL", e_qty, e_price, e_total)
                        st.session_state.pop("editing_sell_co", None)
                        st.rerun()
                    if fc2.form_submit_button("Cancel", use_container_width=True):
                        st.session_state.pop("editing_sell_co", None)
                        st.rerun()

        st.divider()
        st.subheader("📜 Company Sell & Last Buy History")
        selected_co = st.selectbox("Select Company", summary["company_name"].tolist())

        co_sells = sells[sells["company_name"] == selected_co].sort_values("created_at")
        st.markdown(f"**Selling History for {selected_co}** (Oldest → Latest)")
        for idx, (_, r) in enumerate(co_sells.iterrows(), start=1):
            with st.container(border=True):
                hc1, hc2 = st.columns([6, 1])
                hc1.markdown(
                    f"**#{idx}** • 📅 `{str(r['created_at'])[:10]}` | Qty: **{r['qty']:g}** | "
                    f"Sell Price: **₹{r['price_per_stock']:,.2f}** | Received: **₹{r['total_amount']:,.2f}** | "
                    f"Brokerage: ₹{r['brokerage']:,.2f}"
                )
                if hc2.button("🗑️", key=f"del_sell_tx_{r['id']}", help="Move this entry to Deleting Area"):
                    soft_delete_transaction(r["id"])
                    st.rerun()

        co_buys = df[(df["company_name"] == selected_co) & (df["tx_type"] == "BUY")].sort_values("created_at")
        if not co_buys.empty:
            last_b = co_buys.iloc[-1]
            st.markdown(f"**Last Buy for {selected_co}**")
            with st.container(border=True):
                st.markdown(
                    f"<span class='badge-buy'>LAST BUY</span> • 📅 `{str(last_b['created_at'])[:10]}` | "
                    f"Qty: **{last_b['qty']:g}** | Price: **₹{last_b['price_per_stock']:,.2f}** | "
                    f"Spent: **₹{last_b['total_amount']:,.2f}** | Brokerage: ₹{last_b['brokerage']:,.2f}",
                    unsafe_allow_html=True,
                )

# ==========================================
# 3. REVIEW STOCK MENU
# ==========================================
elif menu == "Review Stock":
    st.markdown("""
        <div class="brand-header">
            <h1>📊 Review Stock Performance</h1>
            <p>Live P&L, realized profits from past sells, and 1M / 3M / 6M / 1Y / Overall ranges</p>
        </div>
    """, unsafe_allow_html=True)

    if df.empty:
        st.info("Add some stocks in the Buying menu first to review them here.")
    else:
        companies = sorted(df["company_name"].unique().tolist())
        c_sel, c_sym = st.columns([2, 1])
        selected_co = c_sel.selectbox("Select Company to Review", companies)

        co_df = df[df["company_name"] == selected_co]
        buys = co_df[co_df["tx_type"] == "BUY"]
        sells = co_df[co_df["tx_type"] == "SELL"]

        total_bought_qty = buys["qty"].sum()
        total_bought_amt = buys["total_amount"].sum()
        avg_buy_price = (total_bought_amt / total_bought_qty) if total_bought_qty > 0 else 0.0

        total_sold_qty = sells["qty"].sum()
        total_sold_amt = sells["total_amount"].sum()

        remaining_qty = max(total_bought_qty - total_sold_qty, 0.0)
        invested_remaining = remaining_qty * avg_buy_price
        realized_profit = total_sold_amt - (total_sold_qty * avg_buy_price) if total_sold_qty > 0 else 0.0

        saved_symbols = [s for s in co_df["symbol"].dropna().unique() if str(s).strip()]
        default_sym = saved_symbols[-1] if saved_symbols else selected_co
        sym_input = c_sym.text_input("NSE/BSE Symbol", value=default_sym)

        stats = fetch_stock_stats(sym_input)

        k1, k2, k3, k4 = st.columns(4)
        render_kpi(k1, "Remaining Qty", f"{remaining_qty:g}", f"Invested: ₹{invested_remaining:,.2f}")
        render_kpi(k2, "Avg Buy Price", f"₹{avg_buy_price:,.2f}")
        render_kpi(k3, "Past Sold Qty", f"{total_sold_qty:g}", f"Sold Val: ₹{total_sold_amt:,.2f}")
        render_kpi(
            k4,
            "Realized Profit (Past Sells)",
            f"₹{realized_profit:,.2f}",
            "From completed sells",
            is_negative=(realized_profit < 0),
        )

        if stats:
            current_price = stats["current"]
            current_val = remaining_qty * current_price
            unrealized_pnl = current_val - invested_remaining
            pnl_pct = (unrealized_pnl / invested_remaining * 100) if invested_remaining > 0 else 0.0

            st.markdown("### ⚡ Live Market Valuation")
            m1, m2, m3 = st.columns(3)
            render_kpi(m1, f"Live Price ({stats['symbol']})", f"₹{current_price:,.2f}")
            render_kpi(m2, "Current Holding Value", f"₹{current_val:,.2f}")
            render_kpi(
                m3,
                "Current Gain / Loss",
                f"₹{unrealized_pnl:,.2f}",
                f"{pnl_pct:+.2f}% return",
                is_negative=(unrealized_pnl < 0),
            )

            st.markdown("### 📈 Price Range Performance")
            for label in ["1M", "3M", "6M", "1Y", "Overall"]:
                low, high = stats[label]
                if low is not None and high is not None:
                    render_range_bar(label, low, high, current_price)
        else:
            st.warning("Could not fetch live market data. Enter the exact NSE ticker above (e.g., `TCS.NS` or `RELIANCE.NS`).")

# ==========================================
# 4. SEARCH MENU
# ==========================================
elif menu == "Search":
    st.markdown("""
        <div class="brand-header">
            <h1>🔍 Market Stock Search</h1>
            <p>Check live price and 1M, 3M, 6M, 1Y & Overall highs and lows for any stock</p>
        </div>
    """, unsafe_allow_html=True)

    c_in, c_btn = st.columns([4, 1])
    query = c_in.text_input(
        "Enter NSE/BSE Symbol or Company Name",
        label_visibility="collapsed",
        placeholder="Type symbol or company e.g. TCS.NS, RELIANCE.NS, INFY...",
    )
    search_clicked = c_btn.button("Search", use_container_width=True, type="primary")

    if search_clicked and query.strip():
        with st.spinner("Fetching live market data..."):
            stats = fetch_stock_stats(query)
        if stats:
            k1, k2, k3 = st.columns(3)
            ov_low, ov_high = stats["Overall"]
            render_kpi(k1, f"Current Price ({stats['symbol']})", f"₹{stats['current']:,.2f}")
            render_kpi(k2, "All-Time High", f"₹{ov_high:,.2f}" if ov_high else "N/A")
            render_kpi(k3, "All-Time Low", f"₹{ov_low:,.2f}" if ov_low else "N/A", is_negative=True)

            st.markdown("### 📊 Timeframe High & Low Ranges")
            for label in ["1M", "3M", "6M", "1Y", "Overall"]:
                low, high = stats[label]
                if low is not None and high is not None:
                    render_range_bar(label, low, high, stats["current"])
        else:
            st.error("Stock not found. Try adding `.NS` for NSE stocks (example: `SBIN.NS`).")

# ==========================================
# 5. DELETING AREA (DELETED DATA STORE)
# ==========================================
elif menu == "Deleting Area":
    st.markdown("""
        <div class="brand-header" style="border-left-color: #EB5B3C;">
            <h1>🗑️ Deleting Area (Recycle Bin)</h1>
            <p>All deleted entries are stored safely here — restore anytime or wipe permanently</p>
        </div>
    """, unsafe_allow_html=True)

    trash_df = load_transactions(deleted_only=True)

    if trash_df.empty:
        st.info("Deleting Area is empty. Any stock or entry you delete from Buying or Selling will appear here.")
    else:
        for _, row in trash_df.sort_values("created_at", ascending=False).iterrows():
            badge = "<span class='badge-buy'>BUY</span>" if row["tx_type"] == "BUY" else "<span class='badge-sell'>SELL</span>"
            with st.container(border=True):
                c1, c2, c3 = st.columns([5, 1.2, 1.2])
                c1.markdown(
                    f"{badge} &nbsp; **{row['company_name']}** • Qty: **{row['qty']:g}** | "
                    f"Price: **₹{row['price_per_stock']:,.2f}** | Total: **₹{row['total_amount']:,.2f}**",
                    unsafe_allow_html=True,
                )
                if c2.button("♻️ Restore", key=f"res_{row['id']}", use_container_width=True):
                    restore_transaction(row["id"])
                    st.rerun()
                if c3.button("💣 Delete", key=f"perm_{row['id']}", use_container_width=True):
                    permanent_delete_transaction(row["id"])
                    st.rerun()

        st.divider()
        confirm_all = st.checkbox("I confirm I want to permanently empty the entire Deleting Area")
        if st.button("💣 Empty Deleting Area Permanently", disabled=not confirm_all):
            permanent_delete_all_trash()
            st.rerun()