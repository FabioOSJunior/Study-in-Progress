import xml.etree.ElementTree as ET


def ler_resultados(caminho_xml="reports/resultados.xml"):

    # Abre e interpreta o arquivo XML
    arvore = ET.parse(caminho_xml)

    raiz = arvore.getroot()

    # Localiza os resultados dos testes
    conjunto = raiz.find("testsuite")

    # Captura os resultados gerais
    total = int(conjunto.attrib.get("tests", 0))
    falhas = int(conjunto.attrib.get("failures", 0))
    erros = int(conjunto.attrib.get("errors", 0))
    ignorados = int(conjunto.attrib.get("skipped", 0))
    tempo = float(conjunto.attrib.get("time", 0))

    # Calcula os testes aprovados
    aprovados = total - falhas - erros - ignorados

    return {
        "total": total,
        "aprovados": aprovados,
        "falhas": falhas,
        "erros": erros,
        "ignorados": ignorados,
        "tempo": tempo
    }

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

STATUS GERAL: {'APROVADO' if resultados['falhas'] == 0 and resultados['erros'] == 0 else 'REPROVADO'}

========================================
"""

    with open("reports/relatorio_tecnico.txt", "w", encoding="utf-8") as arquivo:
        arquivo.write(conteudo)


def gerar_relatorio_usuario(resultados):

    sucesso = resultados['falhas'] == 0 and resultados['erros'] == 0

    status = "Sistema funcionando normalmente!" if sucesso else "Foram identificados problemas no sistema."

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

    with open("reports/relatorio_usuario.txt", "w", encoding="utf-8") as arquivo:
        arquivo.write(conteudo)

def executar_guardian():

    # Lê os resultados do Pytest
    resultados = ler_resultados()

    # Gera os dois relatórios
    gerar_relatorio_tecnico(resultados)
    gerar_relatorio_usuario(resultados)

    print("\nStudyFlow Guardian executado!")
    print(f"Testes analisados: {resultados['total']}")
    print("Relatórios gerados com sucesso!")