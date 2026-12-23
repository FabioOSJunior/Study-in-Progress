import xml.etree.ElementTree as ET


def ler_resultados(caminho_xml="reports/resultados.xml"):

    # Abre e interpreta o arquivo XML
    arvore = ET.parse(caminho_xml)

    raiz = arvore.getroot()

    # Pytest pode gravar um <testsuite> ou um <testsuites> com vários
    # conjuntos, dependendo da versão e dos plugins instalados.
    conjuntos = [raiz] if raiz.tag == "testsuite" else raiz.findall("testsuite")
    if not conjuntos and raiz.tag == "testsuites":
        conjuntos = raiz.findall(".//testsuite")

    total = sum(int(item.attrib.get("tests", 0)) for item in conjuntos)
    falhas = sum(int(item.attrib.get("failures", 0)) for item in conjuntos)
    erros = sum(int(item.attrib.get("errors", 0)) for item in conjuntos)
    ignorados = sum(int(item.attrib.get("skipped", 0)) for item in conjuntos)
    tempo = sum(float(item.attrib.get("time", 0)) for item in conjuntos)

    # Calcula os testes aprovados
    aprovados = total - falhas - erros - ignorados

    return {
        "total": total,
        "aprovados": aprovados,
        "falhas": falhas,
        "erros": erros,
        "ignorados": ignorados,
        "tempo": tempo,
        "sucesso": falhas == 0 and erros == 0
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

STATUS GERAL: {'APROVADO' if resultados.get('sucesso', resultados['falhas'] == 0 and resultados['erros'] == 0) else 'REPROVADO'}

========================================
"""

    with open("reports/relatorio_tecnico.txt", "w", encoding="utf-8") as arquivo:
        arquivo.write(conteudo)


def gerar_relatorio_usuario(resultados):

    sucesso = resultados.get(
        'sucesso', resultados['falhas'] == 0 and resultados['erros'] == 0
    )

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
