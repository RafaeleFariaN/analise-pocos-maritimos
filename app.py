from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st

from poco import (
    COLUNAS_OBRIGATORIAS,
    LIMITE_CO2_PCT,
    LIMITE_H2S_PPM,
    CampoMaritimo,
)

st.set_page_config(
    page_title="Análise e Priorização de Poços Marítimos",
    page_icon="🛢️",
    layout="wide",
)

CAMINHO_PADRAO = Path(__file__).parent / "dados_pocos.csv"


def _carregar_modelo_bytes() -> bytes:
    if CAMINHO_PADRAO.exists():
        return CAMINHO_PADRAO.read_bytes()
    cabecalho = ",".join(COLUNAS_OBRIGATORIAS) + "\n"
    exemplo = "Poco A,2.0,3000,60.0,24.5,15,2.3\n"
    return (cabecalho + exemplo).encode("utf-8")


# ---------------- Barra lateral ----------------
st.sidebar.header("Configurações da Análise")

arquivo_enviado = st.sidebar.file_uploader(
    "Upload de CSV de poços (opcional)",
    type=["csv"],
    help="Envie um arquivo CSV no mesmo padrão de colunas para recalcular tudo automaticamente.",
)

st.sidebar.download_button(
    label="Baixar CSV modelo",
    data=_carregar_modelo_bytes(),
    file_name="dados_pocos_modelo.csv",
    mime="text/csv",
)

st.sidebar.divider()
st.sidebar.subheader("Parâmetro econômico")
corte_so = st.sidebar.slider(
    "Corte de saturação de óleo — So (%)",
    min_value=30,
    max_value=80,
    value=55,
    step=1,
    help="Define quais profundidades entram na zona produtora. Não é um valor fixo: varia conforme demanda e preço do óleo.",
)

st.sidebar.divider()
st.sidebar.subheader("Pesos da priorização")
peso_prox = st.sidebar.slider("Proximidade da plataforma", 0, 10, 4)
peso_qual = st.sidebar.slider("Qualidade do petróleo (So + °API)", 0, 10, 4)
peso_seg = st.sidebar.slider("Segurança (baixo H₂S e CO₂)", 0, 10, 2)

if peso_prox + peso_qual + peso_seg == 0:
    st.sidebar.info("Todos os pesos estão em 0: usando pesos iguais automaticamente.")

# ---------------- Carregamento dos dados ----------------
st.title("Análise e Priorização de Poços Marítimos")
st.caption(
    "Comparação entre múltiplos poços para apoiar a decisão de qual produzir primeiro, "
    "combinando proximidade da plataforma, qualidade do petróleo e riscos químicos. "
    "Base padrão composta por dados sintéticos (detalhes na aba Metodologia e Dados)."
)

try:
    if arquivo_enviado is not None:
        campo = CampoMaritimo.carregar_csv(arquivo_enviado)
        st.sidebar.success(f"Arquivo carregado: {arquivo_enviado.name}")
    elif CAMINHO_PADRAO.exists():
        campo = CampoMaritimo.carregar_csv(str(CAMINHO_PADRAO))
    else:
        st.error(
            "Arquivo padrão 'dados_pocos.csv' não encontrado. "
            "Verifique o repositório ou envie um CSV pela barra lateral."
        )
        st.stop()
except ValueError as erro:
    st.error(f"Erro ao validar o CSV: {erro}")
    st.stop()
except Exception as erro:
    st.error(f"Erro inesperado ao processar os dados: {erro}")
    st.stop()

df_comp = campo.comparar(
    corte_so=corte_so,
    peso_prox=peso_prox,
    peso_qual=peso_qual,
    peso_seg=peso_seg,
)

aba_geral, aba_detalhe, aba_metodo = st.tabs(
    ["Visão Geral e Comparação", "Detalhamento por Poço", "Metodologia e Dados"]
)

# ---------------- Aba 1: Visão Geral ----------------
with aba_geral:
    lider = df_comp.iloc[0]

    if lider["viavel"]:
        st.success(
            f"**Prioridade recomendada para produção: {lider['poco']}** "
            f"(nota **{lider['nota_final']:.2f}/10** | distância: **{lider['distancia_km']:.1f} km** | "
            f"So médio: **{lider['so_medio']:.1f}%** | °API médio: **{lider['api_medio']:.1f}** | "
            f"status: **{lider['status_alerta']}**)."
        )
    else:
        st.warning(
            f"Nenhum poço possui zona produtora acima do corte econômico atual (So ≥ {corte_so}%). "
            "Reduza o corte na barra lateral para avaliar alternativas."
        )

    # Indicadores gerais do campo
    total_pocos = len(df_comp)
    total_produtores = int(df_comp["trechos_produtores"].sum())
    mais_proximo = df_comp.loc[df_comp["distancia_km"].idxmin()]
    df_viaveis = df_comp[df_comp["viavel"]]
    qtd_alertas = int(df_comp["tem_alerta"].sum())

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Poços analisados", total_pocos)
    c2.metric("Trechos produtores", total_produtores)
    c3.metric(
        "Mais próximo",
        mais_proximo["poco"],
        f"{mais_proximo['distancia_km']:.1f} km",
        delta_color="off",
    )
    if not df_viaveis.empty:
        melhor_qual = df_viaveis.loc[df_viaveis["api_medio"].idxmax()]
        c4.metric(
            "Melhor óleo (°API)",
            melhor_qual["poco"],
            f"{melhor_qual['api_medio']:.1f} °API",
            delta_color="off",
        )
    else:
        c4.metric("Melhor óleo (°API)", "Nenhum")
    c5.metric("Poços com alerta de gás", f"{qtd_alertas}/{total_pocos}")

    st.subheader("Ranking comparativo")
    df_tabela = df_comp[
        [
            "ranking",
            "poco",
            "distancia_km",
            "trechos_produtores",
            "so_medio",
            "api_medio",
            "h2s_max",
            "co2_max",
            "status_alerta",
            "nota_final",
        ]
    ].copy()
    for col, casas in [
        ("distancia_km", 1),
        ("so_medio", 1),
        ("api_medio", 1),
        ("h2s_max", 1),
        ("co2_max", 1),
        ("nota_final", 2),
    ]:
        df_tabela[col] = df_tabela[col].round(casas)

    df_tabela.columns = [
        "Ranking",
        "Poço",
        "Distância (km)",
        "Trechos prod.",
        "So médio (%)",
        "°API médio",
        "Pico H₂S (ppm)",
        "Pico CO₂ (%)",
        "Status químico",
        "Nota final (0–10)",
    ]
    st.dataframe(df_tabela, hide_index=True)

    nao_viaveis = df_comp[~df_comp["viavel"]]["poco"].tolist()
    if nao_viaveis:
        st.caption(
            f"Nota: {', '.join(nao_viaveis)} recebeu pontuação 0,00 porque não possui "
            f"profundidades com So ≥ {corte_so}%."
        )

    # Gráficos comparativos
    col_esq, col_dir = st.columns(2)

    with col_esq:
        df_plot = df_comp.copy()
        df_plot["tamanho_bolha"] = df_plot["trechos_produtores"].clip(lower=1)
        fig_disp = px.scatter(
            df_plot,
            x="distancia_km",
            y="so_medio",
            size="tamanho_bolha",
            color="status_alerta",
            text="poco",
            color_discrete_map={
                "Sem alerta": "#1f9d55",
                "Com alerta de gás": "#d64545",
            },
            hover_data={
                "tamanho_bolha": False,
                "distancia_km": ":.1f",
                "so_medio": ":.1f",
                "api_medio": ":.1f",
                "trechos_produtores": True,
                "h2s_max": ":.1f",
                "co2_max": ":.1f",
                "nota_final": ":.2f",
            },
            labels={
                "distancia_km": "Distância da plataforma (km)",
                "so_medio": "So médio na zona produtora (%)",
                "status_alerta": "Status químico",
                "api_medio": "°API médio",
                "trechos_produtores": "Trechos produtores",
                "h2s_max": "Pico H₂S (ppm)",
                "co2_max": "Pico CO₂ (%)",
                "nota_final": "Nota final",
            },
            title="Distância × Qualidade do Óleo (tamanho = trechos produtores)",
            size_max=42,
        )
        fig_disp.update_traces(textposition="top center")
        fig_disp.update_layout(height=420)
        st.plotly_chart(fig_disp)

    with col_dir:
        df_bar = df_comp[["poco", "contrib_prox", "contrib_qual", "contrib_seg"]].melt(
            id_vars="poco",
            var_name="Criterio",
            value_name="Pontos",
        )
        mapa_criterios = {
            "contrib_prox": "Proximidade",
            "contrib_qual": "Qualidade (So + °API)",
            "contrib_seg": "Segurança (Gases)",
        }
        df_bar["Criterio"] = df_bar["Criterio"].map(mapa_criterios)
        fig_bar = px.bar(
            df_bar,
            x="poco",
            y="Pontos",
            color="Criterio",
            barmode="stack",
            category_orders={"poco": df_comp["poco"].tolist()},
            color_discrete_map={
                "Proximidade": "#2563eb",
                "Qualidade (So + °API)": "#0d9488",
                "Segurança (Gases)": "#f59e0b",
            },
            labels={
                "poco": "Poço",
                "Pontos": "Contribuição na nota (0 a 10)",
                "Criterio": "Critério",
            },
            title="Composição da Nota de Prioridade",
        )
        fig_bar.update_layout(height=420, yaxis_range=[0, 10.5])
        st.plotly_chart(fig_bar)

    # Insight dinâmico para apoiar apresentação e Form 5
    st.subheader("Insight da visualização")
    if total_pocos == 1:
        st.info(
            "Apenas 1 poço está carregado no momento. Suba um CSV com múltiplos poços "
            "para habilitar a comparação estratégica."
        )
    elif not lider["viavel"]:
        st.info(
            f"Com o corte econômico em **So ≥ {corte_so}%**, nenhum poço é viável. "
            "Esse efeito mostra na prática como o corte econômico regula o aproveitamento do reservatório."
        )
    else:
        segundo = df_comp.iloc[1]
        partes = [
            f"Com os pesos atuais (**Proximidade: {peso_prox}**, **Qualidade: {peso_qual}**, **Segurança: {peso_seg}**), "
            f"**{lider['poco']}** lidera com **{lider['nota_final']:.2f}** pontos."
        ]
        if segundo["viavel"]:
            partes.append(
                f"Ele supera **{segundo['poco']}** (**{segundo['nota_final']:.2f}** pontos) "
                f"por uma diferença de **{lider['nota_final'] - segundo['nota_final']:.2f}**."
            )
        if lider["tem_alerta"]:
            partes.append(
                "Atenção: o líder apresenta **alerta de gás (H₂S/CO₂)** — priorizá-lo exige "
                "dimensionar proteção e tratamento adequado desde o início."
            )
        elif mais_proximo["poco"] != lider["poco"]:
            partes.append(
                f"Embora **{mais_proximo['poco']}** esteja mais perto ({mais_proximo['distancia_km']:.1f} km), "
                f"o trade-off entre qualidade do óleo e segurança favoreceu **{lider['poco']}**."
            )
        else:
            partes.append(
                f"**{lider['poco']}** também é o poço mais próximo ({lider['distancia_km']:.1f} km) "
                "e não ultrapassa os limites críticos de gás."
            )
        st.info(" ".join(partes))

# ---------------- Aba 2: Detalhamento por Poço ----------------
with aba_detalhe:
    nome_escolhido = st.selectbox(
        "Selecione o poço para inspeção individual",
        campo.nomes_pocos(),
    )
    poco_sel = campo.obter_poco(nome_escolhido)
    resumo_sel = poco_sel.resumo(corte_so)
    picos = poco_sel.picos_gases()

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Distância da plataforma", f"{resumo_sel['distancia_km']:.1f} km")
    m2.metric("Amostras carregadas", resumo_sel["total_amostras"])
    m3.metric("Trechos produtores", resumo_sel["trechos_produtores"])
    if resumo_sel["trechos_produtores"] > 0:
        m4.metric(
            "Qualidade média (zona prod.)",
            f"{resumo_sel['so_medio']:.1f}% So",
            f"{resumo_sel['api_medio']:.1f} °API",
            delta_color="off",
        )
    else:
        m4.metric("Qualidade média (zona prod.)", "Sem trecho")

    st.subheader("Alertas de segurança (pior cenário)")
    ca, cb = st.columns(2)
    with ca:
        if picos["alerta_h2s"]:
            profs_txt = ", ".join(f"{p:.0f} m" for p in picos["profs_alerta_h2s"])
            st.error(
                f"**Alerta H₂S:** pico de **{picos['h2s_max']:.1f} ppm** em "
                f"**{picos['prof_h2s_max']:.0f} m** (limite: {LIMITE_H2S_PPM:.0f} ppm). "
                f"Profundidades acima do limite: {profs_txt}."
            )
        else:
            st.success(
                f"**H₂S dentro do limite:** pico de **{picos['h2s_max']:.1f} ppm** "
                f"em {picos['prof_h2s_max']:.0f} m (limite: {LIMITE_H2S_PPM:.0f} ppm)."
            )

    with cb:
        if picos["alerta_co2"]:
            profs_txt = ", ".join(f"{p:.0f} m" for p in picos["profs_alerta_co2"])
            st.error(
                f"**Alerta CO₂:** pico de **{picos['co2_max']:.1f}%** em "
                f"**{picos['prof_co2_max']:.0f} m** (limite: {LIMITE_CO2_PCT:.1f}%). "
                f"Profundidades acima do limite: {profs_txt}."
            )
        else:
            st.success(
                f"**CO₂ dentro do limite:** pico de **{picos['co2_max']:.1f}%** "
                f"em {picos['prof_co2_max']:.0f} m (limite: {LIMITE_CO2_PCT:.1f}%)."
            )

    if picos["profs_alerta_combinado"]:
        profs_comb = ", ".join(f"{p:.0f} m" for p in picos["profs_alerta_combinado"])
        st.warning(
            f"**Risco combinado:** H₂S e CO₂ ultrapassam os limites simultaneamente em "
            f"**{profs_comb}**. O tratamento e a proteção devem ser dimensionados em conjunto para esse trecho."
        )

    st.subheader("Tabela de medições")
    apenas_prod = st.checkbox(
        f"Mostrar apenas zonas produtoras (So ≥ {corte_so}%)",
        value=True,
    )
    df_amostras = poco_sel.tabela_amostras(corte_so=corte_so, apenas_produtoras=apenas_prod)
    if df_amostras.empty:
        st.info(f"Nenhuma profundidade atingiu So ≥ {corte_so}% neste poço.")
    else:
        st.dataframe(df_amostras, hide_index=True)

    st.subheader("Perfil por profundidade")
    df_perfil = poco_sel.dados_perfil()
    g1, g2, g3 = st.columns(3)

    with g1:
        fig_so = px.line(
            df_perfil,
            x="so_pct",
            y="profundidade_m",
            markers=True,
            labels={"so_pct": "So (%)", "profundidade_m": "Profundidade (m)"},
            title="Saturação de óleo (So)",
        )
        fig_so.add_vline(
            x=corte_so,
            line_dash="dash",
            line_color="#1f9d55",
            annotation_text=f"Corte {corte_so}%",
        )
        min_so = min(df_perfil["so_pct"].min(), corte_so) - 5
        max_so = max(df_perfil["so_pct"].max(), corte_so) + 5
        fig_so.update_layout(
            height=380,
            xaxis_range=[max(0, min_so), min(100, max_so)],
            yaxis=dict(autorange="reversed"),
        )
        st.plotly_chart(fig_so)

    with g2:
        fig_h2s = px.line(
            df_perfil,
            x="h2s_ppm",
            y="profundidade_m",
            markers=True,
            labels={"h2s_ppm": "H₂S (ppm)", "profundidade_m": "Profundidade (m)"},
            title="Perfil de H₂S",
        )
        fig_h2s.add_vline(
            x=LIMITE_H2S_PPM,
            line_dash="dash",
            line_color="#d64545",
            annotation_text="Limite 20 ppm",
        )
        max_h2s = max(df_perfil["h2s_ppm"].max(), LIMITE_H2S_PPM) * 1.15
        fig_h2s.update_layout(
            height=380,
            xaxis_range=[0, max_h2s],
            yaxis=dict(autorange="reversed"),
        )
        st.plotly_chart(fig_h2s)

    with g3:
        fig_co2 = px.line(
            df_perfil,
            x="co2_pct",
            y="profundidade_m",
            markers=True,
            labels={"co2_pct": "CO₂ (%)", "profundidade_m": "Profundidade (m)"},
            title="Perfil de CO₂",
        )
        fig_co2.add_vline(
            x=LIMITE_CO2_PCT,
            line_dash="dash",
            line_color="#d64545",
            annotation_text="Limite 3,0%",
        )
        max_co2 = max(df_perfil["co2_pct"].max(), LIMITE_CO2_PCT) * 1.15
        fig_co2.update_layout(
            height=380,
            xaxis_range=[0, max_co2],
            yaxis=dict(autorange="reversed"),
        )
        st.plotly_chart(fig_co2)

# ---------------- Aba 3: Metodologia e Dados ----------------
with aba_metodo:
    st.subheader("Nota metodológica — uso de dados sintéticos")
    st.markdown(
        """
        Na indústria de petróleo e gás, não é possível obter de forma aberta e precisa um conjunto
        completo de medições reais reunindo todos os parâmetros exigidos por esta análise integrada,
        em razão de duas barreiras principais:

        * **Sigilo comercial:** registros detalhados de reservatório e propriedades dos fluidos são
          estratégicos e protegidos pelas operadoras.
        * **Logística de custódia:** restrições de posse, tramitação e liberação das medições brutas
          dificultam o acesso integral por profundidade.

        Por isso, a base padrão (`dados_pocos.csv`) utiliza **dados sintéticos** construídos em faixas
        compatíveis com cenários de poços marítimos. Ainda assim, a arquitetura está pronta para receber
        **dados reais via upload de CSV**, recalculando o ranking, os gráficos e os alertas automaticamente.
        """
    )

    st.subheader("Como a nota de prioridade é calculada")
    st.markdown(
        f"""
        Cada critério é convertido para uma escala de **0 a 10** e multiplicado pelo peso escolhido na barra lateral:

        * **Proximidade da plataforma:** escala normalizada e invertida entre os poços do arquivo
          (quanto menor a distância em km, maior a nota).
        * **Qualidade do petróleo:** média entre as notas normalizadas de **So médio (%)** e **°API médio**
          considerando apenas as profundidades dentro da zona produtora (`So ≥ {corte_so}%`).
        * **Segurança química:** avalia os picos de **H₂S** (limite `{LIMITE_H2S_PPM:.0f} ppm`) e
          **CO₂** (limite `{LIMITE_CO2_PCT:.1f}%`). Quanto mais próximos ou acima do limite, menor a nota.
        * **Trava de viabilidade:** poços sem nenhuma profundidade acima do corte econômico recebem
          pontuação final `0,00`.
        """
    )

    st.subheader("Padrão de colunas para upload de CSV")
    st.markdown(
        """
        | Coluna | Descrição | Formato |
        | :--- | :--- | :--- |
        | `poco` | Nome identificador do poço | Texto (ex.: `Poco D`) |
        | `distancia_km` | Distância até a plataforma | Número ≥ 0 (km) |
        | `profundidade_m` | Profundidade medida | Número (m) |
        | `so_pct` | Saturação de óleo | Número de 0 a 100 (%) |
        | `grau_api` | Grau API do óleo | Número |
        | `h2s_ppm` | Concentração de H₂S | Número ≥ 0 (ppm) |
        | `co2_pct` | Concentração de CO₂ | Número ≥ 0 (%) |

        *Separador: vírgula (`,`). Decimal: ponto (`.`).*
        """
    )
