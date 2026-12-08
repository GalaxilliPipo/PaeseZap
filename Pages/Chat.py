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


st.subheader("Contatos")

CardsPerRow = 3
for StartIdx in range(0, len(OtherUsers), CardsPerRow):
    RowUsers = OtherUsers[StartIdx : StartIdx + CardsPerRow]
    Columns = st.columns(CardsPerRow)

    for Col, Partner in zip(Columns, RowUsers):
        PartnerUsername = Partner["Username"]
        PartnerNickname = Partner["Nickname"]
        InitialLetter = html.escape((PartnerNickname.strip()[:1] or "?").upper())
        SafeNickname = html.escape(PartnerNickname)
        SafeUsername = html.escape(PartnerUsername)
        AvatarColor = GetAvatarColor(PartnerUsername)
        IsActive = st.session_state["SelectedChatUser"] == PartnerUsername

        with Col:
            with st.container(border=True):
                st.markdown(
                    f"""
                    <div style="display:flex; align-items:center; gap:12px; margin-bottom:10px;">
                        <div style="
                            width:46px;
                            height:46px;
                            border-radius:50%;
                            background-color:{AvatarColor};
                            color:#FFFFFF;
                            font-weight:700;
                            font-size:20px;
                            display:flex;
                            align-items:center;
                            justify-content:center;
                            flex-shrink:0;
                        ">
                            {InitialLetter}
                        </div>
                        <div style="overflow:hidden;">
                            <div style="font-weight:600; font-size:16px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">
                                {SafeNickname}
                            </div>
                            <div style="font-size:13px; opacity:0.7;">
                                @{SafeUsername}
                            </div>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                ButtonLabel = "Conversa aberta" if IsActive else "Abrir conversa"
                ButtonType = "primary" if IsActive else "secondary"
                if st.button(
                    ButtonLabel,
                    key=f"SelectChatBtn_{PartnerUsername}",
                    type=ButtonType,
                    use_container_width=True,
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
