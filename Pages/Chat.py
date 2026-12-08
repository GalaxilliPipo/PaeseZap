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
        div[data-testid="stVerticalBlockBorderWrapper"] {
            padding-top: 0.45rem !important;
            padding-bottom: 0.45rem !important;
        }
        div[data-testid="stVerticalBlockBorderWrapper"] div[data-testid="stElementContainer"],
        div[data-testid="stVerticalBlockBorderWrapper"] div[data-testid="stMarkdownContainer"],
        div[data-testid="stVerticalBlockBorderWrapper"] div[data-testid="stMarkdownContainer"] p {
            margin: 0 !important;
            padding: 0 !important;
        }
        div[data-testid="stVerticalBlockBorderWrapper"] div[data-testid="stHorizontalBlock"] {
            gap: 0.35rem !important;
            align-items: center !important;
        }
        div[data-testid="stVerticalBlockBorderWrapper"] div[data-testid="stButton"] {
            display: flex !important;
            justify-content: flex-start !important;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

st.subheader("Contatos")

ListCol, SpacerCol = st.columns([0.85, 1.55])

with ListCol:
    for Partner in OtherUsers:
        PartnerUsername = Partner["Username"]
        PartnerNickname = Partner["Nickname"]
        InitialLetter = html.escape((PartnerNickname.strip()[:1] or "?").upper())
        SafeNickname = html.escape(PartnerNickname)
        SafeUsername = html.escape(PartnerUsername)
        AvatarColor = GetAvatarColor(PartnerUsername)
        IsActive = st.session_state["SelectedChatUser"] == PartnerUsername

        with st.container(border=True):
            InfoCol, ActionCol = st.columns(
                [2.2, 1],
                gap="small",
                vertical_alignment="center",
            )

            with InfoCol:
                st.markdown(
                    f"""
                    <div style="
                        display: flex;
                        align-items: center;
                        gap: 10px;
                        transform: translateY(-4px);
                    ">
                        <div style="
                            width: 38px;
                            height: 38px;
                            border-radius: 50%;
                            background-color: {AvatarColor};
                            color: #FFFFFF;
                            font-weight: 700;
                            font-size: 16px;
                            line-height: 38px;
                            text-align: center;
                            flex-shrink: 0;
                        ">
                            {InitialLetter}
                        </div>
                        <div style="
                            display: flex;
                            flex-direction: column;
                            justify-content: center;
                            gap: 1px;
                            min-width: 0;
                        ">
                            <span style="
                                font-weight: 600;
                                font-size: 15px;
                                line-height: 1.15;
                                white-space: nowrap;
                                overflow: hidden;
                                text-overflow: ellipsis;
                            ">
                                {SafeNickname}
                            </span>
                            <span style="
                                font-size: 12px;
                                line-height: 1.15;
                                opacity: 0.7;
                                white-space: nowrap;
                                overflow: hidden;
                                text-overflow: ellipsis;
                            ">
                                @{SafeUsername}
                            </span>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

            with ActionCol:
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
