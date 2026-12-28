from pathlib import Path

import streamlit as st

from modules.dashboard import exibir_dashboard
from modules.materias import exibir_materias
from modules.tarefas import exibir_tarefas
from modules.sessoes import exibir_sessoes


st.set_page_config(
    page_title="Study in Progress",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded",
)

css = Path(__file__).resolve().parent / "assets" / "style.css"
st.html(f"<style>{css.read_text(encoding='utf-8')}</style>")

st.sidebar.html(
    """
    <div class="sip-brand">
      <div class="sip-brand-sign">S<span>↗</span></div>
      <div><strong>Study in Progress</strong><small>Planeje seus estudos</small></div>
    </div>
    """)

pagina = st.sidebar.radio(
    "Navegação", ["Dashboard", "Sessões", "Matérias", "Tarefas"],
    label_visibility="collapsed", key="sip_navigation",
)

if pagina == "Dashboard":
    exibir_dashboard()
elif pagina == "Sessões":
    exibir_sessoes()
elif pagina == "Matérias":
    exibir_materias()
else:
    exibir_tarefas()
