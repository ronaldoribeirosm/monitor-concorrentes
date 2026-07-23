"""Scraper do Booking.com.

Booking serve pelo menos duas estruturas de página pro bloco de quartos:
  1. Tabela clássica `#hprt-table` (linhas `tr.js-rt-block-row`), com preço exato
     no atributo `data-hotel-rounded-price` — usada quando há disponibilidade.
  2. Quando o hotel está esgotado nas datas pesquisadas, essa tabela não aparece;
     em vez disso a página mostra um alerta (`.bui-alert__title`, texto
     "Não temos disponibilidade aqui de...") e um aviso de "pressão de mercado"
     (ex: "18 hotéis 5 estrelas como este já estão indisponíveis no nosso site").

Se nenhuma das duas estruturas for encontrada (site mudou o HTML de novo),
a linha retornada fica marcada com disponivel=None e pacote_descricao de erro,
e um screenshot é salvo em logs/screenshots/ pra debugar depois.
"""
import re
from datetime import datetime
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

from bs4 import BeautifulSoup

from scraper.base import BaseScraper

COOKIE_SELECTORS = [
    "#onetrust-accept-btn-handler",
    "button[aria-label='Dismiss sign in information.']",
]


def _montar_url_com_datas(url: str, checkin: str, checkout: str) -> str:
    partes = urlsplit(url)
    query = dict(parse_qsl(partes.query))
    query.update({
        "checkin": checkin,
        "checkout": checkout,
        "group_adults": query.get("group_adults", "2"),
        "group_children": query.get("group_children", "0"),
        "no_rooms": query.get("no_rooms", "1"),
    })
    return urlunsplit((partes.scheme, partes.netloc, partes.path, urlencode(query), ""))


class BookingScraper(BaseScraper):
    plataforma = "booking"

    def coletar(self, page, hotel_nome: str, url: str, checkin: str, checkout: str) -> list[dict]:
        alvo = _montar_url_com_datas(url, checkin, checkout)
        page.goto(alvo, wait_until="domcontentloaded", timeout=45000)
        page.wait_for_timeout(3500)

        for sel in COOKIE_SELECTORS:
            try:
                page.click(sel, timeout=1500)
            except Exception:
                pass
        page.wait_for_timeout(1000)

        soup = BeautifulSoup(page.content(), "html.parser")
        agora = datetime.now().isoformat(timespec="seconds")
        nota = self._extrair_nota(soup)

        linhas = self._extrair_tabela_disponivel(soup, hotel_nome, checkin, nota, agora)
        if linhas:
            return linhas

        linha_esgotado = self._extrair_esgotado(soup, hotel_nome, checkin, nota, agora)
        if linha_esgotado:
            return [linha_esgotado]

        self.logger.warning(
            "Estrutura de página não reconhecida para %s (nem tabela de quartos, nem banner de esgotado)",
            hotel_nome,
        )
        return [{
            "hotel_nome": hotel_nome,
            "plataforma": self.plataforma,
            "data_pesquisada": checkin,
            "preco_diaria": None,
            "tipo_quarto": None,
            "disponivel": None,
            "pacote_descricao": "ERRO: estrutura da página não reconhecida (ver screenshot em logs/screenshots)",
            "nota": nota,
            "coletado_em": agora,
        }]

    @staticmethod
    def _extrair_nota(soup: BeautifulSoup) -> float | None:
        el = soup.select_one(".review-score-badge")
        if not el:
            return None
        texto = el.get_text(" ", strip=True).replace(",", ".")
        match = re.search(r"\d+(\.\d+)?", texto)
        return float(match.group()) if match else None

    @staticmethod
    def _extrair_tabela_disponivel(soup: BeautifulSoup, hotel_nome, checkin, nota, agora) -> list[dict]:
        tabela = soup.find("table", id="hprt-table")
        if not tabela:
            return []

        linhas = []
        ultimo_tipo_quarto = None
        for tr in tabela.select("tr.js-rt-block-row"):
            preco_attr = tr.get("data-hotel-rounded-price")
            try:
                preco = float(preco_attr) if preco_attr else None
            except ValueError:
                preco = None

            # quando a célula de nome do quarto tem rowspan > 1, as linhas seguintes do
            # mesmo tipo de quarto não repetem o <th> no HTML — reaproveita o último nome visto
            nome_quarto_el = tr.select_one(".hprt-roomtype-icon-link")
            if nome_quarto_el:
                ultimo_tipo_quarto = nome_quarto_el.get_text(" ", strip=True)
            tipo_quarto = ultimo_tipo_quarto

            condicoes_el = tr.select_one(".hprt-table-cell-conditions")
            pacote_descricao = condicoes_el.get_text(" | ", strip=True) if condicoes_el else None

            linhas.append({
                "hotel_nome": hotel_nome,
                "plataforma": "booking",
                "data_pesquisada": checkin,
                "preco_diaria": preco,
                "tipo_quarto": tipo_quarto,
                "disponivel": 1,
                "pacote_descricao": pacote_descricao,
                "nota": nota,
                "coletado_em": agora,
            })
        return linhas

    @staticmethod
    def _extrair_esgotado(soup: BeautifulSoup, hotel_nome, checkin, nota, agora) -> dict | None:
        alerta = soup.select_one(".bui-alert__title")
        if not alerta or "não temos disponibilidade" not in alerta.get_text(" ", strip=True).lower():
            return None

        descricao_partes = ["ESGOTADO nas datas pesquisadas"]

        texto_pagina = soup.get_text(" ", strip=True)
        match_pressao = re.search(
            r"(\d+)\s+hot[ée]is[^.]*?j[áa] est[ãa]o indispon[íi]veis", texto_pagina, re.IGNORECASE
        )
        if match_pressao:
            descricao_partes.append(
                f"pressão de mercado: {match_pressao.group(1)} hotéis 5 estrelas da região já indisponíveis"
            )

        match_preco_alt = re.search(
            r"a partir de\s*R\$\s*([\d.,]+)", texto_pagina, re.IGNORECASE
        )
        if match_preco_alt:
            descricao_partes.append(f"próxima melhor opção na região a partir de R$ {match_preco_alt.group(1)}")

        return {
            "hotel_nome": hotel_nome,
            "plataforma": "booking",
            "data_pesquisada": checkin,
            "preco_diaria": None,
            "tipo_quarto": None,
            "disponivel": 0,
            "pacote_descricao": " | ".join(descricao_partes),
            "nota": nota,
            "coletado_em": agora,
        }
