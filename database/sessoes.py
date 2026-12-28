"""Uma sessão aberta por banco. Instantes e durações em milissegundos."""
import sqlite3
import time
from contextlib import closing, contextmanager
from datetime import date, datetime, timedelta

from database.conexao import conectar
from database import materias
from database.identidades_sessoes import migrar_identidades


def agora():
    return time.time_ns() // 1_000_000


def valido(ms):
    if type(ms) is not int or ms < 0:
        return False
    try:
        datetime.fromtimestamp(ms // 1000)
    except (OverflowError, OSError, ValueError):
        return False
    return True


def instante_seguro():
    ms = agora()
    if not valido(ms):
        raise ValueError("Data fora do intervalo suportado. Corrija o relógio do sistema.")
    return ms


def opcoes():
    with closing(conectar()) as db:
        migrar = getattr(materias, "migrar_identidades", migrar_identidades)
        migrar(db)
        return db.execute("""
            SELECT m.id, c.cadastro, m.nome FROM materias m
            JOIN materia_cadastros c ON c.materia_id = m.id ORDER BY m.id
        """).fetchall()


@contextmanager
def transacao():
    with closing(conectar()) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN IMMEDIATE")
        yield db


def preparar():
    with transacao() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS sessoes_estudo (
                id INTEGER PRIMARY KEY,
                materia_id INTEGER REFERENCES materias(id) ON DELETE SET NULL,
                nome TEXT NOT NULL,
                inicio INTEGER NOT NULL,
                fim INTEGER CHECK(fim >= inicio),
                duracao INTEGER NOT NULL DEFAULT 0 CHECK(duracao >= 0),
                retomada INTEGER CHECK(retomada >= inicio),
                versao INTEGER NOT NULL DEFAULT 0,
                CHECK(fim IS NOT NULL OR materia_id IS NOT NULL),
                CHECK(fim IS NULL OR retomada IS NULL)
            )
        """)
        if "isolada" not in {r[1] for r in db.execute("PRAGMA table_info(sessoes_estudo)")}:
            db.execute("ALTER TABLE sessoes_estudo ADD COLUMN isolada INTEGER NOT NULL DEFAULT 0")
            db.execute("DROP INDEX IF EXISTS sessao_aberta")
        db.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS sessao_aberta
            ON sessoes_estudo((1)) WHERE fim IS NULL AND isolada = 0
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS trechos_estudo (
                sessao_id INTEGER NOT NULL REFERENCES sessoes_estudo(id),
                inicio INTEGER NOT NULL,
                fim INTEGER NOT NULL CHECK(fim >= inicio)
            )
        """)
        db.execute("CREATE INDEX IF NOT EXISTS trechos_fim ON trechos_estudo(fim)")
        db.execute("CREATE INDEX IF NOT EXISTS trechos_sessao ON trechos_estudo(sessao_id)")


def _aberta(db):
    db.create_function("valido", 1, valido)
    return db.execute("""
        SELECT s.*, EXISTS (
            SELECT 1 FROM trechos_estudo t WHERE t.sessao_id=s.id
            AND (NOT valido(t.inicio) OR NOT valido(t.fim) OR t.inicio < s.inicio
                 OR t.fim > s.retomada)
        ) AS trecho_invalido
        FROM sessoes_estudo s WHERE s.fim IS NULL AND s.isolada=0
    """).fetchone()


def aberta():
    with closing(conectar()) as db:
        db.row_factory = sqlite3.Row
        return _aberta(db)


def _conferir_anterior(db, inicio):
    # Um término impossível não define a fronteira temporal. Mesmo isolados,
    # os registros concluídos continuam protegendo o tempo já estudado.
    db.create_function("valido", 1, valido)
    conflito = db.execute("""
        SELECT s.id FROM sessoes_estudo s WHERE s.fim IS NOT NULL AND (
            (valido(s.fim) AND s.fim > :inicio)
            OR s.inicio > :inicio
            OR (NOT valido(s.fim) AND NOT valido(s.inicio))
            OR EXISTS (
                SELECT 1 FROM trechos_estudo t WHERE t.sessao_id=s.id
                AND (NOT valido(t.inicio) OR NOT valido(t.fim) OR t.fim > :inicio
                     OR t.inicio < s.inicio OR t.fim < t.inicio)
            )
            OR (NOT valido(s.fim) AND s.duracao != (
                SELECT TOTAL(t.fim - t.inicio) FROM trechos_estudo t WHERE t.sessao_id=s.id
            ))
        ) ORDER BY s.id LIMIT 1
    """, {"inicio": inicio}).fetchone()
    if conflito:
        raise ValueError(f"Não foi possível garantir a ordem dos intervalos da sessão "
                         f"histórica {conflito[0]}. Confira o relógio e os trechos registrados. "
                         "Nenhuma alteração foi salva.")


def terminos_invalidos():
    with closing(conectar()) as db:
        db.create_function("valido", 1, valido)
        return db.execute("""
            SELECT id, nome, fim, versao, isolada FROM sessoes_estudo
            WHERE fim IS NOT NULL AND NOT valido(fim) ORDER BY id
        """).fetchall()


def isolar_historico(sessao_id, versao, fim):
    with transacao() as db:
        db.create_function("valido", 1, valido)
        alteracao = db.execute("""
            UPDATE sessoes_estudo SET isolada=1, versao=versao+1
            WHERE id=? AND versao=? AND fim=? AND fim IS NOT NULL
              AND NOT valido(fim) AND isolada=0
        """, (sessao_id, versao, fim))
        if not alteracao.rowcount:
            raise ValueError("Registro histórico alterado ou válido. Revise a seleção.")


def iniciar(materia_id, cadastro):
    with transacao() as db:
        if db.execute("SELECT 1 FROM sessoes_estudo WHERE fim IS NULL AND isolada=0").fetchone():
            raise ValueError("Já existe uma sessão aberta.")
        instante = instante_seguro()
        _conferir_anterior(db, instante)
        insercao = db.execute("""
            INSERT INTO sessoes_estudo(materia_id, nome, inicio, retomada)
            SELECT m.id, m.nome, ?, ? FROM materias m
            JOIN materia_cadastros c ON c.materia_id=m.id
            WHERE m.id=? AND c.cadastro=?
        """, (instante, instante, materia_id, cadastro))
        if not insercao.rowcount:
            raise ValueError("A matéria selecionada deixou de existir. Selecione novamente.")


def decorrido(sessao):
    inicio = sessao["retomada"]
    if inicio is None:
        return sessao["duracao"]
    instante = instante_seguro()
    if instante < inicio:
        raise ValueError("O relógio retrocedeu. Corrija a hora para continuar a contagem.")
    return sessao["duracao"] + instante - inicio


def invalida(sessao):
    return bool(sessao["trecho_invalido"]) or not valido(sessao["inicio"]) or (
        sessao["retomada"] is not None and not valido(sessao["retomada"])
    )


def isolar(sessao_id, versao):
    with transacao() as db:
        atual = _aberta(db)
        if not atual or atual["id"] != sessao_id or atual["versao"] != versao or not invalida(atual):
            raise ValueError("Sessão alterada ou válida. Atualize a página.")
        db.execute("UPDATE sessoes_estudo SET isolada=1, versao=versao+1 WHERE id=?", (sessao_id,))


def alterar(sessao_id, versao, acao):
    with transacao() as db:
        atual = _aberta(db)
        if not atual or atual["id"] != sessao_id or atual["versao"] != versao:
            raise ValueError("Sessão já alterada. Atualize a página.")
        inicio = atual["retomada"]
        if acao not in ("Finalizar", "Continuar" if inicio is None else "Pausar"):
            raise ValueError("Ação inválida para o estado da sessão.")
        instante = instante_seguro()
        ultimo = db.execute(
            "SELECT MAX(fim) FROM trechos_estudo WHERE sessao_id = ?", (sessao_id,)
        ).fetchone()[0]
        if invalida(atual) or (ultimo is not None and not valido(ultimo)):
            raise ValueError("Sessão com data inválida. Verifique os registros.")
        _conferir_anterior(db, atual["inicio"])
        if instante < max(atual["inicio"], inicio or 0, ultimo or 0):
            raise ValueError("Confira o relógio do sistema antes de continuar.")
        duracao = atual["duracao"]
        if inicio is not None:
            db.execute("INSERT INTO trechos_estudo VALUES (?, ?, ?)",
                       (sessao_id, inicio, instante))
            duracao += instante - inicio
        db.execute("""
            UPDATE sessoes_estudo SET duracao = ?, retomada = ?, fim = ?,
                versao = versao + 1 WHERE id = ?
        """, (duracao, instante if acao == "Continuar" else None,
              instante if acao == "Finalizar" else None, sessao_id))


def isoladas(apenas_abertas=False):
    with closing(conectar()) as db:
        return db.execute("""
            SELECT id, nome FROM sessoes_estudo WHERE isolada=1 AND (NOT ? OR fim IS NULL)
        """, (apenas_abertas,)).fetchall()


def historico():
    with closing(conectar()) as db:
        return db.execute("""
            SELECT inicio, fim, nome, duracao FROM sessoes_estudo
            WHERE fim IS NOT NULL ORDER BY fim DESC, id DESC
        """).fetchall()


def indicadores(hoje=None):
    hoje = hoje or date.today()
    semana, dia, limite = [
        int(datetime.combine(hoje + timedelta(days=n), datetime.min.time()).timestamp()) * 1000
        for n in (-6, 0, 1)
    ]
    with closing(conectar()) as db:
        db.execute("BEGIN")
        db.create_function("valido", 1, valido)
        if db.execute("""
            SELECT 1 FROM sessoes_estudo WHERE fim IS NOT NULL AND isolada=0
            AND (NOT valido(inicio) OR NOT valido(fim))
            UNION ALL
            SELECT 1 FROM trechos_estudo t JOIN sessoes_estudo s ON s.id=t.sessao_id
            WHERE s.fim IS NOT NULL AND s.isolada=0 AND (NOT valido(t.inicio) OR NOT valido(t.fim)
                OR t.inicio < s.inicio OR t.fim > s.fim)
            LIMIT 1
        """).fetchone():
            raise ValueError("Datas inválidas no histórico. Indicadores suspensos até revisão.")
        if db.execute("""
            SELECT 1 FROM (
                SELECT t.inicio, MAX(t.fim) OVER (
                    ORDER BY t.inicio ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
                ) AS anterior
                FROM trechos_estudo t JOIN sessoes_estudo s ON s.id=t.sessao_id
                WHERE s.fim IS NOT NULL AND s.isolada=0 AND t.fim > t.inicio
                  AND t.fim > ? AND t.inicio < ?
            ) WHERE inicio < anterior LIMIT 1
        """, (semana, limite)).fetchone():
            raise ValueError("Intervalos sobrepostos no histórico. Revise antes de somar o tempo.")
        linhas = db.execute("""
            SELECT s.nome, SUM(MAX(0, MIN(t.fim, ?) - MAX(t.inicio, ?))),
                   SUM(MIN(t.fim, ?) - MAX(t.inicio, ?))
            FROM trechos_estudo t JOIN sessoes_estudo s ON s.id = t.sessao_id
            WHERE s.fim IS NOT NULL AND s.isolada=0 AND t.fim > ? AND t.inicio < ?
            GROUP BY s.nome ORDER BY 3 DESC, s.nome
        """, (limite, dia, limite, semana, semana, limite)).fetchall()
    return sum(r[1] for r in linhas), {nome: total for nome, _, total in linhas if total}
