"""Linha de comando do Boletim."""

from __future__ import annotations

import argparse
from datetime import date, timedelta
from pathlib import Path

from . import __version__, dados, publicar
from .indicadores import Periodo

SEMANAS_DE_HISTORICO = 10  # base para rupturas e dias atípicos


def _ultima_semana_fechada(hoje: date | None = None) -> Periodo:
    hoje = hoje or date.today()
    return Periodo.semana_de(hoje).anterior


def _vendas(args: argparse.Namespace, periodo: Periodo, semanas: int):
    if args.dados:
        return dados.carregar(args.dados)
    inicio = periodo.inicio - timedelta(days=7 * (semanas + SEMANAS_DE_HISTORICO))
    return dados.simular(inicio, periodo.fim)


def _periodo(args: argparse.Namespace) -> Periodo:
    return Periodo.da_iso(args.semana) if args.semana else _ultima_semana_fechada()


def _cmd_gerar(args: argparse.Namespace) -> int:
    periodo = _periodo(args)
    vendas = _vendas(args, periodo, 1)
    b = publicar.gerar_semana(vendas, periodo, args.saida)
    print(f"Boletim {periodo.rotulo} ({periodo.inicio:%d/%m} a {periodo.fim:%d/%m/%Y})")
    for frase in b.resumo:
        print(f"  • {frase}")
    print(f"\narquivos em {Path(args.saida).resolve()}")
    return 0


def _cmd_site(args: argparse.Namespace) -> int:
    periodo = _periodo(args)
    vendas = _vendas(args, periodo, args.semanas)
    pasta = publicar.gerar_site(vendas, periodo, args.semanas, args.saida)
    print(f"{args.semanas} boletins + índice em {pasta.resolve()}")
    return 0


def _cmd_simular(args: argparse.Namespace) -> int:
    fim = date.fromisoformat(args.fim) if args.fim else date.today() - timedelta(days=1)
    inicio = date.fromisoformat(args.inicio) if args.inicio else fim - timedelta(days=89)
    df = dados.simular(inicio, fim)
    Path(args.saida).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.saida, index=False)
    print(f"{len(df)} itens vendidos de {inicio:%d/%m/%Y} a {fim:%d/%m/%Y} em {args.saida}")
    return 0


def construir_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="boletim", description="Boletim semanal de vendas, gerado automaticamente."
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="comando", required=True)

    def comuns(sp):
        sp.add_argument("--semana", help="ex.: 2026-W49 ou 2026-12-03 (padrão: última fechada)")
        sp.add_argument("--dados", help="CSV de vendas (padrão: dados simulados)")
        sp.add_argument("-o", "--saida", default="site")

    g = sub.add_parser("gerar", help="gera o boletim de uma semana (HTML + Excel)")
    comuns(g)
    g.set_defaults(func=_cmd_gerar)

    s = sub.add_parser("site", help="gera as últimas N semanas e a página índice")
    comuns(s)
    s.add_argument("--semanas", type=int, default=8)
    s.set_defaults(func=_cmd_site)

    m = sub.add_parser("simular", help="exporta vendas fictícias em CSV")
    m.add_argument("--inicio")
    m.add_argument("--fim")
    m.add_argument("-o", "--saida", default="dados/vendas.csv")
    m.set_defaults(func=_cmd_simular)
    return p


def main(argv: list[str] | None = None) -> int:
    args = construir_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
