"""Classe base para scrapers: delay aleatório, rotação de user-agent, retry com backoff,
screenshot em erro. Cada scraper de plataforma (booking.py, trivago.py, airbnb.py) herda daqui.
"""
import logging
import random
import time
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

LOG_DIR = Path(__file__).parent.parent / "logs"
SCREENSHOT_DIR = LOG_DIR / "screenshots"
LOG_DIR.mkdir(exist_ok=True)
SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler(LOG_DIR / "scraper.log", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:130.0) Gecko/20100101 Firefox/130.0",
]


class BaseScraper:
    plataforma = "desconhecida"

    def __init__(self, headless: bool = True, min_delay: float = 3.0, max_delay: float = 8.0):
        self.headless = headless
        self.min_delay = min_delay
        self.max_delay = max_delay
        self.logger = logging.getLogger(self.plataforma)

    def _delay(self) -> None:
        wait = random.uniform(self.min_delay, self.max_delay)
        self.logger.debug("Aguardando %.1fs antes da próxima ação", wait)
        time.sleep(wait)

    def _novo_contexto(self, playwright):
        browser = playwright.chromium.launch(headless=self.headless)
        context = browser.new_context(
            user_agent=random.choice(USER_AGENTS),
            locale="pt-BR",
            viewport={"width": 1366, "height": 900},
        )
        return browser, context

    def _screenshot_erro(self, page, hotel_nome: str) -> str:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_name = "".join(c if c.isalnum() else "_" for c in hotel_nome)[:60]
        path = SCREENSHOT_DIR / f"{self.plataforma}_{safe_name}_{ts}.png"
        try:
            page.screenshot(path=str(path), full_page=True)
            self.logger.warning("Screenshot de erro salvo em %s", path)
        except Exception as exc:
            self.logger.error("Não foi possível salvar screenshot: %s", exc)
        return str(path)

    def buscar_com_retry(self, hotel_nome: str, url: str, checkin: str, checkout: str,
                          tentativas: int = 3) -> list[dict]:
        """Executa self._buscar_uma_vez com retry + backoff exponencial."""
        ultimo_erro = None
        for tentativa in range(1, tentativas + 1):
            try:
                return self._executar(hotel_nome, url, checkin, checkout)
            except PlaywrightTimeoutError as exc:
                ultimo_erro = exc
                self.logger.warning(
                    "Timeout ao buscar %s (tentativa %d/%d): %s",
                    hotel_nome, tentativa, tentativas, exc,
                )
            except Exception as exc:
                ultimo_erro = exc
                self.logger.warning(
                    "Erro ao buscar %s (tentativa %d/%d): %s",
                    hotel_nome, tentativa, tentativas, exc,
                )
            if tentativa < tentativas:
                backoff = (2 ** tentativa) + random.uniform(0, 1)
                self.logger.info("Retry em %.1fs...", backoff)
                time.sleep(backoff)

        self.logger.error("Falhou todas as %d tentativas para %s. Último erro: %s",
                           tentativas, hotel_nome, ultimo_erro)
        return [{
            "hotel_nome": hotel_nome,
            "plataforma": self.plataforma,
            "data_pesquisada": checkin,
            "preco_diaria": None,
            "tipo_quarto": None,
            "disponivel": None,
            "pacote_descricao": f"ERRO: falha na coleta após {tentativas} tentativas ({ultimo_erro})",
            "nota": None,
            "coletado_em": datetime.now().isoformat(timespec="seconds"),
        }]

    def _executar(self, hotel_nome: str, url: str, checkin: str, checkout: str) -> list[dict]:
        with sync_playwright() as p:
            browser, context = self._novo_contexto(p)
            page = context.new_page()
            try:
                resultado = self.coletar(page, hotel_nome, url, checkin, checkout)
                self._delay()
                return resultado
            except Exception:
                self._screenshot_erro(page, hotel_nome)
                raise
            finally:
                browser.close()

    def coletar(self, page, hotel_nome: str, url: str, checkin: str, checkout: str) -> list[dict]:
        raise NotImplementedError("Cada scraper de plataforma deve implementar coletar()")
