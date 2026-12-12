from datetime import date

import pandas as pd
import pytest

from boletim import indicadores as ind
from boletim.indicadores import Kpis, Periodo


def _venda(cupom, quando, produto, valor, sku=None, categoria="Mercearia", qtd=1):
    return {
        "cupom": cupom,
        "data_hora": pd.Timestamp(quando),
        "sku": sku or produto,
        "produto": produto,
        "categoria": categoria,
        "quantidade": qtd,
        "preco_unitario": valor / qtd,
        "valor": valor,
    }


def test_periodo_a_partir_de_semana_iso_ou_data():
    p = Periodo.da_iso("2026-W49")
    assert (p.inicio, p.fim) == (date(2026, 11, 30), date(2026, 12, 6))
    assert Periodo.da_iso("2026-12-03") == p
    assert p.anterior.rotulo == "2026-W48"
    assert date(2026, 12, 6) in p and date(2026, 12, 7) not in p


def test_kpis():
    vendas = pd.DataFrame(
        [
            _venda("1", "2026-12-01 10:00", "Arroz", 30.0),
            _venda("1", "2026-12-01 10:00", "Feijão", 10.0),
            _venda("2", "2026-12-01 11:00", "Arroz", 20.0),
        ]
    )
    k = Kpis.de(vendas)
    assert (k.faturamento, k.cupons, k.ticket_medio, k.itens_por_cupom) == (60.0, 2, 30.0, 1.5)


def test_variacao():
    assert ind.variacao(110, 100) == pytest.approx(0.10)
    assert ind.variacao(5, 0) is None


def test_curva_abc_classifica_pelo_acumulado():
    linhas = [
        _venda(str(i), "2026-12-01 10:00", nome, valor)
        for i, (nome, valor) in enumerate(
            [("P1", 50), ("P2", 25), ("P3", 10), ("P4", 8), ("P5", 4), ("P6", 3)]
        )
    ]
    abc = ind.curva_abc(pd.DataFrame(linhas)).set_index("produto")
    # acumulados: 50, 75, 85, 93, 97, 100
    assert list(abc["classe"]) == ["A", "A", "A", "B", "B", "C"]
    assert abc.loc["P1", "participacao"] == pytest.approx(0.5)


def test_mapa_de_calor_tem_sete_dias():
    vendas = pd.DataFrame([_venda("1", "2026-12-05 17:30", "Arroz", 30.0)])  # sábado
    calor = ind.mapa_de_calor(vendas)
    assert list(calor.index) == ind.DIAS
    assert calor.loc["sáb", 17] == 30.0


def _historico_com_buraco(sem_venda: set[date]) -> pd.DataFrame:
    """Leite vende todo dia por 5 semanas, exceto nos dias de `sem_venda`."""
    linhas = []
    for dia in pd.date_range("2026-11-02", "2026-12-06"):
        linhas.append(_venda(f"{dia:%m%d}a", dia + pd.Timedelta(hours=9), "Pão", 50.0))
        if dia.date() not in sem_venda:
            linhas.append(_venda(f"{dia:%m%d}b", dia + pd.Timedelta(hours=10), "Leite", 20.0))
    return pd.DataFrame(linhas)


def test_ruptura_detecta_dias_seguidos_sem_venda():
    buraco = {date(2026, 12, 2), date(2026, 12, 3), date(2026, 12, 4)}
    rup = ind.rupturas(_historico_com_buraco(buraco), Periodo.da_iso("2026-W49"))
    assert list(rup["produto"]) == ["Leite"]
    assert rup.loc[0, "dias_sem_venda"] == 3
    assert rup.loc[0, "inicio"] == date(2026, 12, 2)
    assert rup.loc[0, "perda_estimada"] == pytest.approx(60.0)


def test_um_dia_sem_venda_nao_e_ruptura():
    rup = ind.rupturas(_historico_com_buraco({date(2026, 12, 2)}), Periodo.da_iso("2026-W49"))
    assert rup.empty


def test_destaques_ignoram_bases_pequenas():
    atual = pd.DataFrame(
        [
            _venda("1", "2026-12-01", "A", 500),
            _venda("2", "2026-12-01", "B", 20),
            _venda("3", "2026-12-01", "C", 100),
        ]
    )
    anterior = pd.DataFrame(
        [
            _venda("4", "2026-11-24", "A", 300),
            _venda("5", "2026-11-24", "B", 5),
            _venda("6", "2026-11-24", "C", 400),
        ]
    )
    subiram, cairam = ind.destaques_produtos(atual, anterior, minimo=150)
    assert list(subiram["produto"]) == ["A"]
    assert list(cairam["produto"]) == ["C"]
