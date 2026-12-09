import streamlit as st
from Auth.AuthManager import AuthManager
from Storage.MessageDatabase import MessageDatabase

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
    st.session_state["AuthCheckDone"] = True
    st.rerun()

if CurrentUser["Username"] == "Benjamim":
    st.divider()
    st.subheader("Administração")
    if st.button("Apagar todas as mensagens do chat"):
        if "MessageDb" not in st.session_state:
            SecretKey = st.secrets.get("PAESEZAP_KEY")
            st.session_state["MessageDb"] = MessageDatabase(
                DbPath="Storage/PaeseZap.db",
                SecretKey=SecretKey,
            )
        st.session_state["MessageDb"].ClearMessages()
        st.success("Histórico do chat apagado.")

st.subheader("Patrocinado pelo Trilingo")
st.image(image="Assets/Trilingo.png", width=100)
st.link_button("Trilingo", "https://trilingo.streamlit.app/")
