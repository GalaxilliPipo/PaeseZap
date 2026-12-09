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

if not OtherUsers and not UserGroups:
    st.title("Chat")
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


def RenderGifSelector(RoomKey: str, SenderNickname: str) -> None:
    with st.popover("GIFs", use_container_width=True):
        GiphyApiKey = str(st.secrets.get("GIPHY_API_KEY", "")).strip()

        if GiphyApiKey and GiphyApiKey != "cole_sua_api_key_do_giphy_aqui":
            SearchQuery = st.text_input(
                "Buscar GIF no GIPHY",
                placeholder="Ex: oi, risada, gg, gato...",
                key=f"GiphySearchInput_{RoomKey}",
            )
            try:
                GifItems = FetchGiphyGifs(SearchQuery, GiphyApiKey, Limit=8)
            except Exception:
                GifItems = []
                st.warning("Erro ao consultar a API do GIPHY. Verifique sua chave.")

            if GifItems:
                Cols = st.columns(2)
                for Idx, GifItem in enumerate(GifItems):
                    with Cols[Idx % 2]:
                        st.image(GifItem["PreviewUrl"], use_container_width=True)
                        if st.button(
                            "Enviar",
                            key=f"SendGiphyBtn_{RoomKey}_{Idx}",
                            use_container_width=True,
                        ):
                            MessageDb.AddMessage(
                                RoomKey=RoomKey,
                                SenderName=SenderNickname,
                                PlainText=f"gif::{GifItem['SendUrl']}",
                            )
                            st.rerun()
            else:
                st.caption("Nenhum GIF encontrado para essa busca.")
        else:
            st.info(
                "Adicione `GIPHY_API_KEY` nos Secrets para habilitar a busca automática no GIPHY."
            )

        st.divider()
        ManualGifUrl = st.text_input(
            "Ou cole um link direto de GIF (GIPHY, Tenor, .gif)",
            placeholder="https://media.giphy.com/media/.../giphy.gif",
            key=f"ManualGifUrlInput_{RoomKey}",
        )
        if st.button("Enviar link de GIF", key=f"SendManualGifBtn_{RoomKey}"):
            if IsValidGifUrl(ManualGifUrl):
                MessageDb.AddMessage(
                    RoomKey=RoomKey,
                    SenderName=SenderNickname,
                    PlainText=f"gif::{ManualGifUrl.strip()}",
                )
                st.rerun()
            else:
                st.error("Cole uma URL HTTPS válida terminada em .gif/.webp ou de mídia GIPHY/Tenor.")


def TriggerBrowserNotification(TitleText: str, BodyText: str, EventNonce: int) -> None:
    SafeTitle = json.dumps(TitleText)
    SafeBody = json.dumps(BodyText)
    components.html(
        f"""
        <script>
            (function() {{
                if (!("Notification" in window)) return;
                if (Notification.permission !== "granted") return;
                try {{
                    new Notification({SafeTitle}, {{
                        body: {SafeBody},
                        tag: "paesezap-msg-{EventNonce}"
                    }});
                }} catch (Err) {{
                    console.error("Falha ao exibir notificação:", Err);
                }}
            }})();
        </script>
        """,
        height=0,
        width=0,
    )


if "ActiveChatTarget" not in st.session_state:
    if OtherUsers:
        FirstUser = OtherUsers[0]
        st.session_state["ActiveChatTarget"] = {
            "Type": "dm",
            "Id": FirstUser["Username"],
            "Title": FirstUser["Nickname"],
            "Subtitle": f"@{FirstUser['Username']}",
            "Seed": FirstUser["Username"],
            "RoomKey": BuildPairRoomKey(CurrentUser["Username"], FirstUser["Username"]),
        }
    else:
        FirstGroup = UserGroups[0]
        st.session_state["ActiveChatTarget"] = {
            "Type": "group",
            "Id": FirstGroup["GroupId"],
            "Title": FirstGroup["Name"],
            "Subtitle": f"{len(FirstGroup['Members'])} membros",
            "Seed": f"group:{FirstGroup['GroupId']}",
            "RoomKey": FirstGroup["RoomKey"],
        }

st.markdown(
    """
    <style>
        .pz-sidebar-item {
            display: flex;
            align-items: center;
            gap: 10px;
            padding: 8px 10px;
            border-radius: 10px;
            border: 1px solid rgba(128, 128, 128,
