import time
import sys
import subprocess
import threading

from pathlib import Path
from threading import Timer

from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler


class MonitorProjeto(FileSystemEventHandler):

    def __init__(self):

        self.timer = None
        self.tempo_espera = 2
        self.lock = threading.Lock()
        self.executando = False

    def on_modified(self, event):

        if event.is_directory:
            return

        arquivo = Path(event.src_path)

        # Monitorar somente arquivos Python
        if arquivo.suffix != ".py":
            return

        # Ignorar pastas internas
        pastas_ignoradas = {
            ".venv",
            ".git",
            "__pycache__",
            "reports"
        }

        if any(pasta in arquivo.parts for pasta in pastas_ignoradas):
            return

        print(f"\nAlteração detectada: {arquivo.name}")

        # Não agendar outra execução durante os testes
        with self.lock:

            if self.executando:
                print("Verificação em andamento. Evento ignorado.")
                return

            if self.timer is not None:
                self.timer.cancel()

            self.timer = Timer(
                self.tempo_espera,
                self.executar_guardian
            )

            self.timer.start()

    def executar_guardian(self):

        with self.lock:
            if self.executando:
                return

            self.executando = True

        try:

            print("\n================================")
            print("  GUARDIAN INICIANDO VERIFICAÇÃO")
            print("================================\n")

            resultado = subprocess.run([
                sys.executable,
                "-m",
                "guardian"
            ])

            if resultado.returncode == 0:
                print("\nGUARDIAN: Todos os testes passaram!")
            else:
                print("\nGUARDIAN: Foram encontrados problemas!")

        finally:

            with self.lock:
                self.executando = False

        print("\nMonitoramento continua ativo.")


def iniciar_monitoramento():

    observador = Observer()
    monitor = MonitorProjeto()

    observador.schedule(
        monitor,
        path=".",
        recursive=True
    )

    observador.start()

    print("\nSTUDYFLOW GUARDIAN")
    print("Monitoramento automático ativo!")
    print("Pressione CTRL + C para encerrar.\n")

    try:

        while True:
            time.sleep(1)

    except KeyboardInterrupt:

        if monitor.timer:
            monitor.timer.cancel()

        observador.stop()
        print("\nMonitoramento encerrado.")

    observador.join()


if __name__ == "__main__":
    iniciar_monitoramento()