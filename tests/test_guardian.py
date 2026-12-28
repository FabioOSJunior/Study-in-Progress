from contextlib import closing
from pathlib import Path
import sqlite3
import subprocess

import pytest

from database import conexao, planejamento, tarefas
from guardian import __main__, diagnostico, operacoes, relatorios
from modules.calendario import aviso_planejamento


@pytest.fixture(autouse=True)
def isolamento(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(conexao, "CAMINHO_BANCO", tmp_path / "teste.db")


@pytest.mark.parametrize("xml,codigo,esperado", [
    ("<testsuites/>", 0, "Nenhum teste coletado"),
    ('<testsuite tests="0"/>', 5, "Nenhum teste coletado"),
    ('<testsuite tests="1"/>', 2, "código 2"),
    pytest.param("<testsuite><testcase><skipped/></testcase></testsuite>", 0,
                 "Todos os testes foram ignorados", id="all-skipped"),
    ("<testsuite>", 0, "inconclusiva"),
    ('<testsuite tests="abc"/>', 0, "inconclusiva"),
    ('<testsuite tests="1" errors="-1"/>', 0, "inconclusiva"),
    ('<testsuite tests="1" time="NaN"/>', 0, "inconclusiva"),
    ("<outro/>", 0, "inconclusiva"),
    (None, 0, "não gerou XML"),
])
def test_execucao_inconclusiva(monkeypatch, capsys, xml, codigo, esperado):
    Path("reports").mkdir()
    destino = Path("reports/resultados.xml")
    anterior = '<testsuite tests="1"><testcase name="antigo"/></testsuite>'
    destino.write_text(anterior)

    def simular(comando):
        if xml:
            Path(comando[-1].split("=", 1)[1]).write_text(xml)
        return subprocess.CompletedProcess(comando, codigo)

    monkeypatch.setattr(__main__.subprocess, "run", simular)
    assert __main__.main() != 0
    assert "verificação aprovada" not in capsys.readouterr().out
    if xml is None or esperado == "inconclusiva":
        assert destino.read_text() == anterior
    else:
        assert destino.read_text() == xml
    if esperado == "Todos os testes foram ignorados":
        resumo = relatorios.ler_resultados(destino)
        assert resumo["aprovados"] == 0 and not resumo["sucesso"]
        assert resumo["ignorados"] == 1
    for nome in ("relatorio_tecnico", "relatorio_usuario", "diagnostico"):
        texto = Path(f"reports/{nome}.txt").read_text(encoding="utf-8")
        assert esperado in texto
        assert "Sistema funcionando normalmente" not in texto
        assert "STATUS GERAL: APROVADO" not in texto


def test_suites_aninhadas():
    xml = Path("casos.xml")
    xml.write_text("""
        <testsuites><testsuite tests="2" time="3">
            <testsuite tests="1" time="1"/>
            <testsuite tests="1" skipped="1" time="2"/>
        </testsuite></testsuites>""")
    assert relatorios.ler_resultados(xml) == {
        "total": 2, "aprovados": 1, "falhas": 0, "erros": 0,
        "ignorados": 1, "tempo": 3, "sucesso": True,
    }


def test_falha_e_erro_no_mesmo_caso():
    xml = Path("casos.xml")
    xml.write_text("""
        <testsuite><testcase name="salvar" file="agenda.py">
            <failure message="assert 1 == 2"/>
            <error type="builtins.KeyError">chave ausente</error>
        </testcase></testsuite>""")
    resumo = relatorios.ler_resultados(xml)
    assert not resumo["sucesso"]
    assert resumo["aprovados"] == 0
    dados = diagnostico.interpretar_diagnostico(diagnostico.analisar_falhas(xml))
    assert [item["tipo_erro"] for item in dados] == ["AssertionError", "KeyError"]
    diagnostico.gerar_relatorio_diagnostico(dados)
    texto = Path("reports/diagnostico.txt").read_text(encoding="utf-8")
    for trecho in ("Falha", "Erro", "salvar", "agenda.py", "chave ausente", "assert 1"):
        assert trecho in texto


def test_conexao_indisponivel(monkeypatch):
    def falhar():
        raise sqlite3.OperationalError("indisponível")

    monkeypatch.setattr(operacoes, "conectar", falhar)
    for verificar in (operacoes.verificar_materia_excluida,
                      operacoes.verificar_tarefa_excluida,
                      operacoes.verificar_planejamento_excluido):
        resultado = verificar(1)
        assert resultado["status"] == "erro"
        assert "indisponível" in resultado["mensagem"]


def test_materia_e_tarefa_com_campos_nulos(banco_teste):
    with closing(conexao.conectar(banco_teste)) as banco:
        banco.execute("INSERT INTO materias VALUES (1, 'Arte', NULL)")
        banco.commit()
    assert operacoes.verificar_materia_cadastrada("Arte", None)["registro_id"] == 1
    assert operacoes.verificar_materia_atualizada(1, "Outra", None)["status"] == "nao_confirmado"
    assert operacoes.verificar_materia_excluida(1)["status"] == "nao_confirmado"
    tarefas.cadastrar_tarefa(1, "Ler", None, None)
    assert operacoes.verificar_tarefa_cadastrada(1, "Ler", None, None)["registro_id"] == 1
    assert operacoes.verificar_tarefa_atualizada(1, "Ler", None, None, "Feita")["status"] == "nao_confirmado"
    tarefas.excluir_tarefa(1)
    assert operacoes.verificar_tarefa_excluida(1)["status"] == "confirmado"


def test_ciclo_planejamento(banco_teste):
    dados = ("Estudar", None, "2026-12-23", "09:00", 60)
    ident = planejamento.cadastrar_planejamento(*dados)
    confirmado = operacoes.verificar_planejamento_cadastrado(ident, *dados)
    assert aviso_planejamento("OK", confirmado) == ("success", "OK")
    novos = ("Revisar", None, "2026-12-24", "10:00", 30)
    assert planejamento.atualizar_planejamento(ident, *novos)
    divergente = operacoes.verificar_planejamento_atualizado(ident, *dados)
    assert aviso_planejamento("OK", divergente)[0] == "warning"
    assert operacoes.verificar_planejamento_atualizado(ident, *novos)["status"] == "confirmado"
    assert operacoes.verificar_planejamento_excluido(ident)["status"] == "nao_confirmado"
    assert planejamento.excluir_planejamento(ident)
    assert operacoes.verificar_planejamento_excluido(ident)["status"] == "confirmado"
