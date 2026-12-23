import xml.etree.ElementTree as ET
import re


BASE_CONHECIMENTO = {

    "AssertionError": {
        "explicacao": "O resultado obtido foi diferente do resultado esperado.",
        "recomendacao": "Verifique as condições e os valores utilizados na comparação."
    },

    "TypeError": {
        "explicacao": "Uma operação foi realizada com um tipo de dado incompatível.",
        "recomendacao": "Verifique os tipos de dados utilizados na operação."
    },

    "NameError": {
        "explicacao": "O Python encontrou uma variável ou função que não foi definida.",
        "recomendacao": "Verifique os nomes e as declarações das variáveis e funções."
    },

    "AttributeError": {
        "explicacao": "Foi tentado acessar um atributo ou método inexistente em um objeto.",
        "recomendacao": "Verifique o objeto e os atributos ou métodos utilizados."
    },

    "KeyError": {
        "explicacao": "Uma chave solicitada não foi encontrada em um dicionário.",
        "recomendacao": "Verifique se a chave existe antes de acessá-la."
    }
}


def analisar_falhas(caminho_xml="reports/resultados.xml"):

    # Abre o arquivo XML
    arvore = ET.parse(caminho_xml)

    raiz = arvore.getroot()

    # O JUnit XML pode ter um conjunto na raiz ou vários dentro de
    # <testsuites>.
    conjuntos = [raiz] if raiz.tag == "testsuite" else raiz.findall(".//testsuite")

    diagnosticos = []

    # Percorre cada teste individualmente
    for teste in (caso for conjunto in conjuntos for caso in conjunto.findall("testcase")):

        falha = teste.find("failure")
        erro = teste.find("error")

        if falha is not None:

            diagnosticos.append({
                "teste": teste.attrib.get("name"),
                "arquivo": teste.attrib.get("classname"),
                "tipo": "Falha",
                "mensagem": falha.attrib.get("message"),
                "detalhes": falha.text
            })

        elif erro is not None:

            diagnosticos.append({
                "teste": teste.attrib.get("name"),
                "arquivo": teste.attrib.get("classname"),
                "tipo": "Erro",
                "mensagem": erro.attrib.get("message"),
                "detalhes": erro.text
            })

    return diagnosticos


def interpretar_diagnostico(diagnosticos):

    resultados = []

    for diagnostico in diagnosticos:

        detalhes = diagnostico.get("detalhes") or ""

        excecao = re.search(r"\b\w+(?:Error|Exception)\b", detalhes)

        if excecao:

            tipo_erro = excecao.group()

        else:

            tipo_erro = "Erro desconhecido"

        conhecimento = BASE_CONHECIMENTO.get(tipo_erro)

        if conhecimento:

            explicacao = conhecimento["explicacao"]
            recomendacao = conhecimento["recomendacao"]

        else:

            explicacao = "O Guardian ainda não possui uma explicação para esse erro."
            recomendacao = "Analise os detalhes técnicos para identificar a causa."

        resultados.append({

            "teste": diagnostico.get("teste"),
            "arquivo": diagnostico.get("arquivo"),
            "tipo_erro": tipo_erro,
            "mensagem": diagnostico.get("mensagem"),
            "detalhes": diagnostico.get("detalhes"),
            "explicacao": explicacao,
            "recomendacao": recomendacao

        })

    return resultados


def gerar_relatorio_diagnostico(resultados):

    conteudo = """
========================================
        STUDYFLOW GUARDIAN
       RELATÓRIO DE DIAGNÓSTICO
========================================
"""

    if not resultados:

        conteudo += """
NENHUM PROBLEMA IDENTIFICADO!

Todos os testes analisados estão sem falhas.
"""

    else:

        for resultado in resultados:

            conteudo += f"""

TESTE: {resultado['teste']}

ARQUIVO: {resultado['arquivo']}

TIPO DE ERRO: {resultado['tipo_erro']}

MENSAGEM ORIGINAL:
{resultado['mensagem']}

EXPLICAÇÃO:
{resultado['explicacao']}

RECOMENDAÇÃO:
{resultado['recomendacao']}

DETALHES TÉCNICOS:
{resultado['detalhes']}

----------------------------------------
"""

    with open("reports/diagnostico.txt", "w", encoding="utf-8") as arquivo:

        arquivo.write(conteudo)
