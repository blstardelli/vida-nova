"""Modelos de séries temporais: os candidatos "de verdade" e a fábrica que monta a lista.

O QUE FAZ: implementa suavização exponencial (ETS), Theta, ARIMA/SARIMA/SARIMAX (statsmodels),
regressão por dia da semana (com ou sem efeito festivo) e um modelo de regimes (normal x atípico).
A função `montar_candidatos` combina esses modelos com as grades do YAML e devolve a lista
completa (cerca de 50 candidatos), cada um com um nome único e uma "família".
POR QUE IMPORTA: sem testar muitos modelos com a mesma régua, não dá para saber qual serve.
Todos seguem a interface de modelos.py, então o resto do fluxo não precisa saber qual é qual.
QUEM USA: selecao.py e congelar.py. DE QUEM DEPENDE: modelos.py, config.py, festivos.py.
"""

from __future__ import annotations

import datetime as dt
import itertools
import warnings
from dataclasses import dataclass

import numpy as np
import pandas as pd
from statsmodels.tsa.forecasting.theta import ThetaModel
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from statsmodels.tsa.regime_switching.markov_regression import MarkovRegression
from statsmodels.tsa.statespace.sarimax import SARIMAX

from src.config import Grades
from src.modelos import BASELINES, MediaMovel, Modelo, Previsao


def _com_freq(serie: pd.Series) -> pd.Series:
    return serie.asfreq("D")


def _dias_futuros(historico: pd.Series, horizonte: int) -> pd.DatetimeIndex:
    ultimo = pd.Timestamp(historico.index[-1])
    return pd.date_range(ultimo + pd.Timedelta(days=1), periods=horizonte, freq="D")


def _calendario(
    indice: pd.DatetimeIndex, festivos: frozenset[dt.date] | None = None
) -> pd.DataFrame:
    """Variáveis conhecidas com antecedência: dia da semana (6 indicadoras) e festivo, se pedido."""
    dow = pd.get_dummies(pd.Series(indice.day_of_week, index=indice), dtype=float)
    dow = dow.reindex(columns=range(7), fill_value=0.0).iloc[:, 1:]
    dow.columns = [f"dow{c}" for c in dow.columns]
    if festivos is not None:
        dow["festivo"] = [1.0 if d.date() in festivos else 0.0 for d in indice]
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
    """Regressão só com calendário: dia da semana (+ efeito festivo, se houver lista)."""

    def __init__(self, festivos: frozenset[dt.date] | None = None) -> None:
        self.festivos = festivos
        self.familia = "calendario" if festivos is None else "calendario_festivo"
        self.nome = "regressao_calendario" if festivos is None else "regressao_calendario_festivo"

    def prever(self, historico: pd.Series, horizonte: int) -> Previsao:
        h = _com_freq(historico)
        cal = _calendario(pd.DatetimeIndex(h.index), self.festivos)
        x = np.column_stack([np.ones(len(h)), cal.to_numpy()])
        # ridge mínimo: com poucos dias festivos no treino, evita coeficientes explosivos
        reg = 1e-3 * np.eye(x.shape[1])
        reg[0, 0] = 0.0
        beta = np.linalg.solve(x.T @ x + reg, x.T @ h.to_numpy(dtype=float))
        futuro = _calendario(_dias_futuros(h, horizonte), self.festivos)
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
        festivos: frozenset[dt.date] | None = None,
    ) -> None:
        self.ordem, self.sazonal, self.calendario, self.familia = (
            ordem,
            sazonal,
            calendario,
            familia,
        )
        self.festivos = festivos
        nome = f"{familia}_{''.join(map(str, ordem))}"
        if any(sazonal[:3]):
            nome += f"x{''.join(map(str, sazonal[:3]))}s{sazonal[3]}"
        self.nome = nome

    def prever(self, historico: pd.Series, horizonte: int) -> Previsao:
        h = _com_freq(historico)
        idx = pd.DatetimeIndex(h.index)
        exog = _calendario(idx, self.festivos) if self.calendario else None
        exog_f = (
            _calendario(_dias_futuros(h, horizonte), self.festivos) if self.calendario else None
        )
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


class Regimes:
    """Dois regimes (normal e atípico) com troca de Markov; previsão pela média dos regimes."""

    familia = "regimes"
    nome = "regimes_markov_2"

    def prever(self, historico: pd.Series, horizonte: int) -> Previsao:
        y = _com_freq(historico).to_numpy(dtype=float)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            res = MarkovRegression(y, k_regimes=2, trend="c", switching_variance=True).fit(
                disp=False, maxiter=200
            )
        p = np.asarray(res.filtered_marginal_probabilities)[-1]
        trans = np.asarray(res.regime_transition)[..., 0]  # trans[i, j] = P(regime i | veio de j)
        nomes = list(res.model.param_names)
        params = np.asarray(res.params, dtype=float)
        medias = np.array([params[nomes.index(f"const[{k}]")] for k in range(2)])
        saida = np.empty(horizonte)
        for h in range(horizonte):
            p = trans @ p
            saida[h] = float(p @ medias)
        if not np.isfinite(saida).all():
            raise ValueError("previsão com NaN ou infinito")
        return saida


@dataclass(frozen=True)
class Candidato:
    modelo: Modelo
    familia: str


def _produto(*listas: list[int]) -> list[tuple[int, ...]]:
    return list(itertools.product(*listas))


def montar_candidatos(
    grades: Grades, festivos: frozenset[dt.date] | None = None
) -> list[Candidato]:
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
    cands.append(Candidato(Regimes(), "regimes"))
    if festivos is not None:
        cands.append(Candidato(MediaPorDiaDaSemana(festivos), "calendario_festivo"))
        for p, d, q in _produto(x.p, x.d, x.q):
            cands.append(
                Candidato(
                    Sarimax((p, d, q), calendario=True, familia="sarimax_fest", festivos=festivos),
                    "sarimax_festivo",
                )
            )
    nomes = [c.modelo.nome for c in cands]
    if len(nomes) != len(set(nomes)):
        raise ValueError("nomes de candidatos repetidos")
    return cands
