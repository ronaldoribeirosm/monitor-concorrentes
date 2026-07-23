# monitor-concorrentes

![CI](https://github.com/ronaldoribeirosm/monitor-concorrentes/actions/workflows/ci.yml/badge.svg)
![License](https://img.shields.io/badge/license-uso%20interno-blue)
![Python](https://img.shields.io/badge/python-3.12-blue)
![Streamlit](https://img.shields.io/badge/streamlit-dashboard-FF4B4B)
![Playwright](https://img.shields.io/badge/playwright-scraper-2EAD33)

> Rastreia preço, disponibilidade e pacotes dos concorrentes de um hotel boutique em Campos do Jordão direto do Booking.com, guarda histórico e mostra tudo num dashboard — pra decidir preço em cima de dado, não de achismo.

## Hero

![Dashboard rodando — cabeçalho, métricas e gráfico de tendência](docs/hero.jpg)

## Links

Projeto de uso interno para um hotel real — não tem demo pública nem Swagger
(não é uma API, é scraper + dashboard local). Roda inteiro na sua máquina, ver
[Como rodar localmente](#como-rodar-localmente).

## O problema

Antes de um feriado ou de alta temporada, quem define o preço da diária de um
hotel boutique em Campos do Jordão precisa saber: os concorrentes estão caros
ou baratos nessa data? Já esgotaram? Têm pacote com café da manhã incluso?
Hoje isso é feito abrindo manualmente uma aba por concorrente no Booking, uma
por uma, toda vez que uma data importante se aproxima — sem histórico (só a
foto do dia), sem comparação estruturada, e sem nenhum sinal agregado de
"a região está cheia ou não".

## A solução (visão geral)

```
[Scraper Python/Playwright] → [SQLite, append-only] → [Dashboard Streamlit]
```

O scraper abre a página de cada concorrente no Booking.com pra uma data
específica, extrai preço por tipo de quarto, disponibilidade, pacote e nota, e
insere no banco — nunca sobrescreve, então cada rodada vira um ponto de
histórico. O dashboard lê esse banco e mostra: seu preço vs. a concorrência,
sua posição no ranking, quantos concorrentes esgotaram, tendência de preço nos
dias que antecedem a data pesquisada, e um card por concorrente com o pacote
que ele está oferecendo. Não existe automação pra Airbnb/Trivago ainda — ver
[decisão 5](#decisões-técnicas) e [o que eu faria diferente](#o-que-eu-faria-diferente).

## Prints

**Visão geral** — cabeçalho com badge de demanda, as 4 métricas e o gráfico de
tendência (você em linha sólida, média dos concorrentes tracejada):

![Visão geral do dashboard](docs/hero.jpg)

**Grid de concorrentes, com o caso de borda** — cada card mostra status,
preço e pacote. O card "Casa Regaleira Hotel Boutique" é o caso que mais
importa: a regra de negócio detecta o hotel esgotado *e* extrai o sinal que o
próprio Booking expõe pra isso ("próxima melhor opção na região a partir de
R$ 1.275") em vez de simplesmente falhar:

![Grid de cards por concorrente, com um esgotado](docs/cards-concorrentes.jpg)

**Barra de pressão de ocupação**, com recomendação textual:

![Barra de pressão de ocupação da região](docs/pressao-ocupacao.jpg)

**O scraper rodando** (entrada = comando, saída = preço por tipo de quarto),
rodada real contra o Hotel Toriba:

```
$ python coletar.py --checkin 2026-08-18 --checkout 2026-08-19 --plataformas booking

--- Coletando booking / Hotel Toriba ---
  [disponível] Apartamento Externo: R$ 1858
  [disponível] Quarto Duplo Standard com Vista do Bosque: R$ 1956
  [disponível] Apartamento Standard: R$ 1956
  [disponível] Suíte com Cama King-size: R$ 1956
  [disponível] Chalé com Vista para a Floresta (2 Adultos): R$ 2726
  [disponível] Chalé Luxo: R$ 3899
  [disponível] Casa de Campo de Luxo: R$ 6233

--- Coletando booking / Casa Regaleira Hotel Boutique ---
  [esgotado] (hotel geral): -

16 linhas inseridas em db/monitor.db
```

## Stack

| Camada | Tecnologia | Por quê |
|---|---|---|
| Scraping | Playwright (Python) | Booking carrega preço via JS — `requests`/BeautifulSoup sozinho não pega |
| Parsing | BeautifulSoup | Extrair texto do HTML já renderizado pelo Playwright |
| Banco | SQLite | Zero setup, arquivo único, já dá histórico sem servidor de banco |
| Dashboard | Streamlit + Plotly | Iteração rápida, sem precisar escrever frontend |
| Testes | pytest | Fixtures com HTML real capturado, sem precisar de rede no CI |
| CI | GitHub Actions | Compila os módulos e roda a suíte a cada push |

## Como rodar localmente

Testado do zero (ambiente limpo, sem nada pré-instalado) antes de publicar:

```bash
git clone https://github.com/ronaldoribeirosm/monitor-concorrentes.git
cd monitor-concorrentes

pip install -r requirements.txt
playwright install chromium

# roda o scraper contra os concorrentes configurados em config/hoteis.json
python coletar.py --checkin 2026-09-07 --checkout 2026-09-08

# abre o dashboard em http://localhost:8501
streamlit run dashboard/app.py
```

Editar a lista de concorrentes: `config/hoteis.json` (cada um com `nome` +
`booking_url`/`trivago_url`/`airbnb_url`, `null` pra plataforma sem link ainda).

Se um site bloquear ou o scraper quebrar, `python coletar_manual.py` insere
uma linha manual direto no banco (mesmo schema, sem depender do scraper).

## Decisões técnicas

**1. Playwright em vez de `requests` + BeautifulSoup puro.**
O preço do Booking não está no HTML que o servidor devolve — ele é montado por
JavaScript no navegador depois do carregamento inicial. Um `requests.get()`
comum retorna a página sem nenhum preço. Só Playwright (ou Selenium)
renderiza o JS antes de eu poder ler o DOM final:

```python
page.goto(alvo, wait_until="domcontentloaded", timeout=45000)
page.wait_for_timeout(3500)  # dá tempo do preço ser injetado no DOM via JS
soup = BeautifulSoup(page.content(), "html.parser")  # só agora o preço existe
```

Resultado: uso Playwright só pra carregar e renderizar a página, e BeautifulSoup
pra extrair — não preciso reimplementar navegação/DOM em cima do Playwright.

**2. O Booking serve pelo menos duas estruturas de página diferentes pro
mesmo tipo de busca, e o parser precisa lidar com as duas sem quebrar.**
Descobri isso testando ao vivo: pedindo a mesma pesquisa (checkin/checkout)
pra hotéis diferentes, um mostra a tabela clássica de quartos
(`table#hprt-table`) e outro — quando está esgotado nas datas — mostra um
banner de alerta em vez da tabela. Sem tratar os dois casos, qualquer hotel
esgotado apareceria como "erro" no lugar de "esgotado":

```python
linhas = self._extrair_tabela_disponivel(soup, hotel_nome, checkin, nota, agora)
if linhas:
    return linhas

linha_esgotado = self._extrair_esgotado(soup, hotel_nome, checkin, nota, agora)
if linha_esgotado:
    return [linha_esgotado]

# nenhuma das duas estruturas bateu — provavelmente o HTML mudou de novo;
# não trava o resto da coleta, só marca a linha e segue pros próximos hotéis
self.logger.warning("Estrutura de página não reconhecida para %s", hotel_nome)
```

Bônus real: quando o hotel está esgotado, o próprio Booking expõe um sinal de
mercado ("18 hotéis 5 estrelas como este já estão indisponíveis") que eu
capturo com regex e guardo em `pacote_descricao` — é dado de graça que eu não
esperava encontrar até ver a página ao vivo.

**3. `rowspan` escondendo o nome do quarto — bug real, encontrado testando
contra dado real, não fabricado em teste.**
Na tabela clássica, quando um tipo de quarto tem mais de uma opção de preço
(com/sem café da manhã, por exemplo), o HTML usa `rowspan` na célula do nome
— e a 2ª linha em diante simplesmente **não tem** a célula de nome no DOM.
Rodando contra o Hotel Vila Inglesa real, isso apareceu como `tipo_quarto=None`
em várias linhas que na verdade eram do mesmo quarto:

```python
ultimo_tipo_quarto = None
for tr in tabela.select("tr.js-rt-block-row"):
    nome_quarto_el = tr.select_one(".hprt-roomtype-icon-link")
    if nome_quarto_el:
        ultimo_tipo_quarto = nome_quarto_el.get_text(" ", strip=True)
    tipo_quarto = ultimo_tipo_quarto  # reaproveita quando o <th> não existe nesta linha
```

Isso virou o teste `test_extrai_tabela_reaproveita_nome_do_quarto_quando_rowspan_esconde_o_th`
— fixture construída a partir da estrutura real que causou o bug.

**4. Gráfico de tendência agrupado por dia, não por timestamp exato.**
Uma rodada de `coletar.py` contra 12 hotéis leva alguns minutos — cada hotel
termina de coletar num segundo diferente. Agrupar o gráfico por
`coletado_em` exato criava uma "tendência" de preço falsa dentro da mesma
rodada (cada hotel virava um ponto diferente no eixo X, mesmo sendo a mesma
coleta). Vi isso ao vivo no primeiro teste do gráfico — a linha tinha uma
variação de centenas de reais em poucos segundos, o que não fazia sentido:

```python
historico_concorrentes = historico_concorrentes.assign(
    dia_coleta=historico_concorrentes["coletado_em"].dt.floor("D")
)
menor_por_hotel_dia = historico_concorrentes.groupby(["dia_coleta", "hotel_nome"])["preco_diaria"].min()
media_por_coleta = menor_por_hotel_dia.groupby("dia_coleta").mean().reset_index()
```

Agora cada dia de coleta vira um ponto — que é a granularidade que realmente
importa pra ver "o preço subiu conforme o feriado se aproximou".

**5. SQLite append-only em vez de upsert, e Trivago/Airbnb deixados como stub
de propósito.**
Cada coleta insere linhas novas — nunca faz update. É a única forma de o
gráfico de tendência existir; um upsert por (hotel, data) destruiria o
histórico que é o motivo do projeto existir. Em compensação, decidi *não*
automatizar Trivago e Airbnb agora: Airbnb em particular tem proteção
anti-bot desproporcionalmente mais agressiva pro benefício (é a plataforma
menos usada pelos concorrentes reais monitorados), então `scraper/airbnb.py`
e `scraper/trivago.py` levantam `NotImplementedError` de propósito, com
`coletar_manual.py` como plano B documentado — não é código quebrado, é escopo
cortado conscientemente.

## Testes

```
pytest -v   # 11 testes, sem rede, sem browser
```

O que é coberto, e por quê:

- **Parsing do HTML do Booking (`test_booking_scraper.py`)** — contra fixtures
  extraídas de páginas reais capturadas ao vivo (`tests/fixtures/`), não HTML
  inventado. Cobre os dois templates (tabela disponível / banner esgotado), a
  extração de preço exato via atributo `data-hotel-rounded-price`, o bug do
  `rowspan` do item 3 acima, e a construção de URL com checkin/checkout. Essa é
  a parte mais frágil do projeto — o Booking muda HTML sem aviso — então é a
  que mais precisa de teste de regressão.
- **Banco de dados (`test_db_models.py`)** — garante que uma coleta persiste
  exatamente como foi inserida, e principalmente que **duas coletas somam
  linhas em vez de sobrescrever** — é a premissa central do projeto (sem isso,
  não existe "evolução de preço", só a foto do dia). Escrever esse teste
  também pegou um bug real: `inserir_varias()` não criava a tabela sozinha se
  `init_db()` não tivesse sido chamado antes — corrigido tornando a função
  autossuficiente.

CI (`.github/workflows/ci.yml`) roda `python -m compileall` em todos os
módulos e a suíte inteira a cada push — sem precisar baixar navegador do
Playwright, já que os testes usam fixtures estáticas.

## O que eu faria diferente

- **Automatizaria Trivago também**, com o mesmo processo de exploração ao vivo
  usado pro Booking — não fiz por tempo, não por dificuldade técnica; Airbnb eu
  manteria manual mesmo (risco de bloqueio real pra plataforma que os
  concorrentes menos usam).
- **Trocaria o SQLite por Postgres se isso um dia rodar em mais de uma máquina
  ou precisar de coleta paralela** — hoje é arquivo único, suficiente pro
  volume de uso (rodadas esporádicas antes de feriado), mas não escalaria bem
  com escrita concorrente.
- **Adicionaria um teste de regressão de layout do Booking rodando contra a
  página real (não só fixture) 1x/semana no CI**, só pra ser avisado assim que
  o HTML mudar de novo, em vez de descobrir só na próxima coleta manual.

## Licença

Uso interno / todos os direitos reservados — ver [`LICENSE`](LICENSE). Não é
projeto open-source.
