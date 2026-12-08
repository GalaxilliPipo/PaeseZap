import streamlit as st
from Auth.AuthManager import AuthManager
from Storage.MessageDatabase import BuildPairRoomKey, MessageDatabase

CurrentUser = st.session_state.get("LoggedUser")
if not CurrentUser:
    st.stop()

if "AuthService" not in st.session_state:
    st.session_state["AuthService"] = AuthManager("Auth/Accounts.json", "Auth/Sessions.json")

if "MessageDb" not in st.session_state:
    SecretKey = st.secrets.get("PAESEZAP_KEY")
    st.session_state["MessageDb"] = MessageDatabase(
        DbPath="Storage/PaeseZap.db",
        SecretKey=SecretKey,
    )

AuthService: AuthManager = st.session_state["AuthService"]
MessageDb: MessageDatabase = st.session_state["MessageDb"]

OtherUsers = AuthService.GetOtherUsers(CurrentUser["Username"])

st.title("Chat privado")

if not OtherUsers:
    st.warning("Não há outros usuários cadastrados para iniciar uma conversa privada.")
    st.stop()

UserLookup = {User["Username"]: User for User in OtherUsers}
UsernamesList = list(UserLookup.keys())

SelectedUsername = st.selectbox(
    "Conversar com:",
    options=UsernamesList,
    format_func=lambda UsernameKey: f"{UserLookup[UsernameKey]['Nickname']} (@{UsernameKey})",
)

TargetUser = UserLookup[SelectedUsername]
ActiveRoomKey = BuildPairRoomKey(CurrentUser["Username"], TargetUser["Username"])

st.caption(f"Conversa privada entre {CurrentUser['Nickname']} e {TargetUser['Nickname']}.")


@st.fragment(run_every="3s", scope="fragment")
def RenderPrivateFeed(RoomKey: str, PartnerName: str) -> None:
    Messages = MessageDb.GetRecentMessages(RoomKey=RoomKey, Limit=100)
    if not Messages:
        st.info(f"Nenhuma mensagem com {PartnerName} ainda. Envie a primeira.")
        return

    for Msg in Messages:
        SenderLabel = Msg["SenderName"]
        with st.chat_message(name=SenderLabel):
            st.caption(SenderLabel)
            st.write(Msg["Text"])


RenderPrivateFeed(RoomKey=ActiveRoomKey, PartnerName=TargetUser["Nickname"])

NewMessage = st.chat_input(f"Mensagem para {TargetUser['Nickname']}...")
if NewMessage and NewMessage.strip():
    MessageDb.AddMessage(
        RoomKey=ActiveRoomKey,
        SenderName=CurrentUser["Nickname"],
        PlainText=NewMessage.strip(),
    )
    st.rerun()
