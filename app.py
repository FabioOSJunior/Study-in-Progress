
import streamlit as st

from modules.materias import exibir_materias
from modules.tarefas import exibir_tarefas


st.set_page_config(
    page_title="Study in Progress",
    page_icon="📚",
    layout="wide"
)

st.sidebar.title("📚 Study in Progress")

pagina = st.sidebar.radio(
    "Navegação",
    ["Matérias", "Tarefas"]
)

if pagina == "Matérias":
    exibir_materias()

elif pagina == "Tarefas":
    exibir_tarefas()
