import sqlite3

import streamlit as st

from database.materias import (
    cadastrar_materia,
    listar_para_exclusao,
    atualizar_materia,
    excluir_materia,
    consultar_vinculos_materia,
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

                try:
                    sucesso = cadastrar_materia(nome.strip(), prioridade)
                except (sqlite3.Error, OSError, RuntimeError):
                    st.error("Cadastro interrompido. Confira o banco e o backup.")
                    return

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

    try:
        materias, cadastros = listar_para_exclusao(incluir_esquema=True)
    except (sqlite3.Error, OSError, RuntimeError):
        st.error("Não foi possível verificar os cadastros. Confira o banco e o backup.")
        return

    if materias:

        for id, nome, prioridade in materias:

            with st.expander(
                f"{nome} | Prioridade: {prioridade}"
            ):

                # ==========================================
                # EDIÇÃO
                # ==========================================

                # O callback recebe o token da tela exibida antes do rerun.
                token = cadastros[id][2]
                chave_token = f"edicao_{id}"
                if st.session_state.get(chave_token) != token:
                    st.session_state.pop(f"nome_{id}", None)
                    st.session_state.pop(f"prioridade_{id}", None)
                    st.session_state[chave_token] = token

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
                        index=prioridades.index(prioridade) if prioridade in prioridades else None,
                        placeholder="Selecione a prioridade",
                        key=f"prioridade_{id}"
                    )

                    salvar = st.form_submit_button(
                        "Salvar alterações",
                        on_click=st.session_state.update,
                        args=({"token_enviado": token},),
                    )

                    if salvar:

                        token_enviado = st.session_state.pop("token_enviado", None)
                        if token_enviado != token:
                            st.error("A matéria mudou. Confira os dados antes de editar.")
                        elif nova_prioridade is None:
                            st.warning("Selecione a prioridade antes de salvar.")
                        elif novo_nome.strip() == "":

                            st.warning(
                                "O nome não pode ficar vazio."
                            )

                        else:

                            sucesso = atualizar_materia(
                                id,
                                novo_nome.strip(),
                                nova_prioridade,
                                token_esperado=token_enviado,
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
                _exibir_exclusao(id, nome, materias, cadastros)

    else:
        st.info("Nenhuma matéria cadastrada.")


def _selecionar_exclusao(materia_id, cadastros=None):
    st.session_state["cadastros_exclusao"] = cadastros
    st.session_state["materia_para_excluir"] = materia_id


def _exibir_exclusao(origem, nome, materias, cadastros):
    if st.session_state.get("materia_para_excluir") != origem:
        st.button("🗑️ Excluir matéria", key=f"excluir_{origem}",
                  on_click=_selecionar_exclusao, args=(origem, cadastros))
        return

    st.button("Cancelar", key=f"cancelar_exclusao_{origem}",
              on_click=_selecionar_exclusao, args=(None,))
    try:
        vinculos = consultar_vinculos_materia(origem)
    except (sqlite3.Error, ValueError):
        st.error("Não foi possível consultar os vínculos. Tente novamente.")
        return

    nomes = {origem: nome}
    destino = None
    acao = "Confirmar exclusão"
    if any(vinculos):
        st.warning(f"“{nome}” tem {len(vinculos[0])} tarefa(s) e "
                   f"{len(vinculos[1])} planejamento(s). Transfira os vínculos para excluir.")
        opcoes = {i: n for i, n, _ in materias if i != origem}
        if not opcoes:
            st.info("Cadastre outra matéria para receber os vínculos.")
            return
        destino = st.selectbox(
            "Matéria de destino", list(opcoes), index=None,
            placeholder="Selecione uma matéria", key=f"destino_transferencia_{origem}",
            format_func=lambda i: f"{opcoes[i]} (ID {i})",
        )
        if destino is None:
            return
        nomes[destino] = opcoes[destino]
        st.write(f"Transferir todos os vínculos para “{nomes[destino]}” e excluir “{nome}”?")
        acao = "Transferir e excluir matéria"
    else:
        st.warning(f"Excluir “{nome}”? Não há tarefas nem planejamentos vinculados.")

    iniciais = st.session_state.get("cadastros_exclusao") or {}
    identidades = {i: cadastros[i] for i in nomes}
    if any(iniciais.get(i) != cadastro for i, cadastro in identidades.items()):
        st.warning("As matérias mudaram. Cancele e revise antes de confirmar.")
        return

    # O callback recebe exatamente a prévia exibida antes do clique.
    st.button(acao, key=f"confirmar_exclusao_{origem}", type="primary",
              on_click=_confirmar_exclusao, args=(origem, destino, (nomes, vinculos, identidades)))


def _confirmar_exclusao(origem, destino, previa):
    try:
        if destino is None:
            if not excluir_materia(origem, previa=previa):
                raise ValueError("Exclusão bloqueada. Verifique os vínculos da matéria.")
            verificar, registro = verificar_materia_excluida, origem
        else:
            registro = transferir_vinculos_e_excluir_materia(origem, destino, previa=previa)
            verificar = verificar_transferencia_materia
    except ValueError as erro:
        _selecionar_exclusao(None)
        st.session_state["aviso_exclusao_materia"] = str(erro)
        return
    except (sqlite3.Error, RuntimeError):
        st.session_state["aviso_exclusao_materia"] = (
            "Não foi possível concluir a exclusão. Nenhuma alteração foi salva. Tente novamente."
        )
        return

    _selecionar_exclusao(None)
    nomes, vinculos, _ = previa
    mensagem = f"Matéria “{nomes[origem]}” excluída."
    if destino is not None:
        mensagem += (f" Transferência para “{nomes[destino]}” concluída com "
                     f"{len(vinculos[0])} tarefa(s) e {len(vinculos[1])} planejamento(s).")
    try:
        confirmado = verificar(registro).get("status") == "confirmado"
    except Exception:
        # O commit já ocorreu. Uma falha do Guardian não desfaz a exclusão.
        confirmado = False
    if confirmado:
        st.session_state["mensagem_guardian"] = mensagem + " Guardian confirmou."
    else:
        st.session_state["aviso_exclusao_materia"] = (
            mensagem + " O Guardian não conseguiu confirmar a operação."
        )
