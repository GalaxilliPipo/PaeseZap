import streamlit as st
from Storage.MessageDatabase import MessageDatabase

CurrentUser = st.session_state.get("LoggedUser")
if not CurrentUser:
    st.stop()

if "MessageDb" not in st.session_state:
    SecretKey = st.secrets.get("PAESEZAP_KEY")
    st.session_state["MessageDb"] = MessageDatabase(
        DbPath="Storage/PaeseZap.db",
        SecretKey=SecretKey,
    )

MessageDb: MessageDatabase = st.session_state["MessageDb"]

st.title("Chat")


@st.fragment(run_every="3s")
def RenderMessagesFeed() -> None:
    Messages = MessageDb.GetRecentMessages(Limit=100)
    if not Messages:
        st.info("Nenhuma mensagem ainda. Comece a conversa abaixo.")
        return

    for Msg in Messages:
        SenderLabel = Msg["SenderName"]
        with st.chat_message(name=SenderLabel):
            st.caption(SenderLabel)
            st.write(Msg["Text"])


RenderMessagesFeed()

NewMessage = st.chat_input("Digite sua mensagem...")
if NewMessage and NewMessage.strip():
    DisplaySender = CurrentUser["Nickname"]
    MessageDb.AddMessage(
        SenderName=DisplaySender,
        PlainText=NewMessage.strip(),
    )
    st.rerun()
