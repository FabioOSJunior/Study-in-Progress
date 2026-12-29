"""Uma sessão aberta por banco. Instantes e durações em milissegundos."""
import sqlite3
import time
from contextlib import closing, contextmanager
from datetime import date, datetime, timedelta

from database.conexao import conectar
from database.materias import identidades, migrar_identidades, validar_identidades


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


def trechos_coerentes(db, sessao):
    inicio, fim, retomada = sessao["inicio"], sessao["fim"], sessao["retomada"]
    duracao, versao, isolada = sessao["duracao"], sessao["versao"], sessao["isolada"]
    if type(duracao) is not int or duracao < 0 or type(versao) is not int:
        return False
    # O isolamento registra justamente uma data inválida. Nesse caso só
    # confirmamos o isolamento, sem reabilitar o registro nos indicadores.
    if not valido(inicio) and not isolada:
        return False
    limite = fim if fim is not None else retomada
    if limite is not None and not valido(limite) and not isolada:
        return False
    if valido(limite) and valido(inicio) and limite < inicio:
        return False
    total = quantidade = 0
    anterior = inicio
    for a, b in db.execute("""
        SELECT inicio, fim FROM trechos_estudo WHERE sessao_id=?
        ORDER BY inicio, fim
    """, (sessao["id"],)):
        if (not valido(a) or not valido(b) or b < a or not valido(anterior)
                or a < anterior or (not quantidade and a != inicio)
                or (valido(limite) and b > limite)):
            return False
        total += b - a
        quantidade += 1
        anterior = b
    # Pausar e finalizar em atividade fecham um trecho. Retomar e
    # finalizar em pausa não criam trecho. Isolar só incrementa a versão.
    passos = versao - isolada
    if passos < 0 or quantidade != (passos + 1) // 2 or total != duracao:
        return False
    if not isolada:
        if fim is None:
            if (retomada is None) != bool(passos % 2) or (not passos and retomada != inicio):
                return False
        elif not passos or retomada is not None:
            return False
    # Em versão ímpar a finalização fechou o próprio trecho ativo.
    # Em versão par pode haver uma pausa até o término registrado.
    if valido(fim) and passos % 2 and anterior != fim:
        return False
    return not db.execute("""
        SELECT 1 FROM trechos_estudo t JOIN trechos_estudo outro
          ON outro.sessao_id <> t.sessao_id
         AND outro.inicio < t.fim AND outro.fim > t.inicio
        WHERE t.sessao_id=? AND t.inicio < t.fim AND outro.inicio < outro.fim
        LIMIT 1
    """, (sessao["id"],)).fetchone()


def opcoes(*, incluir_esquema=False):
    with closing(conectar()) as db:
        migrar_identidades(db)
        db.execute("BEGIN")
        validar_identidades(db)
        linhas = db.execute("""
            SELECT m.id, c.cadastro, m.nome FROM materias m
            JOIN materia_cadastros c ON c.materia_id = m.id ORDER BY m.id
        """).fetchall()
        ids = identidades(db, ((i, c) for i, c, _ in linhas), incluir_esquema)
        return [(i, ids[i], nome) for i, _, nome in linhas]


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


def _registro(db, ident):
    linha = db.execute("SELECT * FROM sessoes_estudo WHERE id=?", (ident,)).fetchone()
    return dict(linha) if linha else None


def _intervalos(db, ident):
    return [tuple(r) for r in db.execute(
        "SELECT inicio,fim FROM trechos_estudo WHERE sessao_id=? ORDER BY inicio,fim", (ident,)
    )]


def _validar_escrita(db, esperado, intervalos, alteracoes):
    # Cada operação abre uma conexão nova. Mudanças indiretas de gatilhos
    # contam em total_changes, inclusive em linhas de outras sessões.
    ident = esperado["id"]
    if (db.total_changes != alteracoes or _registro(db, ident) != esperado
            or _intervalos(db, ident) != intervalos
            or (not esperado["isolada"] and not trechos_coerentes(db, esperado))):
        raise sqlite3.IntegrityError("Gravação divergente. Operação revertida.")


def isolar_historico(sessao_id, versao, fim):
    with transacao() as db:
        db.create_function("valido", 1, valido)
        anterior = _registro(db, sessao_id)
        intervalos = _intervalos(db, sessao_id)
        alteracao = db.execute("""
            UPDATE sessoes_estudo SET isolada=1, versao=versao+1
            WHERE id=? AND versao=? AND fim=? AND fim IS NOT NULL
              AND NOT valido(fim) AND isolada=0
        """, (sessao_id, versao, fim))
        if not alteracao.rowcount:
            raise ValueError("Registro histórico alterado ou válido. Revise a seleção.")
        _validar_escrita(db, dict(anterior, isolada=1, versao=versao+1), intervalos, 1)


def iniciar(materia_id, cadastro):
    with transacao() as db:
        validar_identidades(db)
        materia = db.execute("""
            SELECT m.nome, c.cadastro FROM materias m JOIN materia_cadastros c
            ON c.materia_id=m.id WHERE m.id=?
        """, (materia_id,)).fetchone()
        if not materia or identidades(
            db, [(materia_id, materia["cadastro"])], isinstance(cadastro, tuple)
        )[materia_id] != cadastro:
            raise ValueError("A matéria selecionada deixou de existir. Selecione novamente.")
        if db.execute("SELECT 1 FROM sessoes_estudo WHERE fim IS NULL AND isolada=0").fetchone():
            raise ValueError("Já existe uma sessão aberta.")
        instante = instante_seguro()
        _conferir_anterior(db, instante)
        insercao = db.execute("""
            INSERT INTO sessoes_estudo(materia_id, nome, inicio, retomada)
            VALUES (?, ?, ?, ?)
        """, (materia_id, materia["nome"], instante, instante))
        if not insercao.rowcount:
            raise sqlite3.IntegrityError("Início não gravado.")
        _validar_escrita(db, dict(id=insercao.lastrowid, materia_id=materia_id,
                                  nome=materia["nome"], inicio=instante, fim=None,
                                  duracao=0, retomada=instante, versao=0, isolada=0), [], 1)
        return insercao.lastrowid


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
        esperado = dict(_registro(db, sessao_id), isolada=1, versao=versao+1)
        intervalos = _intervalos(db, sessao_id)
        db.execute("UPDATE sessoes_estudo SET isolada=1, versao=versao+1 WHERE id=?", (sessao_id,))
        _validar_escrita(db, esperado, intervalos, 1)


def alterar(sessao_id, versao, acao):
    with transacao() as db:
        atual = _aberta(db)
        if not atual or atual["id"] != sessao_id or atual["versao"] != versao:
            raise ValueError("Sessão já alterada. Atualize a página.")
        inicio = atual["retomada"]
        if acao not in ("Finalizar", "Continuar" if inicio is None else "Pausar"):
            raise ValueError("Ação inválida para o estado da sessão.")
        instante = instante_seguro()
        if invalida(atual) or not trechos_coerentes(db, atual):
            raise ValueError("Sessão já inconsistente antes da operação. Preserve os dados para revisão.")
        intervalos = _intervalos(db, sessao_id)
        ultimo = intervalos[-1][1] if intervalos else 0
        _conferir_anterior(db, atual["inicio"])
        if instante < max(atual["inicio"], inicio or 0, ultimo or 0):
            raise ValueError("Confira o relógio do sistema antes de continuar.")
        duracao = atual["duracao"]
        esperado = _registro(db, sessao_id)
        if inicio is not None:
            intervalos.append((inicio, instante))
            db.execute("INSERT INTO trechos_estudo VALUES (?, ?, ?)",
                       (sessao_id, inicio, instante))
            duracao += instante - inicio
        db.execute("""
            UPDATE sessoes_estudo SET duracao = ?, retomada = ?, fim = ?,
                versao = versao + 1 WHERE id = ?
        """, (duracao, instante if acao == "Continuar" else None,
              instante if acao == "Finalizar" else None, sessao_id))
        esperado.update(duracao=duracao, versao=versao+1,
                        retomada=instante if acao == "Continuar" else None,
                        fim=instante if acao == "Finalizar" else None)
        _validar_escrita(db, esperado, intervalos, 1 + int(inicio is not None))
        return esperado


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
