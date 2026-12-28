import xml.etree.ElementTree as ET
import re

from guardian.relatorios import _gravar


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

    raiz = ET.parse(caminho_xml).getroot()
    diagnosticos = []
    for teste in raiz.iter("testcase"):
        for evento in teste:
            if evento.tag not in ("failure", "error"):
                continue
            detalhes = (evento.text or "").strip()
            diagnosticos.append({
                "teste": teste.get("name") or "Teste sem nome",
                "arquivo": teste.get("file") or teste.get("classname") or "Não informado",
                "tipo": "Falha" if evento.tag == "failure" else "Erro",
                "excecao": evento.get("type"),
                "mensagem": evento.get("message") or (detalhes.splitlines() or ["Sem mensagem"])[-1],
                "detalhes": detalhes or "Sem detalhes técnicos."
            })
    return diagnosticos


def interpretar_diagnostico(diagnosticos):

    resultados = []

    for diagnostico in diagnosticos:

        detalhes = diagnostico.get("detalhes") or ""

        mensagem = diagnostico.get("mensagem") or ""
        tipo_erro = diagnostico.get("excecao")
        if tipo_erro:
            tipo_erro = tipo_erro.rsplit(".", 1)[-1]
        else:
            nomes = re.findall(r"\b\w+(?:Error|Exception)\b", mensagem + "\n" + detalhes)
            if nomes:
                tipo_erro = nomes[-1]
            elif mensagem.lstrip().startswith("assert "):
                tipo_erro = "AssertionError"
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

            "tipo": diagnostico.get("tipo", "Erro"),
            "teste": diagnostico.get("teste"),
            "arquivo": diagnostico.get("arquivo"),
            "tipo_erro": tipo_erro,
            "mensagem": diagnostico.get("mensagem"),
            "detalhes": diagnostico.get("detalhes"),
            "explicacao": explicacao,
            "recomendacao": recomendacao

        })

    return resultados


def gerar_relatorio_diagnostico(resultados, aviso=None):

    conteudo = """
========================================
        STUDYFLOW GUARDIAN
       RELATÓRIO DE DIAGNÓSTICO
========================================
"""

    if not resultados:

        conteudo += (aviso or "Nenhuma falha registrada no XML.") + "\n"

    else:

        for resultado in resultados:

            conteudo += f"""

OCORRÊNCIA: {resultado.get('tipo', 'Erro')}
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

    _gravar("diagnostico.txt", conteudo)
