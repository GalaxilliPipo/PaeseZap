import streamlit as st
from streamlit_cookies_controller import CookieController
from Auth.AuthManager import AuthManager

st.set_page_config(
    page_title="PaeseZap",
    page_icon=":material/chat:",
    layout="wide",
)

Cookies = CookieController(key="PaeseZapCookies")

AuthService = st.session_state.get("AuthService")
if not isinstance(AuthService, AuthManager) or not hasattr(AuthService, "GetUserGroups"):
    AuthService = AuthManager("Auth/Accounts.json", "Auth/Sessions.json")
    st.session_state["AuthService"] = AuthService

if "LoggedUser" not in st.session_state:
    st.session_state["LoggedUser"] = None

PendingToken = st.session_state.pop("PendingCookieToken", None)
if PendingToken:
    Cookies.set("PaeseZapToken", PendingToken, max_age=30 * 24 * 60 * 60)

if st.session_state.pop("PendingCookieRemove", False):
    AllCookies = Cookies.getAll() or {}
    OldToken = AllCookies.get("PaeseZapToken") or Cookies.get("PaeseZapToken")
    AuthService.RevokeSessionToken(OldToken)
    Cookies.remove("PaeseZapToken")

if not st.session_state["LoggedUser"]:
    AllCookies = Cookies.getAll() or {}
    SavedToken = AllCookies.get("PaeseZapToken") or Cookies.get("PaeseZapToken")
    if SavedToken:
        RestoredUser = AuthService.ValidateSessionToken(SavedToken)
        if RestoredUser:
            st.session_state["LoggedUser"] = RestoredUser
            st.rerun()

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

CurrentPage.run()
