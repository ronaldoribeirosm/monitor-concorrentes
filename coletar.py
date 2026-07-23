"""Ponto de entrada pra rodar uma rodada de coleta.

Uso:
    python coletar.py --checkin 2026-09-07 --checkout 2026-09-08
    python coletar.py --checkin 2026-09-07 --checkout 2026-09-08 --plataformas booking
    python coletar.py --checkin 2026-09-07 --checkout 2026-09-08 --headful   (ver o navegador rodando, útil pra debugar)

Cada rodada insere linhas novas em db/monitor.db (não sobrescreve o histórico).
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from db.models import init_db, inserir_varias
from scraper.booking import BookingScraper
from scraper.trivago import TrivagoScraper
from scraper.airbnb import AirbnbScraper

CONFIG_PATH = Path(__file__).parent / "config" / "hoteis.json"

SCRAPERS = {
    "booking": BookingScraper,
    "trivago": TrivagoScraper,
    "airbnb": AirbnbScraper,
}


def carregar_config() -> dict:
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return json.load(f)


def rodar(checkin: str, checkout: str, plataformas: list[str], headless: bool) -> None:
    init_db()
    config = carregar_config()
    todas_linhas = []

    for concorrente in config["concorrentes"]:
        nome = concorrente["nome"]
        for plataforma in plataformas:
            url = concorrente.get(f"{plataforma}_url")
            if not url:
                continue
            print(f"\n--- Coletando {plataforma} / {nome} ---")
            scraper = SCRAPERS[plataforma](headless=headless)
            try:
                linhas = scraper.buscar_com_retry(nome, url, checkin, checkout)
            except NotImplementedError as exc:
                print(f"  (pulado) {exc}")
                continue
            for linha in linhas:
                status = "disponível" if linha["disponivel"] == 1 else (
                    "esgotado" if linha["disponivel"] == 0 else "ERRO"
                )
                preco = f"R$ {linha['preco_diaria']:.0f}" if linha["preco_diaria"] else "-"
                print(f"  [{status}] {linha.get('tipo_quarto') or '(hotel geral)'}: {preco}")
            todas_linhas.extend(linhas)

    n = inserir_varias(todas_linhas)
    print(f"\n{n} linhas inseridas em db/monitor.db")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Coleta preços/disponibilidade dos concorrentes")
    parser.add_argument("--checkin", required=True, help="Data de check-in pesquisada, formato YYYY-MM-DD")
    parser.add_argument("--checkout", required=True, help="Data de check-out pesquisada, formato YYYY-MM-DD")
    parser.add_argument(
        "--plataformas", nargs="+", default=["booking"],
        choices=list(SCRAPERS.keys()),
        help="Quais plataformas rodar (padrão: só booking, que é o único implementado por ora)",
    )
    parser.add_argument(
        "--headful", action="store_true",
        help="Mostra o navegador rodando em vez de headless (útil pra debugar)",
    )
    args = parser.parse_args()
    rodar(args.checkin, args.checkout, args.plataformas, headless=not args.headful)
