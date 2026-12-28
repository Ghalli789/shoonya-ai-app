        col_btn1, col_btn2 = st.columns(2)
        with col_btn1:
            if 'fig' in locals():
                chart_html = fig.to_html(include_plotlyjs='cdn')
                st.download_button(
                    label=f"📥 {clean_sym} AI ਚਾਰਟ ਡਾਊਨਲੋਡ ਕਰੋ",
                    data=chart_html,
                    file_name=f"{clean_sym}_chart.html",
                    mime="text/html"
                )
            else:
                st.info("💡 AI ਚਾਰਟ ਡਾਊਨਲੋਡ ਕਰਨ ਲਈ ਉੱਪਰ 'ਪ੍ਰੋ AI 5-ਇੰਡੀਕੇਟਰ ਚਾਰਟ' ਚੁਣੋ।")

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
        st.info("ℹ️ Shoonya OAuth ਲੌਗਇਨ ਨਾ ਹੋਣ ਕਰਕੇ ਹੇਠਾਂ **Free Live Index ਡੇਟਾ** ਚੱਲ ਰਿਹਾ ਹੈ:")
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
