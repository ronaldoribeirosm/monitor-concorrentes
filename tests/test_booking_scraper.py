"""Testa a lógica de parsing do scraper do Booking contra páginas reais capturadas
(reduzidas em tests/fixtures/), sem precisar de rede nem navegador — é a parte mais
frágil do projeto (Booking muda de HTML sem aviso) então é a que mais vale testar.
"""
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from bs4 import BeautifulSoup

from scraper.booking import BookingScraper, _montar_url_com_datas

FIXTURES = Path(__file__).parent / "fixtures"


def _soup(nome_arquivo: str) -> BeautifulSoup:
    html = (FIXTURES / nome_arquivo).read_text(encoding="utf-8")
    return BeautifulSoup(html, "html.parser")


def test_monta_url_preenche_checkin_checkout_e_ocupacao_padrao():
    url = _montar_url_com_datas("https://www.booking.com/hotel/br/toriba.html", "2026-09-07", "2026-09-08")
    query = parse_qs(urlsplit(url).query)
    assert query["checkin"] == ["2026-09-07"]
    assert query["checkout"] == ["2026-09-08"]
    assert query["group_adults"] == ["2"]
    assert query["no_rooms"] == ["1"]


def test_monta_url_preserva_query_existente():
    url = _montar_url_com_datas(
        "https://www.booking.com/hotel/br/toriba.html?group_adults=4", "2026-09-07", "2026-09-08"
    )
    query = parse_qs(urlsplit(url).query)
    assert query["group_adults"] == ["4"]


def test_extrai_tabela_disponivel_pega_preco_exato_do_atributo():
    soup = _soup("booking_disponivel.html")
    linhas = BookingScraper._extrair_tabela_disponivel(soup, "Hotel Toriba", "2026-08-18", 9.5, "2026-07-22T10:00:00")

    assert len(linhas) == 3
    precos = [l["preco_diaria"] for l in linhas]
    assert precos == [1858.0, 1956.0, 3300.0]
    assert all(l["disponivel"] == 1 for l in linhas)
    assert all(l["plataforma"] == "booking" for l in linhas)


def test_extrai_tabela_reaproveita_nome_do_quarto_quando_rowspan_esconde_o_th():
    """A 2ª linha de preço do 'Apartamento Externo' não tem <th> no HTML (rowspan=2
    na 1ª linha) — o parser tem que reaproveitar o nome, não deixar tipo_quarto=None."""
    soup = _soup("booking_disponivel.html")
    linhas = BookingScraper._extrair_tabela_disponivel(soup, "Hotel Toriba", "2026-08-18", 9.5, "2026-07-22T10:00:00")

    assert linhas[0]["tipo_quarto"] == "Apartamento Externo"
    assert linhas[1]["tipo_quarto"] == "Apartamento Externo"
    assert linhas[2]["tipo_quarto"] == "Chalé"


def test_extrai_tabela_disponivel_retorna_vazio_se_nao_ha_tabela():
    soup = _soup("booking_esgotado.html")
    linhas = BookingScraper._extrair_tabela_disponivel(soup, "Casa Regaleira", "2026-09-07", None, "agora")
    assert linhas == []


def test_extrai_esgotado_detecta_banner_e_pressao_de_mercado():
    soup = _soup("booking_esgotado.html")
    linha = BookingScraper._extrair_esgotado(soup, "Casa Regaleira Hotel Boutique", "2026-09-07", 9.8, "2026-07-22T10:00:00")

    assert linha is not None
    assert linha["disponivel"] == 0
    assert linha["preco_diaria"] is None
    assert "18 hotéis" in linha["pacote_descricao"]
    assert "ESGOTADO" in linha["pacote_descricao"]


def test_extrai_esgotado_retorna_none_se_nao_ha_banner():
    soup = _soup("booking_disponivel.html")
    assert BookingScraper._extrair_esgotado(soup, "Hotel Toriba", "2026-08-18", 9.5, "agora") is None


def test_extrai_nota():
    assert BookingScraper._extrair_nota(_soup("booking_disponivel.html")) == 9.5
    assert BookingScraper._extrair_nota(_soup("booking_esgotado.html")) == 10.0
