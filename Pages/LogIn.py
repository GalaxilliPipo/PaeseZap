import streamlit as st
from Auth.AuthManager import AuthManager

if "AuthService" not in st.session_state:
    st.session_state["AuthService"] = AuthManager("Auth/Accounts.json", "Auth/Sessions.json")

AuthService: AuthManager = st.session_state["AuthService"]

st.title("PaeseZap")
st.write("Entre com seu usuário e senha para acessar o chat.")

with st.form("LoginForm"):
    InputUser = st.text_input("Usuário")
    InputPassword = st.text_input("Senha", type="password")
    KeepLogged = st.checkbox("Manter conectado", value=True)
    Submitted = st.form_submit_button("Entrar", type="primary", use_container_width="true")

if Submitted:
    if InputPassword and not InputPassword.isascii():
        st.error("A senha não pode conter caracteres não ASCII (como acentos ou emojis).")
    else:
        Ok, UserInfo = AuthService.AuthenticateUser(InputUser, InputPassword)
        if Ok and UserInfo:
            st.session_state["LoggedUser"] = UserInfo
            if KeepLogged:
                NewToken = AuthService.CreateSessionToken(UserInfo["Username"], DaysValid=30)
                st.session_state["PendingCookieToken"] = NewToken
            st.rerun()
        else:
            st.error("Usuário ou senha inválidos.")
