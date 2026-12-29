"""Calendário semanal e agenda diária incorporáveis ao Dashboard."""
from datetime import date, datetime, time, timedelta
from html import escape

import streamlit as st

from database.materias import cadastrar_materia, listar_materias
from guardian.operacoes import (
    verificar_materia_cadastrada, verificar_planejamento_atualizado,
    verificar_planejamento_cadastrado, verificar_planejamento_excluido,
)

from database.planejamento import (
    cadastrar_planejamento, listar_planejamentos, excluir_planejamento,
    atualizar_planejamento,
)

DIAS = ("Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom")
MESES = ("janeiro", "fevereiro", "março", "abril", "maio", "junho",
         "julho", "agosto", "setembro", "outubro", "novembro", "dezembro")
CHAVE_DIA = "sip_selected_day"


def inicio_semana(dia):
    return dia - timedelta(days=dia.weekday())


def formatar_dia(dia):
    return f"{dia.day} de {MESES[dia.month - 1]}"


def mudar_semana(dia, deslocamento):
    return dia + timedelta(weeks=deslocamento)


def selecionar_dia(dia):
    st.session_state[CHAVE_DIA] = dia
    st.session_state.pop("sip_delete_id", None)
    st.session_state.pop("sip_edit_id", None)
    st.session_state.pop("sip_add_draft", None)
    st.session_state.pop("sip_edit_draft", None)
    st.session_state.pop("sip_quick_subject_context", None)


def horas(minutos):
    h, m = divmod(minutos, 60)
    return f"{h}h {m:02d}min" if h and m else (f"{h}h" if h else f"{m} min")


def exibir_calendario():
    hoje = date.today()
    dia = st.session_state.setdefault(CHAVE_DIA, hoje)
    semana = inicio_semana(dia)
    final = semana + timedelta(days=6)
    registros = listar_planejamentos(semana.isoformat(), final.isoformat())
    por_dia = {}
    for registro in registros:
        por_dia.setdefault(registro[4], []).append(registro)

    with st.container(border=True, key="sip_calendar"):
        cab, voltar, avancar, atual = st.columns([5, 1, 1, 1.5], gap="small")
        with cab:
            st.markdown("### Calendário semanal")
            st.caption(f"{formatar_dia(semana)} — {formatar_dia(final)} de {final.year}")
        with voltar:
            st.button("‹", key="sip_prev", help="Semana anterior",
                      use_container_width=True, on_click=selecionar_dia,
                      args=(mudar_semana(dia, -1),))
        with avancar:
            st.button("›", key="sip_next", help="Próxima semana",
                      use_container_width=True, on_click=selecionar_dia,
                      args=(mudar_semana(dia, 1),))
        with atual:
            st.button("Hoje", key="sip_today", use_container_width=True,
                      on_click=selecionar_dia, args=(hoje,))

        for i, coluna in enumerate(st.columns(7, gap="small")):
            d = semana + timedelta(days=i)
            atividades = por_dia.get(d.isoformat(), [])
            with coluna:
                with st.container(border=True, key=f"sip_day_{i}"):
                    st.html(f'<div class="sip-weekday">{DIAS[i]}</div>')
                    st.button(f"{d.day:02d}", key=f"sip_date_{d.isoformat()}",
                              type="primary" if d == dia else "secondary",
                              use_container_width=True, on_click=selecionar_dia,
                              args=(d,), help=d.strftime("%d/%m/%Y"))
                    marcador = "Hoje · " if d == hoje else ""
                    n = len(atividades)
                    st.html(
                        f'<div class="sip-day-count">{marcador}{n} '
                        f'{"atividade" if n == 1 else "atividades"}</div>')
                    if atividades:
                        primeira = escape(str(atividades[0][1]))
                        st.html(
                            f'<div class="sip-day-event" title="{primeira}">{primeira}</div>')

        total = sum(len(items) for items in por_dia.values())
        minutos = sum(int(r[6]) for r in registros)
        st.caption(f"{total} atividades na semana · {horas(minutos)} planejados")

    return dia, por_dia.get(dia.isoformat(), [])


def aviso_planejamento(mensagem, resultado):
    if resultado["status"] == "confirmado":
        return "success", mensagem
    return "warning", "O Guardian não conseguiu confirmar a operação. Confira a agenda."


def exibir_aviso_agenda():
    aviso = st.session_state.pop("sip_agenda_notice", None)
    if aviso is None:
        return
    # Compatível com avisos da versão anterior durante uma sessão.
    tipo, texto = aviso if isinstance(aviso, tuple) else ("success", aviso)
    if tipo == "success":
        st.toast(texto, icon="🛡️" if "Guardian" in texto else "✅")
    elif tipo == "warning":
        st.warning(texto)
    else:
        st.error(texto)


def cadastrar_materia_rapida(nome, prioridade):
    """Cadastra na mesma tabela de matérias e verifica a operação pelo Guardian."""
    nome = nome.strip()
    if not nome:
        raise ValueError("Informe o nome da matéria.")
    if prioridade not in ("Alta", "Média", "Baixa"):
        raise ValueError("Selecione uma prioridade válida.")
    if not cadastrar_materia(nome, prioridade):
        raise ValueError("Essa matéria já está cadastrada.")

    try:
        confirmacao = verificar_materia_cadastrada(nome, prioridade)
        if confirmacao.get("status") == "confirmado" and confirmacao.get("registro_id") is not None:
            return confirmacao["registro_id"], ("success", "Matéria adicionada! Verificada pelo Guardian.")
    except Exception:
        pass

    # O cadastro já ocorreu; uma falha de verificação não deve criar duplicatas.
    try:
        ident = next((m[0] for m in listar_materias() if m[1] == nome), None)
    except Exception:
        ident = None
    return ident, ("warning", "Matéria cadastrada, mas o Guardian não conseguiu confirmar a operação.")


def abrir_cadastro_materia(contexto, rascunho):
    st.session_state[f"sip_{contexto}_draft"] = rascunho
    st.session_state["sip_quick_subject_context"] = contexto
    st.session_state["sip_quick_subject_revision"] = st.session_state.get("sip_quick_subject_revision", 0) + 1
    st.rerun()


def voltar_ao_planejamento(contexto):
    st.session_state.pop("sip_quick_subject_context", None)
    chave = "sip_form_revision" if contexto == "add" else "sip_edit_revision"
    st.session_state[chave] = st.session_state.get(chave, 0) + 1
    st.rerun()


def exibir_cadastro_materia(contexto):
    revisao = st.session_state.get("sip_quick_subject_revision", 0)
    with st.form(f"sip_quick_subject_{contexto}_{revisao}", enter_to_submit=False):
        st.markdown("**Adicionar matéria**")
        st.caption("O rascunho da sua atividade será preservado.")
        nome = st.text_input("Nome da matéria", key=f"sip_new_subject_name_{revisao}")
        prioridade = st.selectbox(
            "Prioridade", ["Alta", "Média", "Baixa"], index=1,
            key=f"sip_new_subject_priority_{revisao}",
        )
        salvar_col, cancelar_col = st.columns(2)
        with salvar_col:
            salvar = st.form_submit_button("Cadastrar matéria", type="primary",
                                           use_container_width=True)
        with cancelar_col:
            cancelar = st.form_submit_button("Voltar", use_container_width=True)

        if cancelar:
            voltar_ao_planejamento(contexto)
        elif salvar:
            try:
                ident, aviso = cadastrar_materia_rapida(nome, prioridade)
            except Exception as erro:
                st.error(f"Não foi possível adicionar a matéria: {erro}")
            else:
                draft = st.session_state.get(f"sip_{contexto}_draft", {}).copy()
                if ident is not None:
                    draft["materia"] = ident
                st.session_state[f"sip_{contexto}_draft"] = draft
                st.session_state["sip_agenda_notice"] = aviso
                voltar_ao_planejamento(contexto)


def exibir_edicao(atividade, materias):
    ident, titulo, materia_id, _, data_atual, horario, duracao_atual, descricao = atividade
    if st.session_state.get("sip_quick_subject_context") == "edit":
        exibir_cadastro_materia("edit")
        return

    nomes = {m[0]: m[1] for m in materias}
    opcoes = [None, *nomes]
    try:
        data_inicial = date.fromisoformat(data_atual)
    except (ValueError, TypeError):
        data_inicial = st.session_state[CHAVE_DIA]
    try:
        hora_inicial = time.fromisoformat(horario)
    except (ValueError, TypeError):
        hora_inicial = time(8)

    draft = st.session_state.get("sip_edit_draft", {})
    materia_id = draft.get("materia", materia_id)
    if materia_id not in opcoes:
        materia_id = None
    versao = st.session_state.get("sip_edit_revision", 0)
    prefixo = f"sip_edit_{ident}_{versao}"
    with st.form(f"{prefixo}_form", enter_to_submit=False):
        st.markdown("**Editar atividade**")
        novo_titulo = st.text_input("Nome da atividade", value=draft.get("titulo", titulo),
                                    key=f"{prefixo}_title")
        nova_materia = st.selectbox(
            "Matéria", opcoes, index=opcoes.index(materia_id),
            format_func=lambda m: nomes.get(m, "Sem matéria"),
            key=f"{prefixo}_subject",
        )
        adicionar = st.form_submit_button("＋ Adicionar matéria", use_container_width=True)
        nova_data = st.date_input("Data", value=draft.get("data", data_inicial), format="DD/MM/YYYY",
                                  key=f"{prefixo}_date")
        c1, c2 = st.columns(2)
        with c1:
            novo_horario = st.time_input("Início", value=draft.get("horario", hora_inicial),
                                          key=f"{prefixo}_time")
        with c2:
            nova_duracao = st.number_input("Duração (min)", min_value=1,
                                           value=draft.get("duracao", max(1, int(duracao_atual))),
                                           step=5, key=f"{prefixo}_duration")
        nova_descricao = st.text_area("Descrição (opcional)", value=draft.get("descricao", descricao or ""),
                                       key=f"{prefixo}_description")
        salvar_col, cancelar_col = st.columns(2)
        with salvar_col:
            salvar = st.form_submit_button("Salvar alterações", type="primary",
                                           use_container_width=True)
        with cancelar_col:
            cancelar = st.form_submit_button("Cancelar", use_container_width=True)

        if adicionar:
            abrir_cadastro_materia("edit", {
                "titulo": novo_titulo, "materia": nova_materia, "data": nova_data,
                "horario": novo_horario, "duracao": int(nova_duracao), "descricao": nova_descricao,
            })
        elif cancelar:
            st.session_state.pop("sip_edit_id", None)
            st.session_state.pop("sip_edit_draft", None)
            st.rerun()
        elif salvar:
            try:
                dados = (
                    novo_titulo, nova_materia, nova_data.isoformat(),
                    novo_horario.strftime("%H:%M"), int(nova_duracao),
                    nova_descricao.strip(),
                )
                if not atualizar_planejamento(ident, *dados):
                    raise ValueError("A atividade não foi encontrada.")
            except Exception as erro:
                st.error(f"Não foi possível salvar: {erro}")
            else:
                selecionar_dia(nova_data)
                st.session_state["sip_agenda_notice"] = aviso_planejamento(
                    "Atividade atualizada.", verificar_planejamento_atualizado(ident, *dados)
                )
                st.rerun()


def exibir_adicao(dia, materias):
    if st.session_state.get("sip_quick_subject_context") == "add":
        exibir_cadastro_materia("add")
        return

    nomes = {m[0]: m[1] for m in materias}
    opcoes = [None, *nomes]
    draft = st.session_state.get("sip_add_draft", {})
    materia_id = draft.get("materia")
    if materia_id not in opcoes:
        materia_id = None
    revisao = st.session_state.get("sip_form_revision", 0)
    prefixo = f"sip_add_{dia.isoformat()}_{revisao}"

    with st.form(f"{prefixo}_form", enter_to_submit=False):
        campo, vinculo, nova = st.columns([2, 1.5, 1], vertical_alignment="bottom")
        titulo = campo.text_input("Título do planejamento", value=draft.get("titulo", ""),
                               key=f"{prefixo}_title")
        materia = vinculo.selectbox(
            "Matéria (opcional)", opcoes, index=opcoes.index(materia_id),
            format_func=lambda ident: nomes.get(ident, "Sem matéria"),
            key=f"{prefixo}_subject",
        )
        with nova:
            adicionar = st.form_submit_button("＋ Adicionar matéria", use_container_width=True)
        data, c1, c2 = st.columns(3)
        data_atividade = data.date_input("Data", value=draft.get("data", dia), format="DD/MM/YYYY",
                                       key=f"{prefixo}_date")
        with c1:
            horario = st.time_input("Início", value=draft.get("horario", time(8)),
                                    key=f"{prefixo}_time")
        with c2:
            duracao = st.number_input("Duração (min)", min_value=1, max_value=1440,
                                       value=draft.get("duracao", 60), key=f"{prefixo}_duration")
        descricao = st.text_area("Descrição (opcional)", value=draft.get("descricao", ""),
                                 height=90, key=f"{prefixo}_description")
        salvar = st.form_submit_button("Salvar planejamento", type="primary")

        if adicionar:
            abrir_cadastro_materia("add", {
                "titulo": titulo, "materia": materia, "data": data_atividade,
                "horario": horario, "duracao": duracao, "descricao": descricao,
            })
        elif salvar:
            if not titulo.strip():
                st.warning("Informe o título do planejamento.")
            else:
                try:
                    dados = dict(
                        titulo=titulo.strip(), materia_id=materia,
                        data=data_atividade.isoformat(),
                        hora_inicio=horario.strftime("%H:%M"),
                        duracao=duracao, descricao=descricao.strip(),
                    )
                    ident = cadastrar_planejamento(**dados)
                except Exception as erro:
                    st.error(f"Não foi possível salvar: {erro}")
                else:
                    selecionar_dia(data_atividade)
                    st.session_state["sip_form_revision"] = revisao + 1
                    st.session_state.pop("sip_cadastro", None)
                    try:
                        resultado = verificar_planejamento_cadastrado(ident, **dados)
                        aviso = aviso_planejamento("Planejamento salvo.", resultado)
                    except Exception:
                        aviso = ("warning", "Falha na verificação. Confira a agenda antes de repetir.")
                    st.session_state["sip_agenda_notice"] = aviso
                    st.rerun()


def exibir_agenda(dia, atividades, materias):
    with st.container(border=False, key="sip_agenda"):
        st.markdown("### Planejamento diário")
        st.caption(f"{DIAS[dia.weekday()]} · {formatar_dia(dia)} de {dia.year}")
        exibir_aviso_agenda()

        total = sum(int(r[6]) for r in atividades)
        st.html(
            f'<div class="sip-agenda-summary"><strong>{len(atividades)}</strong> '
            f'atividades · <strong>{horas(total)}</strong> planejados</div>')
        if not atividades:
            st.html(
                '<div class="sip-empty"><strong>Seu dia está livre.</strong>'
                '<span>Use + Planejar estudo para organizar seu dia.</span></div>')
        for atividade in atividades:
            ident, titulo, _, materia, _, horario, duracao, descricao = atividade
            try:
                inicio = datetime.combine(dia, time.fromisoformat(horario))
                fim = inicio + timedelta(minutes=int(duracao))
                intervalo = f"{inicio:%H:%M} — {fim:%H:%M}"
                if fim.date() != dia:
                    intervalo += " (+1 dia)"
            except (ValueError, TypeError):
                intervalo = str(horario)
            detalhe = escape(str(descricao or ""))
            info, editar, excluir = st.columns([4, 1.4, 1.0], gap="small", vertical_alignment="center")
            with info:
                st.html(
                    f"""
                    <div class="sip-event">
                      <div class="sip-event-time">{escape(intervalo)}</div>
                      <div class="sip-event-body">
                        <strong>{escape(str(titulo))}</strong>
                        <small>{escape(str(materia or "Sem matéria"))} · {horas(int(duracao))}</small>
                        {f'<span>{detalhe}</span>' if detalhe else ''}
                      </div>
                    </div>
                    """)
            with editar:
                if st.button("Editar", key=f"sip_open_edit_{ident}", help="Editar atividade",
                             use_container_width=True):
                    st.session_state["sip_edit_id"] = ident
                    st.session_state.pop("sip_edit_draft", None)
                    st.session_state.pop("sip_quick_subject_context", None)
                    st.session_state["sip_edit_revision"] = st.session_state.get("sip_edit_revision", 0) + 1
                    st.session_state.pop("sip_delete_id", None)
                    st.rerun()
            with excluir:
                if st.button("×", key=f"sip_remove_{ident}", help="Excluir atividade",
                             use_container_width=True):
                    st.session_state["sip_delete_id"] = ident
                    st.session_state.pop("sip_edit_id", None)
                    st.session_state.pop("sip_edit_draft", None)
                    st.session_state.pop("sip_quick_subject_context", None)
                    st.rerun()
            if st.session_state.get("sip_edit_id") == ident:
                exibir_edicao(atividade, materias)
            if st.session_state.get("sip_delete_id") == ident:
                st.warning("Excluir esta atividade do planejamento?")
                sim, nao = st.columns(2)
                if sim.button("Excluir", key=f"sip_confirm_{ident}", type="primary",
                              use_container_width=True):
                    try:
                        if not excluir_planejamento(ident):
                            raise ValueError("A atividade não foi encontrada.")
                    except Exception as erro:
                        st.session_state["sip_agenda_notice"] = ("error", f"Não foi possível excluir: {erro}")
                    else:
                        st.session_state["sip_agenda_notice"] = aviso_planejamento(
                            "Atividade excluída.", verificar_planejamento_excluido(ident)
                        )
                    st.session_state.pop("sip_delete_id", None)
                    st.rerun()
                if nao.button("Cancelar", key=f"sip_cancel_{ident}", use_container_width=True):
                    st.session_state.pop("sip_delete_id", None)
                    st.rerun()
