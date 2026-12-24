"""Gera o carrossel em PDF e as capas do LinkedIn a partir de site/dados.js.

Usa o Chrome já instalado, em modo invisível. Uso: python scripts/build_social.py [--paginas PASTA]
"""

import argparse
import functools
import http.server
import subprocess
import tempfile
import threading
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CHROME = Path("C:/Program Files/Google/Chrome/Application/chrome.exe")


class Silencioso(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--paginas", type=Path, help="salva também cada página como PNG")
    args = parser.parse_args()

    handler = functools.partial(Silencioso, directory=str(RAIZ))
    servidor = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    raiz = f"http://127.0.0.1:{servidor.server_port}"
    base = f"{raiz}/divulgacao/pecas.html"

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as perfil:

        def chrome(url: str, *opcoes: str) -> None:
            subprocess.run(
                [
                    str(CHROME),
                    "--headless=new",
                    "--disable-gpu",
                    "--hide-scrollbars",
                    f"--user-data-dir={perfil}",
                    "--virtual-time-budget=4000",
                    *opcoes,
                    url,
                ],
                check=True,
                capture_output=True,
                timeout=60,
            )

        def foto(url: str, destino: Path, largura: int, altura: int) -> None:
            chrome(url, f"--screenshot={destino}", f"--window-size={largura},{altura}")

        pdf = RAIZ / "divulgacao/carrossel.pdf"
        chrome(f"{base}?peca=carrossel", "--no-pdf-header-footer", f"--print-to-pdf={pdf}")
        foto(f"{base}?peca=link", RAIZ / "site/capa.png", 1200, 627)
        foto(f"{base}?peca=perfil", RAIZ / "divulgacao/capa-perfil.png", 1584, 396)
        foto(f"{raiz}/site/index.html", RAIZ / "docs/imagens/carteira-aberta.png", 1366, 768)
        if args.paginas:
            args.paginas.mkdir(parents=True, exist_ok=True)
            for n in range(1, 9):
                foto(f"{base}?pagina={n}", args.paginas.resolve() / f"{n}.png", 1080, 1350)
    servidor.shutdown()


if __name__ == "__main__":
    main()
