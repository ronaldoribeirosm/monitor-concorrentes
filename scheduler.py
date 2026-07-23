"""Agendamento opcional — só use se quiser rodar a coleta sozinha sem precisar lembrar.

Roda 1x/dia no horário definido em HORARIO, pra uma janela fixa de datas configurada
em CHECKIN/CHECKOUT abaixo (ajuste antes de um feriado específico).

Uso:
    python scheduler.py        # fica rodando em primeiro plano, Ctrl+C pra parar

Alternativa mais simples no Windows: em vez deste script, usar o Task Scheduler
do Windows apontando direto pra:
    python coletar.py --checkin 2026-09-07 --checkout 2026-09-08
"""
import time

import schedule

from coletar import rodar

HORARIO = "08:00"
CHECKIN = "2026-09-07"    # ajuste pra data do feriado/período que você quer monitorar
CHECKOUT = "2026-09-08"
PLATAFORMAS = ["booking"]


def job():
    print(f"\n=== Rodando coleta agendada ({time.strftime('%Y-%m-%d %H:%M')}) ===")
    rodar(CHECKIN, CHECKOUT, PLATAFORMAS, headless=True)


if __name__ == "__main__":
    schedule.every().day.at(HORARIO).do(job)
    print(f"Agendador ativo. Coleta diária às {HORARIO} para {CHECKIN} -> {CHECKOUT}.")
    print("Ctrl+C para parar.")
    while True:
        schedule.run_pending()
        time.sleep(60)
