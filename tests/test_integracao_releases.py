from contextlib import closing
from datetime import date, datetime, timedelta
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


def test_int01_reutilizacao(base):
    _, ids = materias.listar_para_exclusao()
    previa = ({1: "A"}, ((), ()), {1: ids[1]})
    with closing(conexao.conectar()) as db, db:
        db.execute("DROP TRIGGER materia_novo_cadastro")
        db.execute("""CREATE TRIGGER materia_novo_cadastro AFTER INSERT ON materias
                      BEGIN INSERT INTO materia_cadastros VALUES(1,NEW.id); END""")
        db.execute("DELETE FROM materias WHERE id=1")
        db.execute("INSERT INTO materias VALUES(1,'A','Nova')")
        assert db.execute("SELECT cadastro FROM materia_cadastros WHERE materia_id=1").fetchone() == (ids[1],)
    with pytest.raises(RuntimeError, match="Gatilhos"):
        materias.excluir_materia(1, previa=previa)
    assert (1, "A", "Nova") in materias.listar_materias()


def test_int02_1105(base, monkeypatch):
    instante = 1800000000000
    monkeypatch.setattr(sessoes, "agora", lambda: instante)
    ident = iniciar()
    with closing(conexao.conectar()) as db:
        db.execute("""CREATE TRIGGER perder AFTER INSERT ON trechos_estudo
                      BEGIN DELETE FROM trechos_estudo WHERE rowid=NEW.rowid; END""")
    instante += 1105
    with pytest.raises(sqlite3.IntegrityError):
        sessoes.alterar(ident, 0, "Finalizar")
    assert sessoes.aberta()["versao"] == 0
    # O cenário original ainda pode existir em um banco legado. Simular
    # essa entrada externamente e manter a verificação independente.
    with closing(conexao.conectar()) as db, db:
        db.execute("""UPDATE sessoes_estudo SET duracao=1105, fim=?, versao=1,
                      retomada=NULL WHERE id=?""", (instante, ident))
        assert db.execute("SELECT duracao FROM sessoes_estudo").fetchone() == (1105,)
        assert not db.execute("SELECT * FROM trechos_estudo").fetchall()
    assert sessoes.indicadores(datetime.fromtimestamp(instante // 1000).date()) == (0, {})
    assert verificar_sessao("Finalizar", ident, 1)["status"] == "nao_confirmado"


@pytest.mark.parametrize("nome", ["materia_novo_cadastro", "materia_fim_cadastro"])
@pytest.mark.parametrize("substituir", [False, True])
def test_int01_bloqueio_sem_reparo(base, nome, substituir):
    sessoes.preparar()
    _, ids = materias.listar_para_exclusao()
    vincular()
    with closing(conexao.conectar()) as db:
        db.execute(f"DROP TRIGGER {nome}")
        if substituir:
            db.execute(f"CREATE TRIGGER {nome} AFTER DELETE ON materias BEGIN SELECT 1; END")
        antes = list(db.iterdump())
        for operacao in (materias.listar_para_exclusao,
                         lambda: materias.cadastrar_materia("C", "Alta"),
                         lambda: materias.excluir_materia(2),
                         lambda: materias.transferir_vinculos_e_excluir_materia(1, 2),
                         lambda: sessoes.iniciar(1, ids[1])):
            with pytest.raises(RuntimeError, match="Gatilhos"):
                operacao()
        assert list(db.iterdump()) == antes


def test_int01_esquema_restaurado(base):
    _, ids = materias.listar_para_exclusao(incluir_esquema=True)
    previa = ({1: "A"}, ((), ()), {1: ids[1]})
    with closing(conexao.conectar()) as db, db:
        original = db.execute("SELECT sql FROM sqlite_master WHERE name='materia_novo_cadastro'").fetchone()[0]
        db.execute("DROP TRIGGER materia_novo_cadastro")
        db.execute("DELETE FROM materias WHERE id=1")
        db.execute("INSERT INTO materias VALUES(1,'A',NULL)")
        db.execute("INSERT INTO materia_cadastros VALUES(1,1)")
        db.execute(original)
    with pytest.raises(ValueError, match="mudaram"):
        materias.excluir_materia(1, previa=previa)
    assert len(materias.listar_materias()) == 2


@pytest.mark.parametrize("alteracao", [
    "UPDATE sessoes_estudo SET duracao=1999",
    "DELETE FROM trechos_estudo WHERE inicio=4000",
    "UPDATE trechos_estudo SET inicio=1500,fim=2500 WHERE inicio=4000",
    "UPDATE trechos_estudo SET inicio=4500,fim=5500 WHERE inicio=4000",
    "UPDATE trechos_estudo SET inicio=3500,fim=4500 WHERE inicio=4000",
    "UPDATE trechos_estudo SET inicio=900,fim=1900 WHERE inicio=1000",
    "INSERT INTO trechos_estudo VALUES(1,3000,3000)",
])
def test_int02_pausas(base, monkeypatch, alteracao):
    agora = 1000
    monkeypatch.setattr(sessoes, "agora", lambda: agora)
    ident = iniciar()
    for versao, (agora, acao) in enumerate([(2000, "Pausar"), (4000, "Continuar"), (5000, "Finalizar")]):
        sessoes.alterar(ident, versao, acao)
        assert verificar_sessao(acao, ident, versao + 1)["status"] == "confirmado"
    with closing(conexao.conectar()) as db:
        with db:
            db.execute(alteracao)
        antes = list(db.iterdump())
        assert verificar_sessao("Finalizar", ident, 3)["status"] == "nao_confirmado"
        assert list(db.iterdump()) == antes


def test_int02_interface(base, monkeypatch):
    agora = 1000
    monkeypatch.setattr(sessoes, "agora", lambda: agora)
    iniciar()
    with closing(conexao.conectar()) as db:
        db.execute("""CREATE TRIGGER omitir BEFORE INSERT ON trechos_estudo
                      BEGIN SELECT RAISE(IGNORE); END""")
    app = AppTest.from_file("../app.py", default_timeout=15).run()
    app.sidebar.radio[0].set_value("Sessões").run()
    agora += 1105
    next(b for b in app.button if b.label == "Finalizar").click().run()
    assert not app.exception and not app.success
    assert any("Gravação revertida" in aviso.value for aviso in app.error)
    assert not sessoes.historico() and sessoes.aberta()["versao"] == 0


def test_int02_final_pausado_e_conflito_entre_sessoes(base, monkeypatch):
    agora = 1000
    monkeypatch.setattr(sessoes, "agora", lambda: agora)
    ident = iniciar()
    agora = 2105
    sessoes.alterar(ident, 0, "Pausar")
    agora = 6000
    sessoes.alterar(ident, 1, "Finalizar")
    assert verificar_sessao("Finalizar", ident, 2)["status"] == "confirmado"
    with closing(conexao.conectar()) as db, db:
        db.execute("""INSERT INTO sessoes_estudo(id,nome,inicio,fim,duracao,versao)
                      VALUES(2,'Outra',2000,3000,1000,1)""")
        db.execute("INSERT INTO trechos_estudo VALUES(2,2000,3000)")
    assert verificar_sessao("Finalizar", ident, 2)["status"] == "nao_confirmado"


def _substituir(db, modo):
    versao = db.execute("PRAGMA schema_version").fetchone()[0]
    if modo == "reset":
        db.executescript("CREATE TABLE temporaria(x); DROP TABLE temporaria;")
        db.execute(f"PRAGMA schema_version={versao}")
    if modo == "extra":
        db.execute("""CREATE TRIGGER reciclar AFTER INSERT ON materia_cadastros
                      BEGIN UPDATE materia_cadastros SET cadastro=2 WHERE materia_id=2; END""")
    db.execute("DELETE FROM materias WHERE id=2")
    if modo in ("seq", "reset"):
        db.execute("UPDATE sqlite_sequence SET seq=1 WHERE name='materia_cadastros'")
    db.execute("INSERT INTO materias VALUES(2,'B',NULL)")
    if modo == "row":
        db.execute("UPDATE materia_cadastros SET cadastro=2 WHERE materia_id=2")
    db.commit()
    assert db.execute("SELECT cadastro FROM materia_cadastros WHERE materia_id=2").fetchone() == (2,)


@pytest.mark.parametrize("modo", ["seq", "row", "reset"])
def test_int01_reuso_numero_e_esquema(base, modo):
    sessoes.preparar()
    selecao = sessoes.opcoes()[1][:2]
    _, ids = materias.listar_para_exclusao(incluir_esquema=True)
    with closing(conexao.conectar()) as db:
        _substituir(db, modo)
        _, novos = materias.listar_para_exclusao(incluir_esquema=True)
        assert ids[2][:2] == novos[2][:2] and ids[2][2] != novos[2][2]
        antes = list(db.iterdump())
        for antigo in (ids[2], selecao[1]):
            with pytest.raises(ValueError):
                materias.excluir_materia(2, previa=({2: "B"}, ((), ()), {2: antigo}))
            with pytest.raises(ValueError):
                sessoes.iniciar(2, antigo)
        assert list(db.iterdump()) == antes


def test_int01_destino_reciclado(base):
    vincular()
    _, ids = materias.listar_para_exclusao(incluir_esquema=True)
    previa = ({1: "A", 2: "B"}, ((1,), (1,)), ids)
    with closing(conexao.conectar()) as db:
        _substituir(db, "row")
        antes = list(db.iterdump())
        with pytest.raises(ValueError):
            materias.transferir_vinculos_e_excluir_materia(1, 2, previa=previa)
        assert list(db.iterdump()) == antes


def test_int01_gatilho_extra(base):
    sessoes.preparar()
    selecao = sessoes.opcoes()[1][:2]
    with closing(conexao.conectar()) as db:
        _substituir(db, "extra")
    with pytest.raises(ValueError):
        sessoes.iniciar(*selecao)
    assert sessoes.aberta() is None


@pytest.mark.parametrize("pagina", ["Matérias", "Sessões"])
def test_int01_confirmacao_interface(base, pagina):
    app = AppTest.from_file("../app.py", default_timeout=15).run()
    app.sidebar.radio[0].set_value(pagina).run()
    if pagina == "Matérias":
        app.button(key="excluir_2").click().run()
        botao = app.button(key="confirmar_exclusao_2")
    else:
        app.selectbox[0].select(2).run()
        botao = app.button[0]
    with closing(conexao.conectar()) as db:
        _substituir(db, "seq")
    botao.click().run()
    assert not app.exception and not app.success and app.warning
    assert len(materias.listar_materias()) == 2 and not sessoes.aberta()


@pytest.mark.parametrize("gatilho", [
    "BEFORE INSERT ON trechos_estudo BEGIN SELECT RAISE(IGNORE); END",
    "BEFORE UPDATE ON sessoes_estudo BEGIN SELECT RAISE(IGNORE); END",
    """AFTER UPDATE ON sessoes_estudo BEGIN
           UPDATE trechos_estudo SET fim=fim-1000;
           UPDATE sessoes_estudo SET duracao=duracao-1000, fim=fim-1000;
       END""",
])
def test_int02_escrita_atomica(base, monkeypatch, gatilho):
    agora = 1000
    monkeypatch.setattr(sessoes, "agora", lambda: agora)
    ident = iniciar()
    agora += 1105
    with closing(conexao.conectar()) as db:
        db.execute("CREATE TRIGGER falha " + gatilho)
        antes = list(db.iterdump())
        with pytest.raises(sqlite3.IntegrityError):
            sessoes.alterar(ident, 0, "Finalizar")
        assert verificar_sessao("Finalizar", ident, 1)["status"] == "nao_confirmado"
        assert list(db.iterdump()) == antes


def test_int02_inconsistencia_preexistente(base):
    ident = iniciar()
    sessoes.alterar(ident, 0, "Pausar")
    with closing(conexao.conectar()) as db:
        with db:
            db.execute("UPDATE sessoes_estudo SET duracao=duracao+1")
        antes = list(db.iterdump())
        with pytest.raises(ValueError, match="antes da operação"):
            sessoes.alterar(ident, 1, "Continuar")
        assert list(db.iterdump()) == antes


def test_int02_conferencia_apos_commit(base, monkeypatch):
    agora = 1000
    monkeypatch.setattr(sessoes, "agora", lambda: agora)
    ident = iniciar()
    agora += 1105
    esperado = sessoes.alterar(ident, 0, "Finalizar")
    with closing(conexao.conectar()) as db, db:
        db.execute("UPDATE trechos_estudo SET fim=fim-1000")
        db.execute("UPDATE sessoes_estudo SET duracao=duracao-1000, fim=fim-1000")
    assert verificar_sessao("Finalizar", ident, 1, esperado=esperado)["status"] == "nao_confirmado"


def test_qa301_edicao_por_geracao(base):
    _, cadastros = materias.listar_para_exclusao(incluir_esquema=True)
    antigo = cadastros[2][2]
    app = AppTest.from_file("../app.py", default_timeout=15).run()
    app.sidebar.radio[0].set_value("Matérias").run()
    app.text_input(key="nome_2").set_value("Rascunho")
    salvar = next(b for b in app.button if "editar_2" in str(b.key))
    assert materias.excluir_materia(2)
    assert materias.cadastrar_materia("Nova", "Baixa")
    assert not materias.atualizar_materia(2, "Antiga", "Alta", token_esperado=antigo)
    salvar.click().run()
    assert not app.exception and app.error and not app.success
    assert materias.listar_materias()[-1] == (2, "Nova", "Baixa")
    assert app.text_input(key="nome_2").value == "Nova"
    app.text_input(key="nome_2").set_value("Editada")
    next(b for b in app.button if "editar_2" in str(b.key)).click().run()
    assert not app.exception and app.success
    assert materias.listar_materias()[-1] == (2, "Editada", "Baixa")
