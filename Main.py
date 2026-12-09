import json
import time
import traceback
import streamlit as st
from streamlit_cookies_controller import CookieController
from Auth.AuthManager import AuthManager
from Storage.MessageDatabase import MessageDatabase

st.set_page_config(
    page_title="PaeseZap",
    page_icon=":material/chat:",
    layout="wide",
)

MaxCookieRetries = 5


def RunApp() -> None:
    Cookies = CookieController(key="PaeseZapCookies")

    AuthService = st.session_state.get("AuthService")
    if not isinstance(AuthService, AuthManager) or not hasattr(AuthService, "GetUserGroups"):
        AuthService = AuthManager("Auth/Accounts.json", "Auth/Sessions.json")
        st.session_state["AuthService"] = AuthService

    if "MessageDb" not in st.session_state:
        SecretKey = st.secrets.get("PAESEZAP_KEY")
        st.session_state["MessageDb"] = MessageDatabase(
            DbPath="Storage/PaeseZap.db",
            SecretKey=SecretKey,
        )

    if "LoggedUser" not in st.session_state:
        st.session_state["LoggedUser"] = None

    if "AuthCheckDone" not in st.session_state:
        st.session_state["AuthCheckDone"] = False

    if "AuthCheckAttempts" not in st.session_state:
        st.session_state["AuthCheckAttempts"] = 0

    if "CookieSetAttempts" not in st.session_state:
        st.session_state["CookieSetAttempts"] = 0

    if "CookieRemoveAttempts" not in st.session_state:
        st.session_state["CookieRemoveAttempts"] = 0

    PendingToken = st.session_state.get("PendingCookieToken")
    if PendingToken:
        try:
            Cookies.set("PaeseZapToken", PendingToken, max_age=30 * 24 * 60 * 60)
            st.session_state.pop("PendingCookieToken", None)
            st.session_state["CookieSetAttempts"] = 0
            st.session_state["AuthCheckDone"] = True
        except (TypeError, AttributeError):
            st.session_state["CookieSetAttempts"] += 1
            if st.session_state["CookieSetAttempts"] < MaxCookieRetries:
                st.markdown("Finalizando sessão...")
                time.sleep(0.25)
                st.rerun()
            else:
                st.session_state.pop("PendingCookieToken", None)
                st.session_state["CookieSetAttempts"] = 0
                st.session_state["AuthCheckDone"] = True

    if st.session_state.pop("PendingCookieRemove", False):
        RawCookies = Cookies.getAll()
        OldToken = RawCookies.get("PaeseZapToken") if isinstance(RawCookies, dict) else None
        AuthService.RevokeSessionToken(OldToken)
        try:
            Cookies.remove("PaeseZapToken")
            st.session_state["CookieRemoveAttempts"] = 0
            st.session_state["AuthCheckDone"] = True
        except (TypeError, AttributeError):
            st.session_state["CookieRemoveAttempts"] += 1
            if st.session_state["CookieRemoveAttempts"] < MaxCookieRetries:
                st.session_state["PendingCookieRemove"] = True
                time.sleep(0.25)
                st.rerun()
            else:
                st.session_state["CookieRemoveAttempts"] = 0
                st.session_state["AuthCheckDone"] = True

    if not st.session_state["LoggedUser"] and not st.session_state["AuthCheckDone"]:
        RawCookies = Cookies.getAll()
        SavedToken = RawCookies.get("PaeseZapToken") if isinstance(RawCookies, dict) else None

        if SavedToken:
            RestoredUser = AuthService.ValidateSessionToken(SavedToken)
            if RestoredUser:
                st.session_state["LoggedUser"] = RestoredUser
            st.session_state["AuthCheckDone"] = True
            st.rerun()
        elif (RawCookies is None or RawCookies == {}) and st.session_state["AuthCheckAttempts"] < 6:
            st.session_state["AuthCheckAttempts"] += 1
            st.markdown(
                """
                <div style="
                    display: flex;
                    flex-direction: column;
                    align-items: center;
                    justify-content: center;
                    min-height: 65vh;
                    text-align: center;
                    gap: 12px;
                ">
                    <h1 style="margin: 0;">PaeseZap</h1>
                    <p style="opacity: 0.75; font-size: 16px; margin: 0;">
                        Verificando sua sessão, aguarde um instante...
                    </p>
                </div>
                """,
                unsafe_allow_html=True,
            )
            with st.spinner("Conectando..."):
                time.sleep(0.35)
            st.rerun()
        else:
            st.session_state["AuthCheckDone"] = True

    IncomingPushSub = st.query_params.get("push_sub")
    if IncomingPushSub and st.session_state["LoggedUser"]:
        try:
            ParsedSub = json.loads(IncomingPushSub)
            st.session_state["MessageDb"].SavePushSubscription(
                st.session_state["LoggedUser"]["Username"],
                ParsedSub,
            )
            st.session_state["PushSubscribedOk"] = True
        except Exception:
            pass
        del st.query_params["push_sub"]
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


try:
    RunApp()
except Exception as Err:
    st.error(f"Erro na execução do PaeseZap: {Err}")
    st.code(traceback.format_exc())
