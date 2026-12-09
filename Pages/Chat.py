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


def RenderGifSelector(RoomKey: str, SenderNickname: str) -> None:
    with st.popover("GIFs"):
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

@st.fragment(run_every="3s")
def RenderPrivateFeed(RoomKey: str, TargetTitle: str) -> None:
    Messages = MessageDb.GetRecentMessages(RoomKey=RoomKey, Limit=100)
    if not Messages:
        st.info(f"Nenhuma mensagem em {TargetTitle} ainda. Envie a primeira.")
        return

    LastSeenMap = st.session_state.setdefault("LastSeenMessageId", {})
    LatestMsg = Messages[-1]
    LatestId = LatestMsg["Id"]
    PreviousId = LastSeenMap.get(RoomKey)

    if PreviousId is None:
        LastSeenMap[RoomKey] = LatestId
    elif LatestId > PreviousId:
        LastSeenMap[RoomKey] = LatestId
        if LatestMsg["SenderName"] != CurrentUser["Nickname"]:
            PreviewText = (
                "Enviou um GIF"
                if LatestMsg["Text"].startswith("gif::")
                else LatestMsg["Text"]
            )
            TriggerBrowserNotification(
                TitleText=f"PaeseZap · {TargetTitle}",
                BodyText=f"{LatestMsg['SenderName']}: {PreviewText}",
                EventNonce=LatestId,
            )

    for Msg in Messages:
        SenderLabel = Msg["SenderName"]
        RawText = Msg["Text"]
        with st.chat_message(name=SenderLabel):
            st.caption(SenderLabel)
            if RawText.startswith("gif::"):
                GifUrl = RawText.removeprefix("gif::").strip()
                if IsValidGifUrl(GifUrl):
                    st.image(GifUrl, width=250)
                else:
                    st.write(RawText)
            else:
                st.write(RawText)


RenderPrivateFeed(RoomKey=ActiveTarget["RoomKey"], TargetTitle=ActiveTarget["Title"])

RenderGifSelector(
    RoomKey=ActiveTarget["RoomKey"],
    SenderNickname=CurrentUser["Nickname"],
)

NewMessage = st.chat_input(f"Mensagem para {ActiveTarget['Title']}...")
if NewMessage and NewMessage.strip():
    CleanInput = NewMessage.strip()
    if IsValidGifUrl(CleanInput):
        PayloadText = f"gif::{CleanInput}"
    else:
        PayloadText = CleanInput

    MessageDb.AddMessage(
        RoomKey=ActiveTarget["RoomKey"],
        SenderName=CurrentUser["Nickname"],
        PlainText=PayloadText,
    )
    st.rerun()
    
components.html(
        """
        <div style="display: flex; flex-wrap: wrap; gap: 8px; align-items: center;">
            <button id="EnableNotifyBtn" style="
                padding: 6px 12px;
                border-radius: 8px;
                border: 1px solid rgba(128, 128, 128, 0.35);
                background: transparent;
                color: inherit;
                cursor: pointer;
                font-size: 13px;
            ">Ativar notificações do navegador</button>

            <button id="RegisterPushBtn" style="
                padding: 6px 12px;
                border-radius: 8px;
                border: 1px solid rgba(128, 128, 128, 0.35);
                background: transparent;
                color: inherit;
                cursor: pointer;
                font-size: 13px;
            ">Ativar push em segundo plano</button>
        </div>

        <script>
        (function() {
            const VAPID_PUBLIC_KEY = "COLE_AQUI_SUA_CHAVE_PUBLICA_VAPID";
            const NotifyBtn = document.getElementById("EnableNotifyBtn");
            const PushBtn = document.getElementById("RegisterPushBtn");

            function urlBase64ToUint8Array(base64String) {
                const padding = "=".repeat((4 - (base64String.length % 4)) % 4);
                const base64 = (base64String + padding).replace(/-/g, "+").replace(/_/g, "/");
                const rawData = window.atob(base64);
                const outputArray = new Uint8Array(rawData.length);
                for (let i = 0; i < rawData.length; ++i) {
                    outputArray[i] = rawData.charCodeAt(i);
                }
                return outputArray;
            }

            if ("Notification" in window && Notification.permission === "granted") {
                NotifyBtn.textContent = "Notificações ativadas";
            }

            NotifyBtn.addEventListener("click", async () => {
                if (!("Notification" in window)) {
                    NotifyBtn.textContent = "Navegador sem suporte";
                    return;
                }
                const permission = await Notification.requestPermission();
                NotifyBtn.textContent = permission === "granted"
                    ? "Notificações ativadas"
                    : "Permissão negada/pendente";
            });

            PushBtn.addEventListener("click", async () => {
                if (!("serviceWorker" in navigator) || !("PushManager" in window)) {
                    PushBtn.textContent = "Push não suportado neste navegador";
                    return;
                }

                const permission = await Notification.requestPermission();
                if (permission !== "granted") {
                    PushBtn.textContent = "Permissão negada/pendente";
                    return;
                }

                try {
                    const registration = await navigator.serviceWorker.register("./app/static/sw.js", {
                        scope: "./app/static/"
                    });

                    const existingSub = await registration.pushManager.getSubscription();
                    const subscription = existingSub || await registration.pushManager.subscribe({
                        userVisibleOnly: true,
                        applicationServerKey: urlBase64ToUint8Array(VAPID_PUBLIC_KEY)
                    });

                    console.log("PushSubscription:", JSON.stringify(subscription));
                    PushBtn.textContent = "Push registrado no Brave";
                } catch (err) {
                    console.error("Erro ao registrar push:", err);
                    PushBtn.textContent = "Falha ao registrar push";
                }
            });
        })();
        </script>
        """,
        height=54,
    )
