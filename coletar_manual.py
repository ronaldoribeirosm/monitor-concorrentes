"""Plano B: inserir uma coleta manualmente quando o scraper não der conta
(site bloqueou, captcha, Airbnb/Trivago ainda não automatizados, etc).

Uso interativo:
    python coletar_manual.py

Uso direto (sem prompts), útil pra scripts:
    python coletar_manual.py --hotel "Hotel X" --plataforma airbnb --checkin 2026-09-07 \
        --preco 950 --tipo-quarto "Chalé inteiro" --disponivel 1 --pacote "café da manhã incluso" --nota 9.1
"""
import argparse
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from db.models import init_db, inserir_varias


def perguntar(msg: str, obrigatorio: bool = True, tipo=str):
    while True:
        valor = input(msg).strip()
        if not valor and not obrigatorio:
            return None
        if not valor and obrigatorio:
            print("  Esse campo é obrigatório.")
            continue
        try:
            return tipo(valor) if valor else None
        except ValueError:
            print(f"  Valor inválido, esperado tipo {tipo.__name__}.")


def modo_interativo() -> dict:
    print("=== Coleta manual ===")
    hotel_nome = perguntar("Nome do hotel/chalé: ")
    plataforma = perguntar("Plataforma (booking/airbnb/trivago/outra): ")
    data_pesquisada = perguntar("Data pesquisada (YYYY-MM-DD): ")
    disponivel_raw = perguntar("Disponível? (s/n): ").lower()
    disponivel = 1 if disponivel_raw.startswith("s") else 0
    preco = perguntar("Preço da diária (R$, deixe em branco se esgotado): ", obrigatorio=False, tipo=float)
    tipo_quarto = perguntar("Tipo de quarto/acomodação (opcional): ", obrigatorio=False)
    pacote_descricao = perguntar("Pacote/observações (opcional): ", obrigatorio=False)
    nota = perguntar("Nota/avaliação (opcional): ", obrigatorio=False, tipo=float)

    return {
        "hotel_nome": hotel_nome,
        "plataforma": plataforma,
        "data_pesquisada": data_pesquisada,
        "preco_diaria": preco,
        "tipo_quarto": tipo_quarto,
        "disponivel": disponivel,
        "pacote_descricao": pacote_descricao,
        "nota": nota,
        "coletado_em": datetime.now().isoformat(timespec="seconds"),
    }


def main():
    parser = argparse.ArgumentParser(description="Insere uma coleta manual no banco")
    parser.add_argument("--hotel", dest="hotel_nome")
    parser.add_argument("--plataforma")
    parser.add_argument("--checkin", dest="data_pesquisada")
    parser.add_argument("--preco", dest="preco_diaria", type=float)
    parser.add_argument("--tipo-quarto", dest="tipo_quarto")
    parser.add_argument("--disponivel", type=int, choices=[0, 1])
    parser.add_argument("--pacote", dest="pacote_descricao")
    parser.add_argument("--nota", type=float)
    args = parser.parse_args()

    if args.hotel_nome and args.plataforma and args.data_pesquisada is not None:
        linha = {
            "hotel_nome": args.hotel_nome,
            "plataforma": args.plataforma,
            "data_pesquisada": args.data_pesquisada,
            "preco_diaria": args.preco_diaria,
            "tipo_quarto": args.tipo_quarto,
            "disponivel": args.disponivel,
            "pacote_descricao": args.pacote_descricao,
            "nota": args.nota,
            "coletado_em": datetime.now().isoformat(timespec="seconds"),
        }
    else:
        linha = modo_interativo()

    init_db()
    inserir_varias([linha])
    print("\nColeta manual inserida com sucesso.")


if __name__ == "__main__":
    main()
