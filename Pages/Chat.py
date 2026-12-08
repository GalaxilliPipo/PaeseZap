import hashlib
import html
import streamlit as st
from Auth.AuthManager import AuthManager
from Storage.MessageDatabase import BuildPairRoomKey, MessageDatabase

CurrentUser = st.session_state.get("LoggedUser")
if not CurrentUser:
    st.stop()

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

MessageDb: MessageDatabase = st.session_state["MessageDb"]

OtherUsers = AuthService.GetOtherUsers(CurrentUser["Username"])
UserGroups = AuthService.GetUserGroups(CurrentUser["Username"])

st.title("Chat")

if not OtherUsers and not UserGroups:
    st.warning("Não há contatos ou grupos disponíveis para este usuário.")
    st.stop()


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


def RenderCompactCard(
    SeedKey: str,
    TitleText: str,
    SubtitleText: str,
    ButtonKey: str,
    IsSelected: bool,
) -> bool:
    InitialLetter = html.escape((TitleText.strip()[:1] or "?").upper())
    SafeTitle = html.escape(TitleText)
    SafeSubtitle = html.escape(SubtitleText)
    AvatarColor = GetAvatarColor(SeedKey)

    st.markdown(
        f"""
        <div class="paesezap-contact-row">
            <div class="paesezap-avatar" style="background-color: {AvatarColor};">
                {InitialLetter}
            </div>
            <div class="paesezap-user-meta">
                <span class="paesezap-nickname">{SafeTitle}</span>
                <span class="paesezap-username">{SafeSubtitle}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    ButtonLabel = "Aberta" if IsSelected else "Abrir"
    ButtonType = "primary" if IsSelected else "secondary"
    return st.button(
        ButtonLabel,
        key=ButtonKey,
        type=ButtonType,
    )


if "ActiveChatTarget" not in st.session_state:
    if OtherUsers:
        FirstUser = OtherUsers[0]
        st.session_state["ActiveChatTarget"] = {
            "Type": "dm",
            "Id": FirstUser["Username"],
            "Title": FirstUser["Nickname"],
            "RoomKey": BuildPairRoomKey(CurrentUser["Username"], FirstUser["Username"]),
        }
    else:
        FirstGroup = UserGroups[0]
        st.session_state["ActiveChatTarget"] = {
            "Type": "group",
            "Id": FirstGroup["GroupId"],
            "Title": FirstGroup["Name"],
            "RoomKey": FirstGroup["RoomKey"],
        }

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

ActiveTarget = st.session_state["ActiveChatTarget"]

if OtherUsers:
    st.subheader("Contatos")
    for Partner in OtherUsers:
        PartnerUsername = Partner["Username"]
        PartnerNickname = Partner["Nickname"]
        IsSelected = (
            ActiveTarget["Type"] == "dm" and ActiveTarget["Id"] == PartnerUsername
        )
        if RenderCompactCard(
            SeedKey=PartnerUsername,
            TitleText=PartnerNickname,
            SubtitleText=f"@{PartnerUsername}",
            ButtonKey=f"SelectDmBtn_{PartnerUsername}",
            IsSelected=IsSelected,
        ):
            st.session_state["ActiveChatTarget"] = {
                "Type": "dm",
                "Id": PartnerUsername,
                "Title": PartnerNickname,
                "RoomKey": BuildPairRoomKey(CurrentUser["Username"], PartnerUsername),
            }
            st.rerun()

if UserGroups:
    st.subheader("Grupos")
    for Group in UserGroups:
        GroupId = Group["GroupId"]
        GroupName = Group["Name"]
        MemberCount = len(Group["Members"])
        IsSelected = (
            ActiveTarget["Type"] == "group" and ActiveTarget["Id"] == GroupId
        )
        if RenderCompactCard(
            SeedKey=f"group:{GroupId}",
            TitleText=GroupName,
            SubtitleText=f"{MemberCount} membros",
            ButtonKey=f"SelectGroupBtn_{GroupId}",
            IsSelected=IsSelected,
        ):
            st.session_state["ActiveChatTarget"] = {
                "Type": "group",
                "Id": GroupId,
                "Title": GroupName,
                "RoomKey": Group["RoomKey"],
            }
            st.rerun()

st.divider()

ActiveTarget = st.session_state["ActiveChatTarget"]
st.subheader(f"Conversando em {ActiveTarget['Title']}")


@st.fragment(run_every="3s")
def RenderPrivateFeed(RoomKey: str, TargetTitle: str) -> None:
    Messages = MessageDb.GetRecentMessages(RoomKey=RoomKey, Limit=100)
    if not Messages:
        st.info(f"Nenhuma mensagem em {TargetTitle} ainda. Envie a primeira.")
        return

    for Msg in Messages:
        SenderLabel = Msg["SenderName"]
        with st.chat_message(name=SenderLabel):
            st.caption(SenderLabel)
            st.write(Msg["Text"])


RenderPrivateFeed(RoomKey=ActiveTarget["RoomKey"], TargetTitle=ActiveTarget["Title"])

NewMessage = st.chat_input(f"Mensagem para {ActiveTarget['Title']}...")
if NewMessage and NewMessage.strip():
    MessageDb.AddMessage(
        RoomKey=ActiveTarget["RoomKey"],
        SenderName=CurrentUser["Nickname"],
        PlainText=NewMessage.strip(),
    )
    st.rerun()
