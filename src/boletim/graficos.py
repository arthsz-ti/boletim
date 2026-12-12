"""Gráficos em SVG (embutidos no HTML, sem arquivos soltos)."""

from __future__ import annotations

import io

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

AZUL = "#1d4e89"
AZUL_CLARO = "#9cb8d9"
CINZA = "#7b8794"
LARANJA = "#e07a1f"

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": "#cbd2d9",
        "axes.labelcolor": "#52606d",
        "xtick.color": "#52606d",
        "ytick.color": "#52606d",
        "svg.fonttype": "none",
    }
)


def _milhar(x: float, _pos: int | None = None) -> str:
    return f"{x / 1000:.0f} mil" if x >= 1000 else f"{x:.0f}"


def _svg(fig: plt.Figure) -> str:
    buffer = io.StringIO()
    fig.savefig(buffer, format="svg", bbox_inches="tight", transparent=True)
    plt.close(fig)
    texto = buffer.getvalue()
    return texto[texto.index("<svg") :]


def faturamento_diario(diario: pd.Series, inicio_semana: pd.Timestamp) -> str:
    fig, ax = plt.subplots(figsize=(8.5, 2.8))
    cores = [AZUL if d >= inicio_semana else AZUL_CLARO for d in diario.index]
    ax.bar(diario.index, diario.values, color=cores, width=0.8)
    media = diario.rolling(7, min_periods=1).mean()
    ax.plot(media.index, media.values, color=LARANJA, linewidth=2, label="média móvel 7 dias")
    ax.yaxis.set_major_formatter(FuncFormatter(_milhar))
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%d/%m"))
    ax.legend(frameon=False, loc="upper left")
    ax.set_ylabel("R$")
    return _svg(fig)


def categorias(tabela: pd.DataFrame) -> str:
    t = tabela.sort_values("faturamento")
    fig, ax = plt.subplots(figsize=(5.2, 3.2))
    ax.barh(t["categoria"], t["anterior"], color="#e4e7eb", height=0.8, label="semana anterior")
    ax.barh(t["categoria"], t["faturamento"], color=AZUL, height=0.45, label="esta semana")
    ax.xaxis.set_major_formatter(FuncFormatter(_milhar))
    ax.legend(frameon=False, loc="lower right", fontsize=8)
    return _svg(fig)


def curva_abc(abc: pd.DataFrame) -> str:
    fig, ax = plt.subplots(figsize=(5.2, 3.2))
    x = range(1, len(abc) + 1)
    cores = abc["classe"].map({"A": AZUL, "B": AZUL_CLARO, "C": "#e4e7eb"})
    ax.bar(x, abc["participacao"] * 100, color=cores)
    ax2 = ax.twinx()
    ax2.plot(x, abc["acumulado"] * 100, color=LARANJA, linewidth=2)
    ax2.set_ylim(0, 105)
    ax2.axhline(80, color=CINZA, linestyle=":", linewidth=1)
    ax2.spines["top"].set_visible(False)
    ax.set_xlabel("produtos (do maior para o menor)")
    ax.set_ylabel("% do faturamento")
    ax2.set_ylabel("% acumulado")
    return _svg(fig)


def mapa_de_calor(calor: pd.DataFrame) -> str:
    fig, ax = plt.subplots(figsize=(8.5, 2.6))
    im = ax.imshow(calor.values, aspect="auto", cmap="Blues")
    ax.set_yticks(range(len(calor.index)), calor.index)
    ax.set_xticks(range(len(calor.columns)), [f"{h}h" for h in calor.columns])
    for s in ax.spines.values():
        s.set_visible(False)
    barra = fig.colorbar(im, ax=ax, fraction=0.025, pad=0.01)
    barra.ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x / 1000:.1f} mil"))
    barra.outline.set_visible(False)
    return _svg(fig)
