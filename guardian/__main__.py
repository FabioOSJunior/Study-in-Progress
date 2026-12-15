import subprocess
import sys

from guardian.relatorios import executar_guardian
from guardian.diagnostico import (
    analisar_falhas,
    interpretar_diagnostico,
    gerar_relatorio_diagnostico
)


def main():

    print("\n================================")
    print("     STUDYFLOW GUARDIAN")
    print("================================\n")

    print("Executando testes automatizados...\n")

    resultado = subprocess.run([
        sys.executable,
        "-m",
        "pytest",
        "-v",
        "--junitxml=reports/resultados.xml"
    ])

    print("\nInterpretando resultados...\n")

    executar_guardian()

    # Analisa as falhas encontradas
    diagnosticos = analisar_falhas()

    # Interpreta os erros identificados
    resultados_diagnostico = interpretar_diagnostico(diagnosticos)

    # Gera o relatório de diagnóstico
    gerar_relatorio_diagnostico(resultados_diagnostico)

    print("\nRelatório de diagnóstico gerado com sucesso!")

    if resultado.returncode != 0:
        print("\nATENÇÃO: Foram encontrados problemas nos testes.")
        sys.exit(1)


if __name__ == "__main__":
    main()