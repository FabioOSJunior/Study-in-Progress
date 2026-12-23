import streamlit as st

from database.materias import (
    cadastrar_materia,
    listar_materias,
    atualizar_materia,
    excluir_materia,
    contar_tarefas_materia,
    transferir_vinculos_e_excluir_materia,
)

from guardian.operacoes import (
    verificar_materia_cadastrada,
    verificar_materia_atualizada,
    verificar_materia_excluida,
    verificar_transferencia_materia,
)


def exibir_materias():

    st.title("📚 Minhas matérias")

    st.write("Gerencie suas matérias e organize seus estudos.")

    aviso_transferencia = st.session_state.pop("aviso_transferencia_materia", None)
    if aviso_transferencia:
        st.warning(aviso_transferencia)

    st.divider()

    # ==========================================
    # MENSAGEM DO GUARDIAN
    # ==========================================

    if "mensagem_guardian" in st.session_state:

        st.success(st.session_state["mensagem_guardian"])

        del st.session_state["mensagem_guardian"]

    aviso_exclusao = st.session_state.pop("aviso_exclusao_materia", None)
    if aviso_exclusao:
        st.warning(aviso_exclusao)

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

                # SIP_TRANSFERENCIA_MATERIAS_V1
                st.markdown("**Transferir vínculos e excluir matéria**")
                destinos = [(outro_id, outro_nome) for outro_id, outro_nome, _ in materias
                            if outro_id != id]
                if destinos:
                    opcoes = {outro_id: outro_nome for outro_id, outro_nome in destinos}
                    with st.form(f"transferir_materia_{id}"):
                        destino_id = st.selectbox(
                            "Transferir tarefas e planejamentos para",
                            list(opcoes),
                            format_func=lambda valor: opcoes[valor],
                            key=f"destino_transferencia_{id}",
                        )
                        confirmar_transferencia = st.checkbox(
                            f"Confirmo que desejo transferir os vínculos e excluir '{nome}'.",
                            key=f"aceite_transferencia_{id}",
                        )
                        enviar_transferencia = st.form_submit_button(
                            "Transferir e excluir matéria",
                        )
                        if enviar_transferencia:
                            if not confirmar_transferencia:
                                st.warning("Confirme a operação antes de continuar.")
                            else:
                                try:
                                    resumo = transferir_vinculos_e_excluir_materia(id, destino_id)
                                except Exception as erro:
                                    st.error(f"Não foi possível concluir a transferência: {erro}")
                                else:
                                    verificacao = verificar_transferencia_materia(resumo)
                                    st.session_state.pop("materia_para_excluir", None)
                                    if verificacao.get("status") == "confirmado":
                                        st.session_state["mensagem_guardian"] = (
                                            "🛡️ Matéria excluída; "
                                            f"{resumo['tarefas_transferidas']} tarefa(s) e "
                                            f"{resumo['planejamentos_transferidos']} planejamento(s) "
                                            "transferidos. Guardian confirmou!"
                                        )
                                    else:
                                        st.session_state["aviso_transferencia_materia"] = (
                                            "Transferência salva, mas a verificação não foi confirmada: "
                                            + verificacao.get("mensagem", "erro desconhecido")
                                        )
                                    st.rerun()
                else:
                    st.caption("Cadastre outra matéria para poder transferir os vínculos.")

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

                        try:
                            tarefas_vinculadas = contar_tarefas_materia(id)

                            if tarefas_vinculadas:
                                st.session_state.pop(
                                    "materia_para_excluir", None
                                )
                                st.session_state["aviso_exclusao_materia"] = (
                                    f"Não é possível excluir '{nome}' porque "
                                    f"ela está vinculada a {tarefas_vinculadas} "
                                    f"{'tarefa' if tarefas_vinculadas == 1 else 'tarefas'}. "
                                    "Reatribua ou exclua essas tarefas primeiro."
                                )
                                st.rerun()

                            sucesso = excluir_materia(id)

                            if sucesso:
                                verificacao = verificar_materia_excluida(id)

                                if verificacao["status"] == "confirmado":
                                    st.session_state.pop(
                                        "materia_para_excluir", None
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
                                    "A matéria não foi excluída. Verifique se "
                                    "ela ainda está vinculada a alguma tarefa."
                                )

                        except Exception as erro:
                            st.error(
                                "Não foi possível excluir a matéria. "
                                f"Detalhe: {erro}"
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