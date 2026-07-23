"""Scraper do Trivago — AINDA NÃO IMPLEMENTADO.

Trivago é mais protegido contra bot que o Booking (fingerprinting mais agressivo,
preços carregados via chamadas assíncronas que variam a cada sessão). Antes de
implementar de verdade, valha o mesmo processo usado em booking.py: abrir a página
alvo com Playwright, inspecionar o HTML renderizado e achar os seletores estáveis.

Por ora, buscar() levanta NotImplementedError de propósito — use coleta manual
(ver db/models.py: inserir_varias) enquanto isso não for implementado, como
sugerido na seção 9 do documento original ("Riscos técnicos conhecidos").
"""
from scraper.base import BaseScraper


class TrivagoScraper(BaseScraper):
    plataforma = "trivago"

    def coletar(self, page, hotel_nome: str, url: str, checkin: str, checkout: str) -> list[dict]:
        raise NotImplementedError(
            "Scraper do Trivago ainda não implementado. Faça a coleta manual para "
            f"'{hotel_nome}' e insira com db.models.inserir_varias(), ou implemente "
            "este método seguindo o mesmo processo de exploração usado em booking.py."
        )
