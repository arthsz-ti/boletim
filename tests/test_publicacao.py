from datetime import date

from openpyxl import load_workbook

from boletim import dados
from boletim.boletim import brl, montar, pct
from boletim.cli import main
from boletim.indicadores import Periodo


def test_formatos_brasileiros():
    assert brl(1234567.891) == "R$ 1.234.567,89"
    assert pct(0.1234) == "+12,3%"
    assert pct(-0.05) == "-5,0%"
    assert pct(None) == "–"


def test_resumo_menciona_faturamento_e_curva_abc():
    vendas = dados.simular(date(2026, 9, 1), date(2026, 11, 29))
    b = montar(vendas, Periodo.da_iso("2026-W48"))
    assert b.resumo[0].startswith("Faturamento de R$")
    assert any("não podem faltar" in f for f in b.resumo)


def test_site_completo(tmp_path):
    assert main(["site", "--semana", "2026-W48", "--semanas", "2", "-o", str(tmp_path)]) == 0
    arquivos = {p.name for p in tmp_path.iterdir()}
    assert {
        "index.html",
        "ultimo.html",
        "2026-W47.html",
        "2026-W48.html",
        "2026-W48.xlsx",
    } <= arquivos

    html = (tmp_path / "2026-W48.html").read_text(encoding="utf-8")
    assert "<svg" in html and "Resumo da semana" in html
    assert 'href="2026-W47.html"' in html

    wb = load_workbook(tmp_path / "2026-W48.xlsx")
    assert wb.sheetnames == ["Resumo", "Categorias", "Curva ABC", "Rupturas"]
    assert wb["Curva ABC"].max_row == 31  # cabeçalho + 30 produtos


def test_simular_exporta_csv(tmp_path):
    destino = tmp_path / "v.csv"
    assert (
        main(["simular", "--inicio", "2026-10-01", "--fim", "2026-10-03", "-o", str(destino)]) == 0
    )
    assert dados.carregar(destino)["data_hora"].dt.day.nunique() == 3
