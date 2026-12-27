"""Testes do calendário festivo, do modelo de regimes e das previsões congeladas.

O QUE GARANTE: o calendário segue a regra (feriados, entorno do Natal e Ano Novo, datas extras);
a regressão festiva aprende o efeito de uma festa; o modelo de regimes devolve previsão válida;
consulta repetida ao teste vira "exploratório"; previsão congelada não é reescrita e é avaliada
só nos dias que já têm dado real.
PROTEGE: src/festivos.py, src/modelos_ts.py (parte festiva), src/selecao.py e src/congelar.py.
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.config import CalendarioFestivo, Config
from src.congelar import avaliar, congelar
from src.festivos import anos_cobertos, datas_festivas
from src.modelos_ts import MediaPorDiaDaSemana, Regimes, Sarimax, montar_candidatos
from src.selecao import executar, registrar_consulta
from tests.conftest import PADRAO_SEMANAL, _config, escrever_historico

REGRA = CalendarioFestivo(
    pais="BR", feriados_nacionais=True, entorno_um_dia_de=["12-25", "01-01"], datas_extras=[]
)


def test_festivos_por_regra() -> None:
    f = datas_festivas(REGRA, [2026, 2027])
    assert dt.date(2026, 12, 25) in f and dt.date(2026, 11, 15) in f  # feriados nacionais
    assert {dt.date(2026, 12, 24), dt.date(2026, 12, 26)} <= f  # entorno do Natal
    assert {dt.date(2026, 12, 31), dt.date(2027, 1, 2)} <= f  # entorno do Ano Novo
    assert dt.date(2026, 12, 23) not in f and dt.date(2026, 12, 27) not in f


def test_datas_extras_e_desligar_feriados() -> None:
    cfg = CalendarioFestivo(
        feriados_nacionais=False, entorno_um_dia_de=[], datas_extras=["2027-03-14"]
    )
    assert datas_festivas(cfg, [2027]) == frozenset({dt.date(2027, 3, 14)})


def test_anos_cobertos_inclui_folga() -> None:
    assert anos_cobertos(dt.date(2026, 11, 1), dt.date(2026, 12, 31)) == [2025, 2026, 2027]


def _serie_com_festa() -> tuple[pd.Series, frozenset[dt.date]]:
    idx = pd.date_range("2026-01-05", periods=35, freq="D")
    festas = frozenset({idx[10].date(), idx[24].date()})
    y = [PADRAO_SEMANAL[i % 7] - (1500 if idx[i].date() in festas else 0) for i in range(35)]
    return pd.Series(y, index=idx), festas


def test_regressao_festiva_aprende_o_efeito_da_festa() -> None:
    s, festas = _serie_com_festa()
    proximo = s.index[-1].date() + dt.timedelta(days=1)
    prev_com = MediaPorDiaDaSemana(festas | {proximo}).prever(s, 1)[0]
    prev_sem = MediaPorDiaDaSemana(festas).prever(s, 1)[0]
    assert prev_com < prev_sem - 1000  # prevê o superávit quando o dia seguinte é festivo


def test_sarimax_festivo_devolve_previsao_finita() -> None:
    s, festas = _serie_com_festa()
    prev = Sarimax((0, 0, 0), calendario=True, festivos=festas).prever(s, 5)
    assert prev.shape == (5,) and np.isfinite(prev).all()


def test_regimes_devolve_previsao_finita() -> None:
    rng = np.random.default_rng(2)
    idx = pd.date_range("2026-01-01", periods=40, freq="D")
    y = pd.Series(np.where(rng.random(40) < 0.2, -800.0, 400.0) + rng.normal(0, 30, 40), index=idx)
    prev = Regimes().prever(y, 5)
    assert prev.shape == (5,) and np.isfinite(prev).all()


def test_candidatos_festivos_so_com_lista(cfg_semanal: Config) -> None:
    sem = {c.modelo.nome for c in montar_candidatos(cfg_semanal.grades)}
    com = {c.modelo.nome for c in montar_candidatos(cfg_semanal.grades, frozenset())}
    assert "regressao_calendario_festivo" not in sem
    assert {"regressao_calendario_festivo", "sarimax_fest_000", "regimes_markov_2"} <= com


def test_consulta_ao_teste_vira_exploratorio(cfg_semanal: Config, tmp_path: Path) -> None:
    res = executar(cfg_semanal)
    assert registrar_consulta(res, cfg_semanal, tmp_path, "2026-12-27") == 0
    assert res.veredito["exploratorio"] is False
    res2 = executar(cfg_semanal)
    assert registrar_consulta(res2, cfg_semanal, tmp_path, "2026-12-28") == 1
    assert res2.veredito["exploratorio"] is True
    assert str(res2.veredito["conclusao"]).startswith("EXPLORATÓRIO")
    historico = json.loads((tmp_path / "consultas_ao_teste.json").read_text(encoding="utf-8"))
    assert len(historico) == 2


def test_congelar_nao_reescreve_e_avalia(tmp_path: Path) -> None:
    rng = np.random.default_rng(0)
    deficits = [float(PADRAO_SEMANAL[i % 7] + rng.normal(0, 20)) for i in range(50)]
    arq = escrever_historico(tmp_path, deficits, "d.json")
    cfg = _config(arq)
    pasta = tmp_path / "congeladas"
    caminho = congelar(cfg, ["media_7d", "regressao_calendario"], pasta, dt.date(2026, 2, 20), 8)
    c = json.loads(caminho.read_text(encoding="utf-8"))
    assert c["dados_ate"] == "2026-02-19" and len(c["dias"]) == 8
    assert c["dias"][0] == "2026-02-20"
    with pytest.raises(FileExistsError):
        congelar(cfg, ["media_7d"], pasta, dt.date(2026, 2, 20), 8)
    # ainda não há dia real depois de 19/02: nada a avaliar
    assert avaliar(cfg, pasta).empty
    # chegam 3 dias novos: a avaliação usa só esses
    mais = deficits + [float(PADRAO_SEMANAL[(50 + i) % 7]) for i in range(3)]
    cfg2 = _config(escrever_historico(tmp_path, mais, "d2.json"))
    t = avaliar(cfg2, pasta)
    assert set(t["dias_avaliados"]) == {3}
    cal = float(t.loc[t["modelo"] == "regressao_calendario", "mae"].iloc[0])
    base = float(t.loc[t["modelo"] == "media_7d", "mae"].iloc[0])
    assert cal < base


def test_reexecutar_a_mesma_config_no_mesmo_dia_nao_conta_como_nova_consulta(
    cfg_semanal: Config, tmp_path: Path
) -> None:
    res = executar(cfg_semanal)
    registrar_consulta(res, cfg_semanal, tmp_path, "2026-12-27")
    res2 = executar(cfg_semanal)
    assert registrar_consulta(res2, cfg_semanal, tmp_path, "2026-12-27") == 0
    historico = json.loads((tmp_path / "consultas_ao_teste.json").read_text(encoding="utf-8"))
    assert len(historico) == 1


def test_janela_que_anda_continua_contaminada(cfg_semanal: Config, tmp_path: Path) -> None:
    """Se o novo teste tem ao menos um dia já visto, ele conta como reutilizado."""
    arquivo = tmp_path / "consultas_ao_teste.json"
    arquivo.write_text(
        json.dumps([{"data": "2026-01-01", "teste": ["2026-02-05", "2026-02-11"], "config": "x"}]),
        encoding="utf-8",
    )
    res = executar(cfg_semanal)
    p = res.periodo["teste"]  # dias 43 a 49 da série (2026-02-13 a 2026-02-19)
    arquivo.write_text(
        json.dumps([{"data": "2026-01-01", "teste": [p[0], "2026-03-01"], "config": "x"}]),
        encoding="utf-8",
    )
    assert registrar_consulta(res, cfg_semanal, tmp_path, "2026-12-27") == 1
    arquivo.write_text(
        json.dumps([{"data": "2026-01-01", "teste": ["2025-01-01", "2025-01-07"], "config": "x"}]),
        encoding="utf-8",
    )
    res2 = executar(cfg_semanal)
    assert registrar_consulta(res2, cfg_semanal, tmp_path, "2026-12-28") == 0
