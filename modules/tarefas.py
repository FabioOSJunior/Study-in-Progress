
import streamlit as st
from datetime import date

from database.tarefas import (
    cadastrar_tarefa,
    listar_tarefas,
    atualizar_tarefa,
    excluir_tarefa
)

from database.materias import listar_materias

from guardian.operacoes import (
    verificar_tarefa_cadastrada,
    verificar_tarefa_atualizada,
    verificar_tarefa_excluida
)


def exibir_tarefas():

    st.title("Minhas tarefas")
    st.write("Organize suas atividades e acompanhe seu progresso.")

    # ==========================================
    # MENSAGENS DO GUARDIAN
    # ==========================================

    mensagem = st.session_state.pop(
        "mensagem_guardian_tarefas", None
    )

    if mensagem:
        st.success(mensagem)

    st.divider()

    # ==========================================
    # CADASTRO
    # ==========================================

    st.subheader("Cadastrar nova tarefa")

    try:
        materias = listar_materias()
    except Exception as erro:
        st.error(f"Erro ao consultar matérias: {erro}")
        return

    if not materias:
        st.warning("Cadastre uma matéria antes de criar uma tarefa.")
        return

    with st.form("form_cadastro_tarefa"):

        materia_opcoes = {
            materia[1]: materia[0]
            for materia in materias
        }

        materia_nome = st.selectbox(
            "Matéria",
            options=list(materia_opcoes.keys())
        )

        titulo = st.text_input("Título da tarefa")
        descricao = st.text_area("Descrição")
        prazo = st.date_input(
            "Prazo",
            value=date.today()
        )

        cadastrar = st.form_submit_button("Cadastrar tarefa")

        if cadastrar:

            if not titulo.strip():
                st.warning("O título não pode ficar vazio.")

            else:
                materia_id = materia_opcoes[materia_nome]

                try:
                    sucesso = cadastrar_tarefa(
                        materia_id,
                        titulo.strip(),
                        descricao.strip(),
                        prazo.isoformat()
                    )

                    if sucesso:

                        verificacao = verificar_tarefa_cadastrada(
                            materia_id,
                            titulo.strip(),
                            descricao.strip(),
                            prazo.isoformat()
                        )

                        if verificacao["status"] == "confirmado":

                            st.session_state[
                                "mensagem_guardian_tarefas"
                            ] = (
                                "🛡️ Tarefa cadastrada e verificada "
                                "pelo Guardian!"
                            )

                            st.rerun()

                        else:
                            st.error(
                                "A tarefa foi cadastrada, mas não "
                                "foi possível confirmar sua persistência."
                            )

                    else:
                        st.error("Não foi possível cadastrar a tarefa.")

                except Exception as erro:
                    st.error(f"Erro ao cadastrar tarefa: {erro}")

    st.divider()

    # ==========================================
    # LISTAGEM
    # ==========================================

    st.subheader("Tarefas cadastradas")

    try:
        tarefas = listar_tarefas()
    except Exception as erro:
        st.error(f"Erro ao consultar tarefas: {erro}")
        return

    if not tarefas:
        st.info("Nenhuma tarefa cadastrada.")
        return

    prioridades_status = [
        "Pendente",
        "Em andamento",
        "Concluída"
    ]

    # ==========================================
    # EXIBIÇÃO DE CADA TAREFA
    # ==========================================

    for tarefa in tarefas:

        tarefa_id = tarefa[0]
        materia_nome = tarefa[1]
        titulo_atual = tarefa[2]
        descricao_atual = tarefa[3]
        prazo_atual = tarefa[4]
        status_atual = tarefa[5]

        with st.expander(
            f"{titulo_atual} | {materia_nome} | {status_atual}"
        ):

            # ==========================================
            # CONCLUSÃO DA TAREFA
            # ==========================================

            concluida_atualmente = status_atual == "Concluída"

            concluida = st.checkbox(
                "Concluir tarefa",
                value=concluida_atualmente,
                key=f"concluir_{tarefa_id}"
            )

            if concluida != concluida_atualmente:

                novo_status = (
                    "Concluída" if concluida else "Pendente"
                )

                try:
                    sucesso = atualizar_tarefa(
                        tarefa_id,
                        titulo_atual,
                        descricao_atual or "",
                        prazo_atual,
                        novo_status
                    )

                    if sucesso:

                        verificacao = verificar_tarefa_atualizada(
                            tarefa_id,
                            titulo_atual,
                            descricao_atual or "",
                            prazo_atual,
                            novo_status
                        )

                        if verificacao["status"] == "confirmado":

                            st.session_state[
                                "mensagem_guardian_tarefas"
                            ] = (
                                "🛡️ Tarefa concluída e verificada "
                                "pelo Guardian!"
                                if concluida
                                else
                                "🛡️ Tarefa reaberta e verificada "
                                "pelo Guardian!"
                            )

                            st.rerun()

                        else:
                            st.error(
                                "O Guardian não conseguiu confirmar "
                                "a alteração do status."
                            )

                    else:
                        st.error("Não foi possível atualizar o status.")

                except Exception as erro:
                    st.error(f"Erro ao atualizar status: {erro}")

            st.divider()

            # ==========================================
            # EDIÇÃO
            # ==========================================

            with st.form(f"editar_tarefa_{tarefa_id}"):

                novo_titulo = st.text_input(
                    "Título",
                    value=titulo_atual,
                    key=f"titulo_{tarefa_id}"
                )

                nova_descricao = st.text_area(
                    "Descrição",
                    value=descricao_atual or "",
                    key=f"descricao_{tarefa_id}"
                )

                try:
                    prazo_inicial = date.fromisoformat(prazo_atual)
                except (ValueError, TypeError):
                    prazo_inicial = date.today()

                novo_prazo = st.date_input(
                    "Prazo",
                    value=prazo_inicial,
                    key=f"prazo_{tarefa_id}"
                )

                novo_status = st.selectbox(
                    "Status",
                    prioridades_status,
                    index=(
                        prioridades_status.index(status_atual)
                        if status_atual in prioridades_status
                        else 0
                    ),
                    key=f"status_{tarefa_id}"
                )

                salvar = st.form_submit_button("Salvar alterações")

                if salvar:

                    if not novo_titulo.strip():
                        st.warning("O título não pode ficar vazio.")

                    else:

                        prazo = novo_prazo.isoformat()

                        try:
                            sucesso = atualizar_tarefa(
                                tarefa_id,
                                novo_titulo.strip(),
                                nova_descricao.strip(),
                                prazo,
                                novo_status
                            )

                            if sucesso:

                                verificacao = verificar_tarefa_atualizada(
                                    tarefa_id,
                                    novo_titulo.strip(),
                                    nova_descricao.strip(),
                                    prazo,
                                    novo_status
                                )

                                if verificacao["status"] == "confirmado":

                                    st.session_state[
                                        "mensagem_guardian_tarefas"
                                    ] = (
                                        "🛡️ Tarefa atualizada e verificada "
                                        "pelo Guardian!"
                                    )

                                    st.rerun()

                                else:
                                    st.error(
                                        "A atualização foi executada, mas "
                                        "não foi confirmada pelo Guardian."
                                    )

                            else:
                                st.error(
                                    "Não foi possível atualizar a tarefa."
                                )

                        except Exception as erro:
                            st.error(f"Erro ao atualizar tarefa: {erro}")

            st.divider()

            # ==========================================
            # EXCLUSÃO
            # ==========================================

            if st.session_state.get("tarefa_para_excluir") == tarefa_id:

                st.warning(
                    f"Tem certeza que deseja excluir '{titulo_atual}'?"
                )

                coluna1, coluna2 = st.columns(2)

                with coluna1:
                    confirmar = st.button(
                        "Sim, excluir",
                        key=f"confirmar_tarefa_{tarefa_id}"
                    )

                with coluna2:
                    cancelar = st.button(
                        "Cancelar",
                        key=f"cancelar_tarefa_{tarefa_id}"
                    )

                if confirmar:

                    try:
                        sucesso = excluir_tarefa(tarefa_id)

                        if sucesso:

                            verificacao = verificar_tarefa_excluida(
                                tarefa_id
                            )

                            if verificacao["status"] == "confirmado":

                                st.session_state.pop(
                                    "tarefa_para_excluir",
                                    None
                                )

                                st.session_state[
                                    "mensagem_guardian_tarefas"
                                ] = (
                                    "🛡️ Tarefa excluída e verificada "
                                    "pelo Guardian!"
                                )

                                st.rerun()

                            else:
                                st.error(
                                    "A exclusão foi executada, mas não "
                                    "foi confirmada pelo Guardian."
                                )

                        else:
                            st.error("Não foi possível excluir a tarefa.")

                    except Exception as erro:
                        st.error(f"Erro ao excluir tarefa: {erro}")

                if cancelar:
                    st.session_state.pop(
                        "tarefa_para_excluir", None
                    )
                    st.rerun()

            else:

                if st.button(
                    "🗑️ Excluir tarefa",
                    key=f"excluir_tarefa_{tarefa_id}"
                ):
                    st.session_state["tarefa_para_excluir"] = tarefa_id
                    st.rerun()
