
from contextlib import closing
import sqlite3

from database.conexao import conectar
from database.sessoes import trechos_coerentes


def verificar_sessao(acao, sessao_id, versao, materia_id=None, esperado=None):
    """Confere a versão e o estado persistidos em uma conexão independente."""
    estados = {
        "Iniciar": (False, True, 0),
        "Pausar": (False, False, 0),
        "Continuar": (False, True, 0),
        "Finalizar": (True, False, 0),
        "Isolar": (False, None, 1),
        "Isolar histórico": (True, None, 1),
    }
    fim, ativa, isolada = estados[acao]
    resultado = {"operacao": acao, "registro_id": sessao_id, "status": "nao_confirmado"}
    try:
        with closing(conectar()) as db:
            db.row_factory = sqlite3.Row
            db.execute("BEGIN")
            linha = db.execute("""
                SELECT *
                FROM sessoes_estudo WHERE id=? AND versao=?
            """, (sessao_id, versao)).fetchone()
            if (not linha or (linha["fim"] is not None) != fim
                    or linha["isolada"] != isolada
                    or (ativa is not None and (linha["retomada"] is not None) != ativa)
                    or (materia_id is not None and linha["materia_id"] != materia_id)):
                return resultado
            if (type(versao) is not int
                    or (acao == "Iniciar" and (versao != 0 or linha["retomada"] != linha["inicio"]))
                    or (acao == "Continuar" and (versao < 2 or versao % 2))
                    or (acao == "Pausar" and versao % 2 != 1)
                    or (acao == "Finalizar" and versao < 1)
                    or (esperado is not None and dict(linha) != esperado)
                    or not trechos_coerentes(db, linha)):
                resultado["motivo"] = "Trechos ou duração incompatíveis com a sessão."
                return resultado
            resultado["status"] = "confirmado"
    except sqlite3.Error:
        resultado["status"] = "erro"
        return resultado
    return resultado


# ==========================================
# VERIFICAÇÕES DE MATÉRIAS
# ==========================================

def verificar_materia_cadastrada(nome, prioridade):
    conexao = None
    try:
        conexao = conectar()
        cursor = conexao.cursor()
        cursor.execute("""
            SELECT id, nome, prioridade
            FROM materias
            WHERE nome = ? AND prioridade IS ? ORDER BY id DESC LIMIT 1;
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
            "mensagem": "Não foi possível confirmar o cadastro."
        }

    except Exception as erro:
        return {
            "operacao": "Cadastro de matéria",
            "status": "erro",
            "mensagem": str(erro)
        }

    finally:
        if conexao is not None:
            conexao.close()


def verificar_materia_atualizada(materia_id, nome, prioridade):
    conexao = None
    try:
        conexao = conectar()
        cursor = conexao.cursor()
        cursor.execute("""
            SELECT id, nome, prioridade
            FROM materias
            WHERE id = ?;
        """, (materia_id,))

        materia = cursor.fetchone()

        if materia is None:
            return {
                "operacao": "Atualização de matéria",
                "status": "nao_confirmado",
                "mensagem": "Matéria não encontrada."
            }

        if materia[1] == nome and materia[2] == prioridade:
            return {
                "operacao": "Atualização de matéria",
                "status": "confirmado",
                "registro_id": materia[0],
                "nome": materia[1],
                "prioridade": materia[2],
                "mensagem": "Atualização confirmada no banco."
            }

        return {
            "operacao": "Atualização de matéria",
            "status": "nao_confirmado",
            "mensagem": "Os dados encontrados são diferentes dos esperados."
        }

    except Exception as erro:
        return {
            "operacao": "Atualização de matéria",
            "status": "erro",
            "mensagem": str(erro)
        }

    finally:
        if conexao is not None:
            conexao.close()


def verificar_materia_excluida(materia_id):
    conexao = None
    try:
        conexao = conectar()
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
                "mensagem": "Exclusão confirmada no banco."
            }

        return {
            "operacao": "Exclusão de matéria",
            "status": "nao_confirmado",
            "registro_id": materia_id,
            "mensagem": "A matéria ainda existe no banco."
        }

    except Exception as erro:
        return {
            "operacao": "Exclusão de matéria",
            "status": "erro",
            "mensagem": str(erro)
        }

    finally:
        if conexao is not None:
            conexao.close()


# ==========================================
# VERIFICAÇÕES DE TAREFAS
# ==========================================

def verificar_tarefa_cadastrada(
    materia_id, titulo, descricao, prazo
):
    conexao = None
    try:
        conexao = conectar()
        cursor = conexao.cursor()
        cursor.execute("""
            SELECT id, materia_id, titulo, descricao, prazo, status
            FROM tarefas
            WHERE materia_id = ?
              AND titulo = ?
              AND descricao IS ?
              AND prazo IS ?
              AND status = 'Pendente'
            ORDER BY id DESC
            LIMIT 1;
        """, (materia_id, titulo, descricao, prazo))

        tarefa = cursor.fetchone()

        if tarefa:
            return {
                "operacao": "Cadastro de tarefa",
                "status": "confirmado",
                "registro_id": tarefa[0],
                "titulo": tarefa[2],
                "mensagem": "Tarefa encontrada no banco de dados."
            }

        return {
            "operacao": "Cadastro de tarefa",
            "status": "nao_confirmado",
            "mensagem": "Não foi possível confirmar o cadastro."
        }

    except Exception as erro:
        return {
            "operacao": "Cadastro de tarefa",
            "status": "erro",
            "mensagem": str(erro)
        }

    finally:
        if conexao is not None:
            conexao.close()


def verificar_tarefa_atualizada(
    tarefa_id, titulo, descricao, prazo, status
):
    conexao = None
    try:
        conexao = conectar()
        cursor = conexao.cursor()
        cursor.execute("""
            SELECT id, titulo, descricao, prazo, status
            FROM tarefas
            WHERE id = ?;
        """, (tarefa_id,))

        tarefa = cursor.fetchone()

        if tarefa is None:
            return {
                "operacao": "Atualização de tarefa",
                "status": "nao_confirmado",
                "mensagem": "Tarefa não encontrada no banco."
            }

        dados_esperados = (titulo, descricao, prazo, status)
        dados_encontrados = tuple(tarefa[1:])

        if dados_encontrados == dados_esperados:
            return {
                "operacao": "Atualização de tarefa",
                "status": "confirmado",
                "registro_id": tarefa[0],
                "titulo": tarefa[1],
                "mensagem": "Atualização confirmada no banco."
            }

        return {
            "operacao": "Atualização de tarefa",
            "status": "nao_confirmado",
            "mensagem": "Os dados encontrados são diferentes dos esperados."
        }

    except Exception as erro:
        return {
            "operacao": "Atualização de tarefa",
            "status": "erro",
            "mensagem": str(erro)
        }

    finally:
        if conexao is not None:
            conexao.close()


def verificar_tarefa_excluida(tarefa_id):
    conexao = None
    try:
        conexao = conectar()
        cursor = conexao.cursor()
        cursor.execute("""
            SELECT id
            FROM tarefas
            WHERE id = ?;
        """, (tarefa_id,))

        tarefa = cursor.fetchone()

        if tarefa is None:
            return {
                "operacao": "Exclusão de tarefa",
                "status": "confirmado",
                "registro_id": tarefa_id,
                "mensagem": "Exclusão confirmada no banco."
            }

        return {
            "operacao": "Exclusão de tarefa",
            "status": "nao_confirmado",
            "registro_id": tarefa_id,
            "mensagem": "A tarefa ainda existe no banco."
        }

    except Exception as erro:
        return {
            "operacao": "Exclusão de tarefa",
            "status": "erro",
            "mensagem": str(erro)
        }

    finally:
        if conexao is not None:
            conexao.close()


# SIP_TRANSFERENCIA_MATERIAS_V1
def verificar_transferencia_materia(resultado):
    """Confirma que os IDs transferidos apontam ao destino e a origem sumiu."""
    conexao = None
    try:
        origem = resultado["origem_id"]
        destino = resultado["destino_id"]
        conexao = conectar()
        if conexao.execute("SELECT 1 FROM materias WHERE id = ?", (origem,)).fetchone():
            return {"status": "nao_confirmado", "mensagem": "A matéria original ainda existe."}
        if not conexao.execute("SELECT 1 FROM materias WHERE id = ?", (destino,)).fetchone():
            return {"status": "nao_confirmado", "mensagem": "A matéria de destino não foi encontrada."}
        for tarefa_id in resultado["tarefas_ids"]:
            linha = conexao.execute(
                "SELECT materia_id FROM tarefas WHERE id = ?", (tarefa_id,)
            ).fetchone()
            if linha != (destino,):
                return {"status": "nao_confirmado", "mensagem": f"Tarefa {tarefa_id} não foi transferida corretamente."}
        for planejamento_id in resultado["planejamento_ids"]:
            linha = conexao.execute(
                "SELECT materia_id FROM planejamentos WHERE id = ?", (planejamento_id,)
            ).fetchone()
            if linha != (destino,):
                return {"status": "nao_confirmado", "mensagem": f"Planejamento {planejamento_id} não foi transferido corretamente."}
        return {"status": "confirmado", "mensagem": "Transferência e exclusão confirmadas pelo Guardian."}
    except Exception as erro:
        return {"status": "erro", "mensagem": str(erro)}
    finally:
        if conexao is not None:
            conexao.close()


def _verificar_planejamento(operacao, planejamento_id, esperado):
    conexao = None
    try:
        conexao = conectar()
        linha = conexao.execute("""
            SELECT titulo, materia_id, data, hora_inicio, duracao, descricao
            FROM planejamentos WHERE id = ?
        """, (planejamento_id,)).fetchone()
        confirmado = linha == esperado
        return {
            "operacao": operacao,
            "registro_id": planejamento_id,
            "status": "confirmado" if confirmado else "nao_confirmado",
            "mensagem": "Operação confirmada." if confirmado else
                        "O planejamento não corresponde ao estado esperado."
        }
    except Exception as erro:
        return {"operacao": operacao, "status": "erro", "mensagem": str(erro)}
    finally:
        if conexao is not None:
            conexao.close()


def verificar_planejamento_cadastrado(
    planejamento_id, titulo, materia_id, data, hora_inicio, duracao, descricao=""
):
    return _verificar_planejamento(
        "Cadastro de planejamento", planejamento_id,
        (titulo, materia_id, data, hora_inicio, duracao, descricao)
    )


def verificar_planejamento_atualizado(
    planejamento_id, titulo, materia_id, data, hora_inicio, duracao, descricao=""
):
    return _verificar_planejamento(
        "Atualização de planejamento", planejamento_id,
        (titulo.strip(), materia_id, data, hora_inicio, duracao, descricao)
    )


def verificar_planejamento_excluido(planejamento_id):
    return _verificar_planejamento("Exclusão de planejamento", planejamento_id, None)
