import streamlit as st

from modules.materias import exibir_materias


st.set_page_config(
    page_title="StudyFlow",
    page_icon="📚",
    layout="wide"
)

exibir_materias()