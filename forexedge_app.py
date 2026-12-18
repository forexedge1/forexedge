#!/usr/bin/env python3
"""
ForexEdge - App Web Mobile-First
Link que abre no navegador (celular e computador)
"""

import streamlit as st
from datetime import datetime, timezone
from forexedge_engine import run_full_scan, get_strategy_ranking

# ==================== CONFIG DA PÁGINA ====================
st.set_page_config(
    page_title="ForexEdge",
    page_icon="📈",
    layout="centered",
    initial_sidebar_state="collapsed"
)

# CSS mobile-friendly
st.markdown("""
<style>
    .stApp {
        max-width: 480px;
        margin: 0 auto;
    }
    .stButton>button {
        width: 100%;
        border-radius: 10px;
        height: 48px;
        font-weight: 600;
    }
    div[data-testid="stMetricValue"] {
        font-size: 16px !important;
    }
    div[data-testid="stMetricLabel"] {
        font-size: 12px !important;
    }
</style>
""", unsafe_allow_html=True)

# ==================== USUÁRIOS (MVP) ====================
VALID_USERS = {
    "admin": "forexedge2026",
    "demo": "demo123",
    "cliente": "edge29"
}

# ==================== LOGIN ====================
def show_login():
    st.markdown("<h1 style='text-align:center;'>📈 ForexEdge</h1>", unsafe_allow_html=True)
    st.markdown("<p style='text-align:center; color:gray;'>Day Trade Forex</p>", unsafe_allow_html=True)
    st.markdown("---")
    
    with st.form("login_form"):
        st.subheader("Entrar na sua conta")
        username = st.text_input("Usuário", placeholder="seu usuário")
        password = st.text_input("Senha", type="password", placeholder="sua senha")
        submit = st.form_submit_button("Acessar")
        
        if submit:
            if username in VALID_USERS and VALID_USERS[username] == password:
                st.session_state.authenticated = True
                st.session_state.username = username
                st.rerun()
            else:
                st.error("Usuário ou senha incorretos")
    
    st.markdown("---")
    st.info("""
**Planos a partir de R$ 29/mês**

✅ Sinais de Day Trade  
✅ Várias estratégias + Ranking  
✅ Acesso fácil pelo celular  

Fale conosco para assinar.
""")


# ==================== DASHBOARD ====================
def show_dashboard():
    col1, col2 = st.columns([3, 1])
    with col1:
        st.markdown("### 📈 ForexEdge")
    with col2:
        if st.button("Sair"):
            st.session_state.authenticated = False
            st.session_state.username = None
            st.rerun()
    
    st.caption(f"Olá, **{st.session_state.username}** • {datetime.now(timezone.utc).strftime('%H:%M')} UTC")
    
    if st.button("🔄 Atualizar sinais", use_container_width=True):
        st.cache_data.clear()
        st.rerun()
    
    with st.spinner("Analisando o mercado..."):
        signals = get_signals()
    
    if not signals:
        st.warning("Nenhum sinal forte no momento.\nTente novamente em alguns minutos.")
        return
    
    # Ranking
    ranking = get_strategy_ranking(signals)
    st.markdown("#### 📊 Ranking das Estratégias")
    
    for name, data in ranking.items():
        st.markdown(f"**{name}** → Score médio `{data['avg_score']}` • {data['count']} sinais")
    
    st.markdown("---")
    st.markdown(f"#### 🔥 Sinais ({len(signals)})")
    
    for i, s in enumerate(signals[:8], 1):
        is_long = s["direction"] == "LONG"
        direction_text = "🟢 LONG" if is_long else "🔴 SHORT"
        
        st.markdown(f"**{s['pair']}**  {direction_text}  |  {s['strategy']}  |  Score **{s['score']}**")
        
        c1, c2, c3 = st.columns(3)
        c1.metric("Entrada", f"{s['price']}")
        c2.metric("Stop", f"{s['sl']}")
        c3.metric("Alvo", f"{s['tp']}")
        
        c4, c5 = st.columns(2)
        c4.metric("Risco", f"{s['risk_pips']} pips")
        c5.metric("R:R", f"1:{s['rr']}")
        
        with st.expander("Ver motivos da confluência"):
            for reason in s["reasons"]:
                st.write(f"• {reason}")
            st.caption(f"RSI: {s['rsi']} | Candle: {s['time']}")
        
        st.markdown("---")
    
    st.caption("⚠️ Ferramenta de análise técnica. Não é recomendação financeira. Trading envolve risco de perda.")


@st.cache_data(ttl=120)
def get_signals():
    return run_full_scan()


# ==================== MAIN ====================
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False
    st.session_state.username = None

if st.session_state.authenticated:
    show_dashboard()
else:
    show_login()
