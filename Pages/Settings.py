import streamlit as st
from Auth.AuthManager import AuthManager

st.title("Configurações")

CurrentUser = st.session_state.get("LoggedUser")
if not CurrentUser:
    st.stop()

st.subheader("Conta conectada")
st.write(f"**Nickname:** {CurrentUser['Nickname']}")
st.write(f"**Usuário:** `{CurrentUser['Username']}`")

if st.button("Sair da conta / Trocar usuário", type="primary"):
    st.session_state["PendingCookieRemove"] = True
    st.session_state["LoggedUser"] = None
    st.rerun()
