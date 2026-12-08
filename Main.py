import streamlit as st
from streamlit_cookies_controller import CookieController
from Auth.AuthManager import AuthManager

st.set_page_config(
    page_title="PaeseZap",
    page_icon=":material/chat:",
    layout="wide",
)

Cookies = CookieController(key="PaeseZapCookies")

if "AuthService" not in st.session_state:
    st.session_state["AuthService"] = AuthManager("Auth/Accounts.json", "Auth/Sessions.json")

if "LoggedUser" not in st.session_state:
    st.session_state["LoggedUser"] = None

AuthService: AuthManager = st.session_state["AuthService"]

# Se acabou de logar pedindo "Manter conectado", grava o cookie agora
PendingToken = st.session_state.pop("PendingCookieToken", None)
if PendingToken:
    Cookies.set("PaeseZapToken", PendingToken, max_age=30 * 24 * 60 * 60)

if st.session_state.pop("PendingCookieRemove", False):
    AllCookies = Cookies.getAll() or {}
    OldToken = AllCookies.get("PaeseZapToken")
    if OldToken:
        AuthService.RevokeSessionToken(OldToken)
    Cookies.remove("PaeseZapToken")

# Tenta restaurar sessao via cookie ao abrir o site
if not st.session_state["LoggedUser"]:
    AllCookies = Cookies.getAll() or {}
    SavedToken = AllCookies.get("PaeseZapToken")
    if SavedToken:
        RestoredUser = AuthService.ValidateSessionToken(SavedToken)
        if RestoredUser:
            st.session_state["LoggedUser"] = RestoredUser

if not st.session_state["LoggedUser"]:
    LoginPage = st.Page("Pages/LogIn.py", title="Entrar", default=True)
    CurrentPage = st.navigation([LoginPage], position="hidden")
else:
    PagesList = [
        st.Page("Pages/Home.py", title="Home", default=True),
        st.Page("Pages/Chat.py", title="Chat"),
        st.Page("Pages/Settings.py", title="Configurações"),
    ]
    CurrentPage = st.navigation(PagesList, position="top")

st.subheader("Patrocinado pelo Trilingo")
st.image(image="Assets/Trilingo.png", width=100)
st.link_button("Trilingo", "https://https://trilingo.streamlit.app/")

CurrentPage.run()   
