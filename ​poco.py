from typing import IO, Union
import pandas as pd

LIMITE_H2S_PPM = 20.0
LIMITE_CO2_PCT = 3.0

COLUNAS_OBRIGATORIAS = [
    "poco",
    "distancia_km",
    "profundidade_m",
    "so_pct",
    "grau_api",
    "h2s_ppm",
    "co2_pct",
]


class AmostraProfundidade:
    """Representa uma medição individual em uma profundidade do poço."""

    def __init__(
        self,
        profundidade_m: float,
        so_pct: float,
        grau_api: float,
        h2s_ppm: float,
        co2_pct: float,
    ) -> None:
        self.profundidade_m = float(profundidade_m)
        self.so_pct = float(so_pct)
        self.grau_api = float(grau_api)
        self.h2s_ppm = float(h2s_ppm)
        self.co2_pct = float(co2_pct)

    def eh_produtora(self, corte_so: float) -> bool:
        return self.so_pct >= corte_so

    def tem_alerta_h2s(self, limite: float = LIMITE_H2S_PPM) -> bool:
        return self.h2s_ppm > limite

    def tem_alerta_co2(self, limite: float = LIMITE_CO2_PCT) -> bool:
        return self.co2_pct > limite

    def para_dict(self, corte_so: float) -> dict:
        return {
            "Profundidade (m)": round(self.profundidade_m, 0),
            "So (%)": round(self.so_pct, 1),
            "°API": round(self.grau_api, 1),
            "H₂S (ppm)": round(self.h2s_ppm, 1),
            "CO₂ (%)": round(self.co2_pct, 1),
            "Zona produtora": "Sim" if self.eh_produtora(corte_so) else "Não",
            "Alerta H₂S": "Acima do limite" if self.tem_alerta_h2s() else "OK",
            "Alerta CO₂": "Acima do limite" if self.tem_alerta_co2() else "OK",
        }


class PocoMaritimo:
    """Usa composição para reunir objetos AmostraProfundidade de um poço."""

    def __init__(
        self,
        nome: str,
        distancia_km: float,
        amostras: list[AmostraProfundidade] | None = None,
    ) -> None:
        self.nome = nome
        self.distancia_km = float(distancia_km)
        self.amostras: list[AmostraProfundidade] = list(amostras) if amostras else []

    def adicionar_amostra(self, amostra: AmostraProfundidade) -> None:
        self.amostras.append(amostra)

    def zonas_produtoras(self, corte_so: float) -> list[AmostraProfundidade]:
        return [a for a in self.amostras if a.eh_produtora(corte_so)]

    def qualidade_media(self, corte_so: float) -> tuple[float, float]:
        produtoras = self.zonas_produtoras(corte_so)
        if not produtoras:
            return 0.0, 0.0
        so_medio = sum(a.so_pct for a in produtoras) / len(produtoras)
        api_medio = sum(a.grau_api for a in produtoras) / len(produtoras)
        return so_medio, api_medio

    def picos_gases(
        self,
        limite_h2s: float = LIMITE_H2S_PPM,
        limite_co2: float = LIMITE_CO2_PCT,
    ) -> dict:
        if not self.amostras:
            return {
                "h2s_max": 0.0,
                "prof_h2s_max": 0.0,
                "alerta_h2s": False,
                "profs_alerta_h2s": [],
                "co2_max": 0.0,
                "prof_co2_max": 0.0,
                "alerta_co2": False,
                "profs_alerta_co2": [],
                "profs_alerta_combinado": [],
                "tem_alerta": False,
            }

        pior_h2s = max(self.amostras, key=lambda a: a.h2s_ppm)
        pior_co2 = max(self.amostras, key=lambda a: a.co2_pct)

        profs_h2s = sorted(
            a.profundidade_m for a in self.amostras if a.tem_alerta_h2s(limite_h2s)
        )
        profs_co2 = sorted(
            a.profundidade_m for a in self.amostras if a.tem_alerta_co2(limite_co2)
        )
        profs_combinado = sorted(set(profs_h2s) & set(profs_co2))

        alerta_h2s = len(profs_h2s) > 0
        alerta_co2 = len(profs_co2) > 0

        return {
            "h2s_max": pior_h2s.h2s_ppm,
            "prof_h2s_max": pior_h2s.profundidade_m,
            "alerta_h2s": alerta_h2s,
            "profs_alerta_h2s": profs_h2s,
            "co2_max": pior_co2.co2_pct,
            "prof_co2_max": pior_co2.profundidade_m,
            "alerta_co2": alerta_co2,
            "profs_alerta_co2": profs_co2,
            "profs_alerta_combinado": profs_combinado,
            "tem_alerta": alerta_h2s or alerta_co2,
        }

    def tabela_amostras(
        self, corte_so: float, apenas_produtoras: bool = True
    ) -> pd.DataFrame:
        lista = self.zonas_produtoras(corte_so) if apenas_produtoras else self.amostras
        lista_ordenada = sorted(lista, key=lambda a: a.profundidade_m)
        if not lista_ordenada:
            return pd.DataFrame(
                columns=[
                    "Profundidade (m)",
                    "So (%)",
                    "°API",
                    "H₂S (ppm)",
                    "CO₂ (%)",
                    "Zona produtora",
                    "Alerta H₂S",
                    "Alerta CO₂",
                ]
            )
        return pd.DataFrame([a.para_dict(corte_so) for a in lista_ordenada])

    def dados_perfil(self) -> pd.DataFrame:
        lista_ordenada = sorted(self.amostras, key=lambda a: a.profundidade_m)
        return pd.DataFrame(
            [
                {
                    "profundidade_m": a.profundidade_m,
                    "so_pct": a.so_pct,
                    "grau_api": a.grau_api,
                    "h2s_ppm": a.h2s_ppm,
                    "co2_pct": a.co2_pct,
                }
                for a in lista_ordenada
            ]
        )

    def resumo(self, corte_so: float) -> dict:
        produtoras = self.zonas_produtoras(corte_so)
        so_medio, api_medio = self.qualidade_media(corte_so)
        picos = self.picos_gases()
        return {
            "poco": self.nome,
            "distancia_km": self.distancia_km,
            "total_amostras": len(self.amostras),
            "trechos_produtores": len(produtoras),
            "so_medio": so_medio,
            "api_medio": api_medio,
            "h2s_max": picos["h2s_max"],
            "prof_h2s_max": picos["prof_h2s_max"],
            "co2_max": picos["co2_max"],
            "prof_co2_max": picos["prof_co2_max"],
            "alerta_h2s": picos["alerta_h2s"],
            "alerta_co2": picos["alerta_co2"],
            "tem_alerta": picos["tem_alerta"],
            "status_alerta": (
                "Com alerta de gás" if picos["tem_alerta"] else "Sem alerta"
            ),
        }


class CampoMaritimo:
    """Reúne múltiplos objetos PocoMaritimo para comparação e priorização."""

    def __init__(self, pocos: list[PocoMaritimo]) -> None:
        self.pocos = pocos

    @classmethod
    def carregar_csv(cls, fonte: Union[str, IO]) -> "CampoMaritimo":
        if hasattr(fonte, "seek"):
            fonte.seek(0)

        try:
            df = pd.read_csv(fonte, encoding="utf-8-sig")
        except Exception as erro:
            raise ValueError(
                "Não foi possível ler o CSV. Verifique se o separador é vírgula "
                "e se os números usam ponto como decimal."
            ) from erro

        df.columns = [str(c).strip().lower() for c in df.columns]
        faltantes = [c for c in COLUNAS_OBRIGATORIAS if c not in df.columns]
        if faltantes:
            raise ValueError(
                f"Colunas obrigatórias ausentes no CSV: {', '.join(faltantes)}. "
                f"Padrão esperado: {', '.join(COLUNAS_OBRIGATORIAS)}."
            )

        if df.empty:
            raise ValueError("O arquivo CSV está vazio.")

        df = df.copy()
        df["poco"] = df["poco"].astype(str).str.strip()
        if (df["poco"] == "").any() or df["poco"].str.lower().eq("nan").any():
            raise ValueError("A coluna 'poco' contém valores vazios.")

        colunas_numericas = [c for c in COLUNAS_OBRIGATORIAS if c != "poco"]
        for col in colunas_numericas:
            df[col] = pd.to_numeric(df[col], errors="coerce")
            if df[col].isna().any():
                raise ValueError(
                    f"A coluna '{col}' possui valores vazios ou inválidos "
                    "(use ponto como separador decimal)."
                )

        if (df["distancia_km"] < 0).any():
            raise ValueError("A coluna 'distancia_km' não pode ter valores negativos.")
        if ((df["so_pct"] < 0) | (df["so_pct"] > 100)).any():
            raise ValueError("A coluna 'so_pct' deve estar entre 0 e 100.")
        if (df["h2s_ppm"] < 0).any() or (df["co2_pct"] < 0).any():
            raise ValueError("As colunas de H₂S e CO₂ não podem ser negativas.")

        pocos: list[PocoMaritimo] = []
        for nome_poco, grupo in df.groupby("poco", sort=True):
            distancia = float(grupo["distancia_km"].mean())
            poco = PocoMaritimo(nome=str(nome_poco), distancia_km=distancia)
            for linha in grupo.sort_values("profundidade_m").itertuples(index=False):
                amostra = AmostraProfundidade(
                    profundidade_m=linha.profundidade_m,
                    so_pct=linha.so_pct,
                    grau_api=linha.grau_api,
                    h2s_ppm=linha.h2s_ppm,
                    co2_pct=linha.co2_pct,
                )
                poco.adicionar_amostra(amostra)
            pocos.append(poco)

        return cls(pocos)

    def nomes_pocos(self) -> list[str]:
        return [p.nome for p in self.pocos]

    def obter_poco(self, nome: str) -> PocoMaritimo:
        for p in self.pocos:
            if p.nome == nome:
                return p
        raise KeyError(f"Poço '{nome}' não encontrado.")

    @staticmethod
    def _normalizar_maior_melhor(serie: pd.Series, viavel: pd.Series) -> pd.Series:
        v_min = serie.min()
        v_max = serie.max()
        if v_max == v_min:
            return viavel.apply(lambda v: 10.0 if v else 0.0)
        return 10.0 * (serie - v_min) / (v_max - v_min)

    def comparar(
        self,
        corte_so: float,
        peso_prox: float,
        peso_qual: float,
        peso_seg: float,
    ) -> pd.DataFrame:
        df = pd.DataFrame([p.resumo(corte_so) for p in self.pocos])
        df["viavel"] = df["trechos_produtores"] > 0

        # Proximidade: menor distância recebe nota maior (escala 0 a 10)
        d_min = df["distancia_km"].min()
        d_max = df["distancia_km"].max()
        if d_max == d_min:
            df["nota_prox"] = 10.0
        else:
            df["nota_prox"] = 10.0 * (d_max - df["distancia_km"]) / (d_max - d_min)

        # Qualidade: combina saturação de óleo (50%) e grau API (50%)
        nota_so = self._normalizar_maior_melhor(df["so_medio"], df["viavel"])
        nota_api = self._normalizar_maior_melhor(df["api_medio"], df["viavel"])
        df["nota_qual"] = (nota_so + nota_api) / 2.0

        # Segurança química: compara os picos de H2S e CO2 com os limites
        risco_h2s = df["h2s_max"] / LIMITE_H2S_PPM
        risco_co2 = df["co2_max"] / LIMITE_CO2_PCT
        df["nota_seg"] = (
            10.0 * (1.0 - (risco_h2s + risco_co2) / 2.0)
        ).clip(lower=0.0, upper=10.0)

        soma_pesos = peso_prox + peso_qual + peso_seg
        if soma_pesos == 0:
            p_prox = p_qual = p_seg = 1.0 / 3.0
        else:
            p_prox = peso_prox / soma_pesos
            p_qual = peso_qual / soma_pesos
            p_seg = peso_seg / soma_pesos

        fator_viavel = df["viavel"].astype(float)
        df["contrib_prox"] = df["nota_prox"] * p_prox * fator_viavel
        df["contrib_qual"] = df["nota_qual"] * p_qual * fator_viavel
        df["contrib_seg"] = df["nota_seg"] * p_seg * fator_viavel
        df["nota_final"] = df["contrib_prox"] + df["contrib_qual"] + df["contrib_seg"]

        df = df.sort_values(
            by=["viavel", "nota_final", "trechos_produtores", "so_medio"],
            ascending=[False, False, False, False],
        ).reset_index(drop=True)
        df.insert(0, "ranking", range(1, len(df) + 1))
        return df
