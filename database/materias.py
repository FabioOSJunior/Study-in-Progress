from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import NamedTemporaryFile

from database.conexao import conectar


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
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='materia_cadastros'"
        ).fetchone()
        if existe and conexao.execute("""
            SELECT count(*) FROM sqlite_master WHERE type='trigger' AND tbl_name='materias'
            AND name IN ('materia_novo_cadastro', 'materia_fim_cadastro')
        """).fetchone()[0] != 2:
            raise RuntimeError("Gatilhos de identidade incompletos. Revise o banco antes de continuar.")
        return existe

    if instalada():
        return None
    with conexao:
        conexao.execute("BEGIN IMMEDIATE")
        if instalada():
            return None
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
        conexao.execute("""
            CREATE TRIGGER materia_novo_cadastro AFTER INSERT ON materias
            BEGIN
                INSERT INTO materia_cadastros(materia_id) VALUES (NEW.id);
            END
        """)
        conexao.execute("""
            CREATE TRIGGER materia_fim_cadastro AFTER DELETE ON materias
            BEGIN
                DELETE FROM materia_cadastros WHERE materia_id = OLD.id;
            END
        """)
        if conexao.execute("PRAGMA foreign_key_check").fetchone():
            raise RuntimeError("Há vínculos inválidos. Migração cancelada.")
    return backup


def listar_para_exclusao():
    with closing(conectar()) as conexao:
        migrar_identidades(conexao)
        linhas = conexao.execute("""
            SELECT m.id, m.nome, m.prioridade, c.cadastro
            FROM materias m LEFT JOIN materia_cadastros c ON c.materia_id = m.id
            ORDER BY m.id
        """).fetchall()
        if any(cadastro is None for _, _, _, cadastro in linhas):
            raise RuntimeError("Cadastro sem identidade.")
        return [linha[:3] for linha in linhas], {r[0]: r[3] for r in linhas}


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

def atualizar_materia(id, nome, prioridade):

    conexao = conectar()

    try:
        cursor = conexao.cursor()

        cursor.execute("""
            UPDATE materias
            SET nome = ?, prioridade = ?
            WHERE id = ?;
        """, (nome, prioridade, id))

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
        if previa is not None:
            cadastros = dict(conexao.execute("""
                SELECT materia_id, cadastro FROM materia_cadastros
                WHERE materia_id IN (?, ?)
            """, (origem_id, destino_id)))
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
