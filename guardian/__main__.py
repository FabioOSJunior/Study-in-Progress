import subprocess
import sys
from pathlib import Path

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

    pasta_relatorios = Path("reports")
    pasta_relatorios.mkdir(parents=True, exist_ok=True)
    caminho_resultados = pasta_relatorios / "resultados.xml"
    caminho_resultados.unlink(missing_ok=True)

    print("Executando testes automatizados...\n")

    resultado = subprocess.run([
        sys.executable,
        "-m",
        "pytest",
        "-v",
        "--junitxml=reports/resultados.xml"
    ])

    print("\nInterpretando resultados...\n")

    if not caminho_resultados.exists():
        print("\nO pytest não gerou resultados.xml; não há relatório JUnit para analisar.")
        sys.exit(resultado.returncode or 1)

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
