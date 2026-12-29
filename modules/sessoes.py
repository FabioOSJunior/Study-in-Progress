from datetime import datetime
import sqlite3

import streamlit as st

from database import sessoes
from guardian.operacoes import verificar_sessao


def conferir(acao, identificador, versao, materia_id=None, esperado=None):
    resultado = verificar_sessao(acao, identificador, versao, materia_id, esperado)
    if resultado["status"] != "confirmado":
        st.session_state.aviso_guardian_sessao = (
            f"Gravação realizada. O Guardian não confirmou a operação {acao} na sessão {identificador}. "
            f"{resultado.get('motivo', 'Validação inconclusiva.')} "
            "Confira o estado antes de repetir."
        )


def tempo(ms):
    minutos, segundos = divmod(ms // 1000, 60)
    horas, minutos = divmod(minutos, 60)
    return f"{horas:02}:{minutos:02}:{segundos:02}"


def data(ms):
    if not sessoes.valido(ms):
        return f"Data inválida ({ms})"
    return datetime.fromtimestamp(ms // 1000).strftime("%d/%m/%Y %H:%M:%S")


@st.fragment(run_every=1)
def relogio(sessao, rotulo="Em estudo"):
    atual = sessoes.aberta()
    if atual != sessao:
        st.rerun()
    try:
        st.metric(rotulo, tempo(sessoes.decorrido(atual)))
    except ValueError as erro:
        st.warning(str(erro))


def confirmar(materia_id, cadastro):
    # Argumentos da renderização anterior ao clique, nunca da lista recarregada.
    try:
        identificador = sessoes.iniciar(materia_id, cadastro)
        conferir("Iniciar", identificador, 0, materia_id)
    except ValueError as erro:
        st.session_state.aviso_inicio = str(erro)
    except (sqlite3.Error, RuntimeError):
        st.session_state.aviso_inicio = "Falha ao iniciar. Confira o cadastro e tente novamente."


def cronometro():
    atual = sessoes.aberta()
    if aviso := st.session_state.pop("aviso_inicio", None):
        st.warning(aviso)
    if atual is None:
        opcoes = sessoes.opcoes(incluir_esquema=True)
        nomes = {i: nome for i, _, nome in opcoes}
        if not nomes:
            st.info("Cadastre uma matéria em Matérias para começar.")
            return
        cadastros = {i: cadastro for i, cadastro, _ in opcoes}
        chave = "materia_sessao_" + "_".join(map(str, cadastros.values()))
        materia = st.selectbox("Matéria", list(nomes), format_func=nomes.get,
                               index=None, key=chave, placeholder="Selecione uma matéria")
        st.metric("Tempo de estudo", "00:00:00")
        st.button("Iniciar", type="primary", icon=":material/play_arrow:",
                  disabled=materia is None, on_click=confirmar,
                  args=(materia, cadastros.get(materia)))
        return

    st.text(atual["nome"])
    st.caption(f"Início em {data(atual['inicio'])}")
    if sessoes.invalida(atual):
        st.error(f"Data inválida na sessão aberta {atual['id']}. Isolar preserva os dados "
                 "para revisão, sem contabilizar esta sessão.")
        if st.button("Isolar sessão inválida", key=f"isolar_{atual['id']}_{atual['versao']}"):
            sessoes.isolar(atual["id"], atual["versao"])
            conferir("Isolar", atual["id"], atual["versao"] + 1)
            st.rerun()
        return
    if atual["retomada"] is None:
        st.metric("Em pausa", tempo(atual["duracao"]))
        acao = "Continuar"
    else:
        relogio(atual)
        acao = "Pausar"
    escolhido = None
    with st.container(horizontal=True):
        for comando in (acao, "Finalizar"):
            chave = f"sessao_{atual['id']}_{atual['versao']}_{comando}"
            if st.button(comando, key=chave, type="primary" if comando == acao else "secondary"):
                escolhido = comando
    if escolhido:
        esperado = sessoes.alterar(atual["id"], atual["versao"], escolhido)
        conferir(escolhido, atual["id"], atual["versao"] + 1, esperado=esperado)
        st.rerun()


def revisar_historico():
    for identificador, nome, fim, versao, isolada in sessoes.terminos_invalidos():
        estado = ("Registro isolado, fora dos indicadores." if isolada else
                  "Indicadores suspensos. Isolar exclui esta sessão dos totais e preserva "
                  "os dados para revisão. Os trechos continuam protegidos contra sobreposição.")
        st.warning(f"Sessão {identificador} de {nome} no histórico com término inválido "
                   f"({fim} ms). {estado}")
        if not isolada and st.button(f"Isolar registro histórico {identificador}",
                                     key=f"historico_{identificador}_{versao}_{fim}"):
            try:
                sessoes.isolar_historico(identificador, versao, fim)
                conferir("Isolar histórico", identificador, versao + 1)
            except ValueError as erro:
                st.warning(str(erro))
            else:
                st.rerun()


def exibir_sessoes():
    st.title("Sessões de estudo")
    if aviso := st.session_state.pop("aviso_guardian_sessao", None):
        st.warning(aviso)
    try:
        sessoes.preparar()
        with st.container(border=True):
            st.caption("O cronômetro continua com o aplicativo fechado. Pause antes de sair.")
            try:
                cronometro()
            except sqlite3.IntegrityError:
                st.error("Gravação revertida. A sessão anterior foi preservada. Revise o banco.")
            except ValueError as erro:
                st.warning(str(erro))
        st.subheader("Sessões concluídas")
        revisar_historico()
        registros = sessoes.historico()
        for identificador, nome in sessoes.isoladas(apenas_abertas=True):
            st.warning(f"Sessão {identificador} de {nome} isolada. Aguardando revisão.")
        if registros:
            st.dataframe([
                {"Início": data(inicio), "Término": data(fim),
                 "Matéria": nome, "Duração": tempo(duracao)}
                for inicio, fim, nome, duracao in registros
            ], hide_index=True)
        else:
            st.caption("Finalize uma sessão para vê-la aqui.")
    except ValueError as erro:
        st.warning(str(erro))
    except (sqlite3.Error, RuntimeError, OSError):
        st.error("Não foi possível acessar as sessões. Atualize a página.")


def exibir_indicadores():
    try:
        sessoes.preparar()
        for identificador, nome, fim, _, isolada in sessoes.terminos_invalidos():
            estado = "Fora dos totais." if isolada else "Revise em Sessões."
            st.warning(f"Sessão {identificador} de {nome} com término inválido ({fim} ms). {estado}")
        hoje, materias = sessoes.indicadores()
    except ValueError as erro:
        st.warning(str(erro))
        return
    except sqlite3.Error:
        st.warning("Indicadores de estudo indisponíveis.")
        return
    with st.container(border=True):
        st.subheader("Tempo de estudo")
        st.caption("Sessões concluídas · distribuição dos últimos 7 dias, incluindo hoje")
        dia, semana = st.columns(2)
        total = sum(materias.values())
        dia.metric("Hoje", tempo(hoje))
        semana.metric("Últimos 7 dias", tempo(total))
        for nome, valor in materias.items():
            st.text(f"{nome}  ·  {tempo(valor)}  ·  {valor / total:.1%}")
            st.progress(valor / total)
