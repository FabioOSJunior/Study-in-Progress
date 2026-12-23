from datetime import date, timedelta

from modules.calendario import inicio_semana, mudar_semana
from modules.dashboard import calcular_indicadores, converter_data, prazos_abertos


def tarefa(ident, prazo, status):
    return (ident, "Python", "Atividade", "", prazo, status)


def test_indicadores_reais():
    tarefas = [
        tarefa(1, "2026-12-23", "Concluída"),
        tarefa(2, "2026-12-23", "Em andamento"),
        tarefa(3, "2026-12-23", "Pendente"),
    ]
    assert calcular_indicadores(tarefas) == (3, 1, 1, 1)


def test_prazos_atrasados_e_proximos():
    hoje = date(2026, 12, 23)
    tarefas = [
        tarefa(1, "22/12/2026", "Pendente"),
        tarefa(2, "2026-12-23", "Concluída"),
        tarefa(3, "2026-12-30", "Em andamento"),
        tarefa(4, "2026-12-31", "Pendente"),
        tarefa(5, None, "Pendente"),
    ]
    assert [t[0] for _, t in prazos_abertos(tarefas, hoje)] == [1, 3]
    assert converter_data("inválida") is None


def test_navegacao_mantem_dia_na_semana():
    hoje = date(2026, 12, 23)
    assert inicio_semana(hoje) == date(2026, 12, 21)
    assert mudar_semana(hoje, 1) == hoje + timedelta(days=7)
    assert mudar_semana(hoje, -1).weekday() == hoje.weekday()


def test_ordena_abertas_por_urgencia():
    from modules.dashboard import ordenar_tarefas_abertas
    tarefas = [
        tarefa(1, None, "Pendente"),
        tarefa(2, "2026-12-28", "Em andamento"),
        tarefa(3, "2026-12-20", "Concluída"),
        tarefa(4, "2026-12-21", "Pendente"),
        tarefa(5, "2026-12-23", "Pendente"),
    ]
    assert [t[0] for t in ordenar_tarefas_abertas(tarefas)] == [4, 5, 2, 1]


def test_classificacao_de_prazos():
    from modules.dashboard import classificar_prazo
    hoje = date(2026, 12, 23)
    assert classificar_prazo(None, hoje) == ("neutral", "Sem prazo")
    assert classificar_prazo(hoje - timedelta(days=1), hoje) == ("red", "Atrasada")
    assert classificar_prazo(hoje, hoje) == ("amber", "Vence hoje")
    assert classificar_prazo(hoje + timedelta(days=7), hoje) == ("purple", "Próxima")
    assert classificar_prazo(hoje + timedelta(days=8), hoje) == ("neutral", "Agendada")


def test_checkbox_preserva_dados_e_verifica_guardian(monkeypatch):
    from modules import dashboard
    registro = (40, "Python", "Revisar", "Descrição original", "2026-12-28", "Em andamento")
    chave = "sip_task_40_0"
    estado = {chave: True}
    chamadas = []
    monkeypatch.setattr(dashboard.st, "session_state", estado)
    monkeypatch.setattr(dashboard, "listar_tarefas", lambda: [registro])
    monkeypatch.setattr(dashboard, "atualizar_tarefa",
        lambda *args: chamadas.append(("atualizar", args)) or True)
    monkeypatch.setattr(dashboard, "verificar_tarefa_atualizada",
        lambda *args: chamadas.append(("verificar", args)) or {"status": "confirmado"})
    dashboard.alterar_conclusao(40, chave, False)
    esperado = (40, "Revisar", "Descrição original", "2026-12-28", "Concluída")
    assert chamadas == [("atualizar", esperado), ("verificar", esperado)]
    assert estado["sip_task_notice"][0] == "success"


def test_checkbox_reverte_estado_se_atualizacao_falhar(monkeypatch):
    from modules import dashboard
    chave = "sip_task_40_0"
    estado = {chave: True}
    monkeypatch.setattr(dashboard.st, "session_state", estado)
    monkeypatch.setattr(dashboard, "listar_tarefas",
        lambda: [(40, "Python", "Revisar", None, None, "Pendente")])
    monkeypatch.setattr(dashboard, "atualizar_tarefa", lambda *args: False)
    dashboard.alterar_conclusao(40, chave, False)
    assert estado[chave] is False
    assert estado["sip_task_notice"][0] == "error"


def test_confirmacao_guardian_exibe_toast(monkeypatch):
    from modules import dashboard
    estado = {"sip_task_notice": ("success", "Tarefa concluída! Verificada pelo Guardian.")}
    chamadas = []
    monkeypatch.setattr(dashboard.st, "session_state", estado)
    monkeypatch.setattr(dashboard.st, "toast", lambda texto, icon=None: chamadas.append((texto, icon)))
    dashboard.exibir_aviso_tarefa()
    assert chamadas == [("Tarefa concluída! Verificada pelo Guardian.", "🛡️")]
    assert "sip_task_notice" not in estado
    dashboard.exibir_aviso_tarefa()
    assert len(chamadas) == 1


def test_falha_guardian_mantem_aviso_visivel(monkeypatch):
    from modules import dashboard
    estado = {"sip_task_notice": ("warning", "Status salvo; confirmação pendente.")}
    avisos = []
    monkeypatch.setattr(dashboard.st, "session_state", estado)
    monkeypatch.setattr(dashboard.st, "warning", avisos.append)
    dashboard.exibir_aviso_tarefa()
    assert avisos == ["Status salvo; confirmação pendente."]
