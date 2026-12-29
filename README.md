# 📚 Study in Progress

**Organize seus estudos. Acompanhe seu progresso. Evolua todos os dias.**

O **Study in Progress** é uma aplicação de produtividade acadêmica desenvolvida em Python, com interface web em Streamlit e armazenamento local em SQLite.

O projeto reúne gerenciamento de matérias, tarefas, planejamento semanal e sessões de estudo em um ambiente moderno, minimalista e focado em produtividade.

Além das funcionalidades principais, conta com o **Guardian**, um módulo próprio de verificação de operações e integridade dos dados.

![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-1.68-FF4B4B?logo=streamlit&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-Database-003B57?logo=sqlite&logoColor=white)
![Pytest](https://img.shields.io/badge/Tests-Pytest-0A9EDC?logo=pytest&logoColor=white)
![Version](https://img.shields.io/badge/Version-1.0-8B5CF6)

## ✨ Funcionalidades

### 📊 Dashboard

- Indicadores de desempenho e produtividade.
- Visualização do progresso das tarefas.
- Cadastro rápido de matérias e tarefas.
- Calendário semanal e planejamento diário.
- Acompanhamento do tempo de estudo.
- Atalhos para iniciar ou retomar sessões.

### 📖 Matérias e tarefas

- Cadastro, edição e exclusão de matérias.
- Definição de prioridade por matéria.
- Criação de tarefas vinculadas às matérias.
- Controle de prazos e status.
- Conclusão de tarefas diretamente no Dashboard.
- Identificação de atividades atrasadas.

### 📅 Calendário e planejamento

- Navegação entre semanas.
- Organização das atividades por dia.
- Cadastro, edição e exclusão de planejamentos.
- Definição de horários, duração e matérias.
- Acompanhamento das atividades programadas.

### ⏱️ Sessões de estudo

- Cronômetro persistente.
- Início, pausa, retomada e finalização de sessões.
- Histórico de sessões concluídas.
- Indicadores diários e dos últimos sete dias.
- Registro do tempo dedicado a cada matéria.

### 🛡️ Guardian

O **Guardian** é um componente desenvolvido para ajudar a verificar a consistência das operações realizadas pelo aplicativo.

Suas responsabilidades incluem:

- Conferência de registros persistidos.
- Verificação de operações de matérias, tarefas e planejamentos.
- Validação de sessões de estudo.
- Identificação de inconsistências.
- Apoio à execução de testes automatizados e diagnósticos.

## 🖥️ Interface

A aplicação utiliza uma identidade visual **Dark Premium**, com foco em organização, legibilidade e navegação simples.

*Capturas de tela reais do Dashboard, calendário e sessões serão adicionadas em uma próxima atualização da documentação.*

## 🛠️ Tecnologias

| Tecnologia | Finalidade |
|---|---|
| Python | Desenvolvimento da aplicação |
| Streamlit | Interface web |
| SQLite | Banco de dados local |
| Pandas | Manipulação de dados |
| Pytest | Testes automatizados |
| Watchdog | Monitoramento de alterações |
| CSS | Personalização visual |
| Git e GitHub | Versionamento e hospedagem do código |

## 🏗️ Arquitetura

```text
Study-in-Progress/
├── app.py
├── database/
│   ├── conexao.py
│   ├── materias.py
│   ├── tarefas.py
│   ├── planejamento.py
│   └── sessoes.py
├── modules/
│   ├── dashboard.py
│   ├── calendario.py
│   ├── materias.py
│   ├── tarefas.py
│   └── sessoes.py
├── guardian/
│   ├── operacoes.py
│   ├── diagnostico.py
│   ├── relatorios.py
│   └── monitor.py
├── tests/
├── assets/
├── .streamlit/
└── requirements.txt
```

A aplicação segue uma organização modular, separando interface, persistência de dados, verificações e testes.

## 🚀 Executando localmente

### Pré-requisitos

- Python 3.14
- Git
- Windows com PowerShell para os comandos abaixo

### 1. Clonar o repositório

```powershell
git clone https://github.com/FabioOSJunior/Study-in-Progress.git
cd Study-in-Progress
```

### 2. Criar e ativar o ambiente virtual

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3. Instalar as dependências

```powershell
python -m pip install -r requirements.txt
```

### 4. Inicializar o banco de dados

```powershell
python -m database.criar_tabelas
```

As estruturas complementares de identidade, planejamento e sessões também precisam ser inicializadas. A automatização dessa etapa está prevista como melhoria de instalação.

### 5. Executar a aplicação

```powershell
python -m streamlit run app.py
```

Abra o endereço informado pelo Streamlit, normalmente:

`http://localhost:8501`

## 🧪 Testes

O projeto utiliza Pytest para validar regras de negócio, operações de persistência e cenários de regressão.

```powershell
python -m pytest -q
```

Para executar o Guardian:

```powershell
python -m guardian
```

## 🔐 Persistência e integridade

Os dados são armazenados em um banco SQLite local.

A aplicação implementa validações de integridade, proteção de identidade de registros, verificações transacionais e conferência de sessões de estudo.

**Importante:** a V1.0 é destinada à execução local. Uma futura versão online precisará de armazenamento persistente adequado e isolamento dos dados entre usuários.

## 🗺️ Próximos passos

- Automatizar a inicialização do banco de dados.
- Refinar a experiência de instalação.
- Adicionar capturas de tela e demonstrações.
- Preparar uma versão beta acessível pelo navegador.
- Avaliar autenticação e persistência de dados na nuvem.

## 👨‍💻 Desenvolvedor

Projeto desenvolvido por **Fábio Oliveira**, estudante de Sistemas de Informação, como aplicação prática de conhecimentos em desenvolvimento de software, banco de dados, testes automatizados e controle de versão.

**GitHub:** [FabioOSJunior](https://github.com/FabioOSJunior)

---

**Study in Progress — Transformando organização em progresso.** 💜