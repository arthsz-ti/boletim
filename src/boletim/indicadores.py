"""Cálculo dos indicadores do boletim.

Todas as funções recebem o DataFrame de vendas (formato de `dados.COLUNAS`)
e não dependem de onde os dados vieram.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np
import pandas as pd

DIAS = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]


@dataclass(frozen=True)
class Periodo:
    inicio: date  # segunda-feira
    fim: date  # domingo

    @classmethod
    def semana_de(cls, dia: date) -> Periodo:
        segunda = dia - timedelta(days=dia.weekday())
        return cls(segunda, segunda + timedelta(days=6))

    @classmethod
    def da_iso(cls, texto: str) -> Periodo:
        """Aceita '2026-W49' ou uma data qualquer da semana ('2026-12-03')."""
        if "W" in texto.upper():
            ano, semana = texto.upper().split("-W")
            return cls.semana_de(date.fromisocalendar(int(ano), int(semana), 1))
        return cls.semana_de(date.fromisoformat(texto))

    @property
    def anterior(self) -> Periodo:
        return Periodo(self.inicio - timedelta(days=7), self.fim - timedelta(days=7))

    @property
    def rotulo(self) -> str:
        ano, semana, _ = self.inicio.isocalendar()
        return f"{ano}-W{semana:02d}"

    def __contains__(self, dia: date) -> bool:
        return self.inicio <= dia <= self.fim


@dataclass(frozen=True)
class Kpis:
    faturamento: float
    cupons: int
    ticket_medio: float
    itens_por_cupom: float

    @classmethod
    def de(cls, vendas: pd.DataFrame) -> Kpis:
        cupons = vendas["cupom"].nunique()
        fat = float(vendas["valor"].sum())
        return cls(
            faturamento=fat,
            cupons=int(cupons),
            ticket_medio=fat / cupons if cupons else 0.0,
            itens_por_cupom=len(vendas) / cupons if cupons else 0.0,
        )


def recorte(vendas: pd.DataFrame, periodo: Periodo) -> pd.DataFrame:
    dias = vendas["data_hora"].dt.date
    return vendas[(dias >= periodo.inicio) & (dias <= periodo.fim)]


def variacao(atual: float, anterior: float) -> float | None:
    if not anterior:
        return None
    return (atual - anterior) / anterior


def por_categoria(atual: pd.DataFrame, anterior: pd.DataFrame) -> pd.DataFrame:
    a = atual.groupby("categoria")["valor"].sum().rename("faturamento")
    b = anterior.groupby("categoria")["valor"].sum().rename("anterior")
    tabela = pd.concat([a, b], axis=1).fillna(0.0)
    tabela["variacao"] = [
        variacao(x, y) for x, y in zip(tabela["faturamento"], tabela["anterior"], strict=True)
    ]
    tabela["participacao"] = tabela["faturamento"] / tabela["faturamento"].sum()
    return tabela.sort_values("faturamento", ascending=False).reset_index()


def curva_abc(vendas: pd.DataFrame, corte_a: float = 0.80, corte_b: float = 0.95) -> pd.DataFrame:
    """Classifica os produtos pela participação acumulada no faturamento."""
    tabela = (
        vendas.groupby(["sku", "produto", "categoria"])
        .agg(faturamento=("valor", "sum"), quantidade=("quantidade", "sum"))
        .sort_values("faturamento", ascending=False)
        .reset_index()
    )
    total = tabela["faturamento"].sum()
    tabela["participacao"] = tabela["faturamento"] / total if total else 0.0
    tabela["acumulado"] = tabela["participacao"].cumsum()
    anterior = tabela["acumulado"].shift(fill_value=0.0)
    tabela["classe"] = np.select([anterior < corte_a, anterior < corte_b], ["A", "B"], default="C")
    return tabela


def mapa_de_calor(vendas: pd.DataFrame) -> pd.DataFrame:
    """Faturamento por dia da semana (linhas) e hora (colunas)."""
    df = vendas.assign(dia=vendas["data_hora"].dt.dayofweek, hora=vendas["data_hora"].dt.hour)
    tabela = df.pivot_table(
        index="dia", columns="hora", values="valor", aggfunc="sum", fill_value=0.0
    )
    tabela = tabela.reindex(range(7), fill_value=0.0)
    tabela.index = [DIAS[i] for i in tabela.index]
    return tabela


def faturamento_diario(vendas: pd.DataFrame) -> pd.Series:
    serie = vendas.groupby(vendas["data_hora"].dt.date)["valor"].sum()
    serie.index = pd.to_datetime(serie.index)
    return serie


def rupturas(
    vendas: pd.DataFrame,
    periodo: Periodo,
    semanas_base: int = 4,
    regularidade: float = 0.9,
    dias_minimos: int = 2,
) -> pd.DataFrame:
    """Suspeitas de falta de produto na prateleira.

    Um produto que vendia praticamente todo dia nas últimas semanas e passa
    `dias_minimos` dias seguidos sem nenhuma venda provavelmente acabou no
    estoque. A perda estimada é a média diária anterior × dias zerados.
    """
    base = Periodo(
        periodo.inicio - timedelta(days=7 * semanas_base), periodo.inicio - timedelta(days=1)
    )
    historico = recorte(vendas, base)
    atual = recorte(vendas, periodo)
    if historico.empty:
        return pd.DataFrame(
            columns=["sku", "produto", "dias_sem_venda", "inicio", "perda_estimada"]
        )

    dias_base = (base.fim - base.inicio).days + 1
    diario = historico.groupby(["sku", historico["data_hora"].dt.date])["valor"].sum()
    dias_com_venda = diario.groupby(level=0).size()
    media = diario.groupby(level=0).sum() / dias_base
    regulares = dias_com_venda[dias_com_venda / dias_base >= regularidade].index

    nomes = vendas.drop_duplicates("sku").set_index("sku")["produto"]
    dias_periodo = [periodo.inicio + timedelta(days=i) for i in range(7)]
    vendidos = atual.groupby("sku")["data_hora"].agg(lambda s: set(s.dt.date))

    achados = []
    for sku in regulares:
        com_venda = vendidos.get(sku, set())
        maior, corrida, inicio_corrida, inicio_maior = 0, 0, None, None
        for dia in dias_periodo:
            if dia in com_venda:
                corrida = 0
                continue
            corrida += 1
            if corrida == 1:
                inicio_corrida = dia
            if corrida > maior:
                maior, inicio_maior = corrida, inicio_corrida
        if maior >= dias_minimos:
            zerados = sum(1 for d in dias_periodo if d not in com_venda)
            achados.append(
                {
                    "sku": sku,
                    "produto": nomes.get(sku, sku),
                    "dias_sem_venda": maior,
                    "inicio": inicio_maior,
                    "perda_estimada": float(media[sku] * zerados),
                }
            )
    tabela = pd.DataFrame(
        achados, columns=["sku", "produto", "dias_sem_venda", "inicio", "perda_estimada"]
    )
    return tabela.sort_values("perda_estimada", ascending=False).reset_index(drop=True)


def destaques_produtos(
    atual: pd.DataFrame, anterior: pd.DataFrame, minimo: float = 150.0, top: int = 3
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Produtos que mais subiram e mais caíram (em R$), ignorando bases pequenas."""
    a = atual.groupby("produto")["valor"].sum()
    b = anterior.groupby("produto")["valor"].sum()
    tabela = pd.concat([a.rename("atual"), b.rename("anterior")], axis=1).fillna(0.0)
    tabela = tabela[(tabela["atual"] >= minimo) | (tabela["anterior"] >= minimo)]
    tabela["diferenca"] = tabela["atual"] - tabela["anterior"]
    tabela["variacao"] = [
        variacao(x, y) for x, y in zip(tabela["atual"], tabela["anterior"], strict=True)
    ]
    subiram = tabela[tabela["diferenca"] > 0].nlargest(top, "diferenca").reset_index()
    cairam = tabela[tabela["diferenca"] < 0].nsmallest(top, "diferenca").reset_index()
    return subiram, cairam


def dias_atipicos(
    vendas: pd.DataFrame, periodo: Periodo, semanas_base: int = 8, limite_z: float = 2.0
) -> pd.DataFrame:
    """Dias da semana com faturamento fora do padrão do mesmo dia nas semanas anteriores."""
    diario = faturamento_diario(vendas)
    achados = []
    for i in range(7):
        dia = pd.Timestamp(periodo.inicio + timedelta(days=i))
        if dia not in diario.index:
            continue
        passados = [dia - pd.Timedelta(weeks=k) for k in range(1, semanas_base + 1)]
        base = diario.reindex(passados).dropna()
        if len(base) < 4 or base.std(ddof=1) == 0:
            continue
        z = (diario[dia] - base.mean()) / base.std(ddof=1)
        if abs(z) >= limite_z:
            achados.append(
                {
                    "dia": dia.date(),
                    "faturamento": float(diario[dia]),
                    "media_base": float(base.mean()),
                    "z": float(z),
                }
            )
    return pd.DataFrame(achados, columns=["dia", "faturamento", "media_base", "z"])
