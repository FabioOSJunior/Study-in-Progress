from database.conexao import conectar
from database import tarefas


def test_cadastrar_tarefa(banco_teste, monkeypatch):

    # Direciona o módulo para o banco temporário
    monkeypatch.setattr(
        tarefas,
        "conectar",
        lambda: conectar(banco_teste)
    )

    # Cria uma matéria para vincular à tarefa
    conexao = conectar(banco_teste)

    conexao.execute("""
        INSERT INTO materias (nome, prioridade)
        VALUES ('Python', 'Alta')
    """)

    conexao.commit()
    conexao.close()

    # Executa o cadastro
    resultado = tarefas.cadastrar_tarefa(
        1,
        "Estudar funções em Python",
        "Praticar funções",
        "2026-12-20"
    )

    # Verifica se o cadastro funcionou
    assert resultado is True

    # Confere se a tarefa realmente foi salva
    conexao = conectar(banco_teste)

    tarefa = conexao.execute("""
        SELECT titulo, status
        FROM tarefas
        WHERE id = 1
    """).fetchone()

    conexao.close()

    assert tarefa == (
        "Estudar funções em Python",
        "Pendente"
    )

def test_listar_tarefas(banco_teste, monkeypatch):

    # Direciona a conexão para o banco temporário
    monkeypatch.setattr(
        tarefas,
        "conectar",
        lambda: conectar(banco_teste)
    )

    # Cria uma matéria
    conexao = conectar(banco_teste)

    conexao.execute("""
        INSERT INTO materias (nome, prioridade)
        VALUES ('Python', 'Alta')
    """)

    conexao.commit()
    conexao.close()

    # Cadastra uma tarefa
    tarefas.cadastrar_tarefa(
        1,
        "Estudar listas",
        "Praticar listas em Python",
        "2026-12-20"
    )

    # Executa a listagem
    resultado = tarefas.listar_tarefas()

    # Verifica o resultado
    assert len(resultado) == 1

    assert resultado[0][1] == "Python"
    assert resultado[0][2] == "Estudar listas"
    assert resultado[0][5] == "Pendente"

def test_atualizar_tarefa(banco_teste, monkeypatch):

    # Direciona a conexão para o banco temporário
    monkeypatch.setattr(
        tarefas,
        "conectar",
        lambda: conectar(banco_teste)
    )

    # Cria uma matéria
    conexao = conectar(banco_teste)

    conexao.execute("""
        INSERT INTO materias (nome, prioridade)
        VALUES ('Python', 'Alta')
    """)

    conexao.commit()
    conexao.close()

    # Cadastra uma tarefa
    tarefas.cadastrar_tarefa(
        1,
        "Estudar Python",
        "Estudar fundamentos",
        "2026-12-20"
    )

    # Atualiza a tarefa
    resultado = tarefas.atualizar_tarefa(
        1,
        "Estudar funções",
        "Praticar funções em Python",
        "2026-12-25",
        "Concluída"
    )

    # Verifica se a atualização funcionou
    assert resultado is True

    # Consulta os dados atualizados
    conexao = conectar(banco_teste)

    tarefa = conexao.execute("""
        SELECT titulo, descricao, prazo, status
        FROM tarefas
        WHERE id = 1
    """).fetchone()

    conexao.close()

    assert tarefa == (
        "Estudar funções",
        "Praticar funções em Python",
        "2026-12-25",
        "Concluída"
    )

def test_excluir_tarefa(banco_teste, monkeypatch):

    # Direciona a conexão para o banco temporário
    monkeypatch.setattr(
        tarefas,
        "conectar",
        lambda: conectar(banco_teste)
    )

    # Cria uma matéria
    conexao = conectar(banco_teste)

    conexao.execute("""
        INSERT INTO materias (nome, prioridade)
        VALUES ('Python', 'Alta')
    """)

    conexao.commit()
    conexao.close()

    # Cadastra uma tarefa
    tarefas.cadastrar_tarefa(
        1,
        "Estudar listas",
        "Praticar listas em Python",
        "2026-12-20"
    )

    # Executa a exclusão
    resultado = tarefas.excluir_tarefa(1)

    # Verifica se a exclusão foi realizada
    assert resultado is True

    # Confirma que a tarefa não existe mais
    conexao = conectar(banco_teste)

    tarefa = conexao.execute("""
        SELECT * FROM tarefas
        WHERE id = 1
    """).fetchone()

    conexao.close()

    assert tarefa is None