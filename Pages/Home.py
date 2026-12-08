import streamlit as st

st.title("PaeseZap")

st.markdown('''
    O **PaezeZap** é uma rede social de conversa, feita para ser uma alternativa ao WhatsApp e Telegram a um grupo específico de usuários, criado por **Benjamim (GalaxilliPipo)**, o nome deriva de Paese (Uma escola), e Zap de WhatsApp, novas atualizações seram lançadas, e qualquer problema, fale com Benjamim, você também pode fazer pedidos como:
    - Mudar Username
    - Mudar Nickname
    - Mudar Senha
    - Adicionar Grupo
    - Adicionar Usuário
    - Pedir Atualização
    Qualquer outro pedido pode ser feito.
''')

st.header("FAQ")

CMADGR = st.expander("Como adicionar um grupo?")

CMADGR.write("Você deve pedir para Benjamim o grupo, dizendo que membros terão, e o nome do grupo.")



PagesList = [
    st.Page("Pages/Chat.py", title="Chat"),
    st.Page("Pages/Settings.py", title="Configurações"),
]
