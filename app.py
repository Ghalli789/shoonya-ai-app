import os
import json
import base64
import hashlib
import datetime
import requests
import numpy as np
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
import yfinance as yf
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from dotenv import load_dotenv
from google import genai
from streamlit_autorefresh import st_autorefresh

BASE_DIR = r"d:\C DC\dcments" if os.path.exists(r"d:\C DC\dcments") else "."
env_path = os.path.join(BASE_DIR, ".env")
if os.path.exists(env_path):
    load_dotenv(env_path, override=True)
else:
    load_dotenv(override=True)

TOKEN_FILE = os.path.join(BASE_DIR, "shoonya_token.json")
WATCHLIST_FILE = os.path.join(BASE_DIR, "watchlist.txt")

def get_secret(key_name):
    try:
        if key_name in st.secrets:
            return str(st.secrets[key_name]).strip()
    except Exception:
        pass
    return os.getenv(key_name, "").strip()

def play_alert_sound():
    sound_html = "<script>var ctx = new (window.AudioContext || window.webkitAudioContext)();var osc = ctx.createOscillator();osc.type = 'sine';osc.frequency.setValueAtTime(880, ctx.currentTime);osc.connect(ctx.destination);osc.start();setTimeout(function() { osc.stop(); }, 500);</script>"
    components.html(sound_html, height=0)

def load_watchlist():
    if os.path.exists(WATCHLIST_FILE):
        with open(WATCHLIST_FILE, "r") as f:
            items = [line.strip() for line in f if len(line.strip().split('|')) == 3]
            if items:
                return items
    default_wl = [
        "NSE|RELIANCE-EQ|2885",
        "NSE|SBIN-EQ|3045",
        "NSE|TCS-EQ|11536",
        "NSE|HDFCBANK-EQ|1333",
        "NSE|NIFTY 50|26000",
        "NSE|NIFTY BANK|26009"
    ]
    save_watchlist(default_wl)
    return default_wl

def save_watchlist(items):
    with open(WATCHLIST_FILE, "w") as f:
        for item in items:
            f.write(f"{item}\n")

class ShoonyaLiveClient:
    def __init__(self):
        self.base_url = base64.b64decode("aHR0cHM6Ly9hcGkuc2hvb255YS5jb20vTm9yZW5XQ2xpZW50QVBJLw==").decode()
        self.uid = get_secret("SHOONYA_USER_ID")
        self.client_id = get_secret("SHOONYA_VENDOR_CODE")
        self.api_secret = get_secret("SHOONYA_API_SECRET")
        self.token = ""
        self.actid = self.uid
        self.load_saved_token()

    def load_saved_token(self):
        if os.path.exists(TOKEN_FILE):
            try:
                with open(TOKEN_FILE, "r") as f:
                    data = json.load(f)
                    if data.get("date") == str(datetime.date.today()) and data.get("token"):
                        self.token = data["token"]
                        self.actid = data.get("actid", self.uid)
            except Exception:
                pass

    def generate_token(self, auth_code):
        clean_code = auth_code.strip()
        if "code=" in clean_code:
            clean_code = clean_code.split("code=")[1].split("&")[0]
        checksum = hashlib.sha256(f"{self.client_id}{self.api_secret}{clean_code}".encode()).hexdigest()
        payload = {"code": clean_code, "checksum": checksum, "uid": self.uid}
        try:
            r = requests.post(self.base_url + "GenAcsTok", data=f"jData={json.dumps(payload)}", timeout=10)
            if not r.text.strip():
                return False, f"ਸਰਵਰ ਤੋਂ ਖਾਲੀ ਜਵਾਬ ਆਇਆ (Status: {r.status_code})"
            res = r.json()
            if res.get("stat") == "Ok" and res.get("access_token"):
                self.token = res["access_token"]
                self.actid = res.get("actid", self.uid)
                with open(TOKEN_FILE, "w") as f:
                    json.dump({"date": str(datetime.date.today()), "token": self.token, "actid": self.actid}, f)
                return True, "ਸਫਲਤਾਪੂਰਵਕ ਜੁੜ ਗਿਆ!"
            return False, str(res)
        except Exception as e:
            return False, f"ਐਰਰ: {e}"

    def _post(self, endpoint, payload_dict):
        if not self.token:
            return None
        payload_dict["uid"] = self.uid
        headers = {"Authorization": f"Bearer {self.token}"}
        try:
            r = requests.post(self.base_url + endpoint, data=f"jData={json.dumps(payload_dict)}", headers=headers, timeout=8)
            return r.json()
        except Exception:
            return None

    def search_scrip(self, exch, text):
        return self._post("SearchScrip", {"exch": exch, "stext": text})

    def get_quotes(self, exch, token):
        return self._post("GetQuotes", {"exch": exch, "token": str(token)})

    def get_candles(self, exch, token, days_back, interval):
        et = datetime.datetime.now()
        st_dt = et - datetime.timedelta(days=days_back)
        return self._post("TPSeries", {
            "exch": exch, "token": str(token),
            "st": str(int(st_dt.timestamp())), "et": str(int(et.timestamp())),
            "intrv": str(interval)
        })

    def get_option_chain(self, exch, tsym, strike, count):
        return self._post("GetOptionChain", {
            "exch": exch, "tsym": tsym, "strprc": str(strike), "cnt": str(count)
        })

def calculate_indicators(df):
    hl2 = (df['inth'] + df['intl']) / 2
    hlc3 = (df['inth'] + df['intl'] + df['intc']) / 3
    df['VWAP'] = (hlc3 * df['intv']).cumsum() / df['intv'].replace(0, np.nan).cumsum()
    df['VWAP'] = df['VWAP'].fillna(hlc3)

    # Buy vs Sell Volume Pressure ਗਣਨਾ
    rng = (df['inth'] - df['intl']).replace(0, np.nan)
    buy_ratio = ((df['intc'] - df['intl']) / rng).fillna(0.5).clip(0, 1)
    df['Buy_Vol'] = (df['intv'] * buy_ratio).round(0)
    df['Sell_Vol'] = (df['intv'] * (1 - buy_ratio)).round(0)
    df['Vol_SMA20'] = df['intv'].rolling(20).mean()

    # Previous Day High / Low (PDH / PDL) ਗਣਨਾ
    dates = df['time'].astype(str).str.slice(0, 10)
    unique_dates = dates.unique()
    if len(unique_dates) >= 2:
        prev_day = unique_dates[-2]
        prev_df = df[dates == prev_day]
        df['PDH'] = float(prev_df['inth'].max())
        df['PDL'] = float(prev_df['intl'].min())
    else:
        df['PDH'] = float(df['inth'].max())
        df['PDL'] = float(df['intl'].min())

    # ATR ਅਤੇ SuperTrend
    tr = pd.concat([
        df['inth'] - df['intl'],
        (df['inth'] - df['intc'].shift()).abs(),
        (df['intl'] - df['intc'].shift()).abs()
    ], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1/10, adjust=False).mean()
    upper = hl2 + (3 * atr)
    lower = hl2 - (3 * atr)
    st_dir = [True] * len(df)
    st_val = [np.nan] * len(df)
    for i in range(1, len(df)):
        if df['intc'].iloc[i] > upper.iloc[i - 1]:
            st_dir[i] = True
        elif df['intc'].iloc[i] < lower.iloc[i - 1]:
            st_dir[i] = False
        else:
            st_dir[i] = st_dir[i - 1]
            if st_dir[i] and lower.iloc[i] < lower.iloc[i - 1]:
                lower.iloc[i] = lower.iloc[i - 1]
            if not st_dir[i] and upper.iloc[i] > upper.iloc[i - 1]:
                upper.iloc[i] = upper.iloc[i - 1]
        st_val[i] = lower.iloc[i] if st_dir[i] else upper.iloc[i]
    df['SuperTrend'] = st_val
    df['ST_Direction'] = st_dir

    # ADX (14) — ਸਾਈਡਵੇਜ਼ ਮਾਰਕੀਟ ਫਿਲਟਰ
    up_move = df['inth'].diff()
    down_move = -df['intl'].diff()
    plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0.0)
    minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0.0)
    tr14 = tr.ewm(alpha=1/14, adjust=False).mean().replace(0, np.nan)
    plus_di = 100 * (pd.Series(plus_dm, index=df.index).ewm(alpha=1/14, adjust=False).mean() / tr14)
    minus_di = 100 * (pd.Series(minus_dm, index=df.index).ewm(alpha=1/14, adjust=False).mean() / tr14)
    dx = (abs(plus_di - minus_di) / (plus_di + minus_di).replace(0, np.nan)) * 100
    df['ADX'] = dx.ewm(alpha=1/14, adjust=False).mean().fillna(0)
    df['Plus_DI'] = plus_di.fillna(0)
    df['Minus_DI'] = minus_di.fillna(0)

    df['EMA20'] = df['intc'].ewm(span=20, adjust=False).mean()
    df['EMA50'] = df['intc'].ewm(span=50, adjust=False).mean()
    df['SMA20'] = df['intc'].rolling(20).mean()
    std20 = df['intc'].rolling(20).std()
    df['BB_Upper'] = df['SMA20'] + (2 * std20)
    df['BB_Lower'] = df['SMA20'] - (2 * std20)
    delta = df['intc'].diff()
    gain = delta.where(delta > 0, 0).rolling(14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
    df['RSI'] = 100 - (100 / (1 + (gain / loss)))
    df['MACD'] = df['intc'].ewm(span=12, adjust=False).mean() - df['intc'].ewm(span=26, adjust=False).mean()
    df['MACD_Signal'] = df['MACD'].ewm(span=9, adjust=False).mean()
    df['MACD_Hist'] = df['MACD'] - df['MACD_Signal']
    bull = (df['ST_Direction']) & (df['EMA20'] > df['EMA50']) & (df['MACD'] > df['MACD_Signal']) & (df['RSI'] > 50) & (df['RSI'] < 75)
    bear = (~df['ST_Direction']) & (df['EMA20'] < df['EMA50']) & (df['MACD'] < df['MACD_Signal']) & (df['RSI'] < 50) & (df['RSI'] > 25)
    df['Buy_Signal'] = np.where(bull & (~bull.shift(1).fillna(False)), df['intl'] * 0.997, np.nan)
    df['Sell_Signal'] = np.where(bear & (~bear.shift(1).fillna(False)), df['inth'] * 1.003, np.nan)
    return df


st.set_page_config(page_title="Shoonya Private Live Terminal", layout="wide")

# Deploy ਬਟਨ ਲੁਕਾਉਣ ਅਤੇ ਪੂਰੀ ਸਕ੍ਰੀਨ ਨੂੰ Shoonya ਵਾਂਗ ਸਾਫ਼ ਰੱਖਣ ਲਈ CSS
st.markdown("""
[data-testid="stPlotlyChart"] {min-height: 690px; background-color: #0e1117;}
iframe {transition: none !important;}


<style>
.stAppDeployButton {display: none !important;}
#MainMenu {visibility: hidden;}
[data-stale="true"] {opacity: 1 !important; transition: none !important;}
.stElementContainer {transition: none !important;}

html, body, [class*="css"] {font-size: 13px !important;}
.block-container {padding-top: 0.6rem; padding-bottom: 0.5rem; max-width: 100%;}
[data-testid="stMetricValue"] {font-size: 1.05rem !important; font-weight: 600;}
[data-testid="stMetricLabel"] {font-size: 0.78rem !important;}
section[data-testid="stSidebar"] {width: 260px !important;}
section[data-testid="stSidebar"] .stMarkdown h2 {font-size: 0.95rem !important; margin-bottom: 0.2rem;}
</style>
""", unsafe_allow_html=True)



if 'shoonya' not in st.session_state:
    st.session_state.shoonya = ShoonyaLiveClient()
if 'chat_history' not in st.session_state:
    st.session_state.chat_history = []
client_api = st.session_state.shoonya
is_connected = bool(client_api.token)

# ਖੱਬੇ ਪਾਸੇ ਸਿਰਫ਼ Shoonya ਵਾਂਗ ਵਾਚਲਿਸਟ, ਸਰਚ, ਕਨੈਕਸ਼ਨ ਅਤੇ ਪ੍ਰਾਈਸ ਅਲਰਟ (ਸਾਫ਼-ਸੁਥਰਾ ਸਾਈਡਬਾਰ)
st.sidebar.header("🔌 Shoonya ਲਾਈਵ ਕਨੈਕਸ਼ਨ")
if not is_connected:
    oauth_base = base64.b64decode("aHR0cHM6Ly9hcGkuc2hvb255YS5jb20vT0F1dGhsb2dpbi9hdXRob3JpemUvb2F1dGg/Y2xpZW50X2lkPQ==").decode()
    st.sidebar.link_button("🔑 1. Shoonya OAuth ਲੌਗਇਨ ਖੋਲ੍ਹੋ", f"{oauth_base}{client_api.client_id}")
    auth_code_box = st.sidebar.text_input("📋 2. Auth Code ਪੇਸਟ ਕਰੋ:", key="oauth_box")
    if st.sidebar.button("🚀 3. ਲਾਈਵ ਜੁੜੋ"):
        if auth_code_box.strip():
            ok, msg = client_api.generate_token(auth_code_box)
            if ok:
                st.sidebar.success(f"✅ {msg}")
                st.rerun()
            else:
                st.sidebar.error(f"❌ ਫੇਲ੍ਹ: {msg}")
        else:
            st.sidebar.warning("⚠️ ਪਹਿਲਾਂ Auth Code ਪੇਸਟ ਕਰੋ।")
else:
    st.sidebar.success(f"🟢 ਲਾਈਵ ਜੁੜਿਆ ਹੋਇਆ ({client_api.uid})")
    if st.sidebar.button("🔓 ਲੌਗਆਊਟ / ਨਵਾਂ ਟੋਕਨ ਲਓ"):
        client_api.token = ""
        if os.path.exists(TOKEN_FILE):
            os.remove(TOKEN_FILE)
        st.rerun()



active_exch, active_tsym, active_token = "NSE", "RELIANCE-EQ", "2885"

st.sidebar.header("⭐ ਮੇਰੀ ਵਾਚਲਿਸਟ (Market Watch)")
wl_items = load_watchlist()
wl_display = {f"{x.split('|')[1]} ({x.split('|')[0]})": x for x in wl_items if len(x.split('|')) == 3}
if wl_display:
    chosen_wl = st.sidebar.selectbox("ਵਾਚਲਿਸਟ ਵਿੱਚੋਂ ਚੁਣੋ:", list(wl_display.keys()))
    parts = wl_display[chosen_wl].split('|')
    active_exch, active_tsym, active_token = parts[0], parts[1], parts[2]
    if st.sidebar.button("🗑️ ਚੁਣੇ ਹੋਏ ਨੂੰ ਹਟਾਓ"):
        wl_items = [x for x in wl_items if x != wl_display[chosen_wl]]
        save_watchlist(wl_items)
        st.rerun()

st.sidebar.header("🔍 ਲਾਈਵ ਸਰਚ (NSE • NFO • MCX)")
exch_filter = st.sidebar.selectbox("ਐਕਸਚੇਂਜ:", ["ਸਾਰੇ (NSE + NFO + MCX)", "NSE", "NFO", "MCX", "BSE"])
search_txt = st.sidebar.text_input("ਨਾਮ ਲਿਖੋ:", placeholder="ਜਿਵੇਂ: NIFTY, BANKNIFTY, GOLD, SILVER, RELIANCE...")

search_results_map = {}
if search_txt.strip() and is_connected:
    q = search_txt.strip().upper()
    exch_list = ["NSE", "NFO", "MCX", "BSE"] if "ਸਾਰੇ" in exch_filter else [exch_filter]
    for ex in exch_list:
        res = client_api.search_scrip(ex, q)
        if res and res.get("values"):
            for item in res["values"][:15]:
                lbl = f"{item['tsym']} ({ex})"
                search_results_map[lbl] = (ex, item['tsym'], item['token'])

if search_results_map:
    picked_lbl = st.sidebar.selectbox("👇 ਸਰਚ ਨਤੀਜਾ ਚੁਣੋ:", list(search_results_map.keys()))
    active_exch, active_tsym, active_token = search_results_map[picked_lbl]
    if st.sidebar.button("⭐ ਵਾਚਲਿਸਟ ਵਿੱਚ ਜੋੜੋ"):
        wl = load_watchlist()
        entry = f"{active_exch}|{active_tsym}|{active_token}"
        if entry not in wl:
            wl.append(entry)
            save_watchlist(wl)
            st.sidebar.success("✅ ਜੁੜ ਗਿਆ!")
            st.rerun()

st.sidebar.header("🔔 ਆਵਾਜ਼ ਵਾਲਾ ਪ੍ਰਾਈਸ ਅਲਰਟ")
target_high = st.sidebar.number_input("ਉੱਪਰਲਾ ਟਾਰਗੇਟ (₹):", min_value=0.0, value=0.0, step=1.0)
target_low = st.sidebar.number_input("ਹੇਠਲਾ ਸਟੌਪ-ਲੌਸ (₹):", min_value=0.0, value=0.0, step=1.0)

# ਮੁੱਖ ਸਕ੍ਰੀਨ (Shoonya Pro Private Terminal)
tab1, tab2 = st.tabs(["📈 ਲਾਈਵ ਚਾਰਟ + Buy/Sell Volume + AI", "⛓️ ਲਾਈਵ ਆਪਸ਼ਨ ਚੇਨ (NIFTY / BANKNIFTY / MCX)"])

with tab1:
    tb1, tb2, tb3 = st.columns([1.0, 1.2, 1.0])
    with tb1:
        interval_min = st.selectbox("⏱️ ਟਾਈਮਫ੍ਰੇਮ:", ["1", "5", "15", "60"], index=1, format_func=lambda x: f"{x} ਮਿੰਟ")
    with tb2:
        st.write("")
        with st.popover("📊 ਇੰਡੀਕੇਟਰ ਚੁਣੋ", use_container_width=True):
            show_vol = st.checkbox("Buy/Sell Volume", value=True)
            show_signals = st.checkbox("AI BUY/SELL ਤੀਰ", value=True)
            show_vwap = st.checkbox("VWAP ਲਾਈਨ", value=True)
            show_st = st.checkbox("SuperTrend (10, 3)", value=True)
            show_ema = st.checkbox("EMA 20 / 50", value=True)
            show_bb = st.checkbox("Bollinger Bands", value=False)
            show_rsi = st.checkbox("RSI (14)", value=False)
            show_macd = st.checkbox("MACD", value=False)
            show_pdh_pdl = st.checkbox("PDH / PDL (ਕੱਲ੍ਹ ਦਾ High/Low)", value=True)
            show_adx = st.checkbox("ADX (ਸਾਈਡਵੇਜ਼ ਫਿਲਟਰ)", value=False)

    with tb3:
        candle_count = st.selectbox("🔍 ਜ਼ੂਮ (ਕੈਂਡਲਾਂ):", [50, 85, 130, 200], index=1)

    # 1. ਲਾਈਵ ਕੀਮਤ ਪੱਟੀ (ਹਰ 2 ਸਕਿੰਟ ਬਿਨਾਂ ਚਾਰਟ ਹਿਲਾਏ ਅਪਡੇਟ ਹੋਵੇਗੀ — 0% Flicker)
    @st.fragment(run_every=2)
    def render_live_ticker_bar():
        q_live = client_api.get_quotes(active_exch, active_token) if is_connected else None
        df_cached = st.session_state.get("latest_chart_df", pd.DataFrame())

        if q_live and q_live.get("lp"):
            ltp_now = float(q_live["lp"])
            dh_now = float(q_live.get("h", ltp_now))
            dl_now = float(q_live.get("l", ltp_now))
        elif not df_cached.empty:
            ltp_now = round(float(df_cached["intc"].iloc[-1]), 2)
            dh_now = round(float(df_cached["inth"].tail(75).max()), 2)
            dl_now = round(float(df_cached["intl"].tail(75).min()), 2)
        else:
            ltp_now, dh_now, dl_now = 0.0, 0.0, 0.0

        if not df_cached.empty:
            lbv = int(df_cached["Buy_Vol"].iloc[-1])
            lsv = int(df_cached["Sell_Vol"].iloc[-1])
            bp = round((lbv / max(lbv + lsv, 1)) * 100, 1)
            sp = round(100 - bp, 1)
            v_stat = f"🟢 {bp}% | 🔴 {sp}%"
            tr_stat = "🟢 ਤੇਜ਼ੀ" if df_cached["ST_Direction"].iloc[-1] else "🔴 ਮੰਦੀ"
            adx_val = round(float(df_cached["ADX"].iloc[-1]), 1)
            adx_stat = f"{adx_val} ({'⚡ ਤੇਜ਼' if adx_val >= 22 else '💤 ਸਾਈਡਵੇਜ਼'})"
        else:
            v_stat, tr_stat, adx_stat = "ਲੋਡ ਹੋ ਰਿਹਾ...", "—", "—"

        c1, c2, c3, c4, c5, c6 = st.columns([1.2, 0.9, 0.9, 1.3, 1.0, 1.1])
        c1.metric(f"💰 {active_tsym}", f"₹{ltp_now}")
        c2.metric("📈 Day High", f"₹{dh_now}")
        c3.metric("📉 Day Low", f"₹{dl_now}")
        c4.metric("📊 ਕੈਂਡਲ Volume", v_stat)
        c5.metric("🧭 ਰੁਝਾਨ", tr_stat)
        c6.metric("🎯 ADX ਮੋਮੈਂਟਮ", adx_stat)


        if target_high > 0 and ltp_now >= target_high:
            st.error(f"🚨 **TARGET HIT!** {active_tsym} ₹{ltp_now} (>= ₹{target_high})")
            play_alert_sound()
        if target_low > 0 and ltp_now > 0 and ltp_now <= target_low:
            st.warning(f"⚠️ **STOP-LOSS HIT!** {active_tsym} ₹{ltp_now} (<= ₹{target_low})")
            play_alert_sound()

        c1, c2, c3, c4, c5 = st.columns([1.2, 1.0, 1.0, 1.4, 1.0])
        c1.metric(f"💰 {active_tsym} (Live)", f"₹{ltp_now}")
        c2.metric("📈 Day High", f"₹{dh_now}")
        c3.metric("📉 Day Low", f"₹{dl_now}")
        c4.metric("📊 ਕੈਂਡਲ Volume ਦਬਾਅ", v_stat)
        c5.metric("🧭 AI ਰੁਝਾਨ", tr_stat)

    render_live_ticker_bar()

    # 2. ਮੁੱਖ ਕੈਂਡਲਸਟਿੱਕ ਚਾਰਟ (ਹਰ 30 ਸਕਿੰਟ ਬਾਅਦ ਸਥਿਰ ਅਪਡੇਟ — ਕੋਈ ਝਪਕ ਨਹੀਂ)
    @st.fragment(run_every=60)
    def render_live_chart_panel():
        days_lookup = {"1": 3, "5": 7, "15": 20, "60": 60}
        days_to_fetch = days_lookup.get(interval_min, 10)
        quote_data = client_api.get_quotes(active_exch, active_token) if is_connected else None
        df = pd.DataFrame()

        if is_connected:
            raw_candles = client_api.get_candles(active_exch, active_token, days_back=days_to_fetch, interval=interval_min)
            if raw_candles and isinstance(raw_candles, list):
                df = pd.DataFrame(raw_candles).iloc[::-1].reset_index(drop=True)
                for c in ['into', 'inth', 'intl', 'intc', 'intv']:
                    df[c] = pd.to_numeric(df[c])

        if df.empty:
            base_name = active_tsym.replace("-EQ", "").split("2")[0].split("-")[0]
            yf_map = {"NIFTY 50": "^NSEI", "NIFTY": "^NSEI", "NIFTY BANK": "^NSEBANK", "BANKNIFTY": "^NSEBANK", "SENSEX": "^BSESN", "GOLD": "GC=F", "GOLDM": "GC=F", "SILVER": "SI=F", "SILVERM": "SI=F", "CRUDEOIL": "CL=F"}
            yf_ticker = yf_map.get(base_name, f"{base_name}.NS")
            try:
                ydf = yf.download(yf_ticker, period="60d" if interval_min == "60" else "5d", interval=f"{interval_min}m", progress=False)
                if not ydf.empty:
                    if isinstance(ydf.columns, pd.MultiIndex):
                        ydf.columns = ydf.columns.get_level_values(0)
                    ydf = ydf.reset_index()
                    tcol = 'Datetime' if 'Datetime' in ydf.columns else 'Date'
                    df = pd.DataFrame({
                        'time': ydf[tcol].astype(str),
                        'into': pd.to_numeric(ydf['Open']),
                        'inth': pd.to_numeric(ydf['High']),
                        'intl': pd.to_numeric(ydf['Low']),
                        'intc': pd.to_numeric(ydf['Close']),
                        'intv': pd.to_numeric(ydf['Volume'])
                    })
            except Exception:
                pass

        if not df.empty:
            df = calculate_indicators(df)
            ltp = float(quote_data['lp']) if (quote_data and quote_data.get('lp')) else round(float(df['intc'].iloc[-1]), 2)
            oi_val = quote_data.get('oi', 'N/A') if quote_data else 'N/A'

            df.loc[df.index[-1], 'intc'] = ltp
            if ltp > df['inth'].iloc[-1]:
                df.loc[df.index[-1], 'inth'] = ltp
            if ltp < df['intl'].iloc[-1]:
                df.loc[df.index[-1], 'intl'] = ltp

            last_buy_v = int(df['Buy_Vol'].iloc[-1])
            last_sell_v = int(df['Sell_Vol'].iloc[-1])
            tot_v = max(last_buy_v + last_sell_v, 1)
            buy_pct = round((last_buy_v / tot_v) * 100, 1)
            sell_pct = round(100 - buy_pct, 1)

            gc_base = base64.b64decode("aHR0cHM6Ly9nb2NoYXJ0aW5nLmNvbS90ZXJtaW5hbD90aWNrZXI9").decode()
            gc_clean = active_tsym.replace("-EQ", "").replace(" 50", "").replace(" BANK", "BANK")
            st.link_button(f"📊 {active_tsym} ਨੂੰ ਪੂਰੀ ਸਕ੍ਰੀਨ GoCharting 'ਤੇ ਖੋਲ੍ਹੋ", f"{gc_base}{active_exch}:{gc_clean}")

            plot_df = df.tail(candle_count).copy().reset_index(drop=True)
            x_idx = list(range(len(plot_df)))
            tick_labels = plot_df['time'].astype(str).str.slice(0, 16).tolist()

            rows = 1 + (1 if show_vol else 0) + (1 if show_rsi else 0) + (1 if show_macd else 0)
            heights = [0.50, 0.18, 0.16, 0.16] if rows == 4 else ([0.58, 0.22, 0.20] if rows == 3 else ([0.72, 0.28] if rows == 2 else [1.0]))

            fig = make_subplots(rows=rows, cols=1, shared_xaxes=True, vertical_spacing=0.025, row_heights=heights)
            fig.add_trace(go.Candlestick(
                x=x_idx, open=plot_df['into'], high=plot_df['inth'], low=plot_df['intl'], close=plot_df['intc'],
                increasing_line_color='#00e676', decreasing_line_color='#ff1744',
                increasing_fillcolor='#00e676', decreasing_fillcolor='#ff1744', name="ਕੀਮਤ"
            ), row=1, col=1)

            if target_high > 0:
                fig.add_hline(y=target_high, line_dash="dash", line_color="#00e676", row=1, col=1)
            if target_low > 0:
                fig.add_hline(y=target_low, line_dash="dash", line_color="#ff1744", row=1, col=1)

            if show_st:
                fig.add_trace(go.Scatter(x=x_idx, y=plot_df['SuperTrend'].where(plot_df['ST_Direction']), mode='lines', name='ST Bull', line=dict(color='#00e676', width=2)), row=1, col=1)
                fig.add_trace(go.Scatter(x=x_idx, y=plot_df['SuperTrend'].where(~plot_df['ST_Direction']), mode='lines', name='ST Bear', line=dict(color='#ff1744', width=2)), row=1, col=1)
            if show_signals:
                fig.add_trace(go.Scatter(x=x_idx, y=plot_df['Buy_Signal'], mode='markers+text', name='BUY', text=['BUY']*len(plot_df), textposition='bottom center', marker=dict(symbol='triangle-up', size=12, color='#00e676')), row=1, col=1)
                fig.add_trace(go.Scatter(x=x_idx, y=plot_df['Sell_Signal'], mode='markers+text', name='SELL', text=['SELL']*len(plot_df), textposition='top center', marker=dict(symbol='triangle-down', size=12, color='#ff1744')), row=1, col=1)
            if show_ema:
                fig.add_trace(go.Scatter(x=x_idx, y=plot_df['EMA20'], mode='lines', name='EMA 20', line=dict(color='#ffab00', width=1.5)), row=1, col=1)
                fig.add_trace(go.Scatter(x=x_idx, y=plot_df['EMA50'], mode='lines', name='EMA 50', line=dict(color='#00b0ff', width=1.5)), row=1, col=1)
            if show_vwap:
                fig.add_trace(go.Scatter(x=x_idx, y=plot_df['VWAP'], mode='lines', name='VWAP', line=dict(color='#ffff00', width=2, dash='dashdot')), row=1, col=1)
            if show_bb:
                fig.add_trace(go.Scatter(x=x_idx, y=plot_df['BB_Upper'], mode='lines', name='BB Upper', line=dict(color='rgba(173,216,230,0.6)', width=1.2, dash='dot')), row=1, col=1)
                fig.add_trace(go.Scatter(x=x_idx, y=plot_df['BB_Lower'], mode='lines', name='BB Lower', line=dict(color='rgba(173,216,230,0.6)', width=1.2, dash='dot'), fill='tonexty', fillcolor='rgba(173,216,230,0.06)'), row=1, col=1)

            curr_r = 2
            if show_vol:
                fig.add_trace(go.Bar(x=x_idx, y=plot_df['Buy_Vol'], name='Buy Vol', marker_color='rgba(0, 230, 118, 0.85)'), row=curr_r, col=1)
                fig.add_trace(go.Bar(x=x_idx, y=plot_df['Sell_Vol'], name='Sell Vol', marker_color='rgba(255, 23, 68, 0.85)'), row=curr_r, col=1)
                fig.add_trace(go.Scatter(x=x_idx, y=plot_df['Vol_SMA20'], mode='lines', name='Avg Vol', line=dict(color='#ffffff', width=1.2)), row=curr_r, col=1)
                fig.update_yaxes(title_text="Vol", side="right", row=curr_r, col=1)
                curr_r += 1

            if show_rsi:
                fig.add_trace(go.Scatter(x=x_idx, y=plot_df['RSI'], mode='lines', name='RSI', line=dict(color='#e040fb', width=2)), row=curr_r, col=1)
                fig.add_hline(y=70, line_dash="dash", line_color="#ff1744", row=curr_r, col=1)
                fig.add_hline(y=30, line_dash="dash", line_color="#00e676", row=curr_r, col=1)
                fig.update_yaxes(title_text="RSI", range=[0, 100], side="right", row=curr_r, col=1)
                curr_r += 1

            if show_macd:
                m_cols = ['#00e676' if v >= 0 else '#ff1744' for v in plot_df['MACD_Hist']]
                fig.add_trace(go.Bar(x=x_idx, y=plot_df['MACD_Hist'], name='Hist', marker_color=m_cols), row=curr_r, col=1)
                fig.add_trace(go.Scatter(x=x_idx, y=plot_df['MACD'], mode='lines', name='MACD', line=dict(color='#2979ff', width=1.5)), row=curr_r, col=1)
                fig.add_trace(go.Scatter(x=x_idx, y=plot_df['MACD_Signal'], mode='lines', name='Signal', line=dict(color='#ff9100', width=1.5)), row=curr_r, col=1)
                fig.update_yaxes(title_text="MACD", side="right", row=curr_r, col=1)
            step = max(1, len(x_idx) // 8)
            fig.update_yaxes(side="right", showgrid=True, gridcolor="rgba(255,255,255,0.08)", row=1, col=1)
            fig.update_xaxes(
                tickmode='array', tickvals=x_idx[::step], ticktext=[tick_labels[i] for i in x_idx[::step]],
                showgrid=True, gridcolor="rgba(255,255,255,0.08)"
            )
            fig.update_layout(
                template="plotly_dark", barmode="stack",
                title=dict(text=f"📊 {active_tsym} ({active_exch}) • {interval_min}m • OI: {oi_val}", font=dict(size=13)),
                xaxis_rangeslider_visible=False, hovermode="x unified", height=690,
                margin=dict(l=5, r=45, t=32, b=15),
                showlegend=False
            )
            st.plotly_chart(fig, use_container_width=True, key="shoonya_pro_main_chart", config={"displayModeBar": False})


            st.session_state["latest_chart_df"] = df
            st.session_state["latest_chart_meta"] = (active_tsym, active_exch, ltp, buy_pct, sell_pct, last_buy_v, last_sell_v)

    render_live_chart_panel()

   

    if "latest_chart_df" in st.session_state:
        df_ai = st.session_state["latest_chart_df"]
        sym_a, exch_a, ltp_a, bp_a, sp_a, lbv_a, lsv_a = st.session_state["latest_chart_meta"]
        if st.button("🧠 AI ਸਿਗਨਲ ਅਤੇ Buy/Sell Volume ਵਿਸ਼ਲੇਸ਼ਣ ਲਓ"):
            try:
                lat = df_ai.iloc[-1]
                info_txt = (
                    f"ਕੰਟਰੈਕਟ: {sym_a} ({exch_a}) | ਕੀਮਤ: ₹{ltp_a}\n"
                    f"1. Volume ਦਬਾਅ: Buy {bp_a}% ({lbv_a}) vs Sell {sp_a}% ({lsv_a})\n"
                    f"2. SuperTrend: {'Bullish' if lat['ST_Direction'] else 'Bearish'} | VWAP: {round(lat['VWAP'],2)}\n"
                    f"3. EMA20: {round(lat['EMA20'],2)} vs EMA50: {round(lat['EMA50'],2)} | RSI: {round(lat['RSI'],2)}\n"
                    f"4. Bollinger Bands: Upper {round(lat['BB_Upper'],2)}, Lower {round(lat['BB_Lower'],2)}"
                )
                ai_cli = genai.Client(api_key=get_secret("GEMINI_API_KEY"))
                res = ai_cli.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents="ਪੰਜਾਬੀ ਵਿੱਚ ਇਹਨਾਂ ਇੰਡੀਕੇਟਰਾਂ ਅਤੇ Buy vs Sell Volume ਦਬਾਅ ਦਾ ਤਕਨੀਕੀ ਵਿਸ਼ਲੇਸ਼ਣ ਸਮਝਾਓ (ਸਿੱਧੀ ਖਰੀਦ/ਵੇਚ ਦੀ ਸਲਾਹ ਨਾ ਦਿਓ):\n" + info_txt
                )
                st.info(res.text)
            except Exception as e:
                st.error(f"AI ਐਰਰ: {e}")

        lat = df_ai.iloc[-1]
        chart_context = f"ਕੰਟਰੈਕਟ: {sym_a} ({exch_a}), ਕੀਮਤ: {ltp_a}, Buy Vol: {bp_a}%, Sell Vol: {sp_a}%, VWAP: {round(lat['VWAP'],2)}, RSI: {round(lat['RSI'], 2)}"
    else:
        chart_context = f"ਕੰਟਰੈਕਟ: {active_tsym} ({active_exch})"

    st.divider()
    st.subheader("💬 AI ਟ੍ਰੇਡਿੰਗ ਸਹਾਇਕ")
    for m in st.session_state.chat_history:
        with st.chat_message(m["role"]):
            st.write(m["content"])
    q_box = st.chat_input("ਪੰਜਾਬੀ ਵਿੱਚ ਸਵਾਲ ਪੁੱਛੋ...")
    if q_box:
        st.session_state.chat_history.append({"role": "user", "content": q_box})
        with st.chat_message("user"):
            st.write(q_box)
        with st.chat_message("assistant"):
            try:
                ai_cli = genai.Client(api_key=get_secret("GEMINI_API_KEY"))
                ans = ai_cli.models.generate_content(model="gemini-3.5-flash-lite", contents=f"ਤੁਸੀਂ ਪੰਜਾਬੀ ਮਾਰਕੀਟ ਸਹਾਇਕ ਹੋ। {chart_context}\nਸਵਾਲ: {q_box}")
                st.write(ans.text)
                st.session_state.chat_history.append({"role": "assistant", "content": ans.text})
            except Exception as e:
                st.error(f"AI ਐਰਰ: {e}")


 

with tab2:
    st.subheader("⛓️ ਲਾਈਵ ਆਪਸ਼ਨ ਚੇਨ (NIFTY / BANKNIFTY / GOLD / SILVER)")
    oc_col1, oc_col2 = st.columns(2)
    oc_sym = oc_col1.selectbox("ਇੰਡੈਕਸ / ਕਮੋਡਿਟੀ ਚੁਣੋ:", ["NIFTY", "BANKNIFTY", "SENSEX", "GOLD", "SILVER"])
    oc_cnt = oc_col2.slider("ਸਟ੍ਰਾਈਕਾਂ ਦੀ ਗਿਣਤੀ:", 3, 15, 6)

    if is_connected:
        
            idx_map = {"NIFTY": ("NSE", "26000", "NFO"), "BANKNIFTY": ("NSE", "26009", "NFO"), "SENSEX": ("BSE", "1", "BFO"), "GOLD": ("MCX", None, "MCX"), "SILVER": ("MCX", None, "MCX")}
            i_exch, i_tok, o_exch = idx_map[oc_sym]
            spot_val = 0.0
            if i_tok:
                q_res = client_api.get_quotes(i_exch, i_tok)
                if q_res and q_res.get("lp"):
                    spot_val = float(q_res["lp"])
            s_opt = client_api.search_scrip(o_exch, f"{oc_sym} ")
            if s_opt and s_opt.get("values"):
                sample_sym = s_opt["values"][0]["tsym"]
                if spot_val == 0.0:
                    q_f = client_api.get_quotes(o_exch, s_opt["values"][0]["token"])
                    spot_val = float(q_f["lp"]) if (q_f and q_f.get("lp")) else 0.0
                st.metric(f"{oc_sym} ਸਪੌਟ ਕੀਮਤ", f"₹{spot_val}")
                oc_res = client_api.get_option_chain(o_exch, sample_sym, spot_val, oc_cnt)
                if oc_res and oc_res.get("values"):
                    oc_df = pd.DataFrame(oc_res["values"])
                    show_cols = [c for c in ['tsym', 'optt', 'strprc', 'lp', 'oi', 'v'] if c in oc_df.columns]
                    st.dataframe(oc_df[show_cols], use_container_width=True)
    else:
        st.info("👈 ਲਾਈਵ ਆਪਸ਼ਨ ਚੇਨ ਦੇਖਣ ਲਈ ਖੱਬੇ ਪਾਸੇ **Shoonya OAuth ਲੌਗਇਨ** ਕਰੋ।")

