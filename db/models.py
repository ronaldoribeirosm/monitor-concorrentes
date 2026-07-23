"""Camada de acesso ao SQLite. Cada coleta insere linhas novas (histórico, não sobrescreve)."""
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "monitor.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS coletas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    hotel_nome TEXT NOT NULL,
    plataforma TEXT NOT NULL,
    data_pesquisada TEXT NOT NULL,
    preco_diaria REAL,
    tipo_quarto TEXT,
    disponivel INTEGER,
    pacote_descricao TEXT,
    nota REAL,
    coletado_em TEXT NOT NULL
);
"""


def get_connection(db_path: Path = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Path = DB_PATH) -> None:
    conn = get_connection(db_path)
    try:
        conn.execute(SCHEMA)
        conn.commit()
    finally:
        conn.close()


def inserir_coleta(conn: sqlite3.Connection, linha: dict) -> None:
    conn.execute(
        """
        INSERT INTO coletas (
            hotel_nome, plataforma, data_pesquisada, preco_diaria,
            tipo_quarto, disponivel, pacote_descricao, nota, coletado_em
        ) VALUES (
            :hotel_nome, :plataforma, :data_pesquisada, :preco_diaria,
            :tipo_quarto, :disponivel, :pacote_descricao, :nota, :coletado_em
        )
        """,
        linha,
    )


def inserir_varias(linhas: list[dict], db_path: Path = DB_PATH) -> int:
    conn = get_connection(db_path)
    try:
        conn.execute(SCHEMA)  # garante a tabela mesmo se init_db() não foi chamado antes
        for linha in linhas:
            inserir_coleta(conn, linha)
        conn.commit()
        return len(linhas)
    finally:
        conn.close()
