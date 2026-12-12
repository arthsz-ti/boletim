from datetime import date, timedelta

from boletim import dados


def test_mesmo_dia_gera_as_mesmas_vendas():
    a = dados.vendas_do_dia(date(2026, 10, 7))
    b = dados.vendas_do_dia(date(2026, 10, 7))
    assert a.equals(b)
    assert list(a.columns) == dados.COLUNAS


def test_sabado_vende_mais_que_terca_em_media():
    sabado, terca = date(2026, 9, 5), date(2026, 9, 1)
    semanas = [timedelta(weeks=i) for i in range(6)]
    sabados = [dados.vendas_do_dia(sabado + d)["valor"].sum() for d in semanas]
    tercas = [dados.vendas_do_dia(terca + d)["valor"].sum() for d in semanas]
    assert sum(sabados) > sum(tercas)


def test_valor_e_quantidade_vezes_preco():
    df = dados.vendas_do_dia(date(2026, 10, 7))
    assert ((df["quantidade"] * df["preco_unitario"]).round(2) - df["valor"]).abs().max() < 0.011


def test_carregar_valida_colunas(tmp_path):
    arquivo = tmp_path / "v.csv"
    arquivo.write_text("cupom,data_hora\n1,2026-01-01\n")
    try:
        dados.carregar(arquivo)
    except ValueError as erro:
        assert "valor" in str(erro)
    else:
        raise AssertionError("esperava ValueError")
