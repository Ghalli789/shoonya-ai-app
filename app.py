import os
import datetime
import pandas as pd
import streamlit as st
import pyotp
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from dotenv import load_dotenv
from NorenRestApiPy.NorenApi import NorenApi
from google import genai

# 1. ਲੋਕਲ ਕੰਪਿਊਟਰ ਲਈ .env ਫਾਈਲ ਲੋਡ ਕਰਨਾ
if os.path.exists(r"d:\C DC\dcments\.env"):
    load_dotenv(r"d:\C DC\dcments\.env", override=True)
else:
    load_dotenv(override=True)

# 2. ਸੁਰੱਖਿਅਤ ਤਰੀਕੇ ਨਾਲ Keys ਪੜ੍ਹਨ ਵਾਲਾ ਫੰਕਸ਼ਨ
def get_secret(key_name):
    try:
        if key_name in st.secrets:
            return str(st.secrets[key_name]).strip()
    except Exception:
        pass
    return os.getenv(key_name, "").strip()

# 3. ਪੱਕੀ ਵਾਚਲਿਸਟ (Watchlist)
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

st.set_page_config(page_title="Shoonya AI ਤਕਨੀਕੀ ਚਾਰਟ", layout="wide")
st.title("📊 Finvasia (Shoonya) ਤਕਨੀਕੀ ਇੰਡੀਕੇਟਰ ਅਤੇ AI ਵਿਸ਼ਲੇਸ਼ਕ")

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

# --- ਪੱਕੀ ਵਾਚਲਿਸਟ ---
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

# --- ਤਕਨੀਕੀ ਇੰਡੀਕੇਟਰ ਚੁਣਨ ਲਈ ਸੈਟਿੰਗਜ਼ ---
st.sidebar.header("📈 ਤਕਨੀਕੀ ਇੰਡੀਕੇਟਰ (Indicators)")
show_ema = st.sidebar.checkbox("EMA 20 ਅਤੇ EMA 50 ਲਾਈਨਾਂ ਦਿਖਾਓ", value=True)
show_bb = st.sidebar.checkbox("Bollinger Bands (ਘੇਰਾ) ਦਿਖਾਓ", value=False)
show_rsi = st.sidebar.checkbox("RSI (14) ਮੀਟਰ ਦਿਖਾਓ", value=True)
interval_min = st.sidebar.selectbox("ਕੈਂਡਲ ਦਾ ਸਮਾਂ (ਮਿੰਟਾਂ ਵਿੱਚ):", ["1", "5", "15", "60"], index=1)

# --- Shoonya ਲਾਈਵ ਚਾਰਟ ਅਤੇ AI ਵਿਸ਼ਲੇਸ਼ਣ ---
if st.session_state.logged_in:
    shoonya_sym = f"{selected_stock.replace('.NS', '').replace('-EQ', '')}-EQ"
    search_res = st.session_state.api.searchscrip(exchange='NSE', searchtext=shoonya_sym)
    
    if search_res and search_res.get('values'):
        token = search_res['values'][0]['token']
        end_time = datetime.datetime.now()
        start_time = end_time - datetime.timedelta(days=7)
        
        ret_data = st.session_state.api.get_time_price_series(
            exchange='NSE',
            token=token,
            starttime=start_time.timestamp(),
            endtime=end_time.timestamp(),
            interval=interval_min
        )
        
        if ret_data and isinstance(ret_data, list):
            df = pd.DataFrame(ret_data).iloc[::-1].reset_index(drop=True)
            for col in ['into', 'inth', 'intl', 'intc', 'intv']:
                df[col] = pd.to_numeric(df[col])

            # 1. EMA 20 ਅਤੇ EMA 50 ਗਣਨਾ
            df['EMA20'] = df['intc'].ewm(span=20, adjust=False).mean()
            df['EMA50'] = df['intc'].ewm(span=50, adjust=False).mean()

            # 2. Bollinger Bands ਗਣਨਾ
            df['SMA20'] = df['intc'].rolling(window=20).mean()
            df['STD20'] = df['intc'].rolling(window=20).std()
            df['BB_Upper'] = df['SMA20'] + (df['STD20'] * 2)
            df['BB_Lower'] = df['SMA20'] - (df['STD20'] * 2)

            # 3. RSI (14) ਗਣਨਾ
            delta = df['intc'].diff()
            gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
            rs = gain / loss
            df['RSI'] = 100 - (100 / (1 + rs))

            # ਚਾਰਟ ਬਣਾਉਣਾ (ਉੱਪਰ ਕੈਂਡਲ ਚਾਰਟ, ਹੇਠਾਂ RSI)
            rows = 2 if show_rsi else 1
            row_heights = [0.7, 0.3] if show_rsi else [1.0]
            fig = make_subplots(rows=rows, cols=1, shared_xaxes=True, vertical_spacing=0.05, row_heights=row_heights)

            # ਮੁੱਖ ਕੈਂਡਲਸਟਿੱਕ ਚਾਰਟ
            fig.add_trace(go.Candlestick(
                x=df['time'], open=df['into'], high=df['inth'], low=df['intl'], close=df['intc'], name="ਕੀਮਤ"
            ), row=1, col=1)

            if show_ema:
                fig.add_trace(go.Scatter(x=df['time'], y=df['EMA20'], mode='lines', name='EMA 20 (ਤੇਜ਼)', line=dict(color='orange', width=1.5)), row=1, col=1)
                fig.add_trace(go.Scatter(x=df['time'], y=df['EMA50'], mode='lines', name='EMA 50 (ਹੌਲੀ)', line=dict(color='cyan', width=1.5)), row=1, col=1)

            if show_bb:
                fig.add_trace(go.Scatter(x=df['time'], y=df['BB_Upper'], mode='lines', name='BB Upper', line=dict(color='gray', dash='dot')), row=1, col=1)
                fig.add_trace(go.Scatter(x=df['time'], y=df['BB_Lower'], mode='lines', name='BB Lower', line=dict(color='gray', dash='dot')), row=1, col=1)

            if show_rsi:
                fig.add_trace(go.Scatter(x=df['time'], y=df['RSI'], mode='lines', name='RSI (14)', line=dict(color='violet', width=2)), row=2, col=1)
                fig.add_hline(y=70, line_dash="dash", line_color="red", row=2, col=1)
                fig.add_hline(y=30, line_dash="dash", line_color="green", row=2, col=1)
                fig.update_yaxes(title_text="RSI", range=[0, 100], row=2, col=1)

            fig.update_layout(title=f"Shoonya ਲਾਈਵ ਚਾਰਟ: {shoonya_sym} ({interval_min}-ਮਿੰਟ)", xaxis_rangeslider_visible=False, height=650)
            st.plotly_chart(fig, use_container_width=True)

            # Gemini AI ਤਕਨੀਕੀ ਰਿਪੋਰਟ
            st.subheader("🤖 Gemini AI ਤਕਨੀਕੀ ਇੰਡੀਕੇਟਰ ਰਿਪੋਰਟ")
            latest = df.iloc[-1]
            summary_data = f"""
            ਸ਼ੇਅਰ: {shoonya_sym}
            ਮੌਜੂਦਾ ਕੀਮਤ: {latest['intc']}
            EMA 20: {round(latest['EMA20'], 2)} | EMA 50: {round(latest['EMA50'], 2)}
            RSI (14): {round(latest['RSI'], 2)}
            Bollinger Upper: {round(latest['BB_Upper'], 2)} | Lower: {round(latest['BB_Lower'], 2)}
            """
            api_key = get_secret("GEMINI_API_KEY")
            client = genai.Client(api_key=api_key)
            response = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=f"ਤੁਸੀਂ ਤਕਨੀਕੀ ਚਾਰਟ ਵਿਸ਼ਲੇਸ਼ਕ ਹੋ। ਹੇਠਾਂ ਦਿੱਤੇ ਇੰਡੀਕੇਟਰਾਂ (EMA, RSI, Bollinger Bands) ਦੇ ਆਧਾਰ 'ਤੇ ਆਮ ਪੰਜਾਬੀ ਵਿੱਚ ਸਮਝਾਓ ਕਿ ਚਾਰਟ ਕੀ ਸੰਕੇਤ ਦੇ ਰਿਹਾ ਹੈ (ਕੋਈ ਖਰੀਦਣ ਜਾਂ ਵੇਚਣ ਦੀ ਸਲਾਹ ਨਾ ਦਿਓ, ਸਿਰਫ਼ ਤਕਨੀਕੀ ਸਥਿਤੀ ਸਮਝਾਓ):\n{summary_data}"
            )
            st.info(response.text)
        else:
            st.warning("⚠️ ਇਸ ਸ਼ੇਅਰ ਦਾ ਹਾਲੀਆ ਚਾਰਟ ਡੇਟਾ ਨਹੀਂ ਮਿਲਿਆ।")
    else:
        st.error(f"❌ Shoonya ਵਿੱਚ {shoonya_sym} ਨਹੀਂ ਮਿਲਿਆ।")
else:
    st.info("👈 ਸ਼ੁਰੂ ਕਰਨ ਲਈ ਖੱਬੇ ਪਾਸੇ **'Shoonya ਨਾਲ ਸਿੱਧਾ ਜੁੜੋ'** ਬਟਨ 'ਤੇ ਕਲਿੱਕ ਕਰੋ।")
