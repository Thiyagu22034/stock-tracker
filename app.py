from collections import deque
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import html
import re
import secrets
import time
import requests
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

    /* New High Breakout Alert Banner */
    .high-alert-banner {
        background: linear-gradient(135deg, rgba(0, 208, 156, 0.18), rgba(15, 23, 42, 0.92));
        border: 1.5px solid #00D09C;
        border-left: 6px solid #00D09C;
        border-radius: 12px;
        padding: 14px 18px;
        margin: 12px 0 16px 0;
        color: #ffffff;
    }
    .high-alert-banner h4 {
        margin: 0 0 6px 0;
        color: #00D09C;
        font-size: 1.05rem;
    }
    .high-alert-banner p {
        margin: 0;
        font-size: 0.9rem;
        color: #e2e8f0;
    }

    /* Low-High Visual Range Bar */
    .range-box {
        background: var(--secondary-background-color);
        border: 1px solid rgba(148, 163, 184, 0.2);
        border-radius: 12px;
        padding: 12px 16px;
        margin-bottom: 10px;
    }
    .range-box.new-high {
        border: 1.5px solid #00D09C;
        box-shadow: 0 0 10px rgba(0, 208, 156, 0.2);
    }
    .badge-new-high {
        background-color: #00D09C;
        color: #0f172a;
        padding: 2px 8px;
        border-radius: 999px;
        font-size: 0.7rem;
        font-weight: 800;
        margin-left: 6px;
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
# SUPABASE CONNECTION
# ==========================================
@st.cache_resource
def init_connection() -> Client:
    url = st.secrets["SUPABASE_URL"]
    key = st.secrets["SUPABASE_KEY"]
    return create_client(url, key)

supabase = init_connection()

# ==========================================
# TELEGRAM BOT & CALLMEBOT VOICE CALL HELPERS
# ==========================================
def _get_telegram_creds():
    try:
        token = str(st.secrets.get("TELEGRAM_BOT_TOKEN", "")).strip()
        chat_id = str(st.secrets.get("TELEGRAM_CHAT_ID", "")).strip()
        return token, chat_id
    except Exception:
        return "", ""

def _get_callmebot_user():
    try:
        return str(
            st.secrets.get("CALLMEBOT_USER", st.secrets.get("TELEGRAM_USERNAME", ""))
        ).strip()
    except Exception:
        return ""

def send_telegram_message(html_text: str):
    token, chat_id = _get_telegram_creds()
    if not token or not chat_id:
        return False, "Missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID in Streamlit Secrets."
    try:
        resp = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={
                "chat_id": chat_id,
                "text": html_text,
                "parse_mode": "HTML",
            },
            timeout=8,
        )
        data = resp.json()
        if resp.ok and data.get("ok"):
            return True, "Telegram text alert sent."
        return False, data.get("description", f"HTTP {resp.status_code}")
    except Exception as e:
        return False, str(e)

def send_callmebot_voice_call(spoken_text: str):
    cb_user = _get_callmebot_user()
    if not cb_user:
        return False, "Missing CALLMEBOT_USER in Streamlit Secrets."
    clean_text = spoken_text.strip()[:255]
    last_err = "Unknown error"

    for attempt in range(3):
        try:
            resp = requests.get(
                "http://api.callmebot.com/start.php",
                params={
                    "user": cb_user,
                    "text": clean_text,
                    "lang": "en-IN-Standard-A",
                    "rpt": 2,
                    "cc": "no",
                },
                timeout=15,
            )
            body = resp.text or ""
            if resp.ok and "FLOOD" not in body and "Error:" not in body:
                return True, "CallMeBot voice call triggered."
            last_err = "CallMeBot busy (FLOOD) — retrying..." if "FLOOD" in body else body[:140]
        except Exception as e:
            last_err = str(e)

        if attempt < 2:
            time.sleep(4)

    return False, last_err

def notify_new_high(symbol: str, old_high: float, new_high: float, timeframes: list[str]):
    safe_sym = html.escape(symbol)
    tf_str = html.escape(", ".join(timeframes))
    diff = round(new_high - old_high, 2)
    diff_pct = round((diff / old_high) * 100, 2) if old_high > 0 else 0.0

    # 1. Formatted Telegram Bot message
    msg = (
        f"🚀 <b>NEW HIGH ALERT: {safe_sym}</b>\n\n"
        f"📈 <b>New Live High:</b> ₹{new_high:,.2f}\n"
        f"⏮️ <b>Old High:</b> ₹{old_high:,.2f}\n"
        f"🔥 <b>Gain:</b> +₹{diff:,.2f} (+{diff_pct:.2f}%)\n"
        f"⏱️ <b>Broken:</b> {tf_str}\n"
        f"✅ High value updated automatically."
    )
    send_telegram_message(msg)

    # 2. Live Telegram Voice Call via CallMeBot
    spoken_sym = symbol.replace(".NS", "").replace(".BO", "")
    spoken_text = (
        f"Stock alert! {spoken_sym} crossed its previous high of {old_high} rupees. "
        f"New live high is {new_high} rupees."
    )
    send_callmebot_voice_call(spoken_text)

# ==========================================
# AUTHENTICATION: ADMIN (NO LIMIT) & USER (2 HOURS)
# ==========================================
USER_VALID_HOURS = 2
IST_TZ = timezone(timedelta(hours=5, minutes=30))

SECURITY_QUESTIONS = [
    "What is your favourite stock or company?",
    "What is your birthplace / hometown?",
    "What is your pet's or best friend's name?",
    "What is your favourite movie?",
]

def _hash_secret(plain_text: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", plain_text.encode("utf-8"), salt.encode("utf-8"), 200_000
    ).hex()
    return f"{salt}${digest}"

def _verify_secret(plain_text: str, stored_hash: str) -> bool:
    try:
        salt, digest = stored_hash.split("$", 1)
    except (ValueError, AttributeError):
        return False
    check = hashlib.pbkdf2_hmac(
        "sha256", plain_text.encode("utf-8"), salt.encode("utf-8"), 200_000
    ).hex()
    return hmac.compare_digest(check, digest)

def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

def _parse_utc(ts):
    if not ts:
        return None
    dt = pd.to_datetime(ts, utc=True, errors="coerce")
    return None if pd.isna(dt) else dt.to_pydatetime()

def has_admin_account() -> bool:
    res = supabase.table("app_users").select("id").eq("role", "admin").limit(1).execute()
    return bool(res.data)

def get_user(username: str):
    uname = username.strip().lower()
    if not uname:
        return None
    res = supabase.table("app_users").select("*").eq("username", uname).limit(1).execute()
    return res.data[0] if res.data else None

def register_admin(username: str, password: str, sec_question: str, sec_answer: str):
    if has_admin_account():
        return False, "Admin account already exists. Please log in."
    uname = username.strip().lower()
    if len(uname) < 3 or " " in uname:
        return False, "Admin Login ID must be at least 3 characters with no spaces."
    if len(password) < 6:
        return False, "Password must be at least 6 characters."
    if not sec_answer.strip():
        return False, "Please enter a security answer for Forgot Password."

    supabase.table("app_users").insert({
        "username": uname,
        "password_hash": _hash_secret(password),
        "role": "admin",
        "can_edit": True,
        "security_question": sec_question,
        "security_answer_hash": _hash_secret(sec_answer.strip().lower()),
        "account_expires_at": None,
        "session_expires_at": None,
    }).execute()
    return True, uname

def create_temp_user(username: str, password: str, can_edit: bool = False):
    uname = username.strip().lower()
    if len(uname) < 3 or " " in uname:
        return False, "Username must be at least 3 characters with no spaces.", None
    if len(password) < 4:
        return False, "User password must be at least 4 characters.", None

    existing = get_user(uname)
    expires_dt = datetime.now(timezone.utc) + timedelta(hours=USER_VALID_HOURS)

    if existing:
        if existing.get("role") == "admin":
            return False, "Cannot overwrite the Admin Login ID. Choose a different username.", None
        supabase.table("app_users").update({
            "password_hash": _hash_secret(password),
            "role": "user",
            "can_edit": bool(can_edit),
            "account_expires_at": expires_dt.isoformat(),
            "session_token_hash": None,
            "session_expires_at": None,
        }).eq("username", uname).execute()
        return True, f"Updated user `{uname}` with a fresh 2-hour login window.", expires_dt

    supabase.table("app_users").insert({
        "username": uname,
        "password_hash": _hash_secret(password),
        "role": "user",
        "can_edit": bool(can_edit),
        "security_question": "",
        "security_answer_hash": "",
        "account_expires_at": expires_dt.isoformat(),
        "session_token_hash": None,
        "session_expires_at": None,
    }).execute()
    return True, f"Created 2-hour user `{uname}`.", expires_dt

def list_temp_users():
    res = (
        supabase.table("app_users")
        .select("id, username, can_edit, account_expires_at, created_at")
        .eq("role", "user")
        .order("created_at", desc=True)
        .execute()
    )
    return res.data or []

def delete_temp_user(username: str):
    supabase.table("app_users").delete().eq("username", username).eq("role", "user").execute()

def clear_expired_temp_users():
    now_iso = datetime.now(timezone.utc).isoformat()
    supabase.table("app_users").delete().eq("role", "user").lte("account_expires_at", now_iso).execute()

def authenticate_user(username: str, password: str):
    user = get_user(username)
    if not user:
        return False, "Login ID not found.", None
    if not _verify_secret(password, user["password_hash"]):
        return False, "Incorrect password.", None

    role = user.get("role") or "admin"
    if role == "user":
        acc_exp = _parse_utc(user.get("account_expires_at"))
        if not acc_exp or acc_exp <= datetime.now(timezone.utc):
            clear_persistent_session(user["username"])
            return False, "This 2-hour User login has expired. Ask the Admin to create a new login.", None

    return True, "OK", user

def create_persistent_session(user_row: dict) -> str:
    raw_token = secrets.token_urlsafe(32)
    role = user_row.get("role") or "admin"
    sess_exp = None if role == "admin" else user_row.get("account_expires_at")
    supabase.table("app_users").update({
        "session_token_hash": _hash_token(raw_token),
        "session_expires_at": sess_exp,
    }).eq("username", user_row["username"]).execute()
    return raw_token

def verify_persistent_session(raw_token: str):
    if not raw_token:
        return None
    token_hash = _hash_token(raw_token)
    res = (
        supabase.table("app_users")
        .select("username, role, can_edit, account_expires_at, session_expires_at")
        .eq("session_token_hash", token_hash)
        .limit(1)
        .execute()
    )
    if not res.data:
        return None
    user = res.data[0]
    role = user.get("role") or "admin"

    if role == "user":
        acc_exp = _parse_utc(user.get("account_expires_at"))
        if not acc_exp or acc_exp <= datetime.now(timezone.utc):
            clear_persistent_session(user["username"])
            return None

    return user

def clear_persistent_session(username: str):
    supabase.table("app_users").update({
        "session_token_hash": None,
        "session_expires_at": None,
    }).eq("username", username).execute()

def reset_admin_password(username: str, sec_answer: str, new_password: str):
    user = get_user(username)
    if not user or (user.get("role") or "admin") != "admin":
        return False, "Admin Login ID not found. (Temporary users must ask Admin for a new login.)"
    if len(new_password) < 6:
        return False, "New password must be at least 6 characters."
    if not _verify_secret(sec_answer.strip().lower(), user.get("security_answer_hash") or ""):
        return False, "Incorrect security answer."

    supabase.table("app_users").update({
        "password_hash": _hash_secret(new_password),
        "session_token_hash": None,
        "session_expires_at": None,
    }).eq("username", user["username"]).execute()
    return True, "Admin password updated! Switch to the Login tab to sign in."

def render_auth_screen():
    admin_exists = has_admin_account()
    _, center, _ = st.columns([1, 1.5, 1])
    with center:
        st.markdown("""
            <div class="brand-header" style="text-align:center;">
                <h1>📈 GrowwStyle Stock Tracker</h1>
                <p>Admin Login (No Time Limit) • User Login (2-Hour Access)</p>
            </div>
        """, unsafe_allow_html=True)

        expired_notice = st.session_state.pop("session_expired_msg", None)
        if expired_notice:
            st.warning(expired_notice)

        if not admin_exists:
            st.info("First-time setup: Create your **Admin** Login ID & Password. Only Admin can create 2-hour User logins later.")
            with st.form("admin_setup_form"):
                new_id = st.text_input("Admin Login ID (Username)", placeholder="Min 3 chars, no spaces")
                new_pw = st.text_input("Admin Password", type="password", placeholder="Min 6 characters")
                confirm_pw = st.text_input("Confirm Admin Password", type="password")
                sec_q = st.selectbox("Security Question (for Forgot Password)", SECURITY_QUESTIONS)
                sec_a = st.text_input("Security Answer", placeholder="Remember this to reset Admin password")
                keep_logged_in = st.checkbox("Keep Admin logged in (No time limit)", value=True)

                if st.form_submit_button("Create Admin Account & Login", use_container_width=True):
                    if new_pw != confirm_pw:
                        st.error("Passwords do not match.")
                    else:
                        ok, res_msg = register_admin(new_id, new_pw, sec_q, sec_a)
                        if ok:
                            user_row = get_user(res_msg)
                            st.session_state["logged_in_user"] = user_row["username"]
                            st.session_state["user_role"] = "admin"
                            st.session_state["can_edit"] = True
                            st.session_state["login_expires_at"] = None
                            if keep_logged_in:
                                st.query_params["sid"] = create_persistent_session(user_row)
                            st.rerun()
                        else:
                            st.error(res_msg)
            return

        tab_login, tab_forgot = st.tabs(["🔐 Login (Admin / User)", "🔑 Admin Forgot Password"])

        with tab_login:
            with st.form("login_form"):
                login_id = st.text_input("Login ID (Username)", placeholder="Admin or User Login ID")
                password = st.text_input("Password", type="password", placeholder="Enter password")
                keep_logged_in = st.checkbox("Stay logged in (Admin: unlimited • User: within 2-hr window)", value=True)
                if st.form_submit_button("Login", use_container_width=True):
                    ok, msg, user_row = authenticate_user(login_id, password)
                    if ok:
                        role = user_row.get("role") or "admin"
                        st.session_state["logged_in_user"] = user_row["username"]
                        st.session_state["user_role"] = role
                        st.session_state["can_edit"] = True if role == "admin" else bool(user_row.get("can_edit", False))
                        st.session_state["login_expires_at"] = None if role == "admin" else _parse_utc(user_row.get("account_expires_at"))

                        if keep_logged_in:
                            st.query_params["sid"] = create_persistent_session(user_row)
                        else:
                            st.query_params.pop("sid", None)
                        st.rerun()
                    else:
                        st.error(msg)

        with tab_forgot:
            st.caption("Password recovery is for the **Admin** account. If a temporary User login expired, ask the Admin to create a new one.")
            with st.form("find_admin_form"):
                fp_id = st.text_input("Enter Admin Login ID", placeholder="Admin username")
                if st.form_submit_button("Find Admin Account", use_container_width=True):
                    found = get_user(fp_id)
                    if found and (found.get("role") or "admin") == "admin":
                        st.session_state["fp_admin"] = {
                            "username": found["username"],
                            "question": found.get("security_question") or "",
                        }
                    else:
                        st.session_state.pop("fp_admin", None)
                        st.error("Admin Login ID not found.")

            if "fp_admin" in st.session_state:
                fp_info = st.session_state["fp_admin"]
                st.info(f"**Security Question for `{fp_info['username']}`:**  \n{fp_info['question']}")
                with st.form("reset_admin_pw_form"):
                    ans = st.text_input("Your Security Answer")
                    new_pw = st.text_input("New Admin Password", type="password", placeholder="Min 6 characters")
                    confirm_pw = st.text_input("Confirm New Password", type="password")
                    if st.form_submit_button("Reset Admin Password", use_container_width=True):
                        if new_pw != confirm_pw:
                            st.error("Passwords do not match.")
                        else:
                            ok, msg = reset_admin_password(fp_info["username"], ans, new_pw)
                            if ok:
                                st.session_state.pop("fp_admin", None)
                                st.success(msg)
                            else:
                                st.error(msg)

# Enforce strict 2-hour expiry & instant Admin revocation for User sessions
if "logged_in_user" in st.session_state and st.session_state.get("user_role") == "user":
    live_user = get_user(st.session_state["logged_in_user"])
    live_exp = _parse_utc(live_user.get("account_expires_at")) if live_user else None
    if not live_user or not live_exp or datetime.now(timezone.utc) >= live_exp:
        if live_user:
            clear_persistent_session(live_user["username"])
        st.query_params.pop("sid", None)
        st.session_state.clear()
        st.session_state["session_expired_msg"] = "Your 2-hour User login has expired or was revoked. Ask the Admin to create a new login."
    else:
        st.session_state["login_expires_at"] = live_exp
        st.session_state["can_edit"] = bool(live_user.get("can_edit", False))

# Auto-login via persistent URL token (?sid=...)
if "logged_in_user" not in st.session_state:
    sid = st.query_params.get("sid")
    if sid:
        user_row = verify_persistent_session(sid)
        if user_row:
            role = user_row.get("role") or "admin"
            st.session_state["logged_in_user"] = user_row["username"]
            st.session_state["user_role"] = role
            st.session_state["can_edit"] = True if role == "admin" else bool(user_row.get("can_edit", False))
            st.session_state["login_expires_at"] = None if role == "admin" else _parse_utc(user_row.get("account_expires_at"))
        else:
            st.query_params.pop("sid", None)
            st.session_state["session_expired_msg"] = "Session expired or revoked. Please log in again."

if "logged_in_user" not in st.session_state:
    render_auth_screen()
    st.stop()

current_user = st.session_state["logged_in_user"]
user_role = st.session_state["user_role"]
is_admin = (user_role == "admin")
can_edit = is_admin or bool(st.session_state.get("can_edit", False))

# ==========================================
# TRANSACTION HELPERS (ALL YOUR EXISTING STOCKS)
# ==========================================
def format_ist_date(ts) -> str:
    if pd.isna(ts):
        return "N/A"
    return ts.strftime("%Y-%m-%d")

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
    df["created_at"] = pd.to_datetime(df["created_at"], utc=True, errors="coerce").dt.tz_convert("Asia/Kolkata")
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
# FIFO POSITION & PROFIT ENGINE
# ==========================================
def compute_positions(df: pd.DataFrame):
    """FIFO engine: calculates active balance per stock and realized profit per sell."""
    active_holdings = []
    sell_summary = []
    sell_tx_metrics = {}
    company_stats = {}

    if df.empty:
        return active_holdings, sell_summary, sell_tx_metrics, company_stats

    for co, grp in df.sort_values(["created_at", "id"]).groupby("company_name"):
        lots = deque()
        total_bought_qty = 0.0
        total_sold_qty = 0.0
        total_sold_amt = 0.0
        total_sell_brok = 0.0
        total_cost_of_sold = 0.0
        realized_profit = 0.0

        for _, tx in grp.iterrows():
            q = float(tx["qty"])
            amt = float(tx["total_amount"])
            brok = float(tx["brokerage"])

            if tx["tx_type"] == "BUY" and q > 0:
                total_bought_qty += q
                lots.append([q, amt / q, brok / q])

            elif tx["tx_type"] == "SELL" and q > 0:
                to_match = q
                matched_cost = 0.0

                while to_match > 1e-9 and lots:
                    lot_q, unit_cost, _ = lots[0]
                    take = min(to_match, lot_q)
                    matched_cost += take * unit_cost
                    lots[0][0] -= take
                    to_match -= take
                    if lots[0][0] <= 1e-9:
                        lots.popleft()

                tx_profit = amt - matched_cost
                tx_pct = (tx_profit / matched_cost * 100) if matched_cost > 0 else 0.0

                sell_tx_metrics[tx["id"]] = {
                    "buy_cost": round(matched_cost, 2),
                    "profit": round(tx_profit, 2),
                    "pnl_pct": round(tx_pct, 2),
                }

                total_sold_qty += q
                total_sold_amt += amt
                total_sell_brok += brok
                total_cost_of_sold += matched_cost
                realized_profit += tx_profit

        rem_qty = sum(l[0] for l in lots)
        rem_invested = sum(l[0] * l[1] for l in lots)
        rem_brok = sum(l[0] * l[2] for l in lots)
        avg_buy = (rem_invested / rem_qty) if rem_qty > 1e-6 else 0.0

        company_stats[co] = {
            "total_bought_qty": round(total_bought_qty, 4),
            "total_sold_qty": round(total_sold_qty, 4),
            "remaining_qty": round(rem_qty, 4),
            "invested_remaining": round(rem_invested, 2),
            "avg_buy_price": round(avg_buy, 2),
            "total_sold_amt": round(total_sold_amt, 2),
            "cost_of_sold": round(total_cost_of_sold, 2),
            "realized_profit": round(realized_profit, 2),
        }

        if rem_qty > 1e-6:
            active_holdings.append({
                "company_name": co,
                "Bought_Qty": round(total_bought_qty, 4),
                "Sold_Qty": round(total_sold_qty, 4),
                "Balance_Qty": round(rem_qty, 4),
                "Avg_Buy": round(avg_buy, 2),
                "Active_Invested": round(rem_invested, 2),
                "Active_Brokerage": round(rem_brok, 2),
            })

        if total_sold_qty > 1e-6:
            sell_pct = (realized_profit / total_cost_of_sold * 100) if total_cost_of_sold > 0 else 0.0
            sell_summary.append({
                "company_name": co,
                "Qty_Sold": round(total_sold_qty, 4),
                "Avg_Buy_Price": round(total_cost_of_sold / total_sold_qty, 2),
                "Avg_Sell_Price": round(total_sold_amt / total_sold_qty, 2),
                "Buy_Cost": round(total_cost_of_sold, 2),
                "Total_Received": round(total_sold_amt, 2),
                "Total_Brokerage": round(total_sell_brok, 2),
                "Profit": round(realized_profit, 2),
                "Profit_Pct": round(sell_pct, 2),
            })

    return active_holdings, sell_summary, sell_tx_metrics, company_stats

# ==========================================
# MARKET DATA + NEW HIGH TRACKER & ALERTS
# ==========================================
@st.cache_data(ttl=300, show_spinner=False)
def _cached_yf_history(ticker_symbol: str):
    ticker = yf.Ticker(ticker_symbol)
    for period in ["max", "5y", "1y"]:
        hist = ticker.history(period=period)
        if not hist.empty:
            return hist
    return pd.DataFrame()

@st.cache_data(ttl=60, show_spinner=False)
def _cached_live_price(ticker_symbol: str):
    try:
        fi = yf.Ticker(ticker_symbol).fast_info
        lp = fi.get("last_price") if hasattr(fi, "get") else getattr(fi, "last_price", None)
        if lp is not None and float(lp) > 0:
            return round(float(lp), 2)
    except Exception:
        pass
    return None

@st.cache_data(ttl=3600, show_spinner=False)
def resolve_indian_ticker(query: str) -> str:
    q = query.strip().upper()
    if q.endswith(".NS") or q.endswith(".BO"):
        return q

    cleaned = re.sub(r"[^A-Z0-9\s]", " ", q)
    words = [w for w in cleaned.split() if w not in {"LTD", "LIMITED", "MART", "INDIA", "IND"}]

    search_terms = list(dict.fromkeys([
        cleaned.strip(),
        " ".join(words[:2]),
        words[0] if words else "",
    ]))

    for term in search_terms:
        if len(term) < 3:
            continue
        try:
            search = yf.Search(term, max_results=8)
            quotes = getattr(search, "quotes", None) or []
            for suffix in (".NS", ".BO"):
                for item in quotes:
                    sym = item.get("symbol", "")
                    if sym.endswith(suffix):
                        return sym
        except Exception:
            continue

    base = words[0] if words else re.sub(r"[^A-Z0-9]", "", q)
    return f"{base}.NS"

def _get_saved_highs(symbol: str):
    try:
        res = (
            supabase.table("stock_high_tracker")
            .select("*")
            .eq("symbol", symbol)
            .limit(1)
            .execute()
        )
        return res.data[0] if res.data else None
    except Exception:
        return None

def _save_tracked_highs(symbol: str, highs: dict):
    try:
        supabase.table("stock_high_tracker").upsert({
            "symbol": symbol,
            "high_1m": highs.get("1M"),
            "high_3m": highs.get("3M"),
            "high_6m": highs.get("6M"),
            "high_1y": highs.get("1Y"),
            "high_overall": highs.get("Overall"),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }, on_conflict="symbol").execute()
    except Exception:
        pass

def fetch_stock_stats(symbol: str):
    if not symbol or not symbol.strip():
        return None

    raw = symbol.strip().upper()
    if raw.endswith(".NS") or raw.endswith(".BO"):
        candidates = [raw]
    else:
        resolved = resolve_indian_ticker(raw)
        clean_words = re.sub(r"[^A-Z0-9]", " ", raw).split()
        first_word = clean_words[0] if clean_words else ""
        compact = re.sub(r"[^A-Z0-9]", "", raw)
        candidates = [resolved]
        if first_word:
            candidates.extend([f"{first_word}.NS", f"{first_word}.BO"])
        if compact:
            candidates.extend([f"{compact}.NS", f"{compact}.BO", compact])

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

    live_p = _cached_live_price(used_symbol)
    current_price = live_p if live_p is not None else round(float(hist_max["Close"].iloc[-1]), 2)

    today_ist = datetime.now(IST_TZ).date()
    last_ts = pd.Timestamp(hist_max.index[-1])
    last_bar_date = last_ts.date() if last_ts.tzinfo is None else last_ts.tz_convert("Asia/Kolkata").date()
    is_today_bar = (last_bar_date == today_ist)

    saved = _get_saved_highs(used_symbol)
    saved_updated_today = False
    if saved and saved.get("updated_at"):
        saved_dt = _parse_utc(saved["updated_at"])
        saved_updated_today = bool(saved_dt and saved_dt.astimezone(IST_TZ).date() == today_ist)

    now = hist_max.index[-1]
    slices = {
        "1M": hist_max[hist_max.index >= now - pd.DateOffset(months=1)],
        "3M": hist_max[hist_max.index >= now - pd.DateOffset(months=3)],
        "6M": hist_max[hist_max.index >= now - pd.DateOffset(months=6)],
        "1Y": hist_max[hist_max.index >= now - pd.DateOffset(years=1)],
        "Overall": hist_max,
    }
    col_map = {
        "1M": "high_1m",
        "3M": "high_3m",
        "6M": "high_6m",
        "1Y": "high_1y",
        "Overall": "high_overall",
    }

    result = {
        "symbol": used_symbol,
        "current": current_price,
        "alerts": [],
        "prev_highs": {},
    }
    new_highs_to_save = {}
    need_db_update = (saved is None)

    for label, df_slice in slices.items():
        if df_slice.empty:
            result[label] = (None, None)
            continue

        low_val = round(float(df_slice["Low"].min()), 2)
        candle_high = round(float(df_slice["High"].max()), 2)

        if is_today_bar and len(df_slice) > 1:
            hist_prev_high = round(float(df_slice.iloc[:-1]["High"].max()), 2)
        else:
            hist_prev_high = candle_high

        saved_h = None
        if saved and saved.get(col_map[label]) is not None:
            if label == "Overall" or saved_updated_today:
                saved_h = round(float(saved[col_map[label]]), 2)

        baseline_high = max(hist_prev_high, saved_h) if saved_h is not None else hist_prev_high

        if current_price > baseline_high:
            updated_high = round(max(current_price, candle_high), 2)
            diff = round(updated_high - baseline_high, 2)
            diff_pct = round((diff / baseline_high) * 100, 2) if baseline_high > 0 else 0.0

            result[label] = (low_val, updated_high)
            result["prev_highs"][label] = baseline_high
            result["alerts"].append({
                "timeframe": label,
                "old_high": baseline_high,
                "new_high": updated_high,
                "diff": diff,
                "diff_pct": diff_pct,
            })
            new_highs_to_save[label] = updated_high
            need_db_update = True
        else:
            final_high = round(max(baseline_high, candle_high), 2)
            result[label] = (low_val, final_high)
            new_highs_to_save[label] = final_high
            if saved_h is None or final_high > saved_h:
                need_db_update = True

    cache_key = f"high_alert_{used_symbol}"
    if result["alerts"]:
        st.session_state[cache_key] = {
            "alerts": result["alerts"],
            "prev_highs": result["prev_highs"],
        }
        _save_tracked_highs(used_symbol, new_highs_to_save)
        top = result["alerts"][-1]
        notify_new_high(
            used_symbol,
            top["old_high"],
            top["new_high"],
            [a["timeframe"] for a in result["alerts"]],
        )
    else:
        if need_db_update:
            _save_tracked_highs(used_symbol, new_highs_to_save)
        cached_alert = st.session_state.get(cache_key)
        if cached_alert:
            result["alerts"] = cached_alert["alerts"]
            result["prev_highs"] = cached_alert["prev_highs"]

    return result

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

def render_high_alert(stats: dict):
    alerts = stats.get("alerts") or []
    if not alerts:
        return

    tf_list = ", ".join(a["timeframe"] for a in alerts)
    top = alerts[-1]

    toast_key = f"toasted_{stats['symbol']}_{top['new_high']}"
    if not st.session_state.get(toast_key):
        st.toast(
            f"🚀 {stats['symbol']} hit a NEW {top['timeframe']} High: ₹{top['new_high']:,.2f} (was ₹{top['old_high']:,.2f})",
            icon="🔥",
        )
        st.session_state[toast_key] = True

    st.markdown(f"""
        <div class="high-alert-banner">
            <h4>🚀 NEW HIGH ALERT — {stats['symbol']}</h4>
            <p>
                Live price <b>₹{stats['current']:,.2f}</b> crossed the previous high of
                <b>₹{top['old_high']:,.2f}</b>
                (<span class="green-text"><b>+₹{top['diff']:,.2f} / +{top['diff_pct']:.2f}%</b></span>)
                in <b>{tf_list}</b>.<br>
                High value updated to <b>₹{top['new_high']:,.2f}</b> • Telegram alert &amp; voice call triggered.
            </p>
        </div>
    """, unsafe_allow_html=True)

def render_range_bar(label, low, high, current, old_high=None):
    if low is None or high is None:
        return
    if high <= low:
        pct = 100.0 if old_high else 50.0
    else:
        pct = min(max(((current - low) / (high - low)) * 100, 0.0), 100.0)

    is_new = old_high is not None and high > old_high
    box_cls = "range-box new-high" if is_new else "range-box"
    high_label = (
        f"🔥 {label} High: <b>₹{high:,.2f}</b> "
        f"<span style='opacity:0.7; font-size:0.75rem;'>(was ₹{old_high:,.2f})</span>"
        f"<span class='badge-new-high'>NEW HIGH</span>"
        if is_new
        else f"📈 {label} High: ₹{high:,.2f}"
    )

    st.markdown(f"""
        <div class="{box_cls}">
            <div class="range-labels">
                <span>📉 {label} Low: ₹{low:,.2f}</span>
                <span class="green-text">{label}</span>
                <span>{high_label}</span>
            </div>
            <div class="range-track">
                <div class="range-fill" style="width: {pct:.1f}%;"></div>
                <div class="range-dot" style="left: {pct:.1f}%;"></div>
            </div>
        </div>
    """, unsafe_allow_html=True)

# ==========================================
# SIDEBAR NAVIGATION & ROLE BADGE
# ==========================================
if is_admin:
    role_html = f"👑 <b>{current_user}</b> (ADMIN)<br><span style='font-size:0.75rem; color:#00D09C;'>∞ No Time Limit</span>"
else:
    exp_dt = st.session_state["login_expires_at"]
    ist_exp = exp_dt.astimezone(IST_TZ).strftime("%I:%M %p")
    mins_left = max(int((exp_dt - datetime.now(timezone.utc)).total_seconds() // 60), 0)
    mode_tag = "Full Access" if can_edit else "View Only"
    role_html = (
        f"👤 <b>{current_user}</b> ({mode_tag})<br>"
        f"<span style='font-size:0.75rem; color:#EB5B3C;'>⏳ Till {ist_exp} IST ({mins_left}m left)</span>"
    )

st.sidebar.markdown(f"""
    <div style="padding: 10px 0 12px 0;">
        <span style="background:#00D09C; color:#0f172a; font-weight:800; padding:4px 10px; border-radius:8px; font-size:0.85rem;">
            📈 PORTFOLIO PRO
        </span>
        <div style="margin-top: 10px; font-size: 0.85rem; opacity: 0.9;">
            {role_html}
        </div>
    </div>
""", unsafe_allow_html=True)

menu_options = ["Current Active Stock", "Buying", "Selling", "Review Stock", "Search"]
if can_edit:
    menu_options.append("Deleting Area")
if is_admin:
    menu_options.append("User Access (Admin)")

menu = st.sidebar.radio("MENU", menu_options)

st.sidebar.divider()
if st.sidebar.button("🚪 Logout", use_container_width=True):
    clear_persistent_session(current_user)
    st.query_params.clear()
    st.session_state.clear()
    st.rerun()

df = pd.DataFrame()
active_holdings, sell_summary, sell_tx_metrics, company_stats = [], [], {}, {}
if menu in ("Current Active Stock", "Buying", "Selling", "Review Stock"):
    df = load_transactions(deleted_only=False)
    active_holdings, sell_summary, sell_tx_metrics, company_stats = compute_positions(df)

# ==========================================
# 0. CURRENT ACTIVE STOCK MENU
# ==========================================
if menu == "Current Active Stock":
    st.markdown("""
        <div class="brand-header">
            <h1>📌 Current Active Stock</h1>
            <p>Live balance of stocks you currently hold (Total Bought − Total Sold)</p>
        </div>
    """, unsafe_allow_html=True)

    if not active_holdings:
        st.info("No active stocks right now. Add a buy order in **Buying**, or all your previous stocks have been sold.")
    else:
        active_df = pd.DataFrame(active_holdings)

        k1, k2, k3, k4 = st.columns(4)
        render_kpi(k1, "Active Invested", f"₹{active_df['Active_Invested'].sum():,.2f}")
        render_kpi(k2, "Balance Shares", f"{active_df['Balance_Qty'].sum():g}")
        render_kpi(k3, "Active Companies", f"{len(active_df)}")
        render_kpi(k4, "Active Brokerage", f"₹{active_df['Active_Brokerage'].sum():,.2f}")

        st.markdown("### 💼 Active Portfolio Balance")
        for _, row in active_df.iterrows():
            with st.container(border=True):
                c1, c2, c3, c4, c5, c6 = st.columns([2.2, 1, 1, 1.1, 1.3, 1.4])
                c1.markdown(
                    f"**{row['company_name']}**  \n<span class='badge-buy'>ACTIVE</span>",
                    unsafe_allow_html=True,
                )
                c2.markdown(f"**Bought**  \n{row['Bought_Qty']:g}")
                c3.markdown(f"**Sold**  \n{row['Sold_Qty']:g}")
                c4.markdown(
                    f"**Balance**  \n<span class='green-text'><b>{row['Balance_Qty']:g}</b></span>",
                    unsafe_allow_html=True,
                )
                c5.markdown(f"**Avg Buy**  \n₹{row['Avg_Buy']:,.2f}")
                c6.markdown(f"**Invested**  \n₹{row['Active_Invested']:,.2f}")

# ==========================================
# 1. BUYING MENU (FULL BUY LEDGER)
# ==========================================
elif menu == "Buying":
    st.markdown("""
        <div class="brand-header">
            <h1>🛒 Buying Portfolio</h1>
            <p>Track stock purchases, auto-averaged buy prices, and brokerage charges</p>
        </div>
    """, unsafe_allow_html=True)

    if can_edit:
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
        st.info("No buying records yet.")
    else:
        k1, k2, k3, k4 = st.columns(4)
        render_kpi(k1, "Total Invested", f"₹{buys['total_amount'].sum():,.2f}")
        render_kpi(k2, "Total Shares Bought", f"{buys['qty'].sum():g}")
        render_kpi(k3, "Total Brokerage", f"₹{buys['brokerage'].sum():,.2f}")
        render_kpi(k4, "Companies", f"{buys['company_name'].nunique()}")

        st.markdown("### 📋 Buying Summary")
        summary = buys.groupby("company_name", as_index=False).agg(
            Total_Qty=("qty", "sum"),
            Total_Spent=("total_amount", "sum"),
            Total_Brokerage=("brokerage", "sum"),
        )
        summary["Avg_Price"] = (summary["Total_Spent"] / summary["Total_Qty"]).round(2)

        for _, row in summary.iterrows():
            co = row["company_name"]
            with st.container(border=True):
                cols = st.columns([2.2, 1, 1.2, 1.4, 1.3, 1.2] if can_edit else [2.4, 1.1, 1.3, 1.5, 1.4])
                cols[0].markdown(f"**{co}**  \n<span class='badge-buy'>BUY</span>", unsafe_allow_html=True)
                cols[1].markdown(f"**Qty**  \n{row['Total_Qty']:g}")
                cols[2].markdown(f"**Avg Price**  \n₹{row['Avg_Price']:,.2f}")
                cols[3].markdown(f"**Total Spent**  \n₹{row['Total_Spent']:,.2f}")
                cols[4].markdown(f"**Brokerage**  \n₹{row['Total_Brokerage']:,.2f}")

                if can_edit:
                    b_edit, b_del = cols[5].columns(2)
                    if b_edit.button("✏️", key=f"edit_buy_co_{co}", help=f"Edit {co}"):
                        st.session_state["editing_buy_co"] = co
                    if b_del.button("🗑️", key=f"del_buy_co_{co}", help=f"Move {co} to Deleting Area"):
                        soft_delete_company(co, tx_type="BUY")
                        st.session_state.pop("editing_buy_co", None)
                        st.rerun()

        if can_edit and st.session_state.get("editing_buy_co") in summary["company_name"].values:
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

                with st.form(f"inline_edit_buy_form_{r['id']}"):
                    ec1, ec2 = st.columns(2)
                    e_company = ec1.text_input("Company Name", value=r["company_name"])
                    e_symbol = ec2.text_input("NSE Symbol", value=r["symbol"] or "")
                    ec3, ec4, ec5 = st.columns(3)
                    e_qty = ec3.number_input("Qty", min_value=0.01, step=1.0, value=float(r["qty"]))
                    e_price = ec4.number_input("Price per Stock (₹)", min_value=0.01, step=1.0, value=float(r["price_per_stock"]))
                    e_total = ec5.number_input("Total Amount Spent (₹)", min_value=0.01, step=1.0, value=float(r["total_amount"]))

                    fc1, fc2 = st.columns(2)
                    if fc1.form_submit_button("💾 Save Changes", use_container_width=True):
                        if not e_company.strip():
                            st.error("Company name cannot be empty.")
                        else:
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
                if can_edit:
                    hc1, hc2 = st.columns([6, 1])
                    hc1.markdown(
                        f"**#{idx}** • 📅 `{format_ist_date(r['created_at'])}` | Qty: **{r['qty']:g}** | "
                        f"Price: **₹{r['price_per_stock']:,.2f}** | Total Spent: **₹{r['total_amount']:,.2f}** | "
                        f"Brokerage: ₹{r['brokerage']:,.2f}"
                    )
                    if hc2.button("🗑️", key=f"del_buy_tx_{r['id']}", help="Move this entry to Deleting Area"):
                        soft_delete_transaction(r["id"])
                        st.rerun()
                else:
                    st.markdown(
                        f"**#{idx}** • 📅 `{format_ist_date(r['created_at'])}` | Qty: **{r['qty']:g}** | "
                        f"Price: **₹{r['price_per_stock']:,.2f}** | Total Spent: **₹{r['total_amount']:,.2f}** | "
                        f"Brokerage: ₹{r['brokerage']:,.2f}"
                    )

        co_sells = df[(df["company_name"] == selected_co) & (df["tx_type"] == "SELL")].sort_values("created_at")
        if not co_sells.empty:
            last_s = co_sells.iloc[-1]
            st.markdown(f"**Last Sell for {selected_co}**")
            with st.container(border=True):
                st.markdown(
                    f"<span class='badge-sell'>LAST SELL</span> • 📅 `{format_ist_date(last_s['created_at'])}` | "
                    f"Qty: **{last_s['qty']:g}** | Sell Price: **₹{last_s['price_per_stock']:,.2f}** | "
                    f"Received: **₹{last_s['total_amount']:,.2f}** | Brokerage: ₹{last_s['brokerage']:,.2f}",
                    unsafe_allow_html=True,
                )

# ==========================================
# 2. SELLING MENU (WITH MATCHED BUY COST & PROFIT/LOSS)
# ==========================================
elif menu == "Selling":
    st.markdown("""
        <div class="brand-header" style="border-left-color: #EB5B3C;">
            <h1>💰 Selling Ledger</h1>
            <p>Record sold shares, matched buy costs, realized profit/loss, and selling brokerage</p>
        </div>
    """, unsafe_allow_html=True)

    if can_edit:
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
    if not sell_summary:
        st.info("No selling records yet.")
    else:
        sell_df = pd.DataFrame(sell_summary)
        total_profit = sell_df["Profit"].sum()
        total_buy_cost = sell_df["Buy_Cost"].sum()
        total_profit_pct = (total_profit / total_buy_cost * 100) if total_buy_cost > 0 else 0.0

        k1, k2, k3, k4 = st.columns(4)
        render_kpi(k1, "Total Received", f"₹{sell_df['Total_Received'].sum():,.2f}")
        render_kpi(k2, "Buy Cost (Sold)", f"₹{total_buy_cost:,.2f}")
        render_kpi(
            k3,
            "Total Profit / Loss",
            f"₹{total_profit:+,.2f}",
            f"{total_profit_pct:+.2f}% overall",
            is_negative=(total_profit < 0),
        )
        render_kpi(k4, "Sell Brokerage", f"₹{sell_df['Total_Brokerage'].sum():,.2f}", is_negative=True)

        st.markdown("### 📋 Sold Stocks & Profit Summary")
        for _, row in sell_df.iterrows():
            co = row["company_name"]
            p_cls = "green-text" if row["Profit"] >= 0 else "red-text"
            with st.container(border=True):
                cols = st.columns([2.0, 0.9, 1.2, 1.2, 1.3, 1.5, 1.1] if can_edit else [2.2, 1.0, 1.3, 1.3, 1.4, 1.6])
                cols[0].markdown(f"**{co}**  \n<span class='badge-sell'>SOLD</span>", unsafe_allow_html=True)
                cols[1].markdown(f"**Qty**  \n{row['Qty_Sold']:g}")
                cols[2].markdown(f"**Avg Buy**  \n₹{row['Avg_Buy_Price']:,.2f}")
                cols[3].markdown(f"**Avg Sell**  \n₹{row['Avg_Sell_Price']:,.2f}")
                cols[4].markdown(f"**Received**  \n₹{row['Total_Received']:,.2f}")
                cols[5].markdown(
                    f"**Profit / Loss**  \n<span class='{p_cls}'><b>₹{row['Profit']:+,.2f}</b> ({row['Profit_Pct']:+.2f}%)</span>",
                    unsafe_allow_html=True,
                )

                if can_edit:
                    b_edit, b_del = cols[6].columns(2)
                    if b_edit.button("✏️", key=f"edit_sell_co_{co}", help=f"Edit {co}"):
                        st.session_state["editing_sell_co"] = co
                    if b_del.button("🗑️", key=f"del_sell_co_{co}", help=f"Move {co} to Deleting Area"):
                        soft_delete_company(co, tx_type="SELL")
                        st.session_state.pop("editing_sell_co", None)
                        st.rerun()

        if can_edit and st.session_state.get("editing_sell_co") in sell_df["company_name"].values:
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

                with st.form(f"inline_edit_sell_form_{r['id']}"):
                    ec1, ec2 = st.columns(2)
                    e_company = ec1.text_input("Company Name", value=r["company_name"])
                    e_symbol = ec2.text_input("NSE Symbol", value=r["symbol"] or "")
                    ec3, ec4, ec5 = st.columns(3)
                    e_qty = ec3.number_input("Qty Sold", min_value=0.01, step=1.0, value=float(r["qty"]))
                    e_price = ec4.number_input("Sell Price per Stock (₹)", min_value=0.01, step=1.0, value=float(r["price_per_stock"]))
                    e_total = ec5.number_input("Total Amount Received (₹)", min_value=0.01, step=1.0, value=float(r["total_amount"]))

                    fc1, fc2 = st.columns(2)
                    if fc1.form_submit_button("💾 Save Changes", use_container_width=True):
                        if not e_company.strip():
                            st.error("Company name cannot be empty.")
                        else:
                            update_transaction(r["id"], e_company, e_symbol, "SELL", e_qty, e_price, e_total)
                            st.session_state.pop("editing_sell_co", None)
                            st.rerun()
                    if fc2.form_submit_button("Cancel", use_container_width=True):
                        st.session_state.pop("editing_sell_co", None)
                        st.rerun()

        st.divider()
        st.subheader("📜 Company Sell & Last Buy History")
        selected_co = st.selectbox("Select Company", sell_df["company_name"].tolist())

        co_sells = sells[sells["company_name"] == selected_co].sort_values("created_at")
        st.markdown(f"**Selling History for {selected_co}** (Oldest → Latest)")
        for idx, (_, r) in enumerate(co_sells.iterrows(), start=1):
            m = sell_tx_metrics.get(r["id"], {"buy_cost": 0.0, "profit": 0.0, "pnl_pct": 0.0})
            p_cls = "green-text" if m["profit"] >= 0 else "red-text"
            with st.container(border=True):
                if can_edit:
                    hc1, hc2 = st.columns([6, 1])
                    hc1.markdown(
                        f"**#{idx}** • 📅 `{format_ist_date(r['created_at'])}` | Qty: **{r['qty']:g}** | "
                        f"Buy Cost: **₹{m['buy_cost']:,.2f}** | Received: **₹{r['total_amount']:,.2f}** | "
                        f"P&L: <span class='{p_cls}'><b>₹{m['profit']:+,.2f} ({m['pnl_pct']:+.2f}%)</b></span>",
                        unsafe_allow_html=True,
                    )
                    if hc2.button("🗑️", key=f"del_sell_tx_{r['id']}", help="Move this entry to Deleting Area"):
                        soft_delete_transaction(r["id"])
                        st.rerun()
                else:
                    st.markdown(
                        f"**#{idx}** • 📅 `{format_ist_date(r['created_at'])}` | Qty: **{r['qty']:g}** | "
                        f"Buy Cost: **₹{m['buy_cost']:,.2f}** | Received: **₹{r['total_amount']:,.2f}** | "
                        f"P&L: <span class='{p_cls}'><b>₹{m['profit']:+,.2f} ({m['pnl_pct']:+.2f}%)</b></span>",
                        unsafe_allow_html=True,
                    )

        co_buys = df[(df["company_name"] == selected_co) & (df["tx_type"] == "BUY")].sort_values("created_at")
        if not co_buys.empty:
            last_b = co_buys.iloc[-1]
            st.markdown(f"**Last Buy for {selected_co}**")
            with st.container(border=True):
                st.markdown(
                    f"<span class='badge-buy'>LAST BUY</span> • 📅 `{format_ist_date(last_b['created_at'])}` | "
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
        cs = company_stats[selected_co]

        remaining_qty = cs["remaining_qty"]
        invested_remaining = cs["invested_remaining"]
        avg_buy_price = cs["avg_buy_price"]
        total_sold_qty = cs["total_sold_qty"]
        total_sold_amt = cs["total_sold_amt"]
        realized_profit = cs["realized_profit"]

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
            f"₹{realized_profit:+,.2f}",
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
                f"₹{unrealized_pnl:+,.2f}",
                f"{pnl_pct:+.2f}% return",
                is_negative=(unrealized_pnl < 0),
            )

            render_high_alert(stats)

            st.markdown("### 📈 Price Range Performance")
            for label in ["1M", "3M", "6M", "1Y", "Overall"]:
                low, high = stats[label]
                if low is not None and high is not None:
                    render_range_bar(
                        label,
                        low,
                        high,
                        current_price,
                        old_high=stats.get("prev_highs", {}).get(label),
                    )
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

    with st.form("search_form"):
        c_in, c_btn = st.columns([4, 1])
        query = c_in.text_input(
            "Enter NSE/BSE Symbol or Company Name",
            label_visibility="collapsed",
            placeholder="Type symbol or company e.g. TCS.NS, RELIANCE.NS, INFY...",
        )
        search_clicked = c_btn.form_submit_button("Search", use_container_width=True)

    if search_clicked and query.strip():
        with st.spinner("Fetching live market data..."):
            stats = fetch_stock_stats(query)
        if stats:
            k1, k2, k3 = st.columns(3)
            ov_low, ov_high = stats["Overall"]
            render_kpi(k1, f"Current Price ({stats['symbol']})", f"₹{stats['current']:,.2f}")
            render_kpi(k2, "All-Time High", f"₹{ov_high:,.2f}" if ov_high else "N/A")
            render_kpi(k3, "All-Time Low", f"₹{ov_low:,.2f}" if ov_low else "N/A", is_negative=True)

            render_high_alert(stats)

            st.markdown("### 📊 Timeframe High & Low Ranges")
            for label in ["1M", "3M", "6M", "1Y", "Overall"]:
                low, high = stats[label]
                if low is not None and high is not None:
                    render_range_bar(
                        label,
                        low,
                        high,
                        stats["current"],
                        old_high=stats.get("prev_highs", {}).get(label),
                    )
        else:
            st.error("Stock not found. Try adding `.NS` for NSE stocks (example: `SBIN.NS`).")

# ==========================================
# 5. DELETING AREA (ADMIN / EDIT-ENABLED ONLY)
# ==========================================
elif menu == "Deleting Area" and can_edit:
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
        if st.button("🧹 Empty Deleting Area Permanently", use_container_width=True):
            permanent_delete_all_trash()
            st.rerun()

        for _, row in trash_df.sort_values("created_at", ascending=False).iterrows():
            badge = "<span class='badge-buy'>BUY</span>" if row["tx_type"] == "BUY" else "<span class='badge-sell'>SELL</span>"
            with st.container(border=True):
                c1, c2, c3 = st.columns([5, 1.2, 1.2])
                c1.markdown(
                    f"{badge} &nbsp; **{row['company_name']}** • 📅 `{format_ist_date(row['created_at'])}` • "
                    f"Qty: **{row['qty']:g}** | Price: **₹{row['price_per_stock']:,.2f}** | Total: **₹{row['total_amount']:,.2f}**",
                    unsafe_allow_html=True,
                )
                if c2.button("♻️ Restore", key=f"res_{row['id']}", use_container_width=True):
                    restore_transaction(row["id"])
                    st.rerun()
                if c3.button("💣 Delete", key=f"perm_{row['id']}", use_container_width=True):
                    permanent_delete_transaction(row["id"])
                    st.rerun()

# ==========================================
# 6. USER ACCESS & ALERT TESTS (ADMIN ONLY)
# ==========================================
elif menu == "User Access (Admin)" and is_admin:
    st.markdown("""
        <div class="brand-header">
            <h1>👑 Admin • User Access & Mobile Alerts</h1>
            <p>Test Telegram messages &amp; CallMeBot voice calls, or create 2-hour User logins</p>
        </div>
    """, unsafe_allow_html=True)

    # --- Telegram Text + CallMeBot Voice Call Test Card ---
    with st.container(border=True):
        st.subheader("📲 Telegram & CallMeBot Voice Alert Test")
        t_tok, t_cid = _get_telegram_creds()
        cb_user = _get_callmebot_user()

        col_tg, col_cb = st.columns(2)

        with col_tg:
            if t_tok and t_cid:
                st.caption(f"Telegram Bot Chat ID: `{t_cid}`")
                if st.button("🔔 Test Telegram Message", type="primary", use_container_width=True):
                    ok, detail = send_telegram_message(
                        "✅ <b>Stock Tracker Connected!</b>\nYour Telegram breakout alerts are active."
                    )
                    if ok:
                        st.success("Telegram message sent! Check your phone.")
                    else:
                        st.error(f"Telegram error: {detail}")
            else:
                st.warning("Add `TELEGRAM_BOT_TOKEN` & `TELEGRAM_CHAT_ID` to Secrets.")

        with col_cb:
            if cb_user:
                st.caption(f"CallMeBot Target: `{cb_user}`")
                if st.button("📞 Test Telegram Voice Call", type="primary", use_container_width=True):
                    with st.spinner("Placing Telegram voice call..."):
                        ok, detail = send_callmebot_voice_call(
                            "Stock tracker connected! Your voice breakout alerts are working."
                        )
                    if ok:
                        st.success("Voice call triggered! Your Telegram should ring now.")
                    else:
                        st.error(f"CallMeBot error: {detail}")
            else:
                st.warning("Add `CALLMEBOT_USER` (e.g. `@Thiyagu_Euroland`) to Secrets.")

    # --- 2-Hour User Login Creator ---
    with st.container(border=True):
        st.subheader("➕ Create 2-Hour User Login")
        with st.form("create_temp_user_form", clear_on_submit=True):
            c1, c2 = st.columns(2)
            u_name = c1.text_input("User Login ID (Username)", placeholder="e.g. guest01 or friend1")
            u_pass = c2.text_input("User Password", placeholder="Min 4 chars (share this with user)")
            access_mode = st.radio(
                "User Permission",
                ["View Only (Recommended — cannot edit/delete stocks)", "Full Access (Can add, edit & delete stocks)"],
                horizontal=True,
            )

            if st.form_submit_button("Generate 2-Hour Login", use_container_width=True):
                allow_edit = access_mode.startswith("Full Access")
                ok, msg, exp_dt = create_temp_user(u_name, u_pass, can_edit=allow_edit)
                if ok:
                    ist_str = exp_dt.astimezone(IST_TZ).strftime("%d %b %Y, %I:%M %p IST")
                    st.session_state["last_created_user"] = {
                        "username": u_name.strip().lower(),
                        "password": u_pass,
                        "expires_ist": ist_str,
                        "mode": "Full Access" if allow_edit else "View Only",
                    }
                    st.rerun()
                else:
                    st.error(msg)

    if "last_created_user" in st.session_state:
        lu = st.session_state["last_created_user"]
        st.success("2-Hour User Login Ready — share these credentials:")
        st.code(
            f"Login ID : {lu['username']}\n"
            f"Password : {lu['password']}\n"
            f"Access   : {lu['mode']}\n"
            f"Valid To : {lu['expires_ist']} (2 hours)",
            language="text",
        )

    st.divider()
    st.subheader("📋 Created User Logins")
    users = list_temp_users()

    if not users:
        st.info("No temporary user logins created yet.")
    else:
        if st.button("🧹 Clear All Expired Users", use_container_width=True):
            clear_expired_temp_users()
            st.rerun()

        now_utc = datetime.now(timezone.utc)
        for u in users:
            exp_dt = _parse_utc(u.get("account_expires_at"))
            is_active = bool(exp_dt and exp_dt > now_utc)
            ist_exp_str = exp_dt.astimezone(IST_TZ).strftime("%d %b, %I:%M %p IST") if exp_dt else "N/A"
            perm_label = "Full Access" if u.get("can_edit") else "View Only"

            if is_active:
                mins_left = max(int((exp_dt - now_utc).total_seconds() // 60), 0)
                status_html = f"<span class='badge-buy'>ACTIVE • {mins_left}m left</span>"
            else:
                status_html = "<span class='badge-sell'>EXPIRED</span>"

            with st.container(border=True):
                c1, c2, c3 = st.columns([3.5, 2.5, 1.3])
                c1.markdown(
                    f"**👤 {u['username']}** &nbsp; {status_html}  \n"
                    f"Permission: **{perm_label}**",
                    unsafe_allow_html=True,
                )
                c2.markdown(f"**Valid Until**  \n{ist_exp_str}")
                if c3.button("🗑️ Revoke", key=f"del_u_{u['username']}", use_container_width=True):
                    delete_temp_user(u["username"])
                    st.rerun()