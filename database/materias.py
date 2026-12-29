from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import NamedTemporaryFile

from database.conexao import conectar


# A mesma definição cria e valida os gatilhos. Não normalizar comentários,
# literais ou espaços que possam mudar o significado de SQL adulterado.
_GATILHOS = {
    "materia_novo_cadastro": """CREATE TRIGGER materia_novo_cadastro AFTER INSERT ON materias
            BEGIN
                INSERT INTO materia_cadastros(materia_id) VALUES (NEW.id);
            END""",
    "materia_fim_cadastro": """CREATE TRIGGER materia_fim_cadastro AFTER DELETE ON materias
            BEGIN
                DELETE FROM materia_cadastros WHERE materia_id = OLD.id;
            END""",
}


_GERACOES = {
    "geracao_nova": """CREATE TRIGGER geracao_nova AFTER INSERT ON materia_cadastros
        BEGIN
            INSERT INTO materia_geracoes(materia_id, cadastro) VALUES(NEW.materia_id, NEW.cadastro);
        END""",
    "geracao_encerrada": """CREATE TRIGGER geracao_encerrada AFTER DELETE ON materia_cadastros
        BEGIN
            UPDATE materia_geracoes SET ativa=0 WHERE materia_id=OLD.materia_id AND ativa=1;
        END""",
    "geracao_imutavel": """CREATE TRIGGER geracao_imutavel BEFORE UPDATE ON materia_geracoes
        WHEN OLD.ativa<>1 OR NEW.ativa<>0 OR NEW.token<>OLD.token
          OR NEW.materia_id<>OLD.materia_id OR NEW.cadastro<>OLD.cadastro
        BEGIN SELECT RAISE(ABORT, 'Identidade imutável'); END""",
    "geracao_preservada": """CREATE TRIGGER geracao_preservada BEFORE DELETE ON materia_geracoes
        BEGIN SELECT RAISE(ABORT, 'Identidade imutável'); END""",
}


def _validar_cadastros(db):
    encontrados = dict(db.execute("""
        SELECT name, sql FROM sqlite_master WHERE type='trigger' AND tbl_name='materias'
        AND name IN ('materia_novo_cadastro', 'materia_fim_cadastro')
    """))
    if encontrados != _GATILHOS:
        raise RuntimeError("Gatilhos de identidade ausentes ou alterados. Preserve o banco para revisão.")
    if db.execute("""
        SELECT 1 FROM materias m LEFT JOIN materia_cadastros c ON c.materia_id=m.id
        WHERE c.cadastro IS NULL OR c.cadastro <= 0
        UNION ALL
        SELECT 1 FROM materia_cadastros c LEFT JOIN materias m ON m.id=c.materia_id
        WHERE m.id IS NULL
        LIMIT 1
    """).fetchone():
        raise RuntimeError("Vínculo de identidade inválido. Preserve o banco para revisão.")


def validar_identidades(db):
    _validar_cadastros(db)
    gatilhos = dict(db.execute("""
        SELECT name,sql FROM sqlite_master WHERE type='trigger'
        AND name IN ('geracao_nova','geracao_encerrada','geracao_imutavel','geracao_preservada')
    """))
    if gatilhos != _GERACOES:
        raise RuntimeError("Gatilhos de geração ausentes ou alterados.")
    if db.execute("""
        SELECT 1 FROM materia_cadastros c LEFT JOIN materia_geracoes g
          ON g.materia_id=c.materia_id AND g.ativa=1
        WHERE g.token IS NULL OR length(g.token)<>32
        UNION ALL
        SELECT 1 FROM materia_geracoes g LEFT JOIN materia_cadastros c ON c.materia_id=g.materia_id
        WHERE g.ativa=1 AND c.cadastro IS NULL LIMIT 1
    """).fetchone():
        raise RuntimeError("Geração de matéria inconsistente. Preserve o banco para revisão.")


def _instalar_geracoes(db):
    # Sem FK para a matéria: a geração encerrada deve sobreviver à exclusão.
    db.execute("""CREATE TABLE materia_geracoes(
        token TEXT PRIMARY KEY NOT NULL DEFAULT (hex(randomblob(16))),
        materia_id INTEGER NOT NULL, cadastro INTEGER NOT NULL,
        ativa INTEGER NOT NULL DEFAULT 1 CHECK(ativa IN (0,1))
    )""")
    db.execute("CREATE UNIQUE INDEX geracao_ativa ON materia_geracoes(materia_id) WHERE ativa=1")
    db.execute("CREATE INDEX geracao_cadastro ON materia_geracoes(cadastro)")
    db.execute("""INSERT INTO materia_geracoes(materia_id,cadastro)
                  SELECT materia_id,cadastro FROM materia_cadastros""")
    for sql in _GERACOES.values():
        db.execute(sql)
    validar_identidades(db)


def _backup(conexao):
    # Uma segunda conexão lê a versão confirmada enquanto BEGIN IMMEDIATE
    # impede gravações concorrentes. Inclui alterações já confirmadas no WAL.
    caminho = Path(conexao.execute("PRAGMA database_list").fetchone()[2])
    if not caminho.is_file():
        raise RuntimeError("Não foi possível localizar o banco para backup.")
    with NamedTemporaryFile(dir=caminho.parent, prefix=caminho.stem + "-pre-qa01-",
                            suffix=".db", delete=False) as arquivo:
        destino = Path(arquivo.name)
    with closing(sqlite3.connect(caminho.as_uri() + "?mode=ro", uri=True)) as origem, \
            closing(sqlite3.connect(destino)) as copia:
        origem.backup(copia)
        if copia.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise RuntimeError("Falha na validação do backup.")
    return destino


def migrar_identidades(conexao):
    """Recebe uma conexão sem transação ativa. Retorna o backup na primeira migração."""
    def instalada():
        existe = conexao.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='materia_geracoes'"
        ).fetchone()
        if existe:
            validar_identidades(conexao)
        return existe

    if instalada():
        return None
    with conexao:
        conexao.execute("BEGIN IMMEDIATE")
        if instalada():
            return None
        legado = conexao.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='materia_cadastros'"
        ).fetchone()
        if legado:
            _validar_cadastros(conexao)
            backup = _backup(conexao)
            _instalar_geracoes(conexao)
            if conexao.execute("PRAGMA foreign_key_check").fetchone():
                raise RuntimeError("Há vínculos inválidos. Migração cancelada.")
            return backup
        backup = _backup(conexao)
        # A sequência interna nunca reutiliza um cadastro confirmado, mesmo
        # quando o INTEGER PRIMARY KEY público volta a ser usado.
        conexao.execute("""
            CREATE TABLE materia_cadastros (
                cadastro INTEGER PRIMARY KEY AUTOINCREMENT,
                materia_id INTEGER NOT NULL UNIQUE REFERENCES materias(id) ON DELETE CASCADE
            )
        """)
        conexao.execute("INSERT INTO materia_cadastros(materia_id) SELECT id FROM materias")
        for sql in _GATILHOS.values():
            conexao.execute(sql)
        _instalar_geracoes(conexao)
        if conexao.execute("PRAGMA foreign_key_check").fetchone():
            raise RuntimeError("Há vínculos inválidos. Migração cancelada.")
    return backup


def identidades(db, pares, incluir_esquema):
    """Só aceita a API numérica legada quando o número tem uma única geração."""
    esquema = db.execute("PRAGMA schema_version").fetchone()[0]
    resultado = {}
    for i, cadastro in pares:
        geracao = db.execute("""
            SELECT token,cadastro FROM materia_geracoes WHERE materia_id=? AND ativa=1
        """, (i,)).fetchone()
        if incluir_esquema:
            resultado[i] = (cadastro, esquema, geracao[0])
        else:
            if geracao[1] != cadastro or db.execute(
                "SELECT 1 FROM materia_geracoes WHERE cadastro=? AND token<>?",
                (cadastro, geracao[0]),
            ).fetchone():
                raise ValueError("Cadastro numérico ambíguo. Selecione novamente pela interface.")
            resultado[i] = cadastro
    return resultado


def listar_para_exclusao(*, incluir_esquema=False):
    with closing(conectar()) as conexao:
        migrar_identidades(conexao)
        conexao.execute("BEGIN")
        validar_identidades(conexao)
        linhas = conexao.execute("""
            SELECT m.id, m.nome, m.prioridade, c.cadastro
            FROM materias m LEFT JOIN materia_cadastros c ON c.materia_id = m.id
            ORDER BY m.id
        """).fetchall()
        if any(cadastro is None for _, _, _, cadastro in linhas):
            raise RuntimeError("Cadastro sem identidade.")
        return [linha[:3] for linha in linhas], identidades(
            conexao, ((r[0], r[3]) for r in linhas), incluir_esquema
        )


def listar_materias():
    conexao = conectar()

    try:
        cursor = conexao.cursor()

        cursor.execute("""
            SELECT id, nome, prioridade
            FROM materias
            ORDER BY id;
        """)

        materias = cursor.fetchall()

        return materias

    finally:
        conexao.close()


def cadastrar_materia(nome, prioridade):
    conexao = conectar()

    try:
        migrar_identidades(conexao)
        conexao.execute("BEGIN IMMEDIATE")
        validar_identidades(conexao)
        cursor = conexao.cursor()

        cursor.execute("""
            SELECT id
            FROM materias
            WHERE nome = ?;
        """, (nome,))

        materia_existente = cursor.fetchone()

        if materia_existente:
            return False

        cursor.execute("""
            INSERT INTO materias (nome, prioridade)
            VALUES (?, ?);
        """, (nome, prioridade))

        conexao.commit()

        return True

    finally:
        conexao.close()

def atualizar_materia(id, nome, prioridade, *, token_esperado=None):

    conexao = conectar()

    try:
        migrar_identidades(conexao)
        conexao.execute("BEGIN IMMEDIATE")
        validar_identidades(conexao)
        cursor = conexao.cursor()

        cursor.execute("""
            UPDATE materias
            SET nome = ?, prioridade = ?
            WHERE id = ? AND (? IS NULL OR EXISTS (
                SELECT 1 FROM materia_geracoes
                WHERE materia_id = materias.id AND ativa = 1 AND token = ?
            ));
        """, (nome, prioridade, id, token_esperado, token_esperado))

        conexao.commit()

        return cursor.rowcount > 0

    finally:
        conexao.close()


def _validar_id(valor):
    if type(valor) is not int or not 0 < valor <= 2**63 - 1:
        raise ValueError("Selecione uma matéria válida.")


def _vinculos(conexao, materia_id):
    tarefas = tuple(r[0] for r in conexao.execute(
        "SELECT id FROM tarefas WHERE materia_id = ? ORDER BY id", (materia_id,)
    ))
    planos = ()
    # Bancos anteriores ao calendário podem não ter essa tabela.
    if conexao.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='planejamentos'"
    ).fetchone():
        planos = tuple(r[0] for r in conexao.execute(
            "SELECT id FROM planejamentos WHERE materia_id = ? ORDER BY id", (materia_id,)
        ))
    return tarefas, planos


def consultar_vinculos_materia(materia_id):
    _validar_id(materia_id)
    with closing(conectar()) as conexao, conexao:
        conexao.execute("BEGIN")
        return _vinculos(conexao, materia_id)


def contar_tarefas_materia(materia_id):
    return len(consultar_vinculos_materia(materia_id)[0])


def _excluir(origem_id, destino_id, previa):
    _validar_id(origem_id)
    if destino_id is not None:
        _validar_id(destino_id)
        if origem_id == destino_id:
            raise ValueError("Escolha uma matéria diferente para receber os vínculos.")

    # O contexto SQLite confirma ao sair ou desfaz tudo em caso de erro.
    with closing(conectar()) as conexao, conexao:
        conexao.execute("BEGIN IMMEDIATE")
        nomes = dict(conexao.execute(
            "SELECT id, nome FROM materias WHERE id IN (?, ?)", (origem_id, destino_id)
        ))
        if origem_id not in nomes or (destino_id is not None and destino_id not in nomes):
            if destino_id is None and previa is None:
                return False
            raise ValueError("A matéria de origem ou destino não existe mais.")

        tarefas, planos = _vinculos(conexao, origem_id)
        if previa is None and destino_id is None and (tarefas or planos):
            return False
        validar_identidades(conexao)
        if previa is not None:
            cadastros = identidades(conexao, conexao.execute("""
                SELECT materia_id, cadastro FROM materia_cadastros
                WHERE materia_id IN (?, ?)
            """, (origem_id, destino_id)), isinstance(previa[2].get(origem_id), tuple))
            if cadastros.keys() != nomes.keys() or previa != (nomes, (tarefas, planos), cadastros):
                raise ValueError("As matérias ou os vínculos mudaram. Revise antes de confirmar.")

        if conexao.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='sessoes_estudo'"
        ).fetchone() and conexao.execute(
            "SELECT 1 FROM sessoes_estudo WHERE materia_id=? AND fim IS NULL LIMIT 1",
            (origem_id,),
        ).fetchone():
            raise ValueError("Há sessão sem término. Finalize a sessão ou revise o registro isolado.")

        if destino_id is None and (tarefas or planos):
            return False

        for tabela, ids in (("tarefas", tarefas), ("planejamentos", planos)):
            if ids:
                atualizacao = conexao.execute(
                    f"UPDATE {tabela} SET materia_id = ? WHERE materia_id = ?",
                    (destino_id, origem_id),
                )
                if atualizacao.rowcount != len(ids):
                    raise RuntimeError("A transferência ficou incompleta.")

        exclusao = conexao.execute("DELETE FROM materias WHERE id = ?", (origem_id,))
        if exclusao.rowcount != 1:
            raise RuntimeError("Não foi possível excluir a matéria de origem.")
        if destino_id is None:
            return True
        return {
            "origem_id": origem_id, "destino_id": destino_id,
            "tarefas_ids": list(tarefas),
            "planejamento_ids": list(planos),
            "tarefas_transferidas": len(tarefas),
            "planejamentos_transferidos": len(planos),
        }


def excluir_materia(id, *, previa=None):
    try:
        return _excluir(id, None, previa)
    except sqlite3.IntegrityError:
        return False


def transferir_vinculos_e_excluir_materia(origem_id, destino_id, *, previa=None):
    _validar_id(destino_id)
    return _excluir(origem_id, destino_id, previa)
