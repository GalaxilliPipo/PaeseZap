import streamlit as st

st.title("PaeseZap")

st.subheader("O PaezeZap é uma rede social de conversa, feita para um grupo específico de usuários, criado por Benjamim (GalaxilliPipo), o nome deriva de Paese(Uma escola), e Zap de WhatsApp, novas atualizações seram lançadas, para pedir atualizações, criar grupos, mudar senhas, username e nickname e suporte, fale com Benjamim e descreva seu pedido.")



PagesList = [
    st.Page("Pages/Chat.py", title="Chat"),
    st.Page("Pages/Settings.py", title="Configurações"),
]
