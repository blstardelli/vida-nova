"""Testes do backtesting e dos baselines (os testes mais importantes do projeto).

O QUE GARANTE: os baselines calculam o que dizem; o treino cresce a cada origem; a avaliação nunca
passa do fim do bloco; MUDAR O FUTURO NÃO ALTERA A PREVISÃO feita antes dele (prova de que não há
vazamento); e as métricas (MAE, RMSE, MASE) batem com contas feitas à mão.
PROTEGE: src/backtesting.py e src/modelos.py.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.backtesting import backtest, escala_naive, metricas
from src.modelos import BASELINES, MediaMovel, Naive, NaiveSazonal, Previsao


def _serie(valores: list[float]) -> pd.Series:
    idx = pd.date_range("2026-01-01", periods=len(valores), freq="D")
    return pd.Series(valores, index=idx, dtype=float)


def test_baselines() -> None:
    s = _serie([1, 2, 3, 4, 5, 6, 7, 8, 9, 10])
    assert Naive().prever(s, 3).tolist() == [10, 10, 10]
    assert MediaMovel(7).prever(s, 2).tolist() == [7.0, 7.0]  # média de 4..10
    assert NaiveSazonal(7).prever(s, 3).tolist() == [4, 5, 6]  # mesmo dia da semana passada


def test_sazonal_exige_historico() -> None:
    with pytest.raises(ValueError, match="sazonal"):
        NaiveSazonal(7).prever(_serie([1, 2, 3]), 1)


def test_nomes_unicos() -> None:
    nomes = [m.nome for m in BASELINES]
    assert len(nomes) == len(set(nomes)) == 3


def test_backtest_expansivo_e_truncado_no_fim_do_bloco() -> None:
    s = _serie(list(range(20)))
    r = backtest(s, inicio=10, fim=14, modelo=Naive(), horizonte_max=3)
    # origens 10..13; horizontes 3,3,2,1 = 9 pares
    assert len(r) == 9
    assert r["alvo"].max() == s.index[13]  # nunca passa do fim do bloco
    assert (r["alvo"] >= r["origem"]).all()
    primeiro = r[r["origem"] == s.index[10]]
    assert primeiro["real"].tolist() == [10, 11, 12]
    assert primeiro["previsto"].tolist() == [9, 9, 9]  # naive usa o dia 9


def test_treino_cresce_a_cada_origem() -> None:
    tamanhos: list[int] = []

    class Espiao:
        nome = "espiao"

        def prever(self, historico: pd.Series, horizonte: int) -> Previsao:
            tamanhos.append(len(historico))
            return np.zeros(horizonte)

    backtest(_serie(list(range(20))), 10, 14, Espiao(), 2)
    assert tamanhos == [10, 11, 12, 13]


def test_sem_vazamento_do_futuro() -> None:
    """Mudar valores a partir da origem não altera a previsão feita naquela origem."""
    a = _serie([float(x) for x in range(30)])
    b = a.copy()
    b.iloc[15:] = 9999.0
    for modelo in BASELINES:
        pa = backtest(a, 15, 16, modelo, 5)["previsto"].tolist()
        pb = backtest(b, 15, 16, modelo, 5)["previsto"].tolist()
        assert pa == pb, modelo.nome


@pytest.mark.parametrize("ini,fim", [(0, 5), (5, 5), (5, 99)])
def test_backtest_recusa_limites_invalidos(ini: int, fim: int) -> None:
    with pytest.raises(ValueError, match="inválidos"):
        backtest(_serie(list(range(10))), ini, fim, Naive(), 3)


def test_metricas_conhecidas() -> None:
    df = pd.DataFrame({"previsto": [10.0, 10.0], "real": [8.0, 14.0]})
    m = metricas(df, escala=2.0)
    assert m["mae"] == 3.0
    assert m["rmse"] == pytest.approx(np.sqrt((4 + 16) / 2))
    assert m["mase"] == 1.5
    assert m["n"] == 2


def test_escala_naive() -> None:
    assert escala_naive(_serie([1, 3, 2, 6])) == pytest.approx((2 + 1 + 4) / 3)


def test_escala_serie_constante() -> None:
    with pytest.raises(ValueError, match="constante"):
        escala_naive(_serie([5, 5, 5]))
