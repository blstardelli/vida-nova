"""Esquemas de validação (pandera): as "regras de qualidade" de cada camada de dados.

O QUE FAZ: define, para as camadas raw, silver e gold, o que cada coluna precisa ser (tipo, faixa
de valores, sem vazio, sem repetição) e funções que aplicam essas regras e traduzem o erro técnico
do pandera para uma mensagem em português.
POR QUE IMPORTA: dado ruim estraga o modelo em silêncio. Aqui ele é barrado na porta, com a linha
e a coluna do problema. As faixas (ex.: kcal entre 0 e 10.000) ficam no YAML, não no código.
QUEM USA: dados.py e camadas.py. DE QUEM DEPENDE: config.py (as faixas).
"""

from __future__ import annotations

import pandas as pd
import pandera.pandas as pa

from src.config import Faixas

COLUNAS_NUTRICAO = ("kcal", "proteina", "carbo", "gordura", "fibra")
COLUNAS_GOLD_EXTRAS = ("deficit", "gordura_acum_kg", "dia_semana", "fim_de_semana", "festivo")


class DadosInvalidosError(ValueError):
    """O histórico não atende ao esquema esperado."""


def esquema_raw() -> pa.DataFrameSchema:
    """Raw: só confere que as colunas existem e são numéricas. Nada é corrigido aqui."""
    colunas: dict[str, pa.Column] = {"dia": pa.Column(str, nullable=False)}
    for c in COLUNAS_NUTRICAO:
        colunas[c] = pa.Column(float, coerce=True, nullable=False)
    return pa.DataFrameSchema(colunas, strict=False)


def esquema_silver(faixas: Faixas) -> pa.DataFrameSchema:
    """Silver: dados limpos. Índice de dias únicos e crescentes; valores dentro das faixas."""
    colunas: dict[str, pa.Column] = {}
    limites = faixas.model_dump()
    for c in COLUNAS_NUTRICAO:
        minimo, maximo = limites[c]
        pode_zero = minimo <= 0
        colunas[c] = pa.Column(
            float,
            nullable=False,
            checks=pa.Check.in_range(
                minimo, maximo, include_min=pode_zero and c != "kcal", include_max=True
            ),
        )
    return pa.DataFrameSchema(
        colunas,
        index=pa.Index(
            pa.DateTime,
            name="dia",
            unique=True,
            checks=pa.Check(lambda s: s.is_monotonic_increasing, error="dias fora de ordem"),
        ),
        strict=False,
    )


def esquema_gold(gasto_diario_kcal: float, kcal_por_kg: float) -> pa.DataFrameSchema:
    """Gold: silver + variáveis derivadas, conferindo que as contas batem."""
    base = esquema_silver(Faixas())
    colunas = dict(base.columns)
    colunas["deficit"] = pa.Column(float, nullable=False)
    colunas["gordura_acum_kg"] = pa.Column(float, nullable=False)
    colunas["dia_semana"] = pa.Column(int, checks=pa.Check.isin(range(7)), nullable=False)
    colunas["fim_de_semana"] = pa.Column(int, checks=pa.Check.isin([0, 1]), nullable=False)
    colunas["festivo"] = pa.Column(int, checks=pa.Check.isin([0, 1]), nullable=False)
    return pa.DataFrameSchema(
        colunas,
        index=base.index,
        strict=False,
        checks=[
            pa.Check(
                lambda df: ((gasto_diario_kcal - df["kcal"]) - df["deficit"]).abs().max() < 1e-6,
                error="déficit não bate com gasto − kcal",
            ),
            pa.Check(
                lambda df: (
                    (df["deficit"].cumsum() / kcal_por_kg - df["gordura_acum_kg"]).abs().max()
                    < 1e-9
                ),
                error="gordura acumulada não bate com a soma dos déficits",
            ),
        ],
    )


def validar(esquema: pa.DataFrameSchema, df: pd.DataFrame, camada: str) -> pd.DataFrame:
    """Aplica o esquema e, se falhar, levanta DadosInvalidosError com todos os problemas."""
    try:
        return esquema.validate(df, lazy=True)
    except pa.errors.SchemaErrors as erro:
        casos = erro.failure_cases
        itens = []
        for _, linha in casos.head(8).iterrows():
            coluna = linha["column"] if pd.notna(linha["column"]) else "(tabela)"
            itens.append(f"{coluna}: {linha['check']} (valor {linha['failure_case']})")
        raise DadosInvalidosError(f"camada {camada} inválida: " + "; ".join(itens)) from erro
