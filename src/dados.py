"""Dados: leitura do histórico (raw), limpeza e validação (silver) e déficit (base do estudo).

O QUE FAZ: lê `backup/dados/diario.json` (uma linha por dia) e passa por duas portas:
  ler_raw     -> confere só o essencial (colunas e tipos); nada é corrigido
  para_silver -> ordena por data, recusa dia repetido e dia faltando, aplica as faixas do YAML
`carregar_diario` junta tudo e calcula duas colunas novas:
  deficit         = gasto diário (2.850) − kcal do dia
  gordura_acum_kg = soma dos déficits ÷ 7.700
POR QUE IMPORTA: todos os modelos aprendem com esses números; dado errado aqui estraga tudo
sem avisar. Por isso a conferência fica na porta de entrada.
QUEM USA: camadas.py, selecao.py e congelar.py. DE QUEM DEPENDE: esquemas.py e config.py.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from src.config import Faixas
from src.esquemas import (
    COLUNAS_NUTRICAO,
    DadosInvalidosError,
    esquema_raw,
    esquema_silver,
    validar,
)

__all__ = ["DadosInvalidosError", "carregar_diario", "ler_raw", "para_silver"]


def ler_raw(caminho: Path) -> pd.DataFrame:
    """Camada RAW: o JSON como veio, só com as colunas e os tipos conferidos."""
    linhas = json.loads(Path(caminho).read_text(encoding="utf-8"))
    if not linhas:
        raise DadosInvalidosError("histórico vazio")
    df = pd.DataFrame(linhas)
    faltando = {"dia", *COLUNAS_NUTRICAO} - set(df.columns)
    if faltando:
        raise DadosInvalidosError(f"colunas ausentes: {sorted(faltando)}")
    return validar(esquema_raw(), df, "raw")


def para_silver(raw: pd.DataFrame, faixas: Faixas | None = None) -> pd.DataFrame:
    """Camada SILVER: dados limpos, indexados por dia, sem buracos e dentro das faixas."""
    df = raw.copy()
    try:
        df["dia"] = pd.to_datetime(df["dia"], format="%Y-%m-%d")
    except ValueError as erro:
        raise DadosInvalidosError(f"data fora do formato AAAA-MM-DD: {erro}") from erro
    df = df.set_index("dia").sort_index()
    indice = pd.DatetimeIndex(df.index)
    if indice.has_duplicates:
        raise DadosInvalidosError("há dias repetidos")
    esperado = pd.date_range(indice[0], indice[-1], freq="D")
    if len(esperado) != len(df):
        buracos = esperado.difference(indice)
        raise DadosInvalidosError(f"dias sem dados: {[d.date().isoformat() for d in buracos]}")
    df = df[list(COLUNAS_NUTRICAO)].astype(float)
    df = validar(esquema_silver(faixas or Faixas()), df, "silver")
    return df.asfreq("D")


def adicionar_deficit(
    df: pd.DataFrame, gasto_diario_kcal: float, kcal_por_kg: float
) -> pd.DataFrame:
    """Acrescenta `deficit` e `gordura_acum_kg` (as duas fórmulas do projeto)."""
    saida = df.copy()
    saida["deficit"] = gasto_diario_kcal - saida["kcal"]
    saida["gordura_acum_kg"] = saida["deficit"].cumsum() / kcal_por_kg
    return saida


def carregar_diario(
    caminho: Path,
    gasto_diario_kcal: float,
    kcal_por_kg: float,
    faixas: Faixas | None = None,
) -> pd.DataFrame:
    """raw -> silver -> déficit. É o que o estudo usa."""
    silver = para_silver(ler_raw(caminho), faixas)
    return adicionar_deficit(silver, gasto_diario_kcal, kcal_por_kg)
