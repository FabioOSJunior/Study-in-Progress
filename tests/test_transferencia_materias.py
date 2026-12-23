"""Testes da transferência atômica, com SQLite isolado."""
import pytest
from database.conexao import conectar
from database import materias
from guardian import operacoes


@pytest.fixture
def base(tmp_path, monkeypatch):
    caminho = tmp_path / "transferencia.db"
    conn = conectar(caminho)
    conn.executescript("""
        CREATE TABLE materias (id INTEGER PRIMARY KEY, nome TEXT, prioridade TEXT);
        CREATE TABLE tarefas (id INTEGER PRIMARY KEY, materia_id INTEGER NOT NULL
            REFERENCES materias(id), titulo TEXT, status TEXT);
        CREATE TABLE planejamentos (id INTEGER PRIMARY KEY, materia_id INTEGER
            REFERENCES materias(id) ON DELETE SET NULL, titulo TEXT);
        INSERT INTO materias VALUES (1, 'Python', 'Média');
        INSERT INTO materias VALUES (2, 'SQL', 'Alta');
        INSERT INTO tarefas VALUES (10, 1, 'Exercício', 'Concluída');
        INSERT INTO planejamentos VALUES (20, 1, 'Revisão');
    """)
    conn.commit()
    conn.close()
    monkeypatch.setattr(materias, "conectar", lambda: conectar(caminho))
    monkeypatch.setattr(operacoes, "conectar", lambda: conectar(caminho))
    return caminho


def test_transfere_e_preserva_ids_e_historico(base):
    resultado = materias.transferir_vinculos_e_excluir_materia(1, 2)
    assert resultado["tarefas_ids"] == [10]
    assert resultado["planejamento_ids"] == [20]
    conn = conectar(base)
    assert conn.execute("SELECT materia_id, status FROM tarefas WHERE id=10").fetchone() == (2, "Concluída")
    assert conn.execute("SELECT materia_id FROM planejamentos WHERE id=20").fetchone() == (2,)
    assert conn.execute("SELECT id FROM materias WHERE id=1").fetchone() is None
    conn.close()
    assert operacoes.verificar_transferencia_materia(resultado)["status"] == "confirmado"


def test_destino_inexistente_nao_altera(base):
    with pytest.raises(ValueError):
        materias.transferir_vinculos_e_excluir_materia(1, 999)
    conn = conectar(base)
    assert conn.execute("SELECT materia_id FROM tarefas WHERE id=10").fetchone() == (1,)
    assert conn.execute("SELECT id FROM materias WHERE id=1").fetchone() == (1,)
    conn.close()


def test_mesma_materia_nao_permitida(base):
    with pytest.raises(ValueError):
        materias.transferir_vinculos_e_excluir_materia(1, 1)


def test_guardian_reprova_transferencia_incompleta(base):
    registro = {"origem_id": 1, "destino_id": 2, "tarefas_ids": [10], "planejamento_ids": [20]}
    assert operacoes.verificar_transferencia_materia(registro)["status"] == "nao_confirmado"
