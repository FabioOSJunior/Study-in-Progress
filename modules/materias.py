import streamlit as st

from database.materias import (
    cadastrar_materia,
    listar_materias,
    atualizar_materia
)


def exibir_materias():

    st.title("📚 Minhas matérias")

    st.write("Gerencie suas matérias e organize seus estudos.")

    st.divider()

    # CADASTRO
    st.subheader("Cadastrar nova matéria")

    with st.form("form_cadastro_materia"):

        nome = st.text_input("Nome da matéria")

        prioridade = st.selectbox(
            "Prioridade",
            ["Alta", "Média", "Baixa"]
        )

        cadastrar = st.form_submit_button("Cadastrar matéria")

        if cadastrar:

            if nome.strip() == "":
                st.warning("Digite o nome da matéria.")

            else:
                sucesso = cadastrar_materia(nome.strip(), prioridade)

                if sucesso:
                    st.success("Matéria cadastrada com sucesso!")
                    st.rerun()

                else:
                    st.error("Essa matéria já está cadastrada.")

    st.divider()

    # LISTAGEM
    st.subheader("Matérias cadastradas")

    materias = listar_materias()

    if materias:

        for id, nome, prioridade in materias:

            with st.expander(f"{nome} | Prioridade: {prioridade}"):

                with st.form(f"editar_{id}"):

                    novo_nome = st.text_input(
                        "Nome da matéria",
                        value=nome,
                        key=f"nome_{id}"
                    )

                    prioridades = ["Alta", "Média", "Baixa"]

                    nova_prioridade = st.selectbox(
                        "Prioridade",
                        prioridades,
                        index=prioridades.index(prioridade),
                        key=f"prioridade_{id}"
                    )

                    salvar = st.form_submit_button("Salvar alterações")

                    if salvar:

                        if novo_nome.strip() == "":
                            st.warning("O nome não pode ficar vazio.")

                        else:
                            sucesso = atualizar_materia(
                                id,
                                novo_nome.strip(),
                                nova_prioridade
                            )

                            if sucesso:
                                st.success("Matéria atualizada!")
                                st.rerun()

                            else:
                                st.error("Não foi possível atualizar a matéria.")

    else:
        st.info("Nenhuma matéria cadastrada.")