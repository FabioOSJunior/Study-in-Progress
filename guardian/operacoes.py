from database.conexao import conectar


def verificar_materia_cadastrada(nome, prioridade):

    conexao = conectar()

    try:
        cursor = conexao.cursor()

        cursor.execute("""
            SELECT id, nome, prioridade
            FROM materias
            WHERE nome = ? AND prioridade = ?;
        """, (nome, prioridade))

        materia = cursor.fetchone()

        if materia:

            return {
                "operacao": "Cadastro de matéria",
                "status": "confirmado",
                "registro_id": materia[0],
                "nome": materia[1],
                "prioridade": materia[2],
                "mensagem": "Matéria encontrada no banco de dados."
            }

        return {
            "operacao": "Cadastro de matéria",
            "status": "nao_confirmado",
            "mensagem": "Não foi possível confirmar o cadastro no banco."
        }

    except Exception as erro:

        return {
            "operacao": "Cadastro de matéria",
            "status": "erro",
            "mensagem": str(erro)
        }

    finally:
        conexao.close()

def verificar_materia_atualizada(id, nome, prioridade):

    conexao = conectar()

    try:
        cursor = conexao.cursor()

        cursor.execute("""
            SELECT id, nome, prioridade
            FROM materias
            WHERE id = ?;
        """, (id,))

        materia = cursor.fetchone()

        if materia is None:
            return {
                "operacao": "Atualização de matéria",
                "status": "nao_confirmado",
                "mensagem": "Matéria não encontrada no banco de dados."
            }

        if materia[1] == nome and materia[2] == prioridade:
            return {
                "operacao": "Atualização de matéria",
                "status": "confirmado",
                "registro_id": materia[0],
                "nome": materia[1],
                "prioridade": materia[2],
                "mensagem": "Atualização confirmada no banco de dados."
            }

        return {
            "operacao": "Atualização de matéria",
            "status": "nao_confirmado",
            "mensagem": "Os dados encontrados são diferentes dos dados esperados."
        }

    except Exception as erro:

        return {
            "operacao": "Atualização de matéria",
            "status": "erro",
            "mensagem": str(erro)
        }

    finally:
        conexao.close()

def verificar_materia_excluida(materia_id):

    conexao = conectar()

    try:
        cursor = conexao.cursor()

        cursor.execute("""
            SELECT id
            FROM materias
            WHERE id = ?;
        """, (materia_id,))

        materia = cursor.fetchone()

        if materia is None:

            return {
                "operacao": "Exclusão de matéria",
                "status": "confirmado",
                "registro_id": materia_id,
                "mensagem": "Exclusão confirmada no banco de dados."
            }

        return {
            "operacao": "Exclusão de matéria",
            "status": "nao_confirmado",
            "registro_id": materia_id,
            "mensagem": "A matéria ainda existe no banco de dados."
        }

    except Exception as erro:

        return {
            "operacao": "Exclusão de matéria",
            "status": "erro",
            "mensagem": str(erro)
        }

    finally:
        conexao.close()