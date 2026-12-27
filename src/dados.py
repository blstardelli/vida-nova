"""Dados: carrega o histórico diário e confere se ele está em ordem.

O QUE FAZ: lê `backup/dados/diario.json` (uma linha por dia), recusa dados ruins (dia repetido,
dia faltando, coluna ausente, kcal fora de 0 a 10.000) e calcula duas colunas novas:
  deficit         = gasto diário (2.850) − kcal do dia
  gordura_acum_kg = soma dos déficits ÷ 7.700
POR QUE IMPORTA: todos os modelos aprendem com esses números; dado errado aqui estraga tudo
sem avisar. Por isso a conferência fica na porta de entrada.
QUEM USA: selecao.py e congelar.py. DE QUEM DEPENDE: só do arquivo de dados.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

COLUNAS = {
    "kcal": "kcal",
    "proteina": "proteina",
    "carbo": "carbo",
    "gordura": "gordura",
    "fibra": "fibra",
}


class DadosInvalidosError(ValueError):
    """O histórico não atende ao esquema esperado."""


def carregar_diario(caminho: Path, gasto_diario_kcal: float, kcal_por_kg: float) -> pd.DataFrame:
    """Lê o JSON e devolve um DataFrame indexado por dia, com déficit e gordura acumulada.

    déficit = gasto diário − kcal; gordura acumulada (kg) = soma dos déficits ÷ kcal por kg.
    """
    linhas = json.loads(Path(caminho).read_text(encoding="utf-8"))
    if not linhas:
        raise DadosInvalidosError("histórico vazio")
    df = pd.DataFrame(linhas)
    faltando = {"dia", *COLUNAS} - set(df.columns)
    if faltando:
        raise DadosInvalidosError(f"colunas ausentes: {sorted(faltando)}")
    df["dia"] = pd.to_datetime(df["dia"], format="%Y-%m-%d")
    df = df.set_index("dia").sort_index()
    indice = pd.DatetimeIndex(df.index)
    if indice.has_duplicates:
        raise DadosInvalidosError("há dias repetidos")
    esperado = pd.date_range(indice[0], indice[-1], freq="D")
    if len(esperado) != len(df):
        buracos = esperado.difference(indice)
        raise DadosInvalidosError(f"dias sem dados: {[d.date().isoformat() for d in buracos]}")
    df = df[list(COLUNAS)].astype(float)
    if df.isna().any().any():
        raise DadosInvalidosError("valores ausentes")
    if (df["kcal"] <= 0).any() or (df["kcal"] > 10000).any():
        raise DadosInvalidosError("kcal fora da faixa plausível (0 a 10.000)")
    df = df.asfreq("D")
    df["deficit"] = gasto_diario_kcal - df["kcal"]
    df["gordura_acum_kg"] = df["deficit"].cumsum() / kcal_por_kg
    return df
