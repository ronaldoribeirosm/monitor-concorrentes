"""Scraper do Airbnb — NÃO IMPLEMENTADO DE PROPÓSITO.

Airbnb é o mais protegido dos três contra automação (fingerprinting agressivo,
bloqueios rápidos de IP). Como o próprio documento original recomenda (seção 7,
Etapa 3 e seção 9), a abordagem pra Airbnb deve ser manual ou semi-manual:
abra o link no navegador normal, veja o preço/disponibilidade e insira o dado
com db.models.inserir_varias() ou pelo formulário de coleta manual do dashboard.

Automatizar Airbnb por conta própria tem risco real e desproporcional de bloqueio
de IP pro benefício (é a plataforma menos usada pelos concorrentes de Campos do
Jordão de qualquer forma). Não recomendo investir tempo nisso agora.
"""
from scraper.base import BaseScraper


class AirbnbScraper(BaseScraper):
    plataforma = "airbnb"

    def coletar(self, page, hotel_nome: str, url: str, checkin: str, checkout: str) -> list[dict]:
        raise NotImplementedError(
            "Coleta do Airbnb é manual/semi-manual de propósito (ver docstring deste arquivo). "
            f"Confira '{url}' no navegador e insira o dado de '{hotel_nome}' manualmente."
        )
