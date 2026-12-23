
from datetime import date, time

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


def atualizar_planejamento(
    planejamento_id,
    titulo,
    materia_id,
    data,
    hora_inicio,
    duracao,
    descricao=""
):
    """Atualiza um planejamento existente sem alterar seu ID."""
    titulo = titulo.strip()
    if not titulo:
        raise ValueError("Informe o nome da atividade.")
    if isinstance(duracao, bool) or not isinstance(duracao, int) or duracao <= 0:
        raise ValueError("A duração deve ser um número inteiro positivo.")
    data = date.fromisoformat(data).isoformat()
    hora_inicio = time.fromisoformat(hora_inicio).strftime("%H:%M")
    criar_tabela_planejamentos()

    conexao = conectar()
    try:
        cursor = conexao.execute("""
            UPDATE planejamentos
            SET titulo = ?, materia_id = ?, data = ?,
                hora_inicio = ?, duracao = ?, descricao = ?
            WHERE id = ?
        """, (titulo, materia_id, data, hora_inicio, duracao,
              descricao, planejamento_id))
        conexao.commit()
        return cursor.rowcount > 0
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
