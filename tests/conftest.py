import pytest

from database.conexao import conectar


@pytest.fixture
def banco_teste(tmp_path):

    caminho_banco = tmp_path / "teste.db"

    conexao = conectar(caminho_banco)
    cursor = conexao.cursor()

    cursor.execute("""
        CREATE TABLE materias (
            id INTEGER PRIMARY KEY,
            nome TEXT NOT NULL,
            prioridade TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE tarefas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            materia_id INTEGER NOT NULL,
            titulo TEXT NOT NULL,
            descricao TEXT,
            prazo TEXT,
            status TEXT DEFAULT 'Pendente',
            FOREIGN KEY (materia_id) REFERENCES materias(id)
        )
    """)

    conexao.commit()
    conexao.close()

    return caminho_banco