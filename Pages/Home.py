import streamlit as st
from streamlit_keypress import key_press_events

key = key_press_events()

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

CMMDCPE = st.expander("Como mudar a cor do perfil?")

CMMDCPE.write("Atualmente não tem como mudar a cor, a cor é selecionada pelo username, porém, se você quiser trocar a cor... VAI FICAR QUERENDO!")

if key == 'n':
    NVNVNV = st.expander("NEVE Neve NeVe!")

    if NVNVNV.button("NEVE"):
        st.snow()

    NVNVNV.write("NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE NEVE")

st.subheader("Patrocinado pelo Trilingo")
st.image(image="Assets/Trilingo.png", width=100)
st.link_button("Trilingo", "https://https://trilingo.streamlit.app/")

PagesList = [
    st.Page("Pages/Chat.py", title="Chat"),
    st.Page("Pages/Settings.py", title="Configurações"),
]
