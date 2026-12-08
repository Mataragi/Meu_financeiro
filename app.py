import streamlit as st

from components.mobile import render_mobile
from services.logging_config import configurar_logging

configurar_logging()

st.set_page_config(page_title="Financeiro Pro", layout="wide")
st.title("💰 Financeiro Pro")
render_mobile()
