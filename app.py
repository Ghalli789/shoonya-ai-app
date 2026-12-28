import os
import datetime
import requests
import numpy as np
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
import yfinance as yf
import pyotp
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from dotenv import load_dotenv
from NorenRestApiPy.NorenApi import NorenApi
from google import genai
from streamlit_autorefresh import st_autorefresh

BASE_DIR = r"d:\C DC\dcments" if os.path.exists(r"d:\C DC\dcments") else "."
env_path = os.path.join(BASE_DIR, ".env")
if os.path.exists(env_path):
    load_dotenv(env_path, override=True)
else:
    load_dotenv(override=True)

def get_secret(key_name):
    try:
        if key_name in st.secrets:
            return str(st.secrets[key_name]).strip()
    except Exception:
        pass
    return os.getenv(key_name, "").strip()

def play_alert_sound():
    sound_html = "<script>var ctx = new (window.AudioContext || window.webkitAudioContext)();var osc = ctx.createOscillator();osc.type = 'sine';osc.frequency.setValueAtTime(880, ctx.currentTime);osc.connect(ctx.destination);osc.start();setTimeout(function() { osc.stop(); }, 600);</script>"
    components.html(sound_html, height=0)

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

class ShoonyaApiPy(NorenApi):
    def __init__(self):
        api_domain = "api" + "." + "shoonya" + "." + "com"
        NorenApi.__init__(
            self,
            host="https://" + api_domain + "/NorenWClientTP/",
            websocket="wss://" + api_domain + "/NorenWWebsocket/"
        )

st.set_page_config(page_title="Shoonya AI ਪ੍ਰੋ ਡੈਸ਼ਬੋਰਡ", layout="wide")
st.title("📊 Finvasia (Shoonya) AI ਪ੍ਰੋ ਚਾਰਟ, ਸਰਚ ਅਤੇ ਅਲਰਟ")

if 'api' not in st.session_state:
    st.session_state.api = ShoonyaApiPy()
    st.session_state.logged_in = False

if 'chat_history' not in st.session_state:
    st.session_state.chat_history = []

st.sidebar.header("🔄 ਲਾਈਵ ਆਟੋ-ਰਿਫ੍ਰੈਸ਼")
auto_refresh_on = st.sidebar.checkbox("ਆਟੋ-ਰਿਫ੍ਰੈਸ਼ ਚਾਲੂ ਕਰੋ", value=False)
refresh_sec = st.sidebar.selectbox("ਅੱਪਡੇਟ ਸਮਾਂ:", [5, 10, 30, 60, 300], index=2, format_func=lambda x: f"ਹਰ {x} ਸਕਿੰਟ ਬਾਅਦ")
if auto_refresh_on:
    st_autorefresh(interval=refresh_sec * 1000, key="live_market_refresh")

st.sidebar.header("🔌 ਮੋਡ ਚੁਣੋ")
app_mode = st.sidebar.radio("ਚਾਰਟ ਮੋਡ:", [
    "⚡ Free Live Market (ਬਿਨਾਂ ਬ੍ਰੋਕਰ ਸਰਵਰ ਦੇ)",
    "🌐 Shoonya Live (ਬ੍ਰੋਕਰ API + F&O)",
    "📂 Offline Saved Chart (ਬਿਨਾਂ ਇੰਟਰਨੈੱਟ)"
])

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
                st.session_state.api = ShoonyaApiPy()
                ret = st.session_state.api.login(
                    userid=user_id, password=password, twoFA=otp,
                    vendor_code=vendor_code, api_secret=api_secret, imei='abc1234'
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
st.sidebar.header("🔍 ਲਾਈਵ ਸਟਾਕ / F&O ਸਰਚ")
live_search_query = st.sidebar.text_input(
    "ਕੋਈ ਵੀ ਸ਼ੇਅਰ, NIFTY, FUT ਜਾਂ OPT ਲਿਖੋ:",
    placeholder="ਜਿਵੇਂ: RELIANCE, NIFTY, TATAMOTORS..."
)

selected_stock = None
selected_exchange = "NSE"
selected_token = None

if live_search_query.strip():
    q_text = live_search_query.strip().upper()
    search_matches = {}

    if st.session_state.logged_in:
        for exch in ["NSE", "NFO", "BSE"]:
            res = st.session_state.api.searchscrip(exchange=exch, searchtext=q_text)
            if res and res.get("values"):
                for item in res["values"][:12]:
                    label = f"{item['tsym']} ({exch})"
                    search_matches[label] = {"sym": item['tsym'], "exch": exch, "token": item['token']}
        else:
        yf_search_url = "".join(["https://", "query2.finance.", "yahoo.com", "/v1/finance/search"])
        headers = {"User-Agent": "Mozilla/5.0"}
        try:
            r = requests.get(yf_search_url, params={"q": q_text, "quotesCount": 15}, headers=headers, timeout=5).json()
            for q_item in r.get("quotes", []):
                sym = q_item.get("symbol", "")
                name = q_item.get("shortname", sym)
                if sym.endswith(".NS") or sym.endswith(".BO") or sym.startswith("^"):
                    clean_label = f"{sym.replace('.NS', '')} — {name}"
                    search_matches[clean_label] = {"sym": sym, "exch": "YF", "token": None}
        except Exception:
            pass


    if search_matches:
        chosen_label = st.sidebar.selectbox("👇 ਹੇਠਾਂ ਮਿਲਦੇ-ਜੁਲਦੇ ਸਟਾਕ ਚੁਣੋ:", list(search_matches.keys()))
        chosen_info = search_matches[chosen_label]
        selected_stock = chosen_info["sym"]
        selected_exchange = chosen_info["exch"]
        selected_token = chosen_info["token"]

        if st.sidebar.button("⭐ ਇਸ ਨੂੰ ਪੱਕੀ ਵਾਚਲਿਸਟ ਵਿੱਚ ਸੇਵ ਕਰੋ"):
            clean_to_save = selected_stock.replace(".NS", "").replace("-EQ", "")
            wl = load_watchlist()
            if clean_to_save not in wl:
                wl.append(clean_to_save)
                save_watchlist(wl)
                st.sidebar.success(f"✅ {clean_to_save} ਸੇਵ ਹੋ ਗਿਆ!")
    else:
        st.sidebar.warning("⚠️ ਕੋਈ ਮਿਲਦਾ-ਜੁਲਦਾ ਸਟਾਕ ਨਹੀਂ ਮਿਲਿਆ।")

st.sidebar.header("⭐ ਮੇਰੀ ਪੱਕੀ ਵਾਚਲਿਸਟ")
watchlist = load_watchlist()
watchlist_pick = st.sidebar.selectbox("ਜਾਂ ਸੇਵ ਕੀਤੀ ਵਾਚਲਿਸਟ ਵਿੱਚੋਂ ਚੁਣੋ:", watchlist)

if not selected_stock:
    selected_stock = watchlist_pick

st.sidebar.header("🔔 ਆਵਾਜ਼ ਵਾਲਾ ਪ੍ਰਾਈਸ ਅਲਰਟ")
target_high = st.sidebar.number_input("ਉੱਪਰਲਾ ਟਾਰਗੇਟ (₹):", min_value=0.0, value=0.0, step=1.0)
target_low = st.sidebar.number_input("ਹੇਠਲਾ ਸਟੌਪ-ਲੌਸ (₹):", min_value=0.0, value=0.0, step=1.0)

st.sidebar.header("📈 ਤਕਨੀਕੀ ਇੰਡੀਕੇਟਰ")
show_signals = st.sidebar.checkbox("🎯 AI Multi-Indicator BUY/SELL ਤੀਰ", value=True)
show_st = st.sidebar.checkbox("SuperTrend (10, 3)", value=True)
show_ema = st.sidebar.checkbox("EMA 20 ਅਤੇ EMA 50", value=True)
show_bb = st.sidebar.checkbox("Bollinger Bands", value=False)
show_rsi = st.sidebar.checkbox("RSI (14) ਮੀਟਰ", value=True)
show_macd = st.sidebar.checkbox("MACD (12, 26, 9)", value=True)
interval_min = st.sidebar.selectbox("ਕੈਂਡਲ ਸਮਾਂ (ਮਿੰਟ):", ["1", "5", "15", "60"], index=1)

tab1, tab2 = st.tabs(["📈 ਸਟਾਕ ਚਾਰਟ + ਅਲਰਟ + AI ਚੈਟ", "⛓️ NIFTY / BANKNIFTY / SENSEX ਆਪਸ਼ਨ ਚੇਨ"])

with tab1:
    df = pd.DataFrame()
    clean_sym = selected_stock.replace('.NS', '').replace('-EQ', '').upper()
    offline_file = os.path.join(BASE_DIR, f"offline_{clean_sym}_{interval_min}m.csv")

    if "Free Live Market" in app_mode:
        try:
            yf_sym = selected_stock if (selected_stock.endswith(".NS") or selected_stock.endswith(".BO") or selected_stock.startswith("^")) else f"{clean_sym}.NS"
            yf_int = f"{interval_min}m"
            yf_df = yf.download(yf_sym, period="5d", interval=yf_int, progress=False)
            if not yf_df.empty:
                if isinstance(yf_df.columns, pd.MultiIndex):
                    yf_df.columns = yf_df.columns.get_level_values(0)
                yf_df = yf_df.reset_index()
                time_col = 'Datetime' if 'Datetime' in yf_df.columns else 'Date'
                df = pd.DataFrame({
                    'time': yf_df[time_col].astype(str),
                    'into': pd.to_numeric(yf_df['Open']),
                    'inth': pd.to_numeric(yf_df['High']),
                    'intl': pd.to_numeric(yf_df['Low']),
                    'intc': pd.to_numeric(yf_df['Close']),
                    'intv': pd.to_numeric(yf_df['Volume'])
                })
                df.to_csv(offline_file, index=False)
                st.success(f"⚡ {clean_sym} ਦਾ ਲਾਈਵ ਮਾਰਕੀਟ ਚਾਰਟ ਚੱਲ ਰਿਹਾ ਹੈ!")
        except Exception as e:
            st.error(f"ਬੈਕਅੱਪ ਚਾਰਟ ਐਰਰ: {e}")

    elif "Shoonya Live" in app_mode:
        if st.session_state.logged_in:
            if selected_token:
                exch_to_use, token_to_use = selected_exchange, selected_token
            else:
                shoonya_sym = f"{clean_sym}-EQ"
                search_res = st.session_state.api.searchscrip(exchange='NSE', searchtext=shoonya_sym)
                exch_to_use = 'NSE'
                token_to_use = search_res['values'][0]['token'] if (search_res and search_res.get('values')) else None

            if token_to_use:
                end_time = datetime.datetime.now()
                start_time = end_time - datetime.timedelta(days=7)
                ret_data = st.session_state.api.get_time_price_series(
                    exchange=exch_to_use, token=token_to_use, starttime=start_time.timestamp(), endtime=end_time.timestamp(), interval=interval_min
                )
                if ret_data and isinstance(ret_data, list):
                    df = pd.DataFrame(ret_data).iloc[::-1].reset_index(drop=True)
                    for col in ['into', 'inth', 'intl', 'intc', 'intv']:
                        df[col] = pd.to_numeric(df[col])
                    df.to_csv(offline_file, index=False)
        else:
            st.info("👈 ਆਨਲਾਈਨ ਚਾਰਟ ਲਈ **'Shoonya ਨਾਲ ਸਿੱਧਾ ਜੁੜੋ'** ਦਬਾਓ, ਜਾਂ **'Free Live Market'** ਚੁਣੋ।")

    elif "Offline" in app_mode:
        if os.path.exists(offline_file):
            df = pd.read_csv(offline_file)
            st.success(f"📂 ਆਫ਼ਲਾਈਨ ਫਾਈਲ ਤੋਂ {clean_sym} ਦਾ ਚਾਰਟ ਲੋਡ ਕੀਤਾ ਗਿਆ ਹੈ।")
        else:
            st.warning(f"⚠️ ਅਜੇ ਤੱਕ {clean_sym} ਦਾ ਕੋਈ ਆਫ਼ਲਾਈਨ ਡੇਟਾ ਸੇਵ ਨਹੀਂ ਹੈ।")

    chart_context = f"ਯੂਜ਼ਰ {clean_sym} ਸ਼ੇਅਰ ਦੇਖ ਰਿਹਾ ਹੈ।"

    if not df.empty:
        latest_price = float(df['intc'].iloc[-1])

        if target_high > 0 and latest_price >= target_high:
            st.error(f"🚨 **PRICE ALERT!** {clean_sym} ਦੀ ਕੀਮਤ (₹{latest_price}) ਟਾਰਗੇਟ (₹{target_high}) ਤੋਂ ਉੱਪਰ ਪਹੁੰਚ ਗਈ ਹੈ!")
            play_alert_sound()
        if target_low > 0 and latest_price <= target_low:
            st.warning(f"⚠️ **STOP-LOSS ALERT!** {clean_sym} ਦੀ ਕੀਮਤ (₹{latest_price}) ਹੇਠਲੇ ਪੱਧਰ (₹{target_low}) ਤੋਂ ਹੇਠਾਂ ਆ ਗਈ ਹੈ!")
            play_alert_sound()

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

        bull_cond = (df['ST_Direction'] == True) & (df['EMA20'] > df['EMA50']) & (df['MACD'] > df['MACD_Signal']) & (df['RSI'] > 50) & (df['RSI'] < 75)
        bear_cond = (df['ST_Direction'] == False) & (df['EMA20'] < df['EMA50']) & (df['MACD'] < df['MACD_Signal']) & (df['RSI'] < 50) & (df['RSI'] > 25)
        df['Buy_Signal'] = np.where(bull_cond & (~bull_cond.shift(1).fillna(False)), df['intl'] * 0.997, np.nan)
        df['Sell_Signal'] = np.where(bear_cond & (~bear_cond.shift(1).fillna(False)), df['inth'] * 1.003, np.nan)

        total_rows = 1 + (1 if show_rsi else 0) + (1 if show_macd else 0)
        row_heights = [0.55, 0.22, 0.23] if total_rows == 3 else ([0.7, 0.3] if total_rows == 2 else [1.0])

                fig = make_subplots(rows=total_rows, cols=1, shared_xaxes=True, vertical_spacing=0.04, row_heights=row_heights)
        fig.add_trace(go.Candlestick(x=df['time'], open=df['into'], high=df['inth'], low=df['intl'], close=df['intc'], name="ਕੀਮਤ"), row=1, col=1)

        if target_high > 0:
            fig.add_hline(y=target_high, line_dash="dash", line_color="lime", annotation_text=f"Target: {target_high}", row=1, col=1)
        if target_low > 0:
            fig.add_hline(y=target_low, line_dash="dash", line_color="red", annotation_text=f"Alert Low: {target_low}", row=1, col=1)

        if show_st:
            fig.add_trace(go.Scatter(x=df['time'], y=df['SuperTrend'].where(df['ST_Direction'] == True), mode='lines', name='SuperTrend (Bullish)', line=dict(color='lime', width=2.5)), row=1, col=1)
            fig.add_trace(go.Scatter(x=df['time'], y=df['SuperTrend'].where(df['ST_Direction'] == False), mode='lines', name='SuperTrend (Bearish)', line=dict(color='red', width=2.5)), row=1, col=1)

        if show_signals:
            fig.add_trace(go.Scatter(
                x=df['time'], y=df['Buy_Signal'], mode='markers+text',
                name='AI BUY ਸਿਗਨਲ', text=['BUY']*len(df), textposition='bottom center',
                marker=dict(symbol='triangle-up', size=15, color='lime', line=dict(width=1.5, color='black'))
            ), row=1, col=1)
            fig.add_trace(go.Scatter(
                x=df['time'], y=df['Sell_Signal'], mode='markers+text',
                name='AI SELL ਸਿਗਨਲ', text=['SELL']*len(df), textposition='top center',
                marker=dict(symbol='triangle-down', size=15, color='red', line=dict(width=1.5, color='black'))
            ), row=1, col=1)


        if show_ema:
            fig.add_trace(go.Scatter(x=df['time'], y=df['EMA20'], mode='lines', name='EMA 20', line=dict(color='orange', width=1.5)), row=1, col=1)
            fig.add_trace(go.Scatter(x=df['time'], y=df['EMA50'], mode='lines', name='EMA 50', line=dict(color='cyan', width=1.5)), row=1, col=1)

        if show_bb:
            fig.add_trace(go.Scatter(x=df['time'], y=df['BB_Upper'], mode='lines', name='BB Upper', line=dict(color='gray', dash='dot')), row=1, col=1)
            fig.add_trace(go.Scatter(x=df['time'], y=df['BB_Lower'], mode='lines', name='BB Lower', line=dict(color='gray', dash='dot')), row=1, col=1)

        current_row = 2
        if show_rsi:
            fig.add_trace(go.Scatter(x=df['time'], y=df['RSI'], mode='lines', name='RSI (14)', line=dict(color='violet', width=2)), row=current_row, col=1)
            fig.add_hline(y=70, line_dash="dash", line_color="red", row=current_row, col=1)
            fig.add_hline(y=30, line_dash="dash", line_color="green", row=current_row, col=1)
            fig.update_yaxes(title_text="RSI", range=[0, 100], row=current_row, col=1)
            current_row += 1

        if show_macd:
            colors = ['green' if val >= 0 else 'red' for val in df['MACD_Hist']]
            fig.add_trace(go.Bar(x=df['time'], y=df['MACD_Hist'], name='MACD Hist', marker_color=colors), row=current_row, col=1)
            fig.add_trace(go.Scatter(x=df['time'], y=df['MACD'], mode='lines', name='MACD Line', line=dict(color='dodgerblue', width=1.5)), row=current_row, col=1)
            fig.add_trace(go.Scatter(x=df['time'], y=df['MACD_Signal'], mode='lines', name='Signal Line', line=dict(color='orange', width=1.5)), row=current_row, col=1)
            fig.update_yaxes(title_text="MACD", row=current_row, col=1)

        fig.update_layout(title=f"ਚਾਰਟ: {clean_sym} ({interval_min}-ਮਿੰਟ)", xaxis_rangeslider_visible=False, height=650)
        st.plotly_chart(fig, use_container_width=True)
        mode='markers+text', name='AI BUY ਸਿਗਨਲ', text=['BUY']*len(df), textposition='bottom center', marker=dict(symbol='triangle-up', size=15, color='lime', line=dict(width=1.5, color='black'))), row=1, col=1)
        col_btn1, col_btn2 = st.columns(2)
        with col_btn1:
            chart_html = fig.to_html(include_plotlyjs='cdn')
            st.download_button(
                label=f"📥 {clean_sym} ਚਾਰਟ ਫਾਈਲ ਡਾਊਨਲੋਡ ਕਰੋ",
                data=chart_html,
                file_name=f"{clean_sym}_chart.html",
                mime="text/html"
            )
        with col_btn2:
            if st.button("🧠 ਸਾਰੇ 5 ਇੰਡੀਕੇਟਰਾਂ ਦਾ AI ਸਿਗਨਲ ਵਿਸ਼ਲੇਸ਼ਣ ਲਓ"):
                try:
                    latest = df.iloc[-1]
                    st_txt = "Bullish (ਹਰਾ)" if latest['ST_Direction'] else "Bearish (ਲਾਲ)"
                    ema_txt = "Bullish (EMA20 > EMA50)" if latest['EMA20'] > latest['EMA50'] else "Bearish (EMA20 < EMA50)"
                    macd_txt = "Bullish (MACD > Signal)" if latest['MACD'] > latest['MACD_Signal'] else "Bearish (MACD < Signal)"
                    bb_txt = "Upper Band ਦੇ ਨੇੜੇ" if latest['intc'] > latest['SMA20'] else "Lower Band ਦੇ ਨੇੜੇ"

                    full_ind_data = (
                        f"ਸ਼ੇਅਰ: {clean_sym} | ਮੌਜੂਦਾ ਕੀਮਤ: ₹{latest['intc']}\n"
                        f"1. SuperTrend (10,3): {st_txt} (ਪੱਧਰ: {round(latest['SuperTrend'], 2)})\n"
                        f"2. EMA 20 vs 50: {ema_txt} (EMA20: {round(latest['EMA20'], 2)}, EMA50: {round(latest['EMA50'], 2)})\n"
                        f"3. RSI (14): {round(latest['RSI'], 2)}\n"
                        f"4. MACD: {macd_txt} (MACD: {round(latest['MACD'], 2)}, Signal: {round(latest['MACD_Signal'], 2)})\n"
                        f"5. Bollinger Bands: {bb_txt} (Upper: {round(latest['BB_Upper'], 2)}, Lower: {round(latest['BB_Lower'], 2)})"
                    )
                    client = genai.Client(api_key=get_secret("GEMINI_API_KEY"))
                    ai_prompt = (
                        "ਤੁਸੀਂ ਇੱਕ ਤਕਨੀਕੀ ਚਾਰਟ ਵਿਸ਼ਲੇਸ਼ਕ ਹੋ। ਹੇਠਾਂ ਦਿੱਤੇ ਸਾਰੇ 5 ਇੰਡੀਕੇਟਰਾਂ ਦਾ ਇਕੱਠਾ ਵਿਸ਼ਲੇਸ਼ਣ ਕਰਕੇ ਪੰਜਾਬੀ ਵਿੱਚ ਦੱਸੋ:\n"
                        "1. ਪੰਜਾਂ ਵਿੱਚੋਂ ਕਿੰਨੇ ਇੰਡੀਕੇਟਰ ਤੇਜ਼ੀ (Bullish) ਅਤੇ ਕਿੰਨੇ ਮੰਦੀ (Bearish) ਦਿਖਾ ਰਹੇ ਹਨ?\n"
                        "2. ਸਾਰਿਆਂ ਨੂੰ ਮਿਲਾ ਕੇ ਤਕਨੀਕੀ ਸਿਗਨਲ (Strong Bullish / Bullish / Neutral / Bearish / Strong Bearish) ਕੀ ਬਣ ਰਿਹਾ ਹੈ?\n"
                        "(ਨੋਟ: ਕੋਈ ਸਿੱਧੀ ਖਰੀਦਣ ਜਾਂ ਵੇਚਣ ਦੀ ਸਲਾਹ ਨਾ ਦਿਓ, ਸਿਰਫ਼ ਤਕਨੀਕੀ ਸੰਕੇਤ ਸਮਝਾਓ।)\n"
                        + full_ind_data
                    )
                    with st.spinner("AI ਸਾਰੇ 5 ਇੰਡੀਕੇਟਰਾਂ ਨੂੰ ਮਿਲਾ ਕੇ ਸਿਗਨਲ ਤਿਆਰ ਕਰ ਰਿਹਾ ਹੈ..."):
                        res = client.models.generate_content(model="gemini-3.5-flash-lite", contents=ai_prompt)
                        st.info(res.text)
                except Exception as e:
                    st.error(f"AI ਵਿਸ਼ਲੇਸ਼ਣ ਵਿੱਚ ਸਮੱਸਿਆ: {e}")

        latest = df.iloc[-1]
        st_status = "ਉੱਪਰ ਵੱਲ (Bullish)" if latest['ST_Direction'] else "ਹੇਠਾਂ ਵੱਲ (Bearish)"
        chart_context = f"ਸ਼ੇਅਰ: {clean_sym} | ਕੀਮਤ: {latest['intc']} | SuperTrend: {st_status} | MACD: {round(latest['MACD'], 2)} | RSI: {round(latest['RSI'], 2)}"

    st.divider()
    st.subheader("💬 AI ਚਾਰਟ ਸਹਾਇਕ ਨਾਲ ਗੱਲਬਾਤ ਕਰੋ")
    if st.button("🗑️ ਚੈਟ ਸਾਫ਼ ਕਰੋ"):
        st.session_state.chat_history = []
        st.rerun()

    for msg in st.session_state.chat_history:
        with st.chat_message(msg["role"]):
            st.write(msg["content"])

    user_question = st.chat_input("ਚਾਰਟ ਜਾਂ ਸਟਾਕ ਮਾਰਕੀਟ ਬਾਰੇ ਸਵਾਲ ਪੰਜਾਬੀ ਵਿੱਚ ਲਿਖੋ...")
    if user_question:
        st.session_state.chat_history.append({"role": "user", "content": user_question})
        with st.chat_message("user"):
            st.write(user_question)
        with st.chat_message("assistant"):
            try:
                client = genai.Client(api_key=get_secret("GEMINI_API_KEY"))
                history_text = "\n".join([f"{m['role']}: {m['content']}" for m in st.session_state.chat_history[-6:]])
                prompt = f"ਤੁਸੀਂ ਪੰਜਾਬੀ ਸਟਾਕ ਮਾਰਕੀਟ ਅਤੇ ਤਕਨੀਕੀ ਚਾਰਟ ਸਹਾਇਕ ਹੋ। ਸਪੱਸ਼ਟ ਪੰਜਾਬੀ ਵਿੱਚ ਜਵਾਬ ਦਿਓ (ਕੋਈ ਖਰੀਦਣ/ਵੇਚਣ ਦੀ ਸਲਾਹ ਨਾ ਦਿਓ)।\n{chart_context}\nਪਿਛਲੀ ਗੱਲਬਾਤ:\n{history_text}\nਸਵਾਲ: {user_question}"
                response = client.models.generate_content(model="gemini-3.5-flash-lite", contents=prompt)
                st.write(response.text)
                st.session_state.chat_history.append({"role": "assistant", "content": response.text})
            except Exception as e:
                st.error(f"📴 AI ਨਾਲ ਜੁੜਨ ਵਿੱਚ ਸਮੱਸਿਆ: {e}")

with tab2:
    st.subheader("⛓️ NIFTY, BANKNIFTY ਅਤੇ SENSEX ਲਾਈਵ ਇੰਡੈਕਸ ਅਤੇ ਆਪਸ਼ਨ ਚੇਨ")
    col1, col2 = st.columns(2)
    index_choice = col1.selectbox("ਇੰਡੈਕਸ ਚੁਣੋ:", ["NIFTY", "BANKNIFTY", "SENSEX"])
    strike_count = col2.slider("ਉੱਪਰ-ਹੇਠਾਂ ਕਿੰਨੀਆਂ ਸਟ੍ਰਾਈਕਾਂ (Strikes) ਦੇਖਣੀਆਂ ਹਨ?", 3, 15, 6)

    if st.session_state.logged_in:
        if st.button("🔄 Shoonya ਲਾਈਵ ਆਪਸ਼ਨ ਚੇਨ ਲਿਆਓ") or auto_refresh_on:
            try:
                if index_choice == "NIFTY":
                    idx_exch, opt_exch, idx_token = "NSE", "NFO", "26000"
                elif index_choice == "BANKNIFTY":
                    idx_exch, opt_exch, idx_token = "NSE", "NFO", "26009"
                else:
                    idx_exch, opt_exch, idx_token = "BSE", "BFO", "1"

                quote = st.session_state.api.get_quotes(exchange=idx_exch, token=idx_token)
                spot_price = float(quote['lp'])
                st.metric(label=f"{index_choice} ਮੌਜੂਦਾ ਸਪੌਟ ਕੀਮਤ (Spot Price)", value=f"₹{spot_price}")

                search_opt = st.session_state.api.searchscrip(exchange=opt_exch, searchtext=f"{index_choice} ")
                if search_opt and search_opt.get('values'):
                    sample_tsym = search_opt['values'][0]['tsym']
                    oc_data = st.session_state.api.get_option_chain(
                        exchange=opt_exch, tradingsymbol=sample_tsym, strikeprice=spot_price, count=strike_count
                    )
                    if oc_data and oc_data.get('values'):
                        oc_df = pd.DataFrame(oc_data['values'])
                        cols_to_show = [c for c in ['tsym', 'optt', 'strprc', 'lp', 'oi', 'v'] if c in oc_df.columns]
                        st.dataframe(oc_df[cols_to_show], use_container_width=True)
            except Exception as e:
                st.error(f"Shoonya ਆਪਸ਼ਨ ਚੇਨ ਐਰਰ: {e}")
    else:
        st.info("ℹ️ Shoonya API ਸਰਵਰ ਡਾਊਨ/ਲੌਗਇਨ ਨਾ ਹੋਣ ਕਰਕੇ ਹੇਠਾਂ **Free Live Index ਡੇਟਾ** ਚੱਲ ਰਿਹਾ ਹੈ:")
        try:
            yf_idx_map = {"NIFTY": "^NSEI", "BANKNIFTY": "^NSEBANK", "SENSEX": "^BSESN"}
            idx_df = yf.download(yf_idx_map[index_choice], period="2d", interval="5m", progress=False)
            if not idx_df.empty:
                if isinstance(idx_df.columns, pd.MultiIndex):
                    idx_df.columns = idx_df.columns.get_level_values(0)
                idx_df = idx_df.reset_index()
                curr_spot = round(float(idx_df['Close'].iloc[-1]), 2)
                prev_spot = round(float(idx_df['Close'].iloc[-2]), 2)
                diff = round(curr_spot - prev_spot, 2)
                st.metric(label=f"⚡ {index_choice} ਲਾਈਵ ਸਪੌਟ ਕੀਮਤ", value=f"{curr_spot}", delta=f"{diff}")

                t_col = 'Datetime' if 'Datetime' in idx_df.columns else 'Date'
                fig_idx = go.Figure(data=[go.Candlestick(
                    x=idx_df[t_col].astype(str),
                    open=idx_df['Open'], high=idx_df['High'], low=idx_df['Low'], close=idx_df['Close']
                )])
                fig_idx.update_layout(title=f"{index_choice} ਲਾਈਵ 5-ਮਿੰਟ ਚਾਰਟ", xaxis_rangeslider_visible=False, height=450)
                st.plotly_chart(fig_idx, use_container_width=True)
        except Exception as e:
            st.error(f"ਇੰਡੈਕਸ ਡੇਟਾ ਲਿਆਉਣ ਵਿੱਚ ਐਰਰ: {e}")
