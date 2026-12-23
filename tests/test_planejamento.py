import sqlite3

import pytest

from database.conexao import conectar
from database import planejamento


@pytest.fixture
def agenda_teste(banco_teste, monkeypatch):
    monkeypatch.setattr(planejamento, "conectar", lambda: conectar(banco_teste))
    planejamento.criar_tabela_planejamentos()
    conexao = conectar(banco_teste)
    try:
        conexao.execute("INSERT INTO materias (id, nome, prioridade) VALUES (1, 'Python', 'Alta')")
        conexao.execute("INSERT INTO materias (id, nome, prioridade) VALUES (2, 'SQL', 'Alta')")
        conexao.commit()
    finally:
        conexao.close()
    return banco_teste


def test_editar_planejamento_preserva_id_e_move_data(agenda_teste):
    ident = planejamento.cadastrar_planejamento(
        "Revisão", 1, "2026-12-23", "08:00", 60, "Antes"
    )
    assert planejamento.atualizar_planejamento(
        ident, "Praticar SQL", 2, "2026-12-30", "14:30", 90, "Depois"
    ) is True
    assert planejamento.listar_planejamentos("2026-12-23", "2026-12-23") == []
    assert planejamento.listar_planejamentos("2026-12-30", "2026-12-30") == [
        (ident, "Praticar SQL", 2, "SQL", "2026-12-30", "14:30", 90, "Depois")
    ]


def test_editar_planejamento_sem_materia(agenda_teste):
    ident = planejamento.cadastrar_planejamento(
        "Leitura", 1, "2026-12-23", "08:00", 30
    )
    assert planejamento.atualizar_planejamento(
        ident, "Leitura livre", None, "2026-12-23", "09:00", 45, ""
    )
    registro = planejamento.listar_planejamentos("2026-12-23", "2026-12-23")[0]
    assert registro == (ident, "Leitura livre", None, None, "2026-12-23", "09:00", 45, "")


def test_editar_planejamento_inexistente(agenda_teste):
    assert planejamento.atualizar_planejamento(
        999, "Inexistente", 1, "2026-12-23", "08:00", 60
    ) is False


def test_editar_planejamento_fk_invalida_preserva_original(agenda_teste):
    ident = planejamento.cadastrar_planejamento(
        "Original", 1, "2026-12-23", "08:00", 30
    )
    with pytest.raises(sqlite3.IntegrityError):
        planejamento.atualizar_planejamento(
            ident, "Alterado", 999, "2026-12-30", "14:00", 60
        )
    assert planejamento.listar_planejamentos("2026-12-23", "2026-12-23")[0][1] == "Original"
    assert not planejamento.listar_planejamentos("2026-12-30", "2026-12-30")


def test_editar_planejamento_valida_titulo_e_duracao(agenda_teste):
    ident = planejamento.cadastrar_planejamento(
        "Original", 1, "2026-12-23", "08:00", 30
    )
    with pytest.raises(ValueError):
        planejamento.atualizar_planejamento(
            ident, "", 1, "2026-12-23", "14:00", 60
        )
    with pytest.raises(ValueError):
        planejamento.atualizar_planejamento(
            ident, "Alterado", 1, "2026-12-23", "14:00", 0
        )
    assert planejamento.listar_planejamentos("2026-12-23", "2026-12-23")[0][1] == "Original"


def test_adicionar_materia_rapida_verifica_guardian(agenda_teste, monkeypatch):
    from database import materias
    from guardian import operacoes
    from modules import calendario

    monkeypatch.setattr(materias, "conectar", lambda: conectar(agenda_teste))
    monkeypatch.setattr(operacoes, "conectar", lambda: conectar(agenda_teste))
    ident, aviso = calendario.cadastrar_materia_rapida("  Redes  ", "Média")
    assert (ident, "Redes", "Média") in materias.listar_materias()
    assert aviso[0] == "success"
    assert "Guardian" in aviso[1]


def test_materia_rapida_duplicada_nao_insere(agenda_teste, monkeypatch):
    from database import materias
    from modules import calendario

    monkeypatch.setattr(materias, "conectar", lambda: conectar(agenda_teste))
    antes = materias.listar_materias()
    with pytest.raises(ValueError, match="já está cadastrada"):
        calendario.cadastrar_materia_rapida("Python", "Alta")
    assert materias.listar_materias() == antes


def test_materia_salva_sem_confirmacao_exibe_aviso(agenda_teste, monkeypatch):
    from database import materias
    from modules import calendario

    monkeypatch.setattr(materias, "conectar", lambda: conectar(agenda_teste))
    monkeypatch.setattr(calendario, "verificar_materia_cadastrada",
                        lambda *args: {"status": "nao_confirmado"})
    ident, aviso = calendario.cadastrar_materia_rapida("Física", "Alta")
    assert (ident, "Física", "Alta") in materias.listar_materias()
    assert aviso[0] == "warning"


def test_materia_rapida_valida_nome_e_prioridade(agenda_teste, monkeypatch):
    from database import materias
    from modules import calendario

    monkeypatch.setattr(materias, "conectar", lambda: conectar(agenda_teste))
    antes = materias.listar_materias()
    with pytest.raises(ValueError, match="nome"):
        calendario.cadastrar_materia_rapida("  ", "Alta")
    with pytest.raises(ValueError, match="prioridade"):
        calendario.cadastrar_materia_rapida("Física", "Urgente")
    assert materias.listar_materias() == antes
