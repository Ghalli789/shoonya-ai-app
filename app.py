import os
import datetime
import pandas as pd
import streamlit as st
import pyotp
import plotly.graph_objects as go
from dotenv import load_dotenv
from NorenRestApiPy.NorenApi import NorenApi
from google import genai

# 1. ਲੋਕਲ ਕੰਪਿਊਟਰ ਲਈ .env ਫਾਈਲ ਲੋਡ ਕਰਨਾ
if os.path.exists(r"d:\C DC\dcments\.env"):
    load_dotenv(r"d:\C DC\dcments\.env", override=True)
else:
    load_dotenv(override=True)

# 2. ਸੁਰੱਖਿਅਤ ਤਰੀਕੇ ਨਾਲ Keys ਪੜ੍ਹਨ ਵਾਲਾ ਫੰਕਸ਼ਨ (ਲੈਪਟਾਪ ਅਤੇ ਮੋਬਾਈਲ/Cloud ਦੋਵਾਂ ਲਈ)
def get_secret(key_name):
    try:
        if key_name in st.secrets:
            return str(st.secrets[key_name]).strip()
    except Exception:
        pass
    return os.getenv(key_name, "").strip()

# 3. ਪੱਕੀ ਵਾਚਲਿਸਟ (Watchlist) ਸੈੱਟਅੱਪ
WATCHLIST_FILE = r"d:\C DC\dcments\watchlist.txt" if os.path.exists(r"d:\C DC\dcments") else "watchlist.txt"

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

# 4. Finvasia (Shoonya) API ਕਲਾਸ
class ShoonyaApiPy(NorenApi):
    def __init__(self):
        NorenApi.__init__(
            self,
            host='https://shoonya.com',
            websocket='wss://https://shoonya.com'
        )

st.set_page_config(page_title="Shoonya AI ਲਾਈਵ ਚਾਰਟ", layout="wide")
st.title("📈 Finvasia (Shoonya) ਸਿੱਧਾ ਲਾਈਵ ਚਾਰਟ ਅਤੇ AI ਵਿਸ਼ਲੇਸ਼ਕ")

if 'api' not in st.session_state:
    st.session_state.api = ShoonyaApiPy()
    st.session_state.logged_in = False

# --- Shoonya Live API ਲੌਗਇਨ ---
st.sidebar.header("🔌 Shoonya ਕਨੈਕਸ਼ਨ")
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
            st.sidebar.info("ℹ️ ਸ਼ਨੀਵਾਰ-ਐਤਵਾਰ ਨੂੰ Shoonya API ਸਰਵਰ ਮੇਨਟੇਨੈਂਸ ਕਾਰਨ ਬੰਦ ਰਹਿੰਦਾ ਹੈ।")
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

# --- Shoonya ਲਾਈਵ ਚਾਰਟ ਅਤੇ AI ਵਿਸ਼ਲੇਸ਼ਣ ---
if st.session_state.logged_in:
    shoonya_sym = f"{selected_stock.replace('.NS', '').replace('-EQ', '')}-EQ"
    search_res = st.session_state.api.searchscrip(exchange='NSE', searchtext=shoonya_sym)
    
    if search_res and search_res.get('values'):
        token = search_res['values'][0]['token']
        end_time = datetime.datetime.now()
        start_time = end_time - datetime.timedelta(days=5)
        
        ret_data = st.session_state.api.get_time_price_series(
            exchange='NSE',
            token=token,
            starttime=start_time.timestamp(),
            endtime=end_time.timestamp(),
            interval="5"
        )
        
        if ret_data and isinstance(ret_data, list):
            df = pd.DataFrame(ret_data).iloc[::-1]
            for col in ['into', 'inth', 'intl', 'intc', 'intv']:
                df[col] = pd.to_numeric(df[col])

            df['MA20'] = df['intc'].rolling(window=20).mean()
            fig = go.Figure()
            fig.add_trace(go.Candlestick(x=df['time'], open=df['into'], high=df['inth'], low=df['intl'], close=df['intc'], name="ਕੀਮਤ"))
            fig.add_trace(go.Scatter(x=df['time'], y=df['MA20'], mode='lines', name='20-Moving Average', line=dict(color='orange', width=2)))
            fig.update_layout(title=f"Shoonya ਲਾਈਵ ਚਾਰਟ: {shoonya_sym} (5-ਮਿੰਟ)", xaxis_rangeslider_visible=False, height=500)
            st.plotly_chart(fig, use_container_width=True)

            st.subheader("🤖 Gemini AI ਚਾਰਟ ਵਿਸ਼ਲੇਸ਼ਣ")
            last_5 = df[['time', 'into', 'inth', 'intl', 'intc']].tail(5).to_string()
            api_key = get_secret("GEMINI_API_KEY")
            client = genai.Client(api_key=api_key)
            response = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=f"ਤੁਸੀਂ ਸਟਾਕ ਚਾਰਟ ਵਿਸ਼ਲੇਸ਼ਕ ਹੋ। {shoonya_sym} ਦੇ ਆਖਰੀ 5 ਕੈਂਡਲਜ਼ ਦੇਖ ਕੇ ਆਮ ਪੰਜਾਬੀ ਵਿੱਚ ਮਾਰਕੀਟ ਦੀ ਮੂਵਮੈਂਟ ਸਮਝਾਓ (ਕੋਈ ਖਰੀਦਣ/ਵੇਚਣ ਦੀ ਸਲਾਹ ਨਾ ਦਿਓ):\n{last_5}"
            )
            st.info(response.text)
        else:
            st.warning("⚠️ ਇਸ ਸ਼ੇਅਰ ਦਾ ਹਾਲੀਆ ਚਾਰਟ ਡੇਟਾ ਨਹੀਂ ਮਿਲਿਆ।")
    else:
        st.error(f"❌ Shoonya ਵਿੱਚ {shoonya_sym} ਨਹੀਂ ਮਿਲਿਆ।")
else:
    st.info("👈 ਸ਼ੁਰੂ ਕਰਨ ਲਈ ਖੱਬੇ ਪਾਸੇ **'Shoonya ਨਾਲ ਸਿੱਧਾ ਜੁੜੋ'** ਬਟਨ 'ਤੇ ਕਲਿੱਕ ਕਰੋ।")
