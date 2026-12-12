"""Monta o boletim de uma semana: indicadores + resumo escrito."""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from . import indicadores as ind
from .indicadores import Kpis, Periodo


def brl(valor: float) -> str:
    texto = f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {texto}"


def pct(valor: float | None, sinal: bool = True) -> str:
    if valor is None:
        return "–"
    texto = f"{valor:+.1%}" if sinal else f"{valor:.1%}"
    return texto.replace(".", ",")


@dataclass
class Boletim:
    periodo: Periodo
    kpis: Kpis
    kpis_anterior: Kpis
    categorias: pd.DataFrame
    abc: pd.DataFrame
    calor: pd.DataFrame
    diario: pd.Series
    rupturas: pd.DataFrame
    subiram: pd.DataFrame
    cairam: pd.DataFrame
    atipicos: pd.DataFrame
    resumo: list[str] = field(default_factory=list)

    def variacao(self, campo: str) -> float | None:
        return ind.variacao(getattr(self.kpis, campo), getattr(self.kpis_anterior, campo))


def montar(vendas: pd.DataFrame, periodo: Periodo) -> Boletim:
    atual = ind.recorte(vendas, periodo)
    anterior = ind.recorte(vendas, periodo.anterior)
    if atual.empty:
        raise ValueError(f"Sem vendas na semana {periodo.rotulo}.")

    subiram, cairam = ind.destaques_produtos(atual, anterior)
    ultimas_semanas = ind.recorte(
        vendas, Periodo(periodo.inicio - pd.Timedelta(days=7 * 7), periodo.fim)
    )
    b = Boletim(
        periodo=periodo,
        kpis=Kpis.de(atual),
        kpis_anterior=Kpis.de(anterior),
        categorias=ind.por_categoria(atual, anterior),
        abc=ind.curva_abc(atual),
        calor=ind.mapa_de_calor(atual),
        diario=ind.faturamento_diario(ultimas_semanas),
        rupturas=ind.rupturas(vendas, periodo),
        subiram=subiram,
        cairam=cairam,
        atipicos=ind.dias_atipicos(vendas, periodo),
    )
    b.resumo = escrever_resumo(b)
    return b


def escrever_resumo(b: Boletim) -> list[str]:
    """Transforma os números em frases curtas, na ordem em que um gerente leria."""
    frases = []

    v = b.variacao("faturamento")
    if v is None:
        frases.append(f"Faturamento de {brl(b.kpis.faturamento)} na semana.")
    else:
        direcao = "acima" if v >= 0 else "abaixo"
        frases.append(
            f"Faturamento de {brl(b.kpis.faturamento)}, {pct(abs(v), sinal=False)} {direcao} "
            f"da semana anterior."
        )
        vt, vc = b.variacao("ticket_medio"), b.variacao("cupons")
        if vt is not None and vc is not None:
            motor = "do fluxo de clientes" if abs(vc) >= abs(vt) else "do ticket médio"
            frases.append(
                f"A diferença veio principalmente {motor} "
                f"(cupons {pct(vc)}, ticket médio {pct(vt)})."
            )

    cats = b.categorias.dropna(subset=["variacao"])
    cats = cats[cats["anterior"] >= 300]
    if not cats.empty:
        melhor = cats.loc[cats["variacao"].idxmax()]
        pior = cats.loc[cats["variacao"].idxmin()]
        if melhor["variacao"] > 0.05:
            frases.append(f"{melhor['categoria']} foi o destaque: {pct(melhor['variacao'])}.")
        if pior["variacao"] < -0.05:
            frases.append(f"{pior['categoria']} recuou {pct(abs(pior['variacao']), sinal=False)}.")

    a = b.abc[b.abc["classe"] == "A"]
    if not a.empty:
        frases.append(
            f"{len(a)} de {len(b.abc)} produtos ({pct(len(a) / len(b.abc), sinal=False)}) "
            f"respondem por {pct(a['participacao'].sum(), sinal=False)} do faturamento: "
            f"são os que não podem faltar."
        )

    for r in b.rupturas.head(2).itertuples():
        frases.append(
            f"⚠ {r.produto} ficou {r.dias_sem_venda} dias seguidos sem venda a partir de "
            f"{r.inicio:%d/%m}, algo raro para ele. Possível falta na prateleira "
            f"(perda estimada de {brl(r.perda_estimada)})."
        )

    if not b.calor.empty and b.calor.to_numpy().sum() > 0:
        dia, hora = b.calor.stack().idxmax()
        frases.append(f"Pico de vendas: {dia} às {int(hora)}h. Bom horário para reforçar o caixa.")

    for d in b.atipicos.itertuples():
        tipo = "acima" if d.z > 0 else "abaixo"
        frases.append(
            f"{d.dia:%d/%m} vendeu {brl(d.faturamento)}, bem {tipo} do normal para esse dia "
            f"da semana (média {brl(d.media_base)})."
        )
    return frases
