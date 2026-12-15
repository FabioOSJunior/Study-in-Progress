import sqlite3
from pathlib import Path

CAMINHO_BANCO = Path(__file__).resolve().parent / "study_progress.db"


def conectar(caminho_banco=None):

    banco = caminho_banco or CAMINHO_BANCO

    conexao = sqlite3.connect(banco)

    conexao.execute("PRAGMA foreign_keys = ON")

    return conexao


