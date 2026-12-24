"""Testes da transferência atômica, com SQLite isolado."""
import sqlite3
from contextlib import closing

import pytest
from streamlit.testing.v1 import AppTest

from database.conexao import conectar
from database import materias
from guardian import operacoes


@pytest.fixture
def legado(tmp_path, monkeypatch):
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


@pytest.fixture
def base(legado):
    with closing(conectar(legado)) as conn:
        materias.migrar_identidades(conn)
    return legado


def test_migracao_e_recuperacao(legado):
    antes = _estado(legado)
    with closing(conectar(legado)) as conn:
        backup = materias.migrar_identidades(conn)
        assert _estado(backup) == antes
        assert materias.migrar_identidades(conn) is None
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        with closing(conectar(backup)) as copia:
            for tabela in ("materias", "tarefas", "planejamentos"):
                consulta = f"SELECT * FROM {tabela} ORDER BY id"
                assert conn.execute(consulta).fetchall() == copia.execute(consulta).fetchall()
    _, ids = materias.listar_para_exclusao()
    assert len(set(ids.values())) == 2
    assert materias.atualizar_materia(2, "SQL2", "Alta")
    assert materias.listar_para_exclusao()[1] == ids
    assert materias.excluir_materia(2)
    assert materias.cadastrar_materia("SQL2", "Alta")
    assert materias.listar_para_exclusao()[1][2] > max(ids.values())
    assert _estado(backup) == antes


def test_migracao_reverte_ddl_em_falha(legado):
    with closing(conectar(legado)) as conn:
        conn.execute("""CREATE TRIGGER materia_novo_cadastro AFTER INSERT ON materias
                        BEGIN SELECT 1; END""")
        antes = _estado(legado)
        with pytest.raises(sqlite3.OperationalError, match="already exists"):
            materias.migrar_identidades(conn)
        assert _estado(legado) == antes


def test_falha_backup_bloqueia_migracao(legado, monkeypatch):
    def falhar(conn):
        raise OSError("sem espaço")

    antes = _estado(legado)
    monkeypatch.setattr(materias, "_backup", falhar)
    with closing(conectar(legado)) as conn, pytest.raises(OSError):
        materias.migrar_identidades(conn)
    assert _estado(legado) == antes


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


def _estado(base):
    with closing(conectar(base)) as conn:
        return list(conn.iterdump())


def _tela():
    return AppTest.from_string(
        "from modules.materias import exibir_materias\nexibir_materias()"
    ).run()


def test_exclusao_sem_vinculos_exige_confirmacao(base):
    antes = _estado(base)
    tela = _tela()
    tela.button(key="excluir_2").click().run()
    assert _estado(base) == antes
    tela.button(key="confirmar_exclusao_2").click().run()
    assert not tela.exception
    assert "Guardian confirmou" in tela.success[0].value
    assert operacoes.verificar_materia_excluida(2)["status"] == "confirmado"


def test_cancelar_e_transferir_na_tela(base):
    antes = _estado(base)
    tela = _tela()
    tela.button(key="excluir_1").click().run()
    assert not tela.checkbox
    assert tela.selectbox(key="destino_transferencia_1").value is None
    tela.selectbox(key="destino_transferencia_1").set_value(2).run()
    tela.button(key="cancelar_exclusao_1").click().run()
    assert _estado(base) == antes
    tela.button(key="excluir_1").click().run()
    tela.selectbox(key="destino_transferencia_1").set_value(2).run()
    tela.button(key="confirmar_exclusao_1").click().run()
    assert not tela.exception
    assert "Guardian confirmou" in tela.success[0].value
    assert materias.consultar_vinculos_materia(2) == ((10,), (20,))


def test_apenas_planejamento_sem_destino(base):
    with closing(conectar(base)) as conn, conn:
        conn.execute("DELETE FROM tarefas")
        conn.execute("DELETE FROM materias WHERE id=2")
    antes = _estado(base)
    assert not materias.excluir_materia(1)
    tela = _tela()
    tela.button(key="excluir_1").click().run()
    assert "Cadastre outra matéria" in tela.info[0].value
    assert not any(b.key == "confirmar_exclusao_1" for b in tela.button)
    assert _estado(base) == antes


def test_rollback_apos_atualizar_ambos_os_vinculos(base):
    with closing(conectar(base)) as conn:
        conn.execute("""
            CREATE TRIGGER falha BEFORE DELETE ON materias
            BEGIN SELECT RAISE(ABORT, 'falha simulada'); END
        """)
    antes = _estado(base)
    with pytest.raises(sqlite3.IntegrityError, match="falha simulada"):
        materias.transferir_vinculos_e_excluir_materia(1, 2)
    assert _estado(base) == antes


def test_vinculos_alterados_antes_da_confirmacao(base):
    tela = _tela()
    tela.button(key="excluir_1").click().run()
    tela.selectbox(key="destino_transferencia_1").set_value(2).run()
    with closing(conectar(base)) as conn, conn:
        conn.execute("UPDATE planejamentos SET id=21 WHERE id=20")
    antes = _estado(base)
    tela.button(key="confirmar_exclusao_1").click().run()
    assert "mudaram" in tela.warning[0].value
    assert _estado(base) == antes


@pytest.mark.parametrize("valor", [True, None, 0, -1, "2", 2**63])
def test_id_invalido(base, valor):
    antes = _estado(base)
    with pytest.raises(ValueError):
        materias.transferir_vinculos_e_excluir_materia(1, valor)
    with pytest.raises(ValueError):
        materias.excluir_materia(valor)
    assert _estado(base) == antes


def test_banco_sem_calendario(banco_teste, monkeypatch):
    monkeypatch.setattr(materias, "conectar", lambda: conectar(banco_teste))
    with closing(conectar(banco_teste)) as conn, conn:
        conn.execute("INSERT INTO materias VALUES (1, 'Python', 'Alta'), (2, 'SQL', 'Alta')")
        conn.execute("INSERT INTO tarefas (id, materia_id, titulo) VALUES (10, 1, 'Revisão')")
    assert not materias.excluir_materia(1)
    _, ids = materias.listar_para_exclusao()
    previa = ({1: "Python", 2: "SQL"}, ((10,), ()), ids)
    resumo = materias.transferir_vinculos_e_excluir_materia(1, 2, previa=previa)
    assert resumo["planejamento_ids"] == []
    assert materias.consultar_vinculos_materia(2) == ((10,), ())


def test_falha_guardian_apos_commit(base, monkeypatch):
    from modules import materias as tela_materias

    def indisponivel(materia_id):
        raise sqlite3.OperationalError("falha simulada")

    monkeypatch.setattr(tela_materias, "verificar_materia_excluida", indisponivel)
    tela = _tela()
    tela.button(key="excluir_2").click().run()
    tela.button(key="confirmar_exclusao_2").click().run()
    assert not tela.exception
    assert "excluída" in tela.warning[0].value
    assert "Guardian não conseguiu confirmar" in tela.warning[0].value
    assert operacoes.verificar_materia_excluida(2)["status"] == "confirmado"


@pytest.mark.parametrize("prioridade", ["Alta", "Baixa"])
def test_qa01_confirmacao_obsoleta(base, prioridade):
    assert materias.cadastrar_materia("C", "Alta")
    tela = _tela()
    tela.button(key="excluir_3").click().run()
    assert materias.excluir_materia(3)
    assert materias.cadastrar_materia("C", prioridade)
    assert (3, "C", prioridade) in materias.listar_materias()
    antes = _estado(base)
    tela.button(key="confirmar_exclusao_3").click().run()
    assert not tela.exception
    assert _estado(base) == antes
    assert "mudaram" in tela.warning[0].value
    assert not tela.success


def test_qa01_destino_recriado(base):
    tela = _tela()
    tela.button(key="excluir_1").click().run()
    tela.selectbox(key="destino_transferencia_1").set_value(2).run()
    assert materias.excluir_materia(2)
    assert materias.cadastrar_materia("SQL", "Alta")
    assert (2, "SQL", "Alta") in materias.listar_materias()
    antes = _estado(base)
    tela.button(key="confirmar_exclusao_1").click().run()
    assert not tela.exception
    assert _estado(base) == antes
    assert "mudaram" in tela.warning[0].value
    assert materias.consultar_vinculos_materia(1) == ((10,), (20,))


def test_qa01_origem_transferencia_recriada_com_mesmos_vinculos(base):
    tela = _tela()
    tela.button(key="excluir_1").click().run()
    tela.selectbox(key="destino_transferencia_1").set_value(2).run()
    with closing(conectar(base)) as conn, conn:
        conn.execute("UPDATE tarefas SET materia_id=2")
        conn.execute("UPDATE planejamentos SET materia_id=2")
        conn.execute("DELETE FROM materias WHERE id=1")
        conn.execute("INSERT INTO materias VALUES (1, 'Python', 'Média')")
        conn.execute("UPDATE tarefas SET materia_id=1")
        conn.execute("UPDATE planejamentos SET materia_id=1")
    antes = _estado(base)
    tela.button(key="confirmar_exclusao_1").click().run()
    assert not tela.exception
    assert "mudaram" in tela.warning[0].value
    assert _estado(base) == antes
