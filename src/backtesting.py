"""Backtesting em janela expansiva e métricas (MAE, RMSE, MASE)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.modelos import Modelo


def backtest(
    serie: pd.Series,
    inicio: int,
    fim: int,
    modelo: Modelo,
    horizonte_max: int,
) -> pd.DataFrame:
    """Janela expansiva: para cada origem t em [inicio, fim), treina com serie[:t].

    Prevê até `horizonte_max` dias, sem passar de `fim` (dias além do bloco avaliado
    nunca entram na avaliação). O modelo só recebe dias anteriores à origem.
    Devolve uma linha por (origem, passo): previsto e real.
    """
    if not 0 < inicio < fim <= len(serie):
        raise ValueError("inicio e fim inválidos para a série")
    linhas: list[dict[str, object]] = []
    for t in range(inicio, fim):
        h = min(horizonte_max, fim - t)
        prev = modelo.prever(serie.iloc[:t], h)
        for passo in range(1, h + 1):
            linhas.append(
                {
                    "modelo": modelo.nome,
                    "origem": serie.index[t],
                    "alvo": serie.index[t + passo - 1],
                    "passo": passo,
                    "previsto": float(prev[passo - 1]),
                    "real": float(serie.iloc[t + passo - 1]),
                }
            )
    return pd.DataFrame(linhas)


def escala_naive(treino: pd.Series) -> float:
    """MAE do naive de 1 passo no treino (denominador do MASE)."""
    d = np.abs(np.diff(treino.to_numpy(dtype=float)))
    esc = float(d.mean())
    if esc == 0:
        raise ValueError("série constante: MASE indefinido")
    return esc


def metricas(previsoes: pd.DataFrame, escala: float) -> dict[str, float]:
    erro = previsoes["previsto"] - previsoes["real"]
    mae = float(erro.abs().mean())
    return {
        "mae": mae,
        "rmse": float(np.sqrt((erro**2).mean())),
        "mase": mae / escala,
        "n": float(len(previsoes)),
    }
