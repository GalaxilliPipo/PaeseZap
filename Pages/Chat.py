import hashlib
import html
import json
import re
import urllib.parse
import urllib.request
import streamlit as st
import streamlit.components.v1 as components
from Auth.AuthManager import AuthManager
from Notifications.PushManager import PushNotificationService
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
PushService = PushNotificationService(MessageDb)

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


def SendWebPushForTarget(TargetInfo: dict, PreviewBody: str) -> None:
    if TargetInfo["Type"] == "dm":
        Recipients = [TargetInfo["Id"]]
        NotifTitle = f"PaeseZap · {CurrentUser['Nickname']}"
        NotifBody = PreviewBody
    else:
        Members = TargetInfo.get("Members", [])
        Recipients = [M for M in Members if M != CurrentUser["Username"]]
        NotifTitle = f"PaeseZap · {TargetInfo['Title']}"
        NotifBody = f"{CurrentUser['Nickname']}: {PreviewBody}"

    PushService.NotifyRecipients(
        RecipientUsernames=Recipients,
        TitleText=NotifTitle,
        BodyText=NotifBody,
        TagId=f"paesezap-{TargetInfo['RoomKey']}",
    )


def RenderGifSelector(TargetInfo: dict, SenderNickname: str) -> None:
    RoomKey = TargetInfo["RoomKey"]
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
                            SendWebPushForTarget(TargetInfo, "Enviou um GIF")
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
                SendWebPushForTarget(TargetInfo, "Enviou um GIF")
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
            "Members": FirstGroup["Members"],
            "RoomKey": FirstGroup["RoomKey"],
        }

st.markdown(
    """
    <style>
        .stButton button {
            white-space: nowrap !important;
            text-overflow: clip !important;
            overflow: visible !important;
            padding-left: 10px !important;
            padding-right: 10px !important;
        }
        .pz-sidebar-item {
            display: flex;
            align-items: center;
            gap: 10px;
            padding: 8px 10px;
            border-radius: 10px;
            border: 1px solid rgba(128, 128, 128, 0.22);
            margin-bottom: 6px;
        }
        .pz-sidebar-item.active {
            border-color: #16A34A;
            background-color: rgba(22, 163, 74, 0.08);
        }
        .pz-avatar {
            width: 38px;
            height: 38px;
            border-radius: 50%;
            color: #FFFFFF;
            font-weight: 700;
            font-size: 15px;
            line-height: 38px;
            text-align: center;
            flex-shrink: 0;
        }
        .pz-meta {
            display: flex;
            flex-direction: column;
            min-width: 0;
        }
        .pz-title {
            font-weight: 600;
            font-size: 14px;
            line-height: 1.25;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }
        .pz-sub {
            font-size: 12px;
            line-height: 1.2;
            opacity: 0.72;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }
        .pz-chat-header {
            display: flex;
            align-items: center;
            gap: 12px;
            padding: 10px 14px;
            border-radius: 12px;
            border: 1px solid rgba(128, 128, 128, 0.22);
            margin-bottom: 10px;
        }
        .pz-header-title {
            font-weight: 700;
            font-size: 17px;
            line-height: 1.2;
        }
        .pz-header-sub {
            font-size: 12px;
            opacity: 0.72;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

ActiveTarget = st.session_state["ActiveChatTarget"]

LeftCol, RightCol = st.columns([1.15, 2.65], gap="large")

with LeftCol:
    st.subheader("Conversas")
    SearchFilter = st.text_input(
        "Buscar contato ou grupo",
        placeholder="Pesquisar...",
        label_visibility="collapsed",
        key="ChatSidebarSearch",
    ).strip().lower()

    with st.container(height=540):
        if OtherUsers:
            st.caption("CONTATOS")
            for Partner in OtherUsers:
                PartnerUsername = Partner["Username"]
                PartnerNickname = Partner["Nickname"]
                Subtitle = f"@{PartnerUsername}"
                if (
                    SearchFilter
                    and SearchFilter not in PartnerNickname.lower()
                    and SearchFilter not in PartnerUsername.lower()
                ):
                    continue

                IsSelected = (
                    ActiveTarget["Type"] == "dm" and ActiveTarget["Id"] == PartnerUsername
                )
                InitialLetter = html.escape((PartnerNickname.strip()[:1] or "?").upper())
                AvatarColor = GetAvatarColor(PartnerUsername)
                ActiveClass = " active" if IsSelected else ""

                RowLeft, RowBtn = st.columns([2.5, 1.5], vertical_alignment="center")
                with RowLeft:
                    st.markdown(
                        f"""
                        <div class="pz-sidebar-item{ActiveClass}">
                            <div class="pz-avatar" style="background-color: {AvatarColor};">{InitialLetter}</div>
                            <div class="pz-meta">
                                <span class="pz-title">{html.escape(PartnerNickname)}</span>
                                <span class="pz-sub">{html.escape(Subtitle)}</span>
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                with RowBtn:
                    if st.button(
                        "Aberta" if IsSelected else "Abrir",
                        key=f"SelectDmBtn_{PartnerUsername}",
                        type="primary" if IsSelected else "secondary",
                        use_container_width=True,
                    ):
                        st.session_state["ActiveChatTarget"] = {
                            "Type": "dm",
                            "Id": PartnerUsername,
                            "Title": PartnerNickname,
                            "Subtitle": Subtitle,
                            "Seed": PartnerUsername,
                            "RoomKey": BuildPairRoomKey(
                                CurrentUser["Username"], PartnerUsername
                            ),
                        }
                        st.rerun()

        if UserGroups:
            st.caption("GRUPOS")
            for Group in UserGroups:
                GroupId = Group["GroupId"]
                GroupName = Group["Name"]
                MemberCount = len(Group["Members"])
                Subtitle = f"{MemberCount} membros"
                if SearchFilter and SearchFilter not in GroupName.lower():
                    continue

                IsSelected = (
                    ActiveTarget["Type"] == "group" and ActiveTarget["Id"] == GroupId
                )
                InitialLetter = html.escape((GroupName.strip()[:1] or "?").upper())
                AvatarColor = GetAvatarColor(f"group:{GroupId}")
                ActiveClass = " active" if IsSelected else ""

                RowLeft, RowBtn = st.columns([2.5, 1.5], vertical_alignment="center")
                with RowLeft:
                    st.markdown(
                        f"""
                        <div class="pz-sidebar-item{ActiveClass}">
                            <div class="pz-avatar" style="background-color: {AvatarColor};">{InitialLetter}</div>
                            <div class="pz-meta">
                                <span class="pz-title">{html.escape(GroupName)}</span>
                                <span class="pz-sub">{html.escape(Subtitle)}</span>
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                with RowBtn:
                    if st.button(
                        "Aberta" if IsSelected else "Abrir",
                        key=f"SelectGroupBtn_{GroupId}",
                        type="primary" if IsSelected else "secondary",
                        use_container_width=True,
                    ):
                        st.session_state["ActiveChatTarget"] = {
                            "Type": "group",
                            "Id": GroupId,
                            "Title": GroupName,
                            "Subtitle": Subtitle,
                            "Seed": f"group:{GroupId}",
                            "Members": Group["Members"],
                            "RoomKey": Group["RoomKey"],
                        }
                        st.rerun()

with RightCol:
    ActiveTarget = st.session_state["ActiveChatTarget"]
    HeaderInitial = html.escape((ActiveTarget["Title"].strip()[:1] or "?").upper())
    HeaderColor = GetAvatarColor(ActiveTarget.get("Seed", ActiveTarget["Title"]))
    HeaderSubtitle = html.escape(ActiveTarget.get("Subtitle", ""))

    st.markdown(
        f"""
        <div class="pz-chat-header">
            <div class="pz-avatar" style="background-color: {HeaderColor};">{HeaderInitial}</div>
            <div class="pz-meta">
                <span class="pz-header-title">{html.escape(ActiveTarget["Title"])}</span>
                <span class="pz-header-sub">{HeaderSubtitle}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    @st.fragment(run_every="3s")
    def RenderPrivateFeed(RoomKey: str, TargetTitle: str) -> None:
        with st.container(height=430):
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

    RoomKey = ActiveTarget["RoomKey"]
    InputCol, GifCol, SendCol = st.columns([6.6, 1.2, 1.2], vertical_alignment="center")

    with InputCol:
        TypedText = st.text_input(
            "Digite uma mensagem",
            placeholder=f"Mensagem para {ActiveTarget['Title']}...",
            label_visibility="collapsed",
            key=f"ChatMessageInput_{RoomKey}",
        )

    with GifCol:
        RenderGifSelector(
            TargetInfo=ActiveTarget,
            SenderNickname=CurrentUser["Nickname"],
        )

    with SendCol:
        SendClicked = st.button(
            "Enviar",
            type="primary",
            use_container_width=True,
            key=f"SendMsgBtn_{RoomKey}",
        )

    if SendClicked and TypedText and TypedText.strip():
        CleanInput = TypedText.strip()
        IsGif = IsValidGifUrl(CleanInput)
        PayloadText = f"gif::{CleanInput}" if IsGif else CleanInput
        MessageDb.AddMessage(
            RoomKey=RoomKey,
            SenderName=CurrentUser["Nickname"],
            PlainText=PayloadText,
        )
        SendWebPushForTarget(
            ActiveTarget,
            "Enviou um GIF" if IsGif else CleanInput,
        )
        st.session_state[f"ChatMessageInput_{RoomKey}"] = ""
        st.rerun()

    VapidPublicKey = str(st.secrets.get("VAPID_PUBLIC_KEY", "")).strip()
    SafeVapidPublic = json.dumps(VapidPublicKey)
    StatusLabel = (
        "Notificações Push ativas neste dispositivo"
        if st.session_state.get("PushSubscribedOk")
        else "Ativar notificações em segundo plano (Web Push)"
    )

    components.html(
        f"""
        <button id="EnablePushBtn" style="
            padding: 6px 12px;
            border-radius: 8px;
            border: 1px solid rgba(128, 128, 128, 0.35);
            background: transparent;
            color: inherit;
            cursor: pointer;
            font-size: 13px;
        ">{html.escape(StatusLabel)}</button>
        <script>
            const PublicKey = {SafeVapidPublic};
            const Btn = document.getElementById("EnablePushBtn");

            function UrlBase64ToUint8Array(Base64String) {{
                const Padding = "=".repeat((4 - (Base64String.length % 4)) % 4);
                const Base64 = (Base64String + Padding).replace(/-/g, "+").replace(/_/g, "/");
                const RawData = window.atob(Base64);
                const OutputArray = new Uint8Array(RawData.length);
                for (let i = 0; i < RawData.length; ++i) {{
                    OutputArray[i] = RawData.charCodeAt(i);
                }}
                return OutputArray;
            }}

            Btn.addEventListener("click", async () => {{
                try {{
                    if (!("Notification" in window) || !("serviceWorker" in navigator) || !("PushManager" in window)) {{
                        Btn.textContent = "Navegador sem suporte a Web Push";
                        return;
                    }}
                    if (!PublicKey) {{
                        Btn.textContent = "VAPID_PUBLIC_KEY não configurada";
                        return;
                    }}

                    const Permission = await Notification.requestPermission();
                    if (Permission !== "granted") {{
                        Btn.textContent = "Permissão negada pelo navegador";
                        return;
                    }}

                    const Registration = await navigator.serviceWorker.register("/app/static/sw.js", {{
                        scope: "/app/static/"
                    }});
                    await navigator.serviceWorker.ready;

                    let Subscription = await Registration.pushManager.getSubscription();
                    if (!Subscription) {{
                        Subscription = await Registration.pushManager.subscribe({{
                            userVisibleOnly: true,
                            applicationServerKey: UrlBase64ToUint8Array(PublicKey)
                        }});
                    }}

                    const TopUrl = new URL(window.parent.location.href);
                    TopUrl.searchParams.set("push_sub", JSON.stringify(Subscription.toJSON()));
                    window.parent.location.href = TopUrl.toString();
                }} catch (Err) {{
                    console.error("Erro Web Push:", Err);
                    Btn.textContent = "Erro ao ativar: " + (Err.message || Err);
                }}
            }});
        </script>
        """,
        height=44,
    )
