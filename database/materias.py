from database.conexao import conectar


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

def excluir_materia(id):

    conexao = conectar()

    try:
        cursor = conexao.cursor()

        cursor.execute("""
            DELETE FROM materias
            WHERE id = ?;
        """, (id,))

        conexao.commit()

        return cursor.rowcount > 0

    finally:
        conexao.close()