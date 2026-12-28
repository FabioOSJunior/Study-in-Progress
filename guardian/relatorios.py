from math import isfinite
from pathlib import Path
import xml.etree.ElementTree as ET


def _aprovado(dados):
    return (dados["total"] > 0 and dados["aprovados"] > 0
            and not dados["falhas"] and not dados["erros"]
            and dados.get("sucesso", True))


def ler_resultados(caminho_xml="reports/resultados.xml"):
    raiz = ET.parse(caminho_xml).getroot()
    if raiz.tag not in ("testsuite", "testsuites"):
        raise ValueError("Formato JUnit inválido.")

    total = falhas = erros = ignorados = tempo = 0
    for conjunto in raiz.iter("testsuite"):
        # Suítes agrupadoras já incluem os totais das filhas.
        casos = conjunto.findall("testcase")
        atributos = {} if conjunto.find("testsuite") is not None else conjunto.attrib

        def contar(campo, tag=None):
            declarado = int(atributos.get(campo, 0))
            if declarado < 0:
                raise ValueError(f"Contagem JUnit negativa: {campo}.")
            observado = len(casos) if tag is None else sum(
                caso.find(tag) is not None for caso in casos
            )
            return max(observado, declarado)

        total += contar("tests")
        falhas += contar("failures", "failure")
        erros += contar("errors", "error")
        ignorados += contar("skipped", "skipped")
        duracao = float(atributos.get("time", 0))
        if not isfinite(duracao) or duracao < 0:
            raise ValueError("Duração JUnit inválida.")
        tempo += duracao

    aprovados = max(0, total - falhas - erros - ignorados)

    resultados = {
        "total": total,
        "aprovados": aprovados,
        "falhas": falhas,
        "erros": erros,
        "ignorados": ignorados,
        "tempo": tempo,
    }
    resultados["sucesso"] = _aprovado(resultados)
    return resultados


def _gravar(nome, conteudo):
    pasta = Path("reports")
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / nome).write_text(conteudo, encoding="utf-8")


def gerar_relatorio_tecnico(resultados):

    conteudo = f"""
========================================
       STUDYFLOW GUARDIAN
          RELATÓRIO TÉCNICO
========================================

RESULTADOS DOS TESTES

Total de testes: {resultados['total']}
Aprovados: {resultados['aprovados']}
Falhas: {resultados['falhas']}
Erros: {resultados['erros']}
Ignorados: {resultados['ignorados']}

Tempo de execução: {resultados['tempo']} segundos

STATUS GERAL: {'APROVADO' if _aprovado(resultados) else 'REPROVADO'}
{resultados.get('motivo', 'Nenhum teste coletado.' if not resultados['total'] else '')}

========================================
"""

    _gravar("relatorio_tecnico.txt", conteudo)


def gerar_relatorio_usuario(resultados):

    status = "Sistema funcionando normalmente!" if _aprovado(resultados) else "Foram identificados problemas no sistema."
    if not resultados["total"]:
        status = "Nenhum teste coletado. Verificação inconclusiva."
    status = resultados.get("motivo", status)

    conteudo = f"""
========================================
             STUDYFLOW
        RELATÓRIO DO SISTEMA
========================================

{status}

Verificações realizadas: {resultados['total']}
Verificações aprovadas: {resultados['aprovados']}

========================================
"""

    _gravar("relatorio_usuario.txt", conteudo)


def executar_guardian(codigo_pytest=0, caminho_xml="reports/resultados.xml"):
    resultados = ler_resultados(caminho_xml)
    if resultados["total"] and resultados["ignorados"] == resultados["total"] and not (
        resultados["falhas"] or resultados["erros"]
    ):
        resultados["motivo"] = "Todos os testes foram ignorados. Verificação inconclusiva."
    if codigo_pytest:
        resultados["sucesso"] = False
        if resultados["aprovados"] and not (resultados["falhas"] or resultados["erros"]):
            resultados["motivo"] = f"Verificação interrompida pelo pytest (código {codigo_pytest})."
    gerar_relatorio_tecnico(resultados)
    gerar_relatorio_usuario(resultados)
    print(f"Testes analisados: {resultados['total']}")
    return resultados
