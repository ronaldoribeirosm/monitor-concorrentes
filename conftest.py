"""Deixa a raiz do projeto importável nos testes (pytest não faz isso sozinho
porque scraper/ e db/ não ficam dentro de tests/)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
