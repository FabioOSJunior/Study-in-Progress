"""Calendário semanal e agenda diária incorporáveis ao Dashboard."""
from datetime import date, datetime, time, timedelta
from html import escape

import streamlit as st

from database.planejamento import (
    cadastrar_planejamento, listar_planejamentos, excluir_planejamento,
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


def exibir_agenda(dia, atividades, materias):
    with st.container(border=True, key="sip_agenda"):
        st.markdown("### Planejamento diário")
        st.caption(f"{DIAS[dia.weekday()]} · {formatar_dia(dia)} de {dia.year}")
        mensagem = st.session_state.pop("sip_agenda_notice", None)
        if mensagem:
            st.success(mensagem)

        total = sum(int(r[6]) for r in atividades)
        st.html(
            f'<div class="sip-agenda-summary"><strong>{len(atividades)}</strong> '
            f'atividades · <strong>{horas(total)}</strong> planejados</div>')
        if not atividades:
            st.html(
                '<div class="sip-empty"><strong>Seu dia está livre.</strong>'
                '<span>Adicione uma sessão de estudos abaixo.</span></div>')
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
            info, acao = st.columns([5, 1], gap="small")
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
            with acao:
                if st.button("×", key=f"sip_remove_{ident}", help="Excluir atividade",
                             use_container_width=True):
                    st.session_state["sip_delete_id"] = ident
                    st.rerun()
            if st.session_state.get("sip_delete_id") == ident:
                st.warning("Excluir esta atividade do planejamento?")
                sim, nao = st.columns(2)
                if sim.button("Excluir", key=f"sip_confirm_{ident}", type="primary",
                              use_container_width=True):
                    if excluir_planejamento(ident):
                        st.session_state["sip_agenda_notice"] = "Atividade excluída."
                    st.session_state.pop("sip_delete_id", None)
                    st.rerun()
                if nao.button("Cancelar", key=f"sip_cancel_{ident}", use_container_width=True):
                    st.session_state.pop("sip_delete_id", None)
                    st.rerun()

        with st.expander("＋ Adicionar atividade"):
            nomes = {m[0]: m[1] for m in materias}
            revisao = st.session_state.get("sip_form_revision", 0)
            with st.form(f"sip_form_{dia.isoformat()}_{revisao}"):
                titulo = st.text_input("Nome da atividade")
                materia = st.selectbox("Matéria", [None, *nomes],
                    format_func=lambda ident: nomes.get(ident, "Sem matéria"))
                data_atividade = st.date_input("Data", value=dia, format="DD/MM/YYYY")
                c1, c2 = st.columns(2)
                with c1:
                    horario = st.time_input("Início", value=time(8))
                with c2:
                    duracao = st.selectbox("Duração", [15, 30, 45, 60, 90, 120, 150, 180],
                                           index=3, format_func=horas)
                descricao = st.text_area("Descrição (opcional)", height=90)
                salvar = st.form_submit_button("Salvar atividade", type="primary",
                                               use_container_width=True)
                if salvar:
                    if not titulo.strip():
                        st.warning("Informe o nome da atividade.")
                    else:
                        try:
                            cadastrar_planejamento(
                                titulo=titulo.strip(), materia_id=materia,
                                data=data_atividade.isoformat(),
                                hora_inicio=horario.strftime("%H:%M"),
                                duracao=duracao, descricao=descricao.strip(),
                            )
                        except Exception as erro:
                            st.error(f"Não foi possível salvar: {erro}")
                        else:
                            selecionar_dia(data_atividade)
                            st.session_state["sip_form_revision"] = revisao + 1
                            st.session_state["sip_agenda_notice"] = "Atividade adicionada."
                            st.rerun()
