"""Vendas de um mercadinho fictício ("Mercadinho Bom Preço").

O gerador é determinístico por dia: a mesma data sempre produz as mesmas
vendas. Assim o boletim pode ser regenerado a qualquer momento (inclusive
pelo agendamento do GitHub Actions) sem precisar guardar banco de dados.

Formato (uma linha por item vendido):

    cupom, data_hora, sku, produto, categoria, quantidade, preco_unitario, valor
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

COLUNAS = [
    "cupom",
    "data_hora",
    "sku",
    "produto",
    "categoria",
    "quantidade",
    "preco_unitario",
    "valor",
]


@dataclass(frozen=True)
class Produto:
    sku: str
    nome: str
    categoria: str
    preco: float
    popularidade: float  # peso relativo de escolha


CATALOGO: tuple[Produto, ...] = (
    Produto("MER-001", "Arroz 5 kg", "Mercearia", 27.90, 6),
    Produto("MER-002", "Feijão carioca 1 kg", "Mercearia", 8.49, 6),
    Produto("MER-003", "Açúcar 1 kg", "Mercearia", 4.99, 4),
    Produto("MER-004", "Café 500 g", "Mercearia", 18.90, 5),
    Produto("MER-005", "Óleo de soja 900 ml", "Mercearia", 7.29, 4),
    Produto("MER-006", "Macarrão espaguete 500 g", "Mercearia", 4.59, 4),
    Produto("MER-007", "Farinha de trigo 1 kg", "Mercearia", 5.49, 2),
    Produto("PAD-001", "Pão francês (kg)", "Padaria", 15.90, 9),
    Produto("PAD-002", "Bolo de fubá", "Padaria", 14.00, 1.5),
    Produto("PAD-003", "Pão de queijo (kg)", "Padaria", 39.90, 2),
    Produto("LAT-001", "Leite integral 1 L", "Laticínios", 5.19, 8),
    Produto("LAT-002", "Queijo muçarela (kg)", "Laticínios", 44.90, 2.5),
    Produto("LAT-003", "Iogurte morango 170 g", "Laticínios", 2.99, 3),
    Produto("LAT-004", "Manteiga 200 g", "Laticínios", 12.90, 2),
    Produto("HOR-001", "Banana prata (kg)", "Hortifrúti", 6.99, 5),
    Produto("HOR-002", "Tomate (kg)", "Hortifrúti", 8.99, 4),
    Produto("HOR-003", "Batata (kg)", "Hortifrúti", 5.99, 3.5),
    Produto("HOR-004", "Alface", "Hortifrúti", 3.49, 2),
    Produto("BEB-001", "Refrigerante cola 2 L", "Bebidas", 10.99, 5),
    Produto("BEB-002", "Água mineral 1,5 L", "Bebidas", 3.29, 4),
    Produto("BEB-003", "Cerveja lata 350 ml", "Bebidas", 4.29, 6),
    Produto("BEB-004", "Suco de uva 1 L", "Bebidas", 11.90, 1.5),
    Produto("LIM-001", "Detergente 500 ml", "Limpeza", 2.79, 3),
    Produto("LIM-002", "Sabão em pó 1,6 kg", "Limpeza", 21.90, 1.5),
    Produto("LIM-003", "Papel higiênico 12 rolos", "Limpeza", 19.90, 2),
    Produto("HIG-001", "Creme dental 90 g", "Higiene", 4.49, 2),
    Produto("HIG-002", "Sabonete 85 g", "Higiene", 2.29, 2.5),
    Produto("ACO-001", "Carne moída (kg)", "Açougue", 36.90, 3),
    Produto("ACO-002", "Frango inteiro (kg)", "Açougue", 13.90, 3),
    Produto("ACO-003", "Linguiça toscana (kg)", "Açougue", 24.90, 2),
)

# Fluxo relativo de clientes por dia da semana (seg=0) e por hora.
FLUXO_DIA = np.array([0.85, 0.80, 0.90, 0.95, 1.15, 1.45, 1.05])
HORAS = np.arange(7, 22)
FLUXO_HORA = np.array([0.6, 1.0, 0.9, 0.8, 1.1, 1.0, 0.6, 0.5, 0.6, 0.8, 1.3, 1.5, 1.2, 0.8, 0.4])
CLIENTES_BASE_DIA = 170


def _semente(dia: date, extra: str = "") -> int:
    return int(hashlib.sha256(f"{dia.isoformat()}{extra}".encode()).hexdigest()[:8], 16)


def _eventos_do_dia(dia: date) -> dict:
    """Situações especiais que tornam os dados mais realistas.

    - ruptura: um produto popular some da prateleira por alguns dias;
    - promoção: um produto vende bem acima do normal;
    - calor: sextas e sábados de verão vendem mais bebidas.
    """
    rng = np.random.default_rng(_semente(dia - timedelta(days=dia.weekday()), "semana"))
    populares = [p.sku for p in CATALOGO if p.popularidade >= 4]
    ruptura_sku = populares[rng.integers(len(populares))]
    ruptura_inicio = int(rng.integers(0, 5))
    ruptura_dias = int(rng.integers(2, 4))
    promo_sku = CATALOGO[rng.integers(len(CATALOGO))].sku
    tem_ruptura = rng.random() < 0.6
    dias_ruptura = range(ruptura_inicio, ruptura_inicio + ruptura_dias) if tem_ruptura else ()
    return {
        "ruptura": ruptura_sku if dia.weekday() in dias_ruptura else None,
        "promocao": promo_sku,
        "verao": dia.month in (12, 1, 2, 3),
    }


def vendas_do_dia(dia: date) -> pd.DataFrame:
    rng = np.random.default_rng(_semente(dia))
    eventos = _eventos_do_dia(dia)
    tendencia = 1 + 0.0004 * (dia - date(2026, 1, 1)).days  # loja crescendo devagar
    clientes = rng.poisson(CLIENTES_BASE_DIA * FLUXO_DIA[dia.weekday()] * tendencia)

    pesos = np.array([p.popularidade for p in CATALOGO], dtype=float)
    for i, p in enumerate(CATALOGO):
        if p.sku == eventos["ruptura"]:
            pesos[i] = 0
        elif p.sku == eventos["promocao"]:
            pesos[i] *= 2.2
        elif eventos["verao"] and p.categoria == "Bebidas" and dia.weekday() >= 4:
            pesos[i] *= 1.6
    pesos /= pesos.sum()

    horas = rng.choice(HORAS, size=clientes, p=FLUXO_HORA / FLUXO_HORA.sum())
    linhas = []
    for n, hora in enumerate(sorted(horas)):
        minuto = int(rng.integers(0, 60))
        segundo = int(rng.integers(0, 60))
        momento = pd.Timestamp(dia.year, dia.month, dia.day, int(hora), minuto, segundo)
        cupom = f"{dia:%Y%m%d}-{n + 1:04d}"
        itens = 1 + rng.poisson(3.2)
        escolhidos = rng.choice(
            len(CATALOGO), size=min(itens, len(CATALOGO)), replace=False, p=pesos
        )
        for idx in escolhidos:
            p = CATALOGO[idx]
            if p.nome.endswith("(kg)"):
                qtd = round(float(rng.uniform(0.3, 1.8)), 3)
            else:
                qtd = int(1 + rng.poisson(0.6))
            preco = round(p.preco * (0.85 if p.sku == eventos["promocao"] else 1.0), 2)
            linhas.append(
                (cupom, momento, p.sku, p.nome, p.categoria, qtd, preco, round(qtd * preco, 2))
            )
    return pd.DataFrame(linhas, columns=COLUNAS)


def simular(inicio: date, fim: date) -> pd.DataFrame:
    """Vendas de todos os dias entre `inicio` e `fim` (inclusive)."""
    dias = pd.date_range(inicio, fim, freq="D")
    partes = [vendas_do_dia(d.date()) for d in dias]
    if not partes:
        return pd.DataFrame(columns=COLUNAS)
    return pd.concat(partes, ignore_index=True)


def carregar(caminho: str | Path) -> pd.DataFrame:
    df = pd.read_csv(caminho, parse_dates=["data_hora"])
    faltando = set(COLUNAS) - set(df.columns)
    if faltando:
        raise ValueError(f"Colunas ausentes no arquivo de vendas: {', '.join(sorted(faltando))}")
    return df
