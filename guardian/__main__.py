import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from uuid import uuid4

from guardian.relatorios import executar_guardian, _gravar
from guardian.diagnostico import (
    analisar_falhas, interpretar_diagnostico, gerar_relatorio_diagnostico,
)


def main():
    pasta = Path("reports")
    try:
        pasta.mkdir(parents=True, exist_ok=True)
        # Um caminho exclusivo impede reutilizar o XML de uma execução anterior.
        novo = pasta / f"resultados-{uuid4().hex}.xml"
        processo = subprocess.run([
            sys.executable, "-m", "pytest", "-v", f"--junitxml={novo}"
        ])
        if not novo.is_file():
            raise ValueError(f"O pytest não gerou XML (código {processo.returncode}).")
        resumo = executar_guardian(processo.returncode, novo)
        falhas = interpretar_diagnostico(analisar_falhas(novo))
        aviso = resumo.get("motivo")
        if not resumo["total"]:
            aviso = "Nenhum teste coletado."
        elif not resumo["sucesso"] and not aviso:
            aviso = "O XML indica falhas ou erros sem detalhes individuais."
        gerar_relatorio_diagnostico(falhas, aviso)
        novo.replace(pasta / "resultados.xml")
    except (OSError, ET.ParseError, ValueError, LookupError) as erro:
        mensagem = f"Guardian: verificação inconclusiva. {erro}"
        print(mensagem, file=sys.stderr)
        try:
            for nome in ("relatorio_tecnico.txt", "relatorio_usuario.txt", "diagnostico.txt"):
                _gravar(nome, mensagem)
        except OSError as escrita:
            print(f"Erro ao gravar relatórios: {escrita}", file=sys.stderr)
        return 1

    for falha in falhas:
        print(f"{falha['tipo']} em {falha['arquivo']}::{falha['teste']} "
              f"({falha['tipo_erro']}): {falha['mensagem']}")
    if not resumo["sucesso"]:
        print(aviso if not falhas else "Consulte reports/diagnostico.txt.")
        return processo.returncode or 1
    print("Guardian: verificação aprovada.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
