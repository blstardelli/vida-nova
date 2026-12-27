"""Testes dos modelos de séries temporais e da fábrica de candidatos.

O QUE GARANTE: cada modelo devolve previsão do tamanho certo e sem NaN; os modelos de calendário
recuperam um padrão semanal conhecido; os nomes dos candidatos são únicos; e a grade do YAML gera
a quantidade esperada de candidatos.
PROTEGE: src/modelos_ts.py.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.config import Grades
from src.modelos_ts import (
    MediaPorDiaDaSemana,
    Sarimax,
    SuavizacaoExponencial,
    Theta,
    montar_candidatos,
)
from tests.conftest import PADRAO_SEMANAL


def _semanal(n: int = 35) -> pd.Series:
    idx = pd.date_range("2026-01-05", periods=n, freq="D")  # começa numa segunda-feira
    return pd.Series([PADRAO_SEMANAL[i % 7] for i in range(n)], index=idx)


def test_calendario_recupera_o_padrao_semanal() -> None:
    s = _semanal(28)
    prev = MediaPorDiaDaSemana().prever(s, 7)
    assert prev == pytest.approx(PADRAO_SEMANAL, abs=1)


def test_calendario_acompanha_o_dia_da_semana_de_origem() -> None:
    s = _semanal(31)  # 31 dias: o último é uma quarta; a previsão começa na quinta
    prev = MediaPorDiaDaSemana().prever(s, 3)
    assert prev == pytest.approx(PADRAO_SEMANAL[[3, 4, 5]], abs=1)


@pytest.mark.parametrize(
    "modelo",
    [
        SuavizacaoExponencial(False, False),
        SuavizacaoExponencial(True, False),
        SuavizacaoExponencial(False, True),
        Theta(),
        Sarimax((1, 0, 1)),
        Sarimax((1, 1, 1)),
        Sarimax(
            (
                0,
                0,
                0,
            ),
            (1, 0, 0, 7),
            familia="sarima",
        ),
        Sarimax((1, 0, 0), calendario=True, familia="sarimax_cal"),
    ],
    ids=lambda m: m.nome,
)
def test_modelos_devolvem_previsao_finita(modelo: object) -> None:
    rng = np.random.default_rng(1)
    s = _semanal(35) + pd.Series(rng.normal(0, 10, 35), index=_semanal(35).index)
    prev = modelo.prever(s, 7)  # type: ignore[attr-defined]
    assert prev.shape == (7,)
    assert np.isfinite(prev).all()


def test_ets_sazonal_e_sarimax_calendario_acertam_serie_semanal() -> None:
    s = _semanal(35)
    for modelo in (SuavizacaoExponencial(False, True), Sarimax((0, 0, 0), calendario=True)):
        prev = modelo.prever(s, 7)
        esperado = np.array([PADRAO_SEMANAL[(35 + i) % 7] for i in range(7)])
        assert np.abs(prev - esperado).max() < 30, modelo.nome


def test_nomes_dos_modelos() -> None:
    assert Sarimax((1, 0, 1)).nome == "arima_101"
    assert Sarimax((1, 0, 0), (1, 0, 1, 7), familia="sarima").nome == "sarima_100x101s7"
    assert SuavizacaoExponencial(True, True).nome == "ets_holt_hw"


def test_candidatos_com_grade_pequena() -> None:
    g = Grades.model_validate(
        {
            "arima": {"p": [0, 1], "d": [0], "q": [0, 1]},
            "sarima": {"p": [0], "d": [0], "q": [0], "P": [0, 1], "D": [0], "Q": [0, 1], "s": 7},
            "sarimax_calendario": {"p": [0], "d": [0], "q": [0]},
            "media_movel_janelas": [3, 14],
        }
    )
    c = montar_candidatos(g)
    nomes = [x.modelo.nome for x in c]
    assert len(nomes) == len(set(nomes))
    assert "media_7d" in nomes and "media_14d" in nomes
    assert sum(x.familia == "arima" for x in c) == 4
    assert sum(x.familia == "sarima" for x in c) == 3  # (0,0,0) sazonal é descartado
    assert sum(x.familia == "sarimax_calendario" for x in c) == 1
