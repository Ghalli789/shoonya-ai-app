import os
import datetime
import numpy as np
import pandas as pd
import streamlit as st
import pyotp
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from dotenv import load_dotenv
from NorenRestApiPy.NorenApi import NorenApi
from google import genai

# 1. ਫੋਲਡਰ ਅਤੇ .env ਲੋਡ ਕਰਨਾ
BASE_DIR = r"d:\C DC\dcments" if os.path.exists(r"d:\C DC\dcments") else "."
env_path = os.path.join(BASE_DIR, ".env")
if os.path.exists(env_path):
    load_dotenv(env_path, override=True)
else:
    load_dotenv(override=True)

# 2. ਸੁਰੱਖਿਅਤ ਤਰੀਕੇ ਨਾਲ Keys ਪੜ੍ਹਨਾ
def get_secret(key_name):
    try:
        if key_name in st.secrets:
            return str(st.secrets[key_name]).strip()
    except Exception:
        pass
    return os.getenv(key_name, "").strip()

# 3. ਪੱਕੀ ਵਾਚਲਿਸਟ
WATCHLIST_FILE = os.path.join(BASE_DIR, "watchlist.txt")

def load_watchlist():
    if os.path.exists(WATCHLIST_FILE):
        with open(WATCHLIST_FILE, "r") as f:
            stocks = [line.strip() for line in f if line.strip()]
            if stocks:
                return stocks
    return ["RELIANCE", "SBIN", "TCS", "TATAMOTORS", "HDFCBANK", "INFY"]

def save_watchlist(stocks):
    with open(WATCHLIST_FILE, "w") as f:
        for s in stocks:
            f.write(f"{s}\n")

# 4. SuperTrend ਕੱਢਣ ਵਾਲਾ ਫੰਕਸ਼ਨ
def calculate_supertrend(df, period=10, multiplier=3):
    hl2 = (df['inth'] + df['intl']) / 2
    tr1 = df['inth'] - df['intl']
    tr2 = (df['inth'] - df['intc'].shift()).abs()
    tr3 = (df['intl'] - df['intc'].shift()).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1/period, adjust=False).mean()

    upperband = hl2 + (multiplier * atr)
    lowerband = hl2 - (multiplier * atr)

    supertrend = [True] * len(df)
    st_line = [np.nan] * len(df)

    for i in range(1, len(df)):
        if df['intc'].iloc[i] > upperband.iloc[i - 1]:
            supertrend[i] = True
        elif df['intc'].iloc[i] < lowerband.iloc[i - 1]:
            supertrend[i] = False
        else:
            supertrend[i] = supertrend[i - 1]
            if supertrend[i] and lowerband.iloc[i] < lowerband.iloc[i - 1]:
                lowerband.iloc[i] = lowerband.iloc[i - 1]
            if not supertrend[i] and upperband.iloc[i] > upperband.iloc[i - 1]:
                upperband.iloc[i] = upperband.iloc[i - 1]

        st_line[i] = lowerband.iloc[i] if supertrend[i] else upperband.iloc[i]

    df['SuperTrend'] = st_line
    df['ST_Direction'] = supertrend
    return df

# 5. Finvasia (Shoonya) API ਕਲਾਸ
class ShoonyaApiPy(NorenApi):
    def __init__(self):
        NorenApi.__init__(
            self,
            host='https://shoonya.com',
            websocket='wss://https://shoonya.com'
        )

st.set_page_config(page_title="Shoonya AI ਚਾਰਟ ਅਤੇ ਚੈਟ", layout="wide")
st.title("📊 Finvasia (Shoonya) ਲਾਈਵ ਚਾਰਟ ਅਤੇ AI ਚੈਟ ਸਹਾਇਕ")

if 'api' not in st.session_state:
    st.session_state.api = ShoonyaApiPy()
    st.session_state.logged_in = False

if 'chat_history' not in st.session_state:
    st.session_state.chat_history = []

# --- ਮੋਡ ਚੁਣੋ ---
st.sidebar.header("🔌 ਮੋਡ ਚੁਣੋ (Online / Offline)")
app_mode = st.sidebar.radio(
    "ਚਾਰਟ ਕਿਵੇਂ ਦੇਖਣਾ ਹੈ?",
    ["🌐 Shoonya Live (ਆਨਲਾਈਨ)", "📂 Offline Saved Chart (ਬਿਨਾਂ ਇੰਟਰਨੈੱਟ)"]
)

# --- Shoonya ਲੌਗਇਨ ---
if "Shoonya Live" in app_mode:
    if not st.session_state.logged_in:
        if st.sidebar.button("🚀 Shoonya ਨਾਲ ਸਿੱਧਾ ਜੁੜੋ"):
            try:
                user_id = get_secret("SHOONYA_USER_ID")
                password = get_secret("SHOONYA_PASSWORD")
                totp_secret = get_secret("SHOONYA_TOTP_SECRET").replace(" ", "")
                vendor_code = get_secret("SHOONYA_VENDOR_CODE")
                api_secret = get_secret("SHOONYA_API_SECRET")

                otp = pyotp.TOTP(totp_secret).now()
                ret = st.session_state.api.login(
                    userid=user_id,
                    password=password,
                    twoFA=otp,
                    vendor_code=vendor_code,
                    api_secret=api_secret,
                    imei='abc1234'
                )
                if ret and ret.get('stat') == 'Ok':
                    st.session_state.logged_in = True
                    st.sidebar.success("✅ Shoonya ਨਾਲ ਜੁੜ ਗਿਆ!")
                    st.rerun()
                else:
                    st.sidebar.error(f"❌ ਲੌਗਇਨ ਫੇਲ੍ਹ: {ret}")
            except Exception as e:
                st.sidebar.error(f"❌ ਸਰਵਰ ਐਰਰ: {e}")
                st.sidebar.info("ℹ️ ਸ਼ਨੀਵਾਰ-ਐਤਵਾਰ ਸਰਵਰ ਬੰਦ ਰਹਿੰਦਾ ਹੈ। ਅੱਜ 'Offline Saved Chart' ਮੋਡ ਵਰਤੋ।")
    else:
        st.sidebar.success("🟢 Shoonya ਲਾਈਵ ਕਨੈਕਸ਼ਨ ਚਾਲੂ ਹੈ")

# --- ਪੱਕੀ ਵਾਚਲਿਸਟ ---
st.sidebar.header("⭐ ਮੇਰੀ ਪੱਕੀ ਵਾਚਲਿਸਟ")
watchlist = load_watchlist()
selected_stock = st.sidebar.selectbox("ਆਪਣਾ ਸ਼ੇਅਰ ਚੁਣੋ:", watchlist)

new_stock = st.sidebar.text_input("ਨਵਾਂ ਸ਼ੇਅਰ ਜੋੜੋ (ਜਿਵੇਂ WIPRO, ITC):")
if st.sidebar.button("➕ ਵਾਚਲਿਸਟ ਵਿੱਚ ਸੇਵ ਕਰੋ"):
    clean_stock = new_stock.upper().strip()
    if clean_stock and clean_stock not in watchlist:
        watchlist.append(clean_stock)
        save_watchlist(watchlist)
        st.sidebar.success(f"✅ {clean_stock} ਸੇਵ ਹੋ ਗਿਆ!")
        st.rerun()

# --- ਤਕਨੀਕੀ ਇੰਡੀਕੇਟਰ ---
st.sidebar.header("📈 ਤਕਨੀਕੀ ਇੰਡੀਕੇਟਰ (Indicators)")
show_st = st.sidebar.checkbox("SuperTrend (10, 3) ਦਿਖਾਓ", value=True)
show_ema = st.sidebar.checkbox("EMA 20 ਅਤੇ EMA 50 ਦਿਖਾਓ", value=True)
show_bb = st.sidebar.checkbox("Bollinger Bands ਦਿਖਾਓ", value=False)
show_rsi = st.sidebar.checkbox("RSI (14) ਮੀਟਰ ਦਿਖਾਓ", value=True)
show_macd = st.sidebar.checkbox("MACD (12, 26, 9) ਦਿਖਾਓ", value=True)
interval_min = st.sidebar.selectbox("ਕੈਂਡਲ ਦਾ ਸਮਾਂ (ਮਿੰਟਾਂ ਵਿੱਚ):", ["1", "5", "15", "60"], index=1)

# --- ਡੇਟਾ ਪ੍ਰਾਪਤ ਕਰਨਾ ---
df = pd.DataFrame()
clean_sym = selected_stock.replace('.NS', '').replace('-EQ', '').upper()
offline_file = os.path.join(BASE_DIR, f"offline_{clean_sym}_{interval_min}m.csv")

if "Shoonya Live" in app_mode:
    if st.session_state.logged_in:
        shoonya_sym = f"{clean_sym}-EQ"
        search_res = st.session_state.api.searchscrip(exchange='NSE', searchtext=shoonya_sym)
        if search_res and search_res.get('values'):
            token = search_res['values'][0]['token']
            end_time = datetime.datetime.now()
            start_time = end_time - datetime.timedelta(days=7)
            ret_data = st.session_state.api.get_time_price_series(
                exchange='NSE', token=token, starttime=start_time.timestamp(), endtime=end_time.timestamp(), interval=interval_min
            )
            if ret_data and isinstance(ret_data, list):
                df = pd.DataFrame(ret_data).iloc[::-1].reset_index(drop=True)
                for col in ['into', 'inth', 'intl', 'intc', 'intv']:
                    df[col] = pd.to_numeric(df[col])
                df.to_csv(offline_file, index=False)
                st.toast(f"💾 {clean_sym} ਦਾ ਡੇਟਾ ਆਫ਼ਲਾਈਨ ਲਈ ਸੇਵ ਹੋ ਗਿਆ!")
    else:
        st.info("👈 ਆਨਲਾਈਨ ਚਾਰਟ ਲਈ **'Shoonya ਨਾਲ ਸਿੱਧਾ ਜੁੜੋ'** ਦਬਾਓ, ਜਾਂ ਬਿਨਾਂ ਇੰਟਰਨੈੱਟ ਚਾਰਟ ਦੇਖਣ ਲਈ **'Offline Saved Chart'** ਚੁਣੋ।")

elif "Offline" in app_mode:
    if os.path.exists(offline_file):
        df = pd.read_csv(offline_file)
        st.success(f"📂 ਆਫ਼ਲਾਈਨ ਫਾਈਲ ਤੋਂ {clean_sym} ({interval_min}-ਮਿੰਟ) ਦਾ ਚਾਰਟ ਲੋਡ ਕੀਤਾ ਗਿਆ ਹੈ।")
    else:
        st.warning(f"⚠️ ਅਜੇ ਤੱਕ {clean_sym} ({interval_min}-ਮਿੰਟ) ਦਾ ਕੋਈ ਆਫ਼ਲਾਈਨ ਡੇਟਾ ਸੇਵ ਨਹੀਂ ਹੈ।")

# --- ਚਾਰਟ ਦਿਖਾਉਣਾ ---
chart_context = f"ਇਸ ਵੇਲੇ ਯੂਜ਼ਰ {clean_sym} ਸ਼ੇਅਰ ਦੇਖ ਰਿਹਾ ਹੈ।"

if not df.empty:
    df = calculate_supertrend(df)
    df['EMA20'] = df['intc'].ewm(span=20, adjust=False).mean()
    df['EMA50'] = df['intc'].ewm(span=50, adjust=False).mean()
    df['SMA20'] = df['intc'].rolling(window=20).mean()
    df['STD20'] = df['intc'].rolling(window=20).std()
    df['BB_Upper'] = df['SMA20'] + (df['STD20'] * 2)
    df['BB_Lower'] = df['SMA20'] - (df['STD20'] * 2)

    delta = df['intc'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = gain / loss
    df['RSI'] = 100 - (100 / (1 + rs))

    ema12 = df['intc'].ewm(span=12, adjust=False).mean()
    ema26 = df['intc'].ewm(span=26, adjust=False).mean()
    df['MACD'] = ema12 - ema26
    df['MACD_Signal'] = df['MACD'].ewm(span=9, adjust=False).mean()
    df['MACD_Hist'] = df['MACD'] - df['MACD_Signal']

    total_rows = 1 + (1 if show_rsi else 0) + (1 if show_macd else 0)
    row_heights = [0.55, 0.22, 0.23] if total_rows == 3 else ([0.7, 0.3] if total_rows == 2 else [1.0])

    fig = make_subplots(rows=total_rows, cols=1, shared_xaxes=True, vertical_spacing=0.04, row_heights=row_heights)
    fig.add_trace(go.Candlestick(x=df['time'], open=df['into'], high=df['inth'], low=df['intl'], close=df['intc'], name="ਕੀਮਤ"), row=1, col=1)

    if show_st:
        st_up = df['SuperTrend'].where(df['ST_Direction'] == True)
        st_down = df['SuperTrend'].where(df['ST_Direction'] == False)
        fig.add_trace(go.Scatter(x=df['time'], y=st_up, mode='lines', name='SuperTrend (Bullish)', line=dict(color='lime', width=2.5)), row=1, col=1)
        fig.add_trace(go.Scatter(x=df['time'], y=st_down, mode='lines', name='SuperTrend (Bearish)', line=dict(color='red', width=2.5)), row=1, col=1)

    if show_ema:
        fig.add_trace(go.Scatter(x=df['time'], y=df['EMA20'], mode='lines', name='EMA 20', line=dict(color='orange', width=1.5)), row=1, col=1)
        fig.add_trace(go.Scatter(x=df['time'], y=df['EMA50'], mode='lines', name='EMA 50', line=dict(color='cyan', width=1.5)), row=1, col=1)

    if show_bb:
        fig.add_trace(go.Scatter(x=df['time'], y=df['BB_Upper'], mode='lines', name='BB Upper', line=dict(color='gray', dash='dot')), row=1, col=1)
        fig.add_trace(go.Scatter(x=df['time'], y=df['BB_Lower'], mode='lines', name='BB Lower', line=dict(color='gray', dash='dot')), row=1, col=1)

    current_row = 2
    if show_rsi:
