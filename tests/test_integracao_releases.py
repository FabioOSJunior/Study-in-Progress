from contextlib import closing
from datetime import date, timedelta
import sqlite3

import pytest
from streamlit.testing.v1 import AppTest

from database import conexao, materias, planejamento, sessoes
from guardian.operacoes import verificar_sessao
from modules.calendario import CHAVE_DIA


@pytest.fixture
def base(banco_teste, monkeypatch):
    monkeypatch.setattr(conexao, "CAMINHO_BANCO", banco_teste)
    with closing(conexao.conectar()) as db, db:
        db.execute("INSERT INTO materias VALUES (1,'A',NULL),(2,'B',NULL)")
    planejamento.criar_tabela_planejamentos()
    yield banco_teste
    with closing(conexao.conectar()) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert not db.execute("PRAGMA foreign_key_check").fetchall()


@pytest.mark.parametrize("primeiro_sessoes", [True, False])
def test_ordem_migracoes(base, primeiro_sessoes):
    if primeiro_sessoes:
        sessoes.preparar()
    with closing(conexao.conectar()) as db:
        copia = materias.migrar_identidades(db)
        with closing(sqlite3.connect(copia)) as backup:
            assert backup.execute("SELECT count(*) FROM materias").fetchone() == (2,)
            assert not backup.execute("PRAGMA foreign_key_check").fetchall()
    antigas = sessoes.opcoes()
    sessoes.preparar()
    assert sessoes.opcoes() == antigas
    assert len(list(base.parent.glob("*-pre-qa01-*.db"))) == 1
    assert materias.excluir_materia(2)
    materias.cadastrar_materia("B", "Alta")
    assert sessoes.opcoes()[1][1] > antigas[1][1]
    with pytest.raises(ValueError):
        sessoes.iniciar(*antigas[1][:2])
    with closing(conexao.conectar()) as db:
        db.execute("DROP TRIGGER materia_novo_cadastro")
    with pytest.raises(RuntimeError, match="Gatilhos"):
        sessoes.opcoes()


def iniciar():
    sessoes.preparar()
    return sessoes.iniciar(*sessoes.opcoes()[0][:2])


def vincular():
    with closing(conexao.conectar()) as db, db:
        db.execute("INSERT INTO tarefas(materia_id,titulo) VALUES(1,'T')")
        db.execute("""INSERT INTO planejamentos(materia_id,titulo,data,hora_inicio)
                      VALUES(1,'P','2026-12-28','12:00')""")


def test_bloqueio_aberta_e_isolada(base):
    ident = iniciar()
    with pytest.raises(ValueError, match="sem término"):
        materias.excluir_materia(1)
    vincular()
    with closing(conexao.conectar()) as db, db:
        db.execute("UPDATE sessoes_estudo SET inicio=-1")
    sessoes.isolar(ident, 0)
    assert verificar_sessao("Isolar", ident, 1)["status"] == "confirmado"
    with pytest.raises(ValueError, match="sem término"):
        materias.transferir_vinculos_e_excluir_materia(1, 2)
    assert materias.consultar_vinculos_materia(1) == ((1,), (1,))


def test_rollback_e_historico(base):
    ident = iniciar()
    vincular()
    assert verificar_sessao("Iniciar", ident, 0, 1)["status"] == "confirmado"
    for versao, acao in enumerate(("Pausar", "Continuar", "Finalizar")):
        sessoes.alterar(ident, versao, acao)
        assert verificar_sessao(acao, ident, versao + 1)["status"] == "confirmado"
        assert verificar_sessao(acao, ident, versao)["status"] == "nao_confirmado"
    with closing(conexao.conectar()) as db:
        db.execute("""CREATE TRIGGER falha AFTER DELETE ON materias
                      BEGIN SELECT RAISE(ABORT,'falha'); END""")
        with pytest.raises(sqlite3.IntegrityError, match="falha"):
            materias.transferir_vinculos_e_excluir_materia(1, 2)
        assert materias.consultar_vinculos_materia(1) == ((1,), (1,))
        assert db.execute("SELECT materia_id FROM sessoes_estudo").fetchone() == (1,)
        db.execute("DROP TRIGGER falha")
        materias.transferir_vinculos_e_excluir_materia(1, 2)
        assert materias.consultar_vinculos_materia(2) == ((1,), (1,))
        assert db.execute("SELECT materia_id,nome FROM sessoes_estudo").fetchone() == (None, "A")


def test_calendario_e_guardian(base, monkeypatch):
    app = AppTest.from_file("../app.py", default_timeout=15).run()
    assert not app.exception
    app.button(key="sip_next").click().run()
    assert app.session_state[CHAVE_DIA] == date.today() + timedelta(days=7)
    app.button(key="sip_today").click().run()
    assert app.session_state[CHAVE_DIA] == date.today()
    app.sidebar.radio[0].set_value("Sessões").run()
    app.selectbox[0].select(1).run()
    monkeypatch.setattr("modules.sessoes.verificar_sessao", lambda *args: {"status": "erro"})
    app.button[0].click().run()
    assert not app.exception and sessoes.aberta()
    assert any("Guardian" in aviso.value for aviso in app.warning)
