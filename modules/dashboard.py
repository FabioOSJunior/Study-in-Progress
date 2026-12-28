"""Visão geral do Study in Progress, alimentada pelo SQLite."""
from datetime import date, datetime, timedelta
from html import escape
from unicodedata import normalize

import streamlit as st

from database.materias import listar_materias
from modules.sessoes import exibir_indicadores
from database.tarefas import listar_tarefas, atualizar_tarefa
from guardian.operacoes import verificar_tarefa_atualizada
from modules.calendario import exibir_calendario, exibir_agenda, formatar_dia


def texto_normalizado(valor):
    return normalize("NFKD", str(valor or "").strip()).encode(
        "ascii", "ignore"
    ).decode("ascii").casefold()


def status_concluido(status):
    return texto_normalizado(status) in ("concluida", "concluido")


def converter_data(valor):
    if not valor:
        return None
    for formato in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(str(valor), formato).date()
        except (ValueError, TypeError):
            continue
    return None


def calcular_indicadores(tarefas):
    concluidas = sum(status_concluido(t[5]) for t in tarefas)
    andamento = sum(texto_normalizado(t[5]) == "em andamento" for t in tarefas)
    total = len(tarefas)
    return total, concluidas, andamento, total - concluidas - andamento


def prazos_abertos(tarefas, hoje):
    resultado = []
    for tarefa in tarefas:
        prazo = converter_data(tarefa[4])
        if prazo and prazo <= hoje + timedelta(days=7) and not status_concluido(tarefa[5]):
            resultado.append((prazo, tarefa))
    return sorted(resultado, key=lambda item: item[0])


def card(titulo, numero, detalhe, cor, simbolo):
    return f"""
      <article class="sip-kpi">
        <div class="sip-kpi-top"><span>{titulo}</span>
          <span class="sip-symbol {cor}">{simbolo}</span></div>
        <strong>{numero}</strong><small>{detalhe}</small>
      </article>
    """


def exibir_progresso(total, concluidas, andamento, pendentes):
    percentual = 100 * concluidas / total if total else 0
    with st.container(border=False, key="sip_progress"):
        st.markdown("### Progresso das tarefas")
        st.html(
            f"""
            <div class="sip-ring" style="--progress:{percentual:.2f}%"
                 role="img" aria-label="{percentual:.0f}% das tarefas concluídas">
              <div class="sip-ring-center"><strong>{percentual:.0f}%</strong>
                <small>concluídas</small></div>
            </div>
            <div class="sip-chart-detail">{concluidas} de {total} tarefas concluídas</div>
            <div class="sip-legend"><span class="sip-dot green"></span>
              Concluídas <strong>{concluidas}</strong></div>
            <div class="sip-legend"><span class="sip-dot purple"></span>
              Em andamento <strong>{andamento}</strong></div>
            <div class="sip-legend"><span class="sip-dot amber"></span>
              Pendentes <strong>{pendentes}</strong></div>
            """)


def ordenar_tarefas_abertas(tarefas):
    """Mantém as tarefas mais urgentes no topo, inclusive as atrasadas."""
    abertas = [t for t in tarefas if not status_concluido(t[5])]
    return sorted(abertas, key=lambda t: (converter_data(t[4]) or date.max, t[0]))


def alterar_conclusao(tarefa_id, chave, concluida_original):
    """Atualiza somente o status e confirma a gravação com o Guardian."""
    novo_status = "Concluída" if st.session_state[chave] else "Pendente"
    mensagem = "sip_task_notice"
    try:
        tarefa = next((t for t in listar_tarefas() if t[0] == tarefa_id), None)
        if tarefa is None:
            raise ValueError("A tarefa não foi encontrada.")
        _, _, titulo, descricao, prazo, _ = tarefa
        sucesso = atualizar_tarefa(tarefa_id, titulo, descricao, prazo, novo_status)
        if not sucesso:
            raise RuntimeError("Não foi possível atualizar a tarefa.")
    except Exception as erro:
        st.session_state[chave] = concluida_original
        st.session_state[mensagem] = ("error", f"Não foi possível alterar a tarefa: {erro}")
        return

    # Se a gravação funcionou, mas a confirmação falhar, o painel recarrega
    # os dados do SQLite e informa a diferença sem desfazer a alteração.
    try:
        verificacao = verificar_tarefa_atualizada(
            tarefa_id, titulo, descricao, prazo, novo_status
        )
        if verificacao.get("status") != "confirmado":
            raise RuntimeError("O Guardian não confirmou a alteração.")
    except Exception:
        st.session_state[mensagem] = (
            "warning", "Status salvo. O Guardian não conseguiu confirmar a alteração."
        )
    else:
        texto = "Tarefa concluída!" if novo_status == "Concluída" else "Tarefa reaberta."
        st.session_state[mensagem] = ("success", texto + " Verificada pelo Guardian.")


def exibir_aviso_tarefa():
    """Exibe a confirmação no início da página, sem deslocar os cards."""
    aviso = st.session_state.pop("sip_task_notice", None)
    if not aviso:
        return
    tipo, texto = aviso
    if tipo == "success":
        st.toast(texto, icon="🛡️")
    elif tipo == "warning":
        st.warning(texto)
    else:
        st.error(texto)


def classificar_prazo(prazo, hoje):
    if prazo is None:
        return "neutral", "Sem prazo"
    if prazo < hoje:
        return "red", "Atrasada"
    if prazo == hoje:
        return "amber", "Vence hoje"
    if prazo <= hoje + timedelta(days=7):
        return "purple", "Próxima"
    return "neutral", "Agendada"


def exibir_tarefa_linha(tarefa, hoje):
    tarefa_id, materia, titulo, _, valor_prazo, status = tarefa
    concluida = status_concluido(status)
    chave = f"sip_task_{tarefa_id}_{int(concluida)}"
    prazo = converter_data(valor_prazo)
    classe, rotulo = ("green", "Concluída") if concluida else classificar_prazo(prazo, hoje)
    data_texto = prazo.strftime("%d/%m/%Y") if prazo else "Sem data"
    if not concluida and texto_normalizado(status) == "em andamento":
        materia = f"{materia} · Em andamento"

    with st.container(border=True, key=f"sip_task_row_{tarefa_id}"):
        info, data_col = st.columns([3.6, 1.7], gap="small", vertical_alignment="center")
        with info:
            st.checkbox(
                str(titulo), value=concluida, key=chave,
                on_change=alterar_conclusao,
                args=(tarefa_id, chave, concluida),
                help="Marque para concluir ou desmarque para reabrir.",
            )
            st.html(f'<div class="sip-task-subtitle">{escape(str(materia))}</div>')
        with data_col:
            st.html(
                f'<div class="sip-task-meta"><span>{data_texto}</span>'
                f'<span class="sip-pill {classe}">{rotulo}</span></div>'
            )


def exibir_tarefas_dashboard(tarefas, hoje):
    with st.container(border=True, key="sip_deadlines"):
        st.markdown("### Tarefas")
        abertas = ordenar_tarefas_abertas(tarefas)
        concluidas = [t for t in tarefas if status_concluido(t[5])]
        atrasadas = sum(
            1 for t in abertas if converter_data(t[4]) and converter_data(t[4]) < hoje
        )
        vencem_hoje = sum(converter_data(t[4]) == hoje for t in abertas)
        st.caption(f"{len(abertas)} em aberto · {atrasadas} atrasadas · {vencem_hoje} vencem hoje")

        if not abertas:
            st.html('<div class="sip-empty"><strong>Tudo em dia!</strong>'
                    '<span>Nenhuma tarefa aberta.</span></div>')
        for tarefa in abertas:
            exibir_tarefa_linha(tarefa, hoje)
        if concluidas:
            with st.expander(f"Concluídas ({len(concluidas)})"):
                for tarefa in concluidas:
                    exibir_tarefa_linha(tarefa, hoje)


def exibir_materias_resumo(materias, tarefas):
    with st.container(border=True, key="sip_subjects"):
        st.markdown("### Minhas matérias")
        if not materias:
            st.caption("Nenhuma matéria cadastrada.")
            return
        linhas = []
        for _, nome, prioridade in materias:
            concluido = sum(t[1] == nome and status_concluido(t[5]) for t in tarefas)
            total = sum(t[1] == nome for t in tarefas)
            pct = 100 * concluido / total if total else 0
            classe = {"alta": "red", "media": "amber", "baixa": "green"}.get(
                texto_normalizado(prioridade), "purple"
            )
            linhas.append(
                f"""
                <div class="sip-subject">
                  <div class="sip-subject-top"><strong>{escape(str(nome))}</strong>
                    <span class="sip-pill {classe}">{escape(str(prioridade or "Sem prioridade"))}</span>
                  </div>
                  <div class="sip-mini-track"><span style="width:{pct:.2f}%"></span></div>
                  <small>{concluido}/{total} tarefas concluídas</small>
                </div>
                """
            )
        st.html('<div class="sip-subject-grid">' + "".join(linhas) + '</div>')


def exibir_dashboard():
    exibir_aviso_tarefa()
    hoje = date.today()
    materias = listar_materias()
    tarefas = listar_tarefas()
    total, concluidas, andamento, pendentes = calcular_indicadores(tarefas)
    abertas = total - concluidas

    st.html(
        f"""
        <header class="sip-hero">
          <div><h1>Visão geral</h1><p>Organize seu dia e acompanhe seus estudos.</p></div>
          <time>{formatar_dia(hoje)} · {hoje.year}</time>
        </header>
        """)
    html_cards = "".join([
        card("Matérias", len(materias), "matérias cadastradas", "purple", "▤"),
        card("Tarefas abertas", abertas, f"{pendentes} pendentes · {andamento} em andamento",
             "amber", "◷"),
        card("Concluídas", concluidas, f"de {total} tarefas", "green", "✓"),
        card("Progresso", f"{(100 * concluidas / total if total else 0):.0f}%",
             "taxa de conclusão", "blue", "↗"),
    ])
    st.html(f'<div class="sip-kpi-grid">{html_cards}</div>')

    dia, atividades = exibir_calendario()
    with st.container(key="sip_overview_row"):
        agenda, progresso = st.columns([1.6, 1], gap="medium", border=True)
        with agenda:
            exibir_agenda(dia, atividades, materias)
        with progresso:
            exibir_progresso(total, concluidas, andamento, pendentes)

    # Todo o espaço horizontal para concluir e reabrir tarefas sem sair do painel.
    exibir_tarefas_dashboard(tarefas, hoje)
    exibir_materias_resumo(materias, tarefas)
    exibir_indicadores()
