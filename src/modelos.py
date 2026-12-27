"""Modelos de previsão. Todos seguem a mesma interface: recebem só o passado."""

from __future__ import annotations

from typing import Protocol

import numpy as np
import numpy.typing as npt
import pandas as pd

Previsao = npt.NDArray[np.float64]


class Modelo(Protocol):
    nome: str

    def prever(self, historico: pd.Series, horizonte: int) -> Previsao:
        """Ajusta com `historico` (apenas dias anteriores à origem) e prevê `horizonte` dias."""
        ...


class Naive:
    """Repete o último valor observado."""

    nome = "naive"

    def prever(self, historico: pd.Series, horizonte: int) -> Previsao:
        return np.full(horizonte, float(historico.iloc[-1]))


class MediaMovel:
    """Média dos últimos `janela` dias (com janela=7 é o baseline oficial)."""

    def __init__(self, janela: int = 7) -> None:
        self.janela = janela
        self.nome = f"media_{janela}d"

    def prever(self, historico: pd.Series, horizonte: int) -> Previsao:
        return np.full(horizonte, float(historico.iloc[-self.janela :].mean()))


class NaiveSazonal:
    """Repete o valor do mesmo dia da semana (período `s`)."""

    def __init__(self, s: int = 7) -> None:
        self.s = s
        self.nome = f"naive_sazonal_{s}"

    def prever(self, historico: pd.Series, horizonte: int) -> Previsao:
        if len(historico) < self.s:
            raise ValueError(f"histórico menor que o período sazonal ({self.s})")
        ultimo = historico.to_numpy(dtype=float)[-self.s :]
        return np.array([ultimo[h % self.s] for h in range(horizonte)])


BASELINES: tuple[Modelo, ...] = (Naive(), MediaMovel(7), NaiveSazonal(7))
