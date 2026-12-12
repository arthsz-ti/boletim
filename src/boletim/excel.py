"""Exporta o boletim para Excel, já formatado para quem vai abrir no escritório."""

from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .boletim import Boletim

CABECALHO = PatternFill("solid", fgColor="1D4E89")
FONTE_CAB = Font(bold=True, color="FFFFFF")
MOEDA = "R$ #,##0.00"
PERC = "0.0%"


def _tabela(ws, titulo: str, colunas: list[str], linhas: list[list], formatos: dict[int, str]):
    ws.title = titulo
    ws.append(colunas)
    for c in ws[1]:
        c.fill, c.font = CABECALHO, FONTE_CAB
        c.alignment = Alignment(horizontal="center")
    for linha in linhas:
        ws.append(linha)
    for idx, fmt in formatos.items():
        for (celula,) in ws.iter_rows(min_row=2, min_col=idx, max_col=idx):
            celula.number_format = fmt
    for i, nome in enumerate(colunas, start=1):
        largura = max([len(str(nome))] + [len(str(r[i - 1])) for r in linhas[:200]]) + 2
        ws.column_dimensions[get_column_letter(i)].width = min(largura, 48)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions


def salvar(b: Boletim, destino: str | Path) -> Path:
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()

    ws = wb.active
    ws.title = "Resumo"
    ws["A1"] = f"Boletim semanal · {b.periodo.inicio:%d/%m/%Y} a {b.periodo.fim:%d/%m/%Y}"
    ws["A1"].font = Font(bold=True, size=14, color="1D4E89")
    linhas = [
        ("Faturamento", b.kpis.faturamento, b.kpis_anterior.faturamento, MOEDA),
        ("Cupons", b.kpis.cupons, b.kpis_anterior.cupons, "0"),
        ("Ticket médio", b.kpis.ticket_medio, b.kpis_anterior.ticket_medio, MOEDA),
        ("Itens por cupom", b.kpis.itens_por_cupom, b.kpis_anterior.itens_por_cupom, "0.00"),
    ]
    ws.append([])
    ws.append(["Indicador", "Semana", "Semana anterior", "Variação"])
    for c in ws[3]:
        c.fill, c.font = CABECALHO, FONTE_CAB
    for nome, atual, anterior, fmt in linhas:
        ws.append([nome, atual, anterior, (atual - anterior) / anterior if anterior else None])
        linha = ws.max_row
        ws.cell(linha, 2).number_format = fmt
        ws.cell(linha, 3).number_format = fmt
        ws.cell(linha, 4).number_format = PERC
    ws.append([])
    ws.append(["Resumo"])
    ws.cell(ws.max_row, 1).font = Font(bold=True)
    for frase in b.resumo:
        ws.append([frase])
    ws.column_dimensions["A"].width = 22
    for col in "BCD":
        ws.column_dimensions[col].width = 18

    _tabela(
        wb.create_sheet(),
        "Categorias",
        ["Categoria", "Faturamento", "Semana anterior", "Variação", "Participação"],
        b.categorias[
            ["categoria", "faturamento", "anterior", "variacao", "participacao"]
        ].values.tolist(),
        {2: MOEDA, 3: MOEDA, 4: PERC, 5: PERC},
    )
    _tabela(
        wb.create_sheet(),
        "Curva ABC",
        [
            "SKU",
            "Produto",
            "Categoria",
            "Faturamento",
            "Quantidade",
            "Participação",
            "Acumulado",
            "Classe",
        ],
        b.abc[
            [
                "sku",
                "produto",
                "categoria",
                "faturamento",
                "quantidade",
                "participacao",
                "acumulado",
                "classe",
            ]
        ].values.tolist(),
        {4: MOEDA, 5: "0.0", 6: PERC, 7: PERC},
    )
    _tabela(
        wb.create_sheet(),
        "Rupturas",
        ["SKU", "Produto", "Dias sem venda", "A partir de", "Perda estimada"],
        b.rupturas[
            ["sku", "produto", "dias_sem_venda", "inicio", "perda_estimada"]
        ].values.tolist(),
        {4: "dd/mm/yyyy", 5: MOEDA},
    )
    wb.save(destino)
    return destino
