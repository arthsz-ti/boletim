"""Gera os arquivos do boletim (HTML + Excel) e o site com o histórico."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pandas as pd
from jinja2 import Environment, PackageLoader, select_autoescape

from . import excel, graficos
from .boletim import Boletim, brl, montar, pct
from .indicadores import Periodo

LOJA = "Mercadinho Bom Preço"


def _ambiente() -> Environment:
    env = Environment(
        loader=PackageLoader("boletim", "templates"),
        autoescape=select_autoescape(["html", "j2"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.globals.update(brl=brl, pct=pct)
    return env


@dataclass
class Graficos:
    diario: str
    categorias: str
    abc: str
    calor: str

    @classmethod
    def de(cls, b: Boletim) -> Graficos:
        return cls(
            diario=graficos.faturamento_diario(b.diario, pd.Timestamp(b.periodo.inicio)),
            categorias=graficos.categorias(b.categorias),
            abc=graficos.curva_abc(b.abc),
            calor=graficos.mapa_de_calor(b.calor),
        )


def html(b: Boletim, anterior: str | None = None) -> str:
    return (
        _ambiente()
        .get_template("boletim.html.j2")
        .render(
            b=b,
            g=Graficos.de(b),
            loja=LOJA,
            anterior=anterior,
            classe_a=int((b.abc["classe"] == "A").sum()),
            gerado_em=datetime.now().strftime("%d/%m/%Y %H:%M"),
        )
    )


def gerar_semana(
    vendas: pd.DataFrame, periodo: Periodo, pasta: str | Path, anterior: str | None = None
) -> Boletim:
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    b = montar(vendas, periodo)
    (pasta / f"{periodo.rotulo}.html").write_text(html(b, anterior), encoding="utf-8")
    excel.salvar(b, pasta / f"{periodo.rotulo}.xlsx")
    return b


def gerar_site(vendas: pd.DataFrame, ultima: Periodo, semanas: int, pasta: str | Path) -> Path:
    """Gera as últimas `semanas` semanas até `ultima`, mais a página índice."""
    pasta = Path(pasta)
    periodos = [ultima]
    for _ in range(semanas - 1):
        periodos.append(periodos[-1].anterior)
    periodos.reverse()

    itens = []
    anterior_rotulo = None
    for p in periodos:
        b = gerar_semana(vendas, p, pasta, anterior=anterior_rotulo)
        anterior_rotulo = p.rotulo
        v = b.variacao("faturamento")
        itens.append(
            {
                "rotulo": p.rotulo,
                "inicio": f"{p.inicio:%d/%m}",
                "fim": f"{p.fim:%d/%m/%Y}",
                "faturamento": brl(b.kpis.faturamento),
                "variacao": v,
                "variacao_txt": pct(v),
            }
        )
    itens.reverse()

    indice = _ambiente().get_template("indice.html.j2").render(loja=LOJA, semanas=itens)
    (pasta / "index.html").write_text(indice, encoding="utf-8")
    (pasta / "ultimo.html").write_text(
        f'<meta http-equiv="refresh" content="0; url={ultima.rotulo}.html">', encoding="utf-8"
    )
    return pasta
