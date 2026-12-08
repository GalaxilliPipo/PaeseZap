import hashlib
import html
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

if (
    "SelectedChatUser" not in st.session_state
    or st.session_state["SelectedChatUser"] not in UserLookup
):
    st.session_state["SelectedChatUser"] = UsernamesList[0]


def GetAvatarColor(SeedText: str) -> str:
    Palette = [
        "#2563EB",
        "#16A34A",
        "#D97706",
        "#DC2626",
        "#7C3AED",
        "#0891B2",
        "#DB2777",
        "#4F46E5",
    ]
    HashValue = int(hashlib.sha256(SeedText.encode("utf-8")).hexdigest(), 16)
    return Palette[HashValue % len(Palette)]


st.markdown(
    """
    <style>
        .paesezap-contact-row {
            display: inline-flex;
            align-items: center;
            gap: 10px;
            padding: 8px 12px;
            border: 1px solid rgba(128, 128, 128, 0.25);
            border-radius: 10px;
            margin-bottom: 8px;
            vertical-align: middle;
        }
        .paesezap-contact-row p {
            margin: 0 !important;
            padding: 0 !important;
        }
        .paesezap-avatar {
            width: 38px;
            height: 38px;
            border-radius: 50%;
            color: #FFFFFF;
            font-weight: 700;
            font-size: 16px;
            line-height: 38px;
            text-align: center;
            flex-shrink: 0;
        }
        .paesezap-user-meta {
            display: flex;
            flex-direction: column;
            justify-content: center;
            gap: 1px;
            margin-right: 4px;
        }
        .paesezap-nickname {
            font-weight: 600;
            font-size: 15px;
            line-height: 1.2;
        }
        .paesezap-username {
            font-size: 12px;
            line-height: 1.2;
            opacity: 0.7;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

st.subheader("Contatos")

for Partner in OtherUsers:
    PartnerUsername = Partner["Username"]
    PartnerNickname = Partner["Nickname"]
    InitialLetter = html.escape((PartnerNickname.strip()[:1] or "?").upper())
    SafeNickname = html.escape(PartnerNickname)
    SafeUsername = html.escape(PartnerUsername)
    AvatarColor = GetAvatarColor(PartnerUsername)
    IsActive = st.session_state["SelectedChatUser"] == PartnerUsername

    st.markdown(
        f"""
        <div class="paesezap-contact-row">
            <div class="paesezap-avatar" style="background-color: {AvatarColor};">
                {InitialLetter}
            </div>
            <div class="paesezap-user-meta">
                <span class="paesezap-nickname">{SafeNickname}</span>
                <span class="paesezap-username">@{SafeUsername}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    ButtonLabel = "Aberta" if IsActive else "Abrir"
    ButtonType = "primary" if IsActive else "secondary"
    if st.button(
        ButtonLabel,
        key=f"SelectChatBtn_{PartnerUsername}",
        type=ButtonType,
    ):
        st.session_state["SelectedChatUser"] = PartnerUsername
        st.rerun()

st.divider()

TargetUser = UserLookup[st.session_state["SelectedChatUser"]]
ActiveRoomKey = BuildPairRoomKey(CurrentUser["Username"], TargetUser["Username"])

st.subheader(f"Conversando com {TargetUser['Nickname']}")


@st.fragment(run_every="3s")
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
