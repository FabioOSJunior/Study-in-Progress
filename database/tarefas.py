from database.conexao import conectar


def cadastrar_tarefa(materia_id, titulo, descricao, prazo):

    conexao = conectar()
    cursor = conexao.cursor()

    cursor.execute("""
        INSERT INTO tarefas (materia_id, titulo, descricao, prazo)
        VALUES (?, ?, ?, ?)
    """, (materia_id, titulo, descricao, prazo))

    conexao.commit()
    conexao.close()

    return True


def listar_tarefas():

    conexao = conectar()
    cursor = conexao.cursor()

    cursor.execute("""
        SELECT
            tarefas.id,
            materias.nome,
            tarefas.titulo,
            tarefas.descricao,
            tarefas.prazo,
            tarefas.status
        FROM tarefas
        INNER JOIN materias
        ON tarefas.materia_id = materias.id
        ORDER BY tarefas.id DESC
    """)

    tarefas = cursor.fetchall()

    conexao.close()

    return tarefas


def atualizar_tarefa(id, titulo, descricao, prazo, status):

    conexao = conectar()
    cursor = conexao.cursor()

    cursor.execute("""
        UPDATE tarefas
        SET titulo = ?, descricao = ?, prazo = ?, status = ?
        WHERE id = ?
    """, (titulo, descricao, prazo, status, id))

    conexao.commit()
    sucesso = cursor.rowcount > 0
    conexao.close()

    return sucesso


def excluir_tarefa(id):

    conexao = conectar()
    cursor = conexao.cursor()

    cursor.execute("""
        DELETE FROM tarefas
        WHERE id = ?
    """, (id,))

    conexao.commit()
    sucesso = cursor.rowcount > 0
    conexao.close()

    return sucesso

# Teste de monitoramento do Guardian
#testando
#teste