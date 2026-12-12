# 📰 Boletim

**Relatório semanal de vendas que se gera, se escreve e se publica sozinho.**

[![CI](https://github.com/arthsz-ti/boletim/actions/workflows/ci.yml/badge.svg)](https://github.com/arthsz-ti/boletim/actions/workflows/ci.yml)
[![Publicar](https://github.com/arthsz-ti/boletim/actions/workflows/publicar.yml/badge.svg)](https://github.com/arthsz-ti/boletim/actions/workflows/publicar.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-3776AB)

**[Ver os boletins publicados →](https://arthsz-ti.github.io/boletim/)**

Em pequeno varejo, o relatório da semana costuma ser montado na mão: exportar planilha,
copiar, fazer gráfico, escrever o resumo. O Boletim faz isso toda segunda-feira às 8h,
sem servidor e sem ninguém clicar em nada: o GitHub Actions gera o relatório da semana
que acabou e publica no GitHub Pages, junto com o histórico e a versão em Excel.

O diferencial está no que ele **percebe** além dos números:

- **escreve o resumo** em frases curtas, na ordem em que um gerente leria;
- **detecta falta de produto na prateleira**: item que vendia todo dia e de repente
  passa dias seguidos sem venda, com a perda estimada em R$;
- **aponta dias atípicos** comparando com o mesmo dia da semana nas 8 semanas anteriores;
- mostra **quem sustenta o faturamento** (curva ABC) e **quando a loja vende** (mapa de calor).

<p align="center">
  <img src="docs/boletim.png" alt="Boletim semanal" width="820">
</p>

## Exemplo de resumo gerado

> - Faturamento de R$ 98.982,93, 7,1% acima da semana anterior.
> - A diferença veio principalmente do fluxo de clientes (cupons +4,2%, ticket médio +2,8%).
> - Bebidas foi o destaque: +24,5%.
> - 16 de 30 produtos (53,3%) respondem por 82,1% do faturamento: são os que não podem faltar.
> - ⚠ Óleo de soja 900 ml ficou 3 dias seguidos sem venda a partir de 27/11, algo raro para ele.
>   Possível falta na prateleira (perda estimada de R$ 1.056,01).
> - 28/11 vendeu R$ 21.761,01, bem acima do normal para esse dia da semana (média R$ 18.512,43).

Arquivos de exemplo: [`docs/exemplo-2026-W48.html`](docs/exemplo-2026-W48.html) ·
[`docs/exemplo-2026-W48.xlsx`](docs/exemplo-2026-W48.xlsx)

## Como funciona

```
 dados (CSV ou simulador) ──► indicadores ──► resumo escrito ──► HTML com gráficos SVG
                                   │                                    │
                                   └────────────► Excel formatado ◄─────┘
                                                                        │
              GitHub Actions (toda segunda, 8h) ──► GitHub Pages ◄──────┘
```

| Indicador | Como é calculado |
|---|---|
| Faturamento, cupons, ticket médio, itens/cupom | soma e contagens da semana, com variação contra a anterior |
| Motor da variação | compara a variação de cupons (fluxo) com a do ticket médio |
| Curva ABC | participação acumulada: A até 80%, B até 95%, C o resto |
| Ruptura | produto que vendeu em ≥ 90% dos dias das 4 semanas anteriores e ficou ≥ 2 dias seguidos sem venda; perda = média diária × dias zerados |
| Dia atípico | z-score do faturamento contra o mesmo dia da semana nas 8 semanas anteriores (\|z\| ≥ 2) |

## Rodando localmente

```bash
git clone https://github.com/arthsz-ti/boletim.git
cd boletim
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e .

boletim gerar                       # última semana fechada → site/AAAA-Wnn.html e .xlsx
boletim gerar --semana 2026-W48     # uma semana específica
boletim site --semanas 8            # histórico completo + index.html
```

### Com os seus dados

Qualquer CSV com uma linha por item vendido:

```
cupom,data_hora,sku,produto,categoria,quantidade,preco_unitario,valor
20261201-0001,2026-12-01 08:14:02,MER-001,Arroz 5 kg,Mercearia,1,27.90,27.90
```

```bash
boletim site --dados minhas_vendas.csv --semanas 12
```

Para gerar um CSV de exemplo: `boletim simular --inicio 2026-09-01 --fim 2026-11-30`.

### Publicação automática

O workflow [`publicar.yml`](.github/workflows/publicar.yml) roda toda segunda às 11:00 UTC
(8h em Brasília). Para usar no seu fork: *Settings → Pages → Source: GitHub Actions*.

## Sobre os dados

O **Mercadinho Bom Preço** não existe. As vendas vêm de um simulador determinístico
(`boletim/dados.py`): a mesma data sempre gera as mesmas vendas, com fluxo por dia e hora,
crescimento lento, promoções, calor de fim de semana e faltas de produto sorteadas. Isso permite
regenerar qualquer semana sem guardar banco de dados, e testar os alertas com casos conhecidos.

## Estrutura

```
src/boletim/
├── dados.py         catálogo e simulador de vendas
├── indicadores.py   KPIs, ABC, mapa de calor, rupturas, dias atípicos
├── boletim.py       monta a semana e escreve o resumo
├── graficos.py      gráficos matplotlib em SVG (embutidos no HTML)
├── excel.py         planilha formatada (openpyxl)
├── publicar.py      HTML da semana e índice do site
└── cli.py           comandos gerar, site e simular
tests/               indicadores com resposta conhecida + geração ponta a ponta
```

```bash
pip install -e ".[dev]" && pytest && ruff check .
```

## Próximos passos

- [ ] Envio do boletim por e-mail
- [ ] Meta semanal por categoria
- [ ] Ler as vendas direto da API do [Repõe](https://github.com/arthsz-ti/repoe)

---

Feito por [Arthur Saraiva](https://github.com/arthsz-ti) · Licença MIT
