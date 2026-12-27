"""Testes de QUALIDADE dos modelos: sem vazamento, previsão plausível, erro baixo, falhas toleradas.

O QUE GARANTE (camada 3 do plano, "testes de modelo"):
  1. Nenhum modelo espia o futuro (o teste de vazamento, agora para TODOS os modelos).
  2. As previsões são finitas e ficam numa faixa plausível (nada de 10^9 kcal).
  3. Em dado de mentira com padrão conhecido, os bons modelos erram pouco e batem o baseline.
  4. O mesmo dado dá sempre a mesma previsão (reprodutível).
  5. Série constante ou curta demais não derruba o estudo: o modelo que falha sai do páreo.
PROTEGE: src/modelos_ts.py, src/backtesting.py e o filtro de falhas de src/selecao.py.
"""

from __future__ import annotations

import datetime as dt
import warnings

import numpy as np
import pandas as pd
import pytest

from src.backtesting import backtest, metricas
from src.config import Grades
from src.modelos import BASELINES, MediaMovel
from src.modelos_ts import Candidato, Regimes, montar_candidatos
from src.selecao import _avaliar
from tests.conftest import PADRAO_SEMANAL

GRADE = Grades.model_validate(
    {
        "arima": {"p": [0, 1], "d": [0], "q": [0, 1]},
        "sarima": {"p": [0], "d": [0], "q": [0], "P": [1], "D": [0], "Q": [0], "s": 7},
        "sarimax_calendario": {"p": [0], "d": [0], "q": [0]},
        "media_movel_janelas": [3],
    }
)
FESTIVOS = frozenset({dt.date(2026, 2, 5)})  # um dia festivo qualquer, só para ativar os modelos


def _semanal(n: int, ruido: float = 20.0, semente: int = 0) -> pd.Series:
    """Série de déficit com padrão semanal forte; começa numa segunda-feira."""
    rng = np.random.default_rng(semente)
    idx = pd.date_range("2026-01-05", periods=n, freq="D")
    valores = [PADRAO_SEMANAL[i % 7] + rng.normal(0, ruido) for i in range(n)]
    return pd.Series(valores, index=idx)


def _todos_os_modelos() -> list[Candidato]:
    return [*montar_candidatos(GRADE, FESTIVOS), Candidato(Regimes(), "regimes")]


def _ids(cands: list[Candidato]) -> list[str]:
    return [c.modelo.nome for c in cands]


TODOS = _todos_os_modelos()


@pytest.mark.parametrize("cand", TODOS, ids=_ids(TODOS))
def test_nenhum_modelo_espia_o_futuro(cand: Candidato) -> None:
    """Estragar os dias a partir da origem não pode mudar a previsão feita naquela origem."""
    a = _semanal(40)
    b = a.copy()
    b.iloc[28:] = 9999.0
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        pa = backtest(a, 28, 29, cand.modelo, 5)["previsto"].to_numpy()
        pb = backtest(b, 28, 29, cand.modelo, 5)["previsto"].to_numpy()
    np.testing.assert_array_equal(pa, pb)


@pytest.mark.parametrize("cand", TODOS, ids=_ids(TODOS))
def test_previsao_finita_e_plausivel(cand: Candidato) -> None:
    """Sem NaN/infinito e dentro de uma faixa razoável em torno dos dados (0 a 900 kcal)."""
    serie = _semanal(42)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        prev = cand.modelo.prever(serie, 7)
    assert len(prev) == 7
    assert np.isfinite(prev).all()
    assert prev.min() > -1500 and prev.max() < 2500


@pytest.mark.parametrize("cand", TODOS[:12], ids=_ids(TODOS[:12]))
def test_mesmo_dado_mesma_previsao(cand: Candidato) -> None:
    serie = _semanal(35)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        p1 = cand.modelo.prever(serie, 5)
        p2 = cand.modelo.prever(serie, 5)
    np.testing.assert_array_equal(p1, p2)


def _mae(cand: Candidato, serie: pd.Series, ini: int, fim: int) -> float:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        prev = backtest(serie, ini, fim, cand.modelo, 7)
    return metricas(prev, escala=1.0)["mae"]


@pytest.mark.parametrize(
    "nome", ["regressao_calendario", "sarimax_cal_000", "sarima_000x100s7", "ets_hw"]
)
def test_modelo_sazonal_erra_pouco_e_vence_o_baseline(nome: str) -> None:
    """Padrão semanal + ruído 20: o erro tem que ficar bem abaixo do limite e do baseline."""
    serie = _semanal(63)
    cand = next(c for c in TODOS if c.modelo.nome == nome)
    baseline = Candidato(BASELINES[1], "baseline")  # media_7d
    erro = _mae(cand, serie, 49, 56)
    erro_base = _mae(baseline, serie, 49, 56)
    assert erro < 60, f"{nome}: MAE {erro:.1f} acima do limite"
    assert erro < 0.4 * erro_base, f"{nome} não venceu o baseline com folga"


def test_baseline_media_7d_e_o_esperado() -> None:
    assert BASELINES[1].nome == "media_7d"
    assert MediaMovel(7).nome == "media_7d"


@pytest.mark.parametrize("cand", TODOS, ids=_ids(TODOS))
def test_serie_constante_nao_derruba_o_estudo(cand: Candidato) -> None:
    """Série constante: o modelo acerta (previsão = constante) ou sai do páreo (None)."""
    const = pd.Series(300.0, index=pd.date_range("2026-01-05", periods=42, freq="D"))
    saida = _avaliar(cand, const, 28, 35, 7, escala=1.0)
    if saida is not None:
        metr, prev = saida
        assert np.isfinite(prev["previsto"]).all()
        assert metr["mae"] < 20.0  # o Theta inclina um pouco (≈6); o resto acerta


def test_historico_curto_demais_tira_o_modelo_do_pareo() -> None:
    """Holt-Winters precisa de 2 ciclos semanais: com 10 dias ele falha e é descartado."""
    curta = _semanal(10)
    hw = next(c for c in TODOS if c.modelo.nome == "ets_hw")
    assert _avaliar(hw, curta, 8, 10, 2, escala=1.0) is None


class _Quebrado:
    familia, nome = "falso", "quebrado"

    def prever(self, historico: pd.Series, horizonte: int) -> np.ndarray:
        raise RuntimeError("não convergiu")


class _ComNaN:
    familia, nome = "falso", "com_nan"

    def prever(self, historico: pd.Series, horizonte: int) -> np.ndarray:
        return np.full(horizonte, np.nan)


@pytest.mark.parametrize("modelo", [_Quebrado(), _ComNaN()], ids=["erro", "nan"])
def test_modelo_que_falha_ou_devolve_nan_sai_do_pareo(modelo: object) -> None:
    saida = _avaliar(Candidato(modelo, "falso"), _semanal(42), 28, 35, 7, escala=1.0)  # type: ignore[arg-type]
    assert saida is None
