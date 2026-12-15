from database.conexao import conectar

conexao = conectar()
cursor = conexao.cursor()

# Tabela de matérias
cursor.execute("""
CREATE TABLE IF NOT EXISTS materias (
    id INTEGER PRIMARY KEY,
    nome TEXT NOT NULL,
    prioridade TEXT
);
""")

# Tabela de tarefas
cursor.execute("""
CREATE TABLE IF NOT EXISTS tarefas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    materia_id INTEGER NOT NULL,
    titulo TEXT NOT NULL,
    descricao TEXT,
    prazo TEXT,
    status TEXT DEFAULT 'Pendente',

    FOREIGN KEY (materia_id)
    REFERENCES materias(id)
);
""")

conexao.commit()
conexao.close()

print("Tabelas criadas com sucesso!")