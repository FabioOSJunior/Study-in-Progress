"""Compatibilidade com 0247220 até a integração da v3.2."""
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import NamedTemporaryFile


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
        return conexao.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='materia_cadastros'"
        ).fetchone()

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
