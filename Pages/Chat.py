import hashlib
import html
import json
import re
import urllib.parse
import urllib.request
import streamlit as st
import streamlit.components.v1 as components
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


def IsValidGifUrl(UrlText: str) -> bool:
    Cleaned = UrlText.strip()
    if not re.match(r"^https://", Cleaned, flags=re.IGNORECASE):
        return False
    Parsed = urllib.parse.urlparse(Cleaned)
    PathLower = Parsed.path.lower()
    NetlocLower = Parsed.netloc.lower()
    return (
        PathLower.endswith(".gif")
        or PathLower.endswith(".webp")
        or "giphy.com" in NetlocLower
        or "tenor.com" in NetlocLower
    )


@st.cache_data(ttl=120, show_spinner=False)
def FetchGiphyGifs(QueryText: str, ApiKey: str, Limit: int = 8) -> list[dict]:
    CleanQuery = QueryText.strip()
    if CleanQuery:
        Endpoint = (
            "https://api.giphy.com/v1/gifs/search?"
            + urllib.parse.urlencode(
                {
                    "api_key": ApiKey,
                    "q": CleanQuery,
                    "limit": Limit,
                    "rating": "pg-13",
                    "lang": "pt",
                }
            )
        )
    else:
        Endpoint = (
            "https://api.giphy.com/v1/gifs/trending?"
            + urllib.parse.urlencode(
                {
                    "api_key": ApiKey,
                    "limit": Limit,
                    "rating": "pg-13",
                }
            )
        )

    Req = urllib.request.Request(
        Endpoint,
        headers={"User-Agent": "PaeseZap/1.0"},
    )
    with urllib.request.urlopen(Req, timeout=8) as Resp:
        Payload = json.loads(Resp.read().decode("utf-8"))

    Results = []
    for Item in Payload.get("data", []):
        Images = Item.get("images", {})
        FixedHeight = Images.get("fixed_height", {})
        PreviewGif = Images.get("fixed_height_small", {})
        SendUrl = FixedHeight.get("url") or Images.get("original", {}).get("url")
        PreviewUrl = PreviewGif.get("url") or SendUrl
        Title = str(Item.get("title") or "GIF")
        if SendUrl and str(SendUrl).startswith("https://"):
            Results.append(
                {
                    "Title": Title,
                    "PreviewUrl": str(PreviewUrl),
                    "SendUrl": str(SendUrl),
                }
            )
    return Results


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

    ColCard, ColBtn = st.columns([4.2, 1.3], vertical_alignment="center")
    with ColCard:
        ActiveClass = " paesezap-contact-row--active" if IsSelected else ""
        st.markdown(
            f"""
            <div class="paesezap-contact-row{ActiveClass}">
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
    with ColBtn:
        ButtonLabel = "Aberta" if IsSelected else "Abrir"
        ButtonType = "primary" if IsSelected else "secondary"
        return st.button(
            ButtonLabel,
            key=ButtonKey,
            type=ButtonType,
            use_container_width=True,
        )


def RenderGifSelector(RoomKey: str, SenderNickname: str) -> None:
    with st.popover("GIFs"):
        GiphyApiKey = str(st.secrets.get("GIPHY_API_KEY", "")).strip()

        if GiphyApiKey and GiphyApiKey != "cole_sua_api_key_do_giphy_aqui":
            SearchQuery = st.text_input(
                "Buscar GIF
