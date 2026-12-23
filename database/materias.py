import sqlite3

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

        # Evita excluir uma matéria que ainda é usada por tarefas.
        cursor.execute("""
            SELECT COUNT(*)
            FROM tarefas
            WHERE materia_id = ?;
        """, (id,))
        if cursor.fetchone()[0] > 0:
            return False

        try:
            cursor.execute("""
                DELETE FROM materias
                WHERE id = ?;
            """, (id,))
            conexao.commit()
            return cursor.rowcount > 0
        except sqlite3.IntegrityError:
            # Proteção adicional para qualquer outra referência com FK restritiva.
            conexao.rollback()
            return False

    finally:
        conexao.close()

def contar_tarefas_materia(materia_id):
    """Retorna quantas tarefas ainda dependem da matéria."""
    conexao = conectar()

    try:
        cursor = conexao.cursor()
        cursor.execute("""
            SELECT COUNT(*)
            FROM tarefas
            WHERE materia_id = ?;
        """, (materia_id,))
        resultado = cursor.fetchone()
        return resultado[0] if resultado else 0
    finally:
        conexao.close()


# SIP_TRANSFERENCIA_MATERIAS_V1
def transferir_vinculos_e_excluir_materia(origem_id, destino_id):
    """Transfere tarefas e planejamentos e remove a origem numa única transação."""
    if (not isinstance(origem_id, int) or isinstance(origem_id, bool)
            or not isinstance(destino_id, int) or isinstance(destino_id, bool)
            or origem_id <= 0 or destino_id <= 0 or origem_id == destino_id):
        raise ValueError("Escolha duas matérias diferentes e válidas.")

    conexao = conectar()
    try:
        conexao.execute("BEGIN IMMEDIATE")
        presentes = {linha[0] for linha in conexao.execute(
            "SELECT id FROM materias WHERE id IN (?, ?)", (origem_id, destino_id)
        )}
        if origem_id not in presentes or destino_id not in presentes:
            raise ValueError("A matéria de origem ou destino não existe mais.")

        tarefas_ids = [r[0] for r in conexao.execute(
            "SELECT id FROM tarefas WHERE materia_id = ?", (origem_id,)
        )]
        existe_planejamento = conexao.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='planejamentos'"
        ).fetchone() is not None
        planejamento_ids = ([r[0] for r in conexao.execute(
            "SELECT id FROM planejamentos WHERE materia_id = ?", (origem_id,)
        )] if existe_planejamento else [])

        conexao.execute(
            "UPDATE tarefas SET materia_id = ? WHERE materia_id = ?",
            (destino_id, origem_id),
        )
        if existe_planejamento:
            conexao.execute(
                "UPDATE planejamentos SET materia_id = ? WHERE materia_id = ?",
                (destino_id, origem_id),
            )
        exclusao = conexao.execute(
            "DELETE FROM materias WHERE id = ?", (origem_id,)
        )
        if exclusao.rowcount != 1:
            raise RuntimeError("Não foi possível excluir a matéria de origem.")
        conexao.commit()
        return {
            "origem_id": origem_id, "destino_id": destino_id,
            "tarefas_ids": tarefas_ids,
            "planejamento_ids": planejamento_ids,
            "tarefas_transferidas": len(tarefas_ids),
            "planejamentos_transferidos": len(planejamento_ids),
        }
    except Exception:
        conexao.rollback()
        raise
    finally:
        conexao.close()
