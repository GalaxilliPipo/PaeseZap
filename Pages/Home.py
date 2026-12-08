import streamlit as st

st.title("PaeseZap")

PagesList = [
    st.Page("Pages/Chat.py", title="Chat"),
    st.Page("Pages/Settings.py", title="Configurações"),
]
