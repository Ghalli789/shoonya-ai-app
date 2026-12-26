import os
import datetime
import pandas as pd
import yfinance as yf
import streamlit as st
import pyotp
import plotly.graph_objects as go
from dotenv import load_dotenv
from NorenRestApiPy.NorenApi import NorenApi
from google import genai

# ਲੋਕਲ ਕੰਪਿਊਟਰ ਲਈ .env ਲੋਡ ਕਰਨਾ
load_dotenv(override=True)

# ਸੁਰੱਖਿਅਤ ਤਰੀਕੇ ਨਾਲ Keys ਪੜ੍ਹਨ ਵਾਲਾ ਫੰਕਸ਼ਨ (ਕੰਪਿਊਟਰ ਅਤੇ Cloud ਦੋਵਾਂ ਲਈ)
def get_secret(key_name):
    if key_name in st.secrets:
        return str(st.secrets[key_name]).strip()
    return os.getenv(key_name, "").strip()

WATCHLIST_FILE = "watchlist.txt"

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

class ShoonyaApiPy(NorenApi):
    def __init__(self):
        NorenApi.__init__(
            self,
            host='https://shoonya.com',
            websocket='wss://https://shoonya.com'
        )

st.set_page_config(page_title="AI ਲਾਈਵ ਚਾਰਟ ਅਤੇ ਟ੍ਰੇਡਿੰਗ", layout="wide")
st.title("📈 Finvasia (Shoonya) ਅਤੇ AI ਮਾਰਕੀਟ ਚਾਰਟ ਵਿਸ਼ਲੇਸ਼ਕ")

# ਮੋਡ ਚੁਣਨ ਲਈ ਵਿਕਲਪ
st.sidebar.header("🔌 ਕਨੈਕਸ਼ਨ ਮੋਡ ਚੁਣੋ")
mode = st.sidebar.radio(
    "ਡੇਟਾ ਕਿੱਥੋਂ ਲੈਣਾ ਹੈ?",
    ["Practice / Weekend Mode (ਬਿਨਾਂ ਲੌਗਇਨ ਚੱਲਦਾ ਹੈ)", "Shoonya Live API (ਸੋਮਵਾਰ-ਸ਼ੁੱਕਰਵਾਰ)"]
)

if 'api' not in st.session_state:
    st.session_state.api = ShoonyaApiPy()
    st.session_state.logged_in = False

# --- Shoonya Live API ਲੌਗਇਨ ---
if "Shoonya Live" in mode:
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
    else:
        st.sidebar.success("🟢 Shoonya ਲਾਈਵ ਕਨੈਕਸ਼ਨ ਚਾਲੂ ਹੈ")

# --- ਪੱਕੀ ਵਾਚਲਿਸਟ (Watchlist) ਸੈਕਸ਼ਨ ---
st.sidebar.header("⭐ ਮੇਰੀ ਪੱਕੀ ਵਾਚਲਿਸਟ")
watchlist = load_watchlist()
selected_stock = st.sidebar.selectbox("ਆਪਣਾ ਸੇਵ ਕੀਤਾ ਸ਼ੇਅਰ ਚੁਣੋ:", watchlist)

new_stock = st.sidebar.text_input("ਨਵਾਂ ਸ਼ੇਅਰ ਜੋੜੋ (ਜਿਵੇਂ WIPRO, ITC):")
if st.sidebar.button("➕ ਵਾਚਲਿਸਟ ਵਿੱਚ ਸੇਵ ਕਰੋ"):
    clean_stock = new_stock.upper().strip()
    if clean_stock and clean_stock not in watchlist:
        watchlist.append(clean_stock)
        save_watchlist(watchlist)
        st.sidebar.success(f"✅ {clean_stock} ਸੇਵ ਹੋ ਗਿਆ!")
        st.rerun()

# --- ਚਾਰਟ ਅਤੇ AI ਵਿਸ਼ਲੇਸ਼ਣ ---
df = pd.DataFrame()

if "Practice" in mode:
    yf_symbol = f"{selected_stock.replace('-EQ', '')}.NS"
    raw_df = yf.download(yf_symbol, period="1mo", interval="1d", progress=False)
    if hasattr(raw_df.columns, 'levels'):
        raw_df.columns = raw_df.columns.get_level_values(0)
    if not raw_df.empty:
        df = raw_df.reset_index()
        df.rename(columns={'Date': 'time', 'Open': 'into', 'High': 'inth', 'Low': 'intl', 'Close': 'intc', 'Volume': 'intv'}, inplace=True)

elif st.session_state.logged_in:
    shoonya_sym = f"{selected_stock.replace('.NS', '')}-EQ"
    search_res = st.session_state.api.searchscrip(exchange='NSE', searchtext=shoonya_sym)
    if search_res and search_res.get('values'):
        token = search_res['values'][0]['token']
        end_time = datetime.datetime.now()
        start_time = end_time - datetime.timedelta(days=5)
        ret_data = st.session_state.api.get_time_price_series(
            exchange='NSE', token=token, starttime=start_time.timestamp(), endtime=end_time.timestamp(), interval="5"
        )
        if ret_data and isinstance(ret_data, list):
            df = pd.DataFrame(ret_data).iloc[::-1]
            for col in ['into', 'inth', 'intl', 'intc', 'intv']:
                df[col] = pd.to_numeric(df[col])

if not df.empty:
    df['MA20'] = df['intc'].rolling(window=20).mean()
    fig = go.Figure()
    fig.add_trace(go.Candlestick(x=df['time'], open=df['into'], high=df['inth'], low=df['intl'], close=df['intc'], name="ਕੀਮਤ"))
    fig.add_trace(go.Scatter(x=df['time'], y=df['MA20'], mode='lines', name='20-Moving Average', line=dict(color='orange', width=2)))
    fig.update_layout(title=f"{selected_stock} - ਕੈਂਡਲਸਟਿੱਕ ਚਾਰਟ ਅਤੇ ਮੂਵਮੈਂਟ", xaxis_rangeslider_visible=False, height=500)
    st.plotly_chart(fig, use_container_width=True)

    st.subheader("🤖 Gemini AI ਚਾਰਟ ਵਿਸ਼ਲੇਸ਼ਣ")
    last_5 = df[['time', 'into', 'inth', 'intl', 'intc']].tail(5).to_string()
    api_key = get_secret("GEMINI_API_KEY")
    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=f"ਤੁਸੀਂ ਸਟਾਕ ਚਾਰਟ ਵਿਸ਼ਲੇਸ਼ਕ ਹੋ। {selected_stock} ਦੇ ਆਖਰੀ 5 ਕੈਂਡਲਜ਼ ਦੇਖ ਕੇ ਆਮ ਪੰਜਾਬੀ ਵਿੱਚ ਮਾਰਕੀਟ ਦੀ ਮੂਵਮੈਂਟ ਸਮਝਾਓ (ਕੋਈ ਖਰੀਦਣ/ਵੇਚਣ ਦੀ ਸਲਾਹ ਨਾ ਦਿਓ):\n{last_5}"
    )
    st.info(response.text)
elif "Shoonya Live" in mode and not st.session_state.logged_in:
    st.info("👈 ਪਹਿਲਾਂ ਖੱਬੇ ਪਾਸੇ Shoonya ਨਾਲ ਲੌਗਇਨ ਕਰੋ, ਜਾਂ ਅੱਜ ਲਈ **Practice / Weekend Mode** ਚੁਣੋ।")





