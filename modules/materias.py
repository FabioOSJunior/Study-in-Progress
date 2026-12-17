import streamlit as st

from database.materias import (
    cadastrar_materia,
    listar_materias,
    atualizar_materia,
    excluir_materia,
)

from guardian.operacoes import (
    verificar_materia_cadastrada,
    verificar_materia_atualizada,
    verificar_materia_excluida,
)


def exibir_materias():

    st.title("📚 Minhas matérias")

    st.write("Gerencie suas matérias e organize seus estudos.")

    st.divider()

    # ==========================================
    # MENSAGEM DO GUARDIAN
    # ==========================================

    if "mensagem_guardian" in st.session_state:

        st.success(st.session_state["mensagem_guardian"])

        del st.session_state["mensagem_guardian"]

    # ==========================================
    # CADASTRO DE MATÉRIAS
    # ==========================================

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

                sucesso = cadastrar_materia(
                    nome.strip(),
                    prioridade
                )

                if sucesso:

                    verificacao = verificar_materia_cadastrada(
                        nome.strip(),
                        prioridade
                    )

                    if verificacao["status"] == "confirmado":

                        st.session_state["mensagem_guardian"] = (
                            "🛡️ Matéria cadastrada e verificada pelo Guardian!"
                        )

                        st.rerun()

                    else:

                        st.error(
                            "A matéria foi cadastrada, mas o Guardian "
                            "não conseguiu confirmar o registro."
                        )

                elif sucesso is False:

                    st.warning("Essa matéria já está cadastrada.")

                else:

                    st.error("Não foi possível executar o cadastro.")

    st.divider()

    # ==========================================
    # LISTAGEM DE MATÉRIAS
    # ==========================================

    st.subheader("Matérias cadastradas")

    materias = listar_materias()

    if materias:

        for id, nome, prioridade in materias:

            with st.expander(
                f"{nome} | Prioridade: {prioridade}"
            ):

                # ==========================================
                # EDIÇÃO
                # ==========================================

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

                    salvar = st.form_submit_button(
                        "Salvar alterações"
                    )

                    if salvar:

                        if novo_nome.strip() == "":

                            st.warning(
                                "O nome não pode ficar vazio."
                            )

                        else:

                            sucesso = atualizar_materia(
                                id,
                                novo_nome.strip(),
                                nova_prioridade
                            )

                            if sucesso:

                                verificacao = verificar_materia_atualizada(
                                    id,
                                    novo_nome.strip(),
                                    nova_prioridade
                                )

                                if verificacao["status"] == "confirmado":

                                    st.session_state["mensagem_guardian"] = (
                                        "🛡️ Matéria atualizada e verificada "
                                        "pelo Guardian!"
                                    )

                                    st.rerun()

                                else:

                                    st.error(
                                        "A matéria foi atualizada, mas o "
                                        "Guardian não conseguiu confirmar "
                                        "a alteração."
                                    )

                            else:

                                st.error(
                                    "Não foi possível atualizar a matéria."
                                )

                st.divider()

                # ==========================================
                # EXCLUSÃO
                # ==========================================

                st.subheader("Excluir matéria")

                if st.session_state.get("materia_para_excluir") == id:

                    st.warning(
                        f"Tem certeza que deseja excluir '{nome}'?"
                    )

                    coluna1, coluna2 = st.columns(2)

                    with coluna1:

                        confirmar = st.button(
                            "Sim, excluir",
                            key=f"confirmar_exclusao_{id}"
                        )

                    with coluna2:

                        cancelar = st.button(
                            "Cancelar",
                            key=f"cancelar_exclusao_{id}"
                        )

                    if confirmar:

                        sucesso = excluir_materia(id)

                        if sucesso:

                            verificacao = verificar_materia_excluida(id)

                            if verificacao["status"] == "confirmado":

                                st.session_state.pop(
                                    "materia_para_excluir",
                                    None
                                )

                                st.session_state["mensagem_guardian"] = (
                                    "🛡️ Matéria excluída e verificada "
                                    "pelo Guardian!"
                                )

                                st.rerun()

                            else:

                                st.error(
                                    "A exclusão foi executada, mas o "
                                    "Guardian não conseguiu confirmá-la."
                                )

                        else:

                            st.error(
                                "Não foi possível excluir a matéria."
                            )

                    if cancelar:

                        st.session_state.pop(
                            "materia_para_excluir",
                            None
                        )

                        st.rerun()

                else:

                    excluir = st.button(
                        "🗑️ Excluir matéria",
                        key=f"excluir_{id}"
                    )

                    if excluir:

                        st.session_state["materia_para_excluir"] = id

                        st.rerun()

    else:

        st.info("Nenhuma matéria cadastrada.")