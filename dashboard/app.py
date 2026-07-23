"""Dashboard Streamlit — só leitura, o scraper roda separado (via coletar.py).

Uso:
    streamlit run dashboard/app.py
"""
import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, str(Path(__file__).parent.parent))

from db.models import DB_PATH, get_connection

MEU_HOTEL_PRECOS_PATH = Path(__file__).parent / "meu_hotel_precos.json"
CONFIG_PATH = Path(__file__).parent.parent / "config" / "hoteis.json"

st.set_page_config(page_title="Monitor de Concorrentes — Campos do Jordão", layout="wide")


def formatar_reais(valor) -> str:
    if valor is None or (isinstance(valor, float) and pd.isna(valor)):
        return "-"
    return f"R$ {valor:,.0f}".replace(",", ".")


@st.cache_data(ttl=60)
def carregar_dados() -> pd.DataFrame:
    if not DB_PATH.exists():
        return pd.DataFrame()
    conn = get_connection()
    try:
        df = pd.read_sql("SELECT * FROM coletas", conn, parse_dates=["coletado_em"])
    finally:
        conn.close()
    return df


def carregar_meu_hotel_nome() -> str:
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return json.load(f)["meu_hotel"]["nome"]


def carregar_precos_meu_hotel() -> dict:
    if MEU_HOTEL_PRECOS_PATH.exists():
        with open(MEU_HOTEL_PRECOS_PATH, encoding="utf-8") as f:
            return json.load(f)
    return {}


def salvar_precos_meu_hotel(precos: dict) -> None:
    with open(MEU_HOTEL_PRECOS_PATH, "w", encoding="utf-8") as f:
        json.dump(precos, f, ensure_ascii=False, indent=2)


def registrar_preco_meu_hotel(precos: dict, data_pesquisada: str, preco: float) -> None:
    """Acrescenta um ponto no histórico (não sobrescreve) pra formar a série de tendência."""
    historico = precos.setdefault(data_pesquisada, [])
    historico.append({"registrado_em": datetime.now().isoformat(timespec="seconds"), "preco": preco})
    salvar_precos_meu_hotel(precos)


def preco_atual_meu_hotel(precos: dict, data_pesquisada: str) -> float:
    historico = precos.get(data_pesquisada, [])
    return historico[-1]["preco"] if historico else 0.0


meu_hotel_nome = carregar_meu_hotel_nome()
df = carregar_dados()

if df.empty:
    st.title("Monitor de Concorrentes — Campos do Jordão")
    st.warning(
        "Ainda não há dados coletados. Rode `python coletar.py --checkin AAAA-MM-DD "
        "--checkout AAAA-MM-DD` a partir da pasta do projeto pra popular o banco."
    )
    st.stop()

# --- Sidebar: filtros ---
st.sidebar.header("Filtros")
datas_disponiveis = sorted(df["data_pesquisada"].dropna().unique(), reverse=True)
data_selecionada = st.sidebar.selectbox("Data pesquisada (check-in)", datas_disponiveis)

hoteis_disponiveis = sorted(df["hotel_nome"].dropna().unique())
hoteis_selecionados = st.sidebar.multiselect(
    "Concorrentes", hoteis_disponiveis, default=hoteis_disponiveis
)

plataformas_disponiveis = sorted(df["plataforma"].dropna().unique())
plataformas_selecionadas = st.sidebar.multiselect(
    "Plataformas", plataformas_disponiveis, default=plataformas_disponiveis
)

st.sidebar.divider()
st.sidebar.subheader(f"Preço do {meu_hotel_nome}")
precos_meu_hotel = carregar_precos_meu_hotel()
seu_preco = st.sidebar.number_input(
    f"Diária nesta data ({data_selecionada})",
    min_value=0.0, value=float(preco_atual_meu_hotel(precos_meu_hotel, str(data_selecionada))), step=10.0,
    help="Preenchimento manual — o dashboard não faz scraping do próprio hotel. "
         "Cada vez que você salva, um ponto novo entra no histórico (pra formar a tendência).",
)
if st.sidebar.button("Salvar preço"):
    registrar_preco_meu_hotel(precos_meu_hotel, str(data_selecionada), seu_preco)
    st.sidebar.success("Salvo.")

# --- Filtragem: só a coleta mais recente de cada hotel/plataforma pra essa data ---
filtrado = df[
    (df["data_pesquisada"] == data_selecionada)
    & (df["hotel_nome"].isin(hoteis_selecionados))
    & (df["plataforma"].isin(plataformas_selecionadas))
].sort_values("coletado_em")

if not filtrado.empty:
    ultimo_ts = filtrado.groupby(["hotel_nome", "plataforma"])["coletado_em"].transform("max")
    ultima_coleta = filtrado[filtrado["coletado_em"] == ultimo_ts]
else:
    ultima_coleta = filtrado

# --- Métricas derivadas ---
disponiveis = ultima_coleta[ultima_coleta["disponivel"] == 1]
menor_preco_por_hotel = disponiveis.groupby("hotel_nome")["preco_diaria"].min()
vagas_por_hotel = disponiveis.groupby("hotel_nome")["tipo_quarto"].nunique()

total_hoteis = ultima_coleta["hotel_nome"].nunique()
esgotados_hoteis = total_hoteis - menor_preco_por_hotel.index.nunique()
pressao = (esgotados_hoteis / total_hoteis) if total_hoteis else 0.0

mediana_concorrentes = menor_preco_por_hotel.median() if not menor_preco_por_hotel.empty else None

if seu_preco and not menor_preco_por_hotel.empty:
    precos_ranking = sorted([seu_preco, *menor_preco_por_hotel.tolist()])
    posicao = precos_ranking.index(seu_preco) + 1
    texto_posicao = f"{posicao}º mais barato de {len(precos_ranking)}"
else:
    texto_posicao = "informe seu preço"

# =========================================================
# Cabeçalho
# =========================================================
col1, col2 = st.columns([3, 1])
with col1:
    st.caption(f"Data pesquisada: {data_selecionada}")
    st.subheader(f"{meu_hotel_nome} vs. {total_hoteis} concorrentes")
with col2:
    if pressao >= 0.6:
        st.warning("🔥 Demanda alta", icon="🔥")
    elif pressao >= 0.3:
        st.info("🙂 Demanda normal", icon="🙂")
    else:
        st.success("🧊 Demanda baixa", icon="🧊")

# =========================================================
# Métricas
# =========================================================
c1, c2, c3, c4 = st.columns(4)
c1.metric(f"{meu_hotel_nome} (seu preço)", formatar_reais(seu_preco) if seu_preco else "não informado")
c2.metric(
    "Mediana concorrentes",
    formatar_reais(mediana_concorrentes),
    delta=(f"{formatar_reais(seu_preco - mediana_concorrentes)} vs você"
           if seu_preco and mediana_concorrentes is not None else None),
)
c3.metric("Sua posição", texto_posicao)
c4.metric("Concorrentes esgotados", f"{esgotados_hoteis} de {total_hoteis}" if total_hoteis else "-")

st.divider()

# =========================================================
# Gráfico de tendência — seu preço (sólido) vs média concorrentes (tracejado)
# =========================================================
st.markdown("**Evolução de preço nos dias que antecederam a data pesquisada**")

historico_concorrentes = df[
    (df["data_pesquisada"] == data_selecionada)
    & (df["hotel_nome"].isin(hoteis_selecionados))
    & (df["plataforma"].isin(plataformas_selecionadas))
    & (df["disponivel"] == 1)
]

fig = go.Figure()
tem_dados_grafico = False

if not historico_concorrentes.empty:
    historico_concorrentes = historico_concorrentes.assign(
        dia_coleta=historico_concorrentes["coletado_em"].dt.floor("D")
    )
    # menor preço por hotel em cada dia de coleta, depois a média entre hotéis nesse dia
    # (uma rodada de coletar.py leva alguns minutos e cada hotel termina num segundo
    # diferente — agrupar por dia evita tratar isso como uma falsa variação de preço)
    menor_por_hotel_dia = (
        historico_concorrentes.groupby(["dia_coleta", "hotel_nome"])["preco_diaria"].min()
    )
    media_por_coleta = menor_por_hotel_dia.groupby("dia_coleta").mean().reset_index()
    media_por_coleta.columns = ["dia_coleta", "preco_diaria"]
    fig.add_trace(go.Scatter(
        x=media_por_coleta["dia_coleta"], y=media_por_coleta["preco_diaria"],
        name="Média concorrentes", line=dict(width=2, dash="dash"), mode="lines+markers",
    ))
    tem_dados_grafico = True

historico_seu_hotel = precos_meu_hotel.get(str(data_selecionada), [])
if historico_seu_hotel:
    hist_df = pd.DataFrame(historico_seu_hotel)
    fig.add_trace(go.Scatter(
        x=pd.to_datetime(hist_df["registrado_em"]), y=hist_df["preco"],
        name=meu_hotel_nome, line=dict(width=2), mode="lines+markers",
    ))
    tem_dados_grafico = True

if tem_dados_grafico:
    fig.update_layout(height=280, margin=dict(l=0, r=0, t=10, b=0), legend=dict(orientation="h", y=1.15))
    st.plotly_chart(fig, use_container_width=True)
else:
    st.info("Sem histórico suficiente ainda — colete em dias diferentes (ou salve seu preço mais de uma vez) pra ver a tendência.")

st.divider()

# =========================================================
# Grid de cards por concorrente
# =========================================================
st.markdown("**Comparativo por concorrente**")

if ultima_coleta.empty:
    st.info("Nenhum dado para os filtros selecionados.")
else:
    nomes_concorrentes = sorted(ultima_coleta["hotel_nome"].unique())
    cards = [("__meu_hotel__", meu_hotel_nome)] + [(nome, nome) for nome in nomes_concorrentes]

    POR_LINHA = 4
    for inicio in range(0, len(cards), POR_LINHA):
        linha_cards = cards[inicio:inicio + POR_LINHA]
        cols = st.columns(POR_LINHA)
        for col, (chave, nome_exibido) in zip(cols, linha_cards):
            with col:
                borda = chave == "__meu_hotel__"
                with st.container(border=True):
                    if chave == "__meu_hotel__":
                        st.badge("Seu hotel", icon="🏠", color="violet")
                        st.markdown(f"**{nome_exibido}**")
                        st.markdown(f"### {formatar_reais(seu_preco) if seu_preco else '—'}")
                        st.caption("preço informado manualmente")
                    else:
                        preco = menor_preco_por_hotel.get(nome_exibido)
                        vagas = vagas_por_hotel.get(nome_exibido, 0)
                        if preco is not None:
                            st.badge(f"{int(vagas)} vagas", icon="✅", color="green")
                        else:
                            st.badge("Esgotado", icon="⛔", color="red")
                        st.markdown(f"**{nome_exibido}**")
                        st.markdown(f"### {formatar_reais(preco)}")
                        linha_hotel = ultima_coleta[ultima_coleta["hotel_nome"] == nome_exibido].iloc[0]
                        pacote = linha_hotel["pacote_descricao"] or "sem observações"
                        st.caption(pacote[:120] + ("…" if len(pacote) > 120 else ""))

st.divider()

# =========================================================
# Barra de pressão de ocupação
# =========================================================
st.markdown("**Pressão de ocupação da região**")
st.progress(min(pressao, 1.0), text=f"{int(pressao * 100)}% dos concorrentes esgotados")
if pressao > 0.6:
    st.caption("⚠️ Demanda alta na região — pode ser hora de reavaliar seu preço.")
elif pressao > 0.3:
    st.caption("Demanda moderada — vale acompanhar de perto conforme a data se aproxima.")
else:
    st.caption("Demanda baixa — ainda há bastante oferta disponível na região.")

with st.expander("Ver todos os dados coletados (bruto)"):
    st.dataframe(df.sort_values("coletado_em", ascending=False), use_container_width=True, hide_index=True)
