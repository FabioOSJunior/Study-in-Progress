from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime
import sqlite3

import pytest
from streamlit.testing.v1 import AppTest

from database import conexao, sessoes


@pytest.fixture
def instante(banco_teste, monkeypatch):
    monkeypatch.setattr(conexao, "CAMINHO_BANCO", banco_teste)
    with closing(conexao.conectar()) as db, db:
        db.execute("INSERT INTO materias VALUES (1, 'Python', 'Alta')")
        db.execute("INSERT INTO materias VALUES (2, 'SQL', 'Alta')")
    sessoes.preparar()
    sessoes.opcoes()
    relogio = [int(datetime(2026, 12, 28).timestamp()) * 1000]
    monkeypatch.setattr(sessoes, "agora", lambda: relogio[0])
    return relogio


def test_pausa_reinicio_e_virada_do_dia(instante):
    instante[0] -= 5000
    sessoes.iniciar(1, 1)
    instante[0] += 7200
    sessoes.alterar(1, 0, "Pausar")
    instante[0] += 60000
    sessoes.preparar()
    assert sessoes.decorrido(sessoes.aberta()) == 7200
    with pytest.raises(ValueError):
        sessoes.iniciar(2, 2)
    sessoes.alterar(1, 1, "Continuar")
    with pytest.raises(ValueError):
        sessoes.alterar(1, 0, "Pausar")
    instante[0] += 2800
    sessoes.alterar(1, 2, "Finalizar")
    with pytest.raises(ValueError):
        sessoes.alterar(1, 2, "Finalizar")
    assert sessoes.historico() == [(instante[0] - 70000, instante[0], "Python", 10000)]
    assert sessoes.indicadores(datetime(2026, 12, 28).date()) == (5000, {"Python": 10000})
    assert sessoes.indicadores(datetime(2027, 1, 3).date()) == (0, {"Python": 5000})


def test_concorrencia_e_integridade(instante):
    with pytest.raises(ValueError):
        sessoes.iniciar(99, 99)
    with ThreadPoolExecutor(2) as pool:
        resultados = [pool.submit(sessoes.iniciar, 1, 1) for _ in range(2)]
    assert sum(isinstance(r.exception(), ValueError) for r in resultados) == 1
    assert sum(r.exception() is None for r in resultados) == 1
    with closing(conexao.conectar()) as db:
        with pytest.raises(sqlite3.IntegrityError), db:
            db.execute("DELETE FROM materias WHERE id=1")
        sessoes.alterar(1, 0, "Finalizar")
        with db:
            db.execute("DELETE FROM materias WHERE id=1")
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
    assert sessoes.historico()[0][2] == "Python"


def test_recarregar_streamlit(instante):
    instante[0] = int(datetime.now().replace(hour=12, minute=0).timestamp()) * 1000

    def abrir():
        app = AppTest.from_file("../app.py", default_timeout=15).run()
        assert not app.exception
        app.sidebar.radio[0].set_value("Sessões").run()
        assert not app.exception
        return app

    app = abrir()
    app.selectbox[0].select(1).run()
    app.button[0].click().run()
    instante[0] += 12000
    app = abrir()
    assert app.metric[0].value == "00:00:12"
    assert app.button[0].label == "Pausar"
    app.button[0].click().run()
    instante[0] += 15000
    app = abrir()
    assert app.button[0].label == "Continuar"
    assert app.metric[0].value == "00:00:12"
    app.button[1].click().run()
    assert not app.exception
    assert app.dataframe[0].value.iloc[0]["Duração"] == "00:00:12"
    assert sessoes.aberta() is None
    app.sidebar.radio[0].set_value("Dashboard").run()
    assert not app.exception
    valores = {m.label: m.value for m in app.metric}
    assert valores["Hoje"] == valores["Últimos 7 dias"] == "00:00:12"


def tela():
    app = AppTest.from_file("../app.py", default_timeout=15).run()
    app.sidebar.radio[0].set_value("Sessões").run()
    assert not app.exception
    return app


def historico_corrompido(instante):
    sessoes.iniciar(1, 1)
    instante[0] += 5000
    sessoes.alterar(1, 0, "Finalizar")
    sessoes.iniciar(2, 2)
    with closing(conexao.conectar()) as db, db:
        db.execute("UPDATE sessoes_estudo SET fim=? WHERE id=1", (2**62,))


def dump():
    with closing(conexao.conectar()) as db:
        return list(db.iterdump())


def test_v403_r1_apptest(instante):
    historico_corrompido(instante)
    app = tela()
    assert [b.label for b in app.button][:2] == ["Pausar", "Finalizar"]
    assert all(b.label != "Isolar sessão inválida" for b in app.button)
    assert any("Sessão 1" in w.value and str(2**62) in w.value for w in app.warning)
    assert not sessoes.invalida(sessoes.aberta())
    antes = dump()
    with pytest.raises(ValueError):
        sessoes.isolar(2, 0)
    assert dump() == antes
    for comando, delta in [("Pausar", 2000), ("Continuar", 7000), ("Finalizar", 3000)]:
        instante[0] += delta
        next(b for b in app.button if b.label == comando).click().run()
        assert not app.exception
        assert any(str(2**62) in w.value for w in app.warning)
    assert sessoes.aberta() is None
    assert sessoes.historico()[0][1] == 2**62
    assert sessoes.historico()[1][3] == 5000
    with pytest.raises(ValueError, match="Datas inválidas"):
        sessoes.indicadores()
    next(b for b in app.button if b.label == "Isolar registro histórico 1").click().run()
    assert not app.exception
    assert sessoes.isoladas() == [(1, "Python")]
    assert sessoes.historico()[0][1] == 2**62
    assert sessoes.indicadores(datetime(2026, 12, 28).date()) == (5000, {"SQL": 5000})
    sessoes.iniciar(2, 2)
    assert sessoes.aberta()["id"] == 3


@pytest.mark.parametrize("isolada", [False, True])
def test_v403_r1_sobreposicao_real(instante, isolada):
    historico_corrompido(instante)
    with closing(conexao.conectar()) as db, db:
        db.execute("UPDATE trechos_estudo SET fim=fim+1 WHERE sessao_id=1")
        db.execute("UPDATE sessoes_estudo SET duracao=duracao+1 WHERE id=1")
    if isolada:
        sessoes.isolar_historico(1, 1, 2**62)
    app = tela()  # O calendário inicializa planejamentos na primeira abertura.
    antes = dump()
    app.button[0].click().run()
    assert not app.exception
    assert any("histórica 1" in w.value for w in app.warning)
    assert any(str(2**62) in w.value for w in app.warning)
    assert [b.label for b in app.button][:2] == ["Pausar", "Finalizar"]
    assert "Data inválida" in app.dataframe[0].value.iloc[0]["Término"]
    with pytest.raises(ValueError, match="histórica 1"):
        sessoes.alterar(2, 0, "Finalizar")
    assert dump() == antes


def test_v403_r1_confirmacao_obsoleta(instante):
    historico_corrompido(instante)
    with closing(conexao.conectar()) as db, db:
        db.execute("UPDATE sessoes_estudo SET fim=? WHERE id=1", (instante[0],))
    antes = dump()
    for alvo, versao, fim in [(1, 1, 2**62), (1, 1, instante[0]), (2, 0, None)]:
        with pytest.raises(ValueError):
            sessoes.isolar_historico(alvo, versao, fim)
    assert dump() == antes


def test_v403_r1_novo_inicio_sem_isolamento(instante):
    historico_corrompido(instante)
    sessoes.alterar(2, 0, "Finalizar")
    sessoes.iniciar(2, 2)
    assert sessoes.aberta()["id"] == 3
    assert sessoes.terminos_invalidos() == [(1, "Python", 2**62, 1, 0)]


@pytest.mark.parametrize("recriar", [False, True])
@pytest.mark.parametrize("clicar", [False, True])
def test_v401_selecao_obsoleta(instante, recriar, clicar):
    app = tela()
    app.selectbox[0].select(2).run()
    assert app.selectbox[0].value == 2
    with closing(conexao.conectar()) as db, db:
        db.execute("DELETE FROM materias WHERE id=2")
        if recriar:
            db.execute("INSERT INTO materias VALUES (2, 'SQL', 'Alta')")
    if clicar:
        app.button[0].click()
    app.run()
    assert not app.exception
    assert sessoes.aberta() is None
    assert app.selectbox[0].value is None
    assert app.button[0].disabled
    if clicar:
        assert "deixou de existir" in app.warning[0].value
    if recriar:
        with pytest.raises(ValueError):
            sessoes.iniciar(2, 2)
        app.selectbox[0].select(2).run()
        app.button[0].click().run()
        assert sessoes.aberta()["materia_id"] == 2


def test_v402_retrocesso(instante):
    sessoes.iniciar(1, 1)
    instante[0] += 10000
    sessoes.alterar(1, 0, "Pausar")
    instante[0] -= 5000
    for acao in ("Continuar", "Finalizar"):
        with pytest.raises(ValueError, match="relógio"):
            sessoes.alterar(1, 1, acao)
    instante[0] += 5000
    sessoes.alterar(1, 1, "Continuar")
    instante[0] += 3000
    sessoes.alterar(1, 2, "Finalizar")
    instante[0] -= 1000
    with pytest.raises(ValueError, match="relógio"):
        sessoes.iniciar(2, 2)
    assert sessoes.aberta() is None
    instante[0] += 1000
    sessoes.iniciar(2, 2)
    instante[0] += 2000
    sessoes.alterar(2, 0, "Finalizar")
    assert sessoes.indicadores(datetime(2026, 12, 28).date()) == (15000, {"Python": 13000, "SQL": 2000})


def test_v402_sobreposicao_legada(instante):
    for i in (1, 2):
        sessoes.iniciar(i, i)
        instante[0] += 5000
        sessoes.alterar(i, 0, "Finalizar")
    with closing(conexao.conectar()) as db, db:
        db.execute("UPDATE sessoes_estudo SET inicio=inicio-1000 WHERE id=2")
        db.execute("UPDATE trechos_estudo SET inicio=inicio-1000 WHERE sessao_id=2")
    with pytest.raises(ValueError, match="sobrepostos"):
        sessoes.indicadores(datetime(2026, 12, 28).date())
    assert len(sessoes.historico()) == 2


@pytest.mark.parametrize("valor", [-1, 2**63-1, 10**30])
def test_v403_rejeitar_antes_de_gravar(instante, valor):
    original = instante[0]
    instante[0] = valor
    with pytest.raises(ValueError):
        sessoes.iniciar(1, 1)
    assert sessoes.aberta() is None
    instante[0] = original
    sessoes.iniciar(1, 1)
    instante[0] = valor
    with pytest.raises(ValueError):
        sessoes.alterar(1, 0, "Finalizar")
    assert sessoes.aberta()["versao"] == 0
    assert not sessoes.historico()


def test_v403_isolar_e_preservar(instante):
    ruim = 2**63 - 1
    sessoes.iniciar(1, 1)
    with closing(conexao.conectar()) as db, db:
        db.execute("UPDATE sessoes_estudo SET inicio=?, retomada=?", (ruim, ruim))
    app = tela()
    assert "Data inválida" in app.error[0].value
    app.button[0].click().run()
    assert not app.exception
    assert sessoes.aberta() is None
    assert sessoes.isoladas() == [(1, "Python")]
    sessoes.iniciar(2, 2)
    sessoes.alterar(2, 0, "Finalizar")
    with closing(conexao.conectar()) as db, db:
        assert db.execute("SELECT inicio, retomada FROM sessoes_estudo WHERE id=1").fetchone() == (ruim, ruim)
        db.execute("UPDATE sessoes_estudo SET fim=? WHERE id=2", (ruim,))
    app = AppTest.from_file("../app.py", default_timeout=15).run()
    assert not app.exception
    assert any("Datas inválidas" in w.value for w in app.warning)
    app.sidebar.radio[0].set_value("Sessões").run()
    assert not app.exception
    assert "Data inválida" in app.dataframe[0].value.iloc[0]["Término"]
    assert sessoes.historico()[0][1] == ruim


def test_v403_trecho_pausado_invalido(instante):
    sessoes.iniciar(1, 1)
    sessoes.alterar(1, 0, "Pausar")
    with closing(conexao.conectar()) as db, db:
        db.execute("UPDATE trechos_estudo SET fim=?", (2**63 - 1,))
    with pytest.raises(ValueError):
        sessoes.alterar(1, 1, "Continuar")
    sessoes.isolar(1, 1)
    assert sessoes.aberta() is None


def test_v403_migracao_legada(banco_teste, monkeypatch):
    monkeypatch.setattr(conexao, "CAMINHO_BANCO", banco_teste)
    with closing(conexao.conectar()) as db, db:
        db.execute("INSERT INTO materias VALUES (1, 'Python', 'Alta')")
        db.execute("""CREATE TABLE sessoes_estudo (
            id INTEGER PRIMARY KEY, materia_id INTEGER, nome TEXT, inicio INTEGER,
            fim INTEGER, duracao INTEGER DEFAULT 0, retomada INTEGER, versao INTEGER DEFAULT 0
        )""")
        db.execute("CREATE UNIQUE INDEX sessao_aberta ON sessoes_estudo((1)) WHERE fim IS NULL")
        db.execute("INSERT INTO sessoes_estudo VALUES (1,1,'Python',-1,NULL,0,-1,0)")
    sessoes.preparar()
    sessoes.preparar()
    sessoes.isolar(1, 0)
    assert sessoes.opcoes() == [(1, 1, "Python")]
    sessoes.iniciar(1, 1)
    assert sessoes.aberta()["id"] == 2
    assert sessoes.isoladas() == [(1, "Python")]
