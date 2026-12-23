
from database.conexao import conectar


def criar_tabela_planejamentos():
    conexao = conectar()

    try:
        cursor = conexao.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS planejamentos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                titulo TEXT NOT NULL,
                materia_id INTEGER,
                data TEXT NOT NULL,
                hora_inicio TEXT NOT NULL,
                duracao INTEGER NOT NULL DEFAULT 60,
                descricao TEXT,

                FOREIGN KEY (materia_id)
                REFERENCES materias(id)
                ON DELETE SET NULL
            );
        """)

        conexao.commit()

    finally:
        conexao.close()


def cadastrar_planejamento(
    titulo,
    materia_id,
    data,
    hora_inicio,
    duracao,
    descricao=""
):
    criar_tabela_planejamentos()

    conexao = conectar()

    try:
        cursor = conexao.cursor()

        cursor.execute("""
            INSERT INTO planejamentos (
                titulo,
                materia_id,
                data,
                hora_inicio,
                duracao,
                descricao
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            titulo,
            materia_id,
            data,
            hora_inicio,
            duracao,
            descricao
        ))

        conexao.commit()

        return cursor.lastrowid

    finally:
        conexao.close()


def listar_planejamentos(data_inicio, data_fim):
    criar_tabela_planejamentos()

    conexao = conectar()

    try:
        cursor = conexao.cursor()

        cursor.execute("""
            SELECT
                p.id,
                p.titulo,
                p.materia_id,
                m.nome,
                p.data,
                p.hora_inicio,
                p.duracao,
                p.descricao
            FROM planejamentos p
            LEFT JOIN materias m
                ON p.materia_id = m.id
            WHERE p.data BETWEEN ? AND ?
            ORDER BY p.data, p.hora_inicio
        """, (data_inicio, data_fim))

        return cursor.fetchall()

    finally:
        conexao.close()


def excluir_planejamento(planejamento_id):
    conexao = conectar()

    try:
        cursor = conexao.cursor()

        cursor.execute("""
            DELETE FROM planejamentos
            WHERE id = ?
        """, (planejamento_id,))

        conexao.commit()

        return cursor.rowcount > 0

    finally:
        conexao.close()
