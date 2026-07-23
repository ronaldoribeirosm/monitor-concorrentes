"""Round-trip do schema SQLite: garante que uma coleta inserida sai exatamente
como entrou, e que cada rodada soma linhas novas em vez de sobrescrever o histórico
(é a premissa central do projeto — sem isso não dá pra ver evolução de preço)."""
import sqlite3

import pytest

from db.models import SCHEMA, get_connection, inserir_coleta, inserir_varias


@pytest.fixture
def conn(tmp_path):
    db_path = tmp_path / "teste.db"
    connection = get_connection(db_path)
    connection.execute(SCHEMA)
    connection.commit()
    yield connection
    connection.close()


def _linha(**overrides):
    base = {
        "hotel_nome": "Hotel Teste",
        "plataforma": "booking",
        "data_pesquisada": "2026-09-07",
        "preco_diaria": 1000.0,
        "tipo_quarto": "Suíte",
        "disponivel": 1,
        "pacote_descricao": "Café da manhã incluído",
        "nota": 9.1,
        "coletado_em": "2026-07-22T10:00:00",
    }
    base.update(overrides)
    return base


def test_inserir_e_ler_uma_coleta(conn):
    inserir_coleta(conn, _linha())
    conn.commit()

    row = conn.execute("SELECT * FROM coletas").fetchone()
    assert row["hotel_nome"] == "Hotel Teste"
    assert row["preco_diaria"] == 1000.0
    assert row["disponivel"] == 1


def test_cada_coleta_soma_linha_nova_em_vez_de_sobrescrever(conn):
    inserir_coleta(conn, _linha(preco_diaria=1000.0, coletado_em="2026-07-20T10:00:00"))
    inserir_coleta(conn, _linha(preco_diaria=1200.0, coletado_em="2026-07-22T10:00:00"))
    conn.commit()

    precos = [r["preco_diaria"] for r in conn.execute(
        "SELECT preco_diaria FROM coletas ORDER BY coletado_em"
    )]
    assert precos == [1000.0, 1200.0]


def test_inserir_varias_aceita_linha_sem_preco_disponivel_none(tmp_path):
    db_path = tmp_path / "teste2.db"
    n = inserir_varias([_linha(preco_diaria=None, disponivel=None, tipo_quarto=None)], db_path=db_path)
    assert n == 1

    conn = get_connection(db_path)
    row = conn.execute("SELECT * FROM coletas").fetchone()
    assert row["preco_diaria"] is None
    assert row["disponivel"] is None
    conn.close()
