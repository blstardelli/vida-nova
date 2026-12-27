"""Modelos de séries temporais (statsmodels) e geração das grades de candidatos."""

from __future__ import annotations

import itertools
import warnings
from dataclasses import dataclass

import numpy as np
import pandas as pd
from statsmodels.tsa.forecasting.theta import ThetaModel
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from statsmodels.tsa.statespace.sarimax import SARIMAX

from src.config import Grades
from src.modelos import BASELINES, MediaMovel, Modelo, Previsao


def _com_freq(serie: pd.Series) -> pd.Series:
    return serie.asfreq("D")


def _dias_futuros(historico: pd.Series, horizonte: int) -> pd.DatetimeIndex:
    ultimo = pd.Timestamp(historico.index[-1])
    return pd.date_range(ultimo + pd.Timedelta(days=1), periods=horizonte, freq="D")


def _calendario(indice: pd.DatetimeIndex) -> pd.DataFrame:
    """Variáveis conhecidas com antecedência: dia da semana (6 indicadoras) e fim de semana."""
    dow = pd.get_dummies(pd.Series(indice.day_of_week, index=indice), dtype=float)
    dow = dow.reindex(columns=range(7), fill_value=0.0).iloc[:, 1:]
    dow.columns = [f"dow{c}" for c in dow.columns]
    return dow


class SuavizacaoExponencial:
    """ETS: SES, Holt amortecido ou Holt-Winters aditivo (s=7)."""

    familia = "ets"

    def __init__(self, tendencia: bool, sazonal: bool, s: int = 7) -> None:
        self.tendencia, self.sazonal, self.s = tendencia, sazonal, s
        partes = ["ses"] if not (tendencia or sazonal) else []
        if tendencia:
            partes.append("holt")
        if sazonal:
            partes.append("hw")
        self.nome = "ets_" + "_".join(partes)

    def prever(self, historico: pd.Series, horizonte: int) -> Previsao:
        h = _com_freq(historico)
        m = ExponentialSmoothing(
            h.to_numpy(dtype=float),
            trend="add" if self.tendencia else None,
            damped_trend=self.tendencia,
            seasonal="add" if self.sazonal else None,
            seasonal_periods=self.s if self.sazonal else None,
            initialization_method="estimated",
        ).fit()
        return np.asarray(m.forecast(horizonte), dtype=float)


class Theta:
    familia = "theta"
    nome = "theta"

    def __init__(self, periodo: int = 7) -> None:
        self.periodo = periodo

    def prever(self, historico: pd.Series, horizonte: int) -> Previsao:
        m = ThetaModel(_com_freq(historico), period=self.periodo).fit()
        return np.asarray(m.forecast(horizonte), dtype=float)


class MediaPorDiaDaSemana:
    """Regressão só com calendário: média do déficit de cada dia da semana (com intercepto)."""

    familia = "calendario"
    nome = "regressao_calendario"

    def prever(self, historico: pd.Series, horizonte: int) -> Previsao:
        h = _com_freq(historico)
        x = np.column_stack([np.ones(len(h)), _calendario(pd.DatetimeIndex(h.index)).to_numpy()])
        beta, *_ = np.linalg.lstsq(x, h.to_numpy(dtype=float), rcond=None)
        futuro = _calendario(_dias_futuros(h, horizonte))
        xf = np.column_stack([np.ones(horizonte), futuro.to_numpy()])
        return np.asarray(xf @ beta, dtype=float)


class Sarimax:
    """ARIMA, SARIMA ou SARIMAX (com variáveis de calendário como exógenas)."""

    def __init__(
        self,
        ordem: tuple[int, int, int],
        sazonal: tuple[int, int, int, int] = (0, 0, 0, 0),
        calendario: bool = False,
        familia: str = "arima",
    ) -> None:
        self.ordem, self.sazonal, self.calendario, self.familia = (
            ordem,
            sazonal,
            calendario,
            familia,
        )
        nome = f"{familia}_{''.join(map(str, ordem))}"
        if any(sazonal[:3]):
            nome += f"x{''.join(map(str, sazonal[:3]))}s{sazonal[3]}"
        self.nome = nome

    def prever(self, historico: pd.Series, horizonte: int) -> Previsao:
        h = _com_freq(historico)
        exog = _calendario(pd.DatetimeIndex(h.index)) if self.calendario else None
        exog_f = _calendario(_dias_futuros(h, horizonte)) if self.calendario else None
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            m = SARIMAX(
                h,
                exog=exog,
                order=self.ordem,
                seasonal_order=self.sazonal,
                trend="c" if self.ordem[1] == 0 and self.sazonal[1] == 0 else None,
            ).fit(disp=False, maxiter=200)
            prev = m.forecast(horizonte, exog=exog_f)
        resultado = np.asarray(prev, dtype=float)
        if not np.isfinite(resultado).all():
            raise ValueError("previsão com NaN ou infinito")
        return resultado


@dataclass(frozen=True)
class Candidato:
    modelo: Modelo
    familia: str


def _produto(*listas: list[int]) -> list[tuple[int, ...]]:
    return list(itertools.product(*listas))


def montar_candidatos(grades: Grades) -> list[Candidato]:
    """Todos os modelos avaliados: baselines + média móvel + ETS + Theta + calendário + ARIMA."""
    cands = [Candidato(m, "baseline") for m in BASELINES]
    cands += [Candidato(MediaMovel(j), "media_movel") for j in grades.media_movel_janelas]
    for tendencia, sazonal in [(False, False), (True, False), (False, True)]:
        cands.append(Candidato(SuavizacaoExponencial(tendencia, sazonal), "ets"))
    cands.append(Candidato(Theta(), "theta"))
    cands.append(Candidato(MediaPorDiaDaSemana(), "calendario"))
    a = grades.arima
    for p, d, q in _produto(a.p, a.d, a.q):
        cands.append(Candidato(Sarimax((p, d, q)), "arima"))
    sa = grades.sarima
    for p, d, q, ps, ds, qs in _produto(sa.p, sa.d, sa.q, sa.P, sa.D, sa.Q):
        if ps == 0 and ds == 0 and qs == 0:
            continue  # sem parte sazonal é só ARIMA
        cands.append(Candidato(Sarimax((p, d, q), (ps, ds, qs, sa.s), familia="sarima"), "sarima"))
    x = grades.sarimax_calendario
    for p, d, q in _produto(x.p, x.d, x.q):
        cands.append(
            Candidato(
                Sarimax((p, d, q), calendario=True, familia="sarimax_cal"), "sarimax_calendario"
            )
        )
    nomes = [c.modelo.nome for c in cands]
    if len(nomes) != len(set(nomes)):
        raise ValueError("nomes de candidatos repetidos")
    return cands
