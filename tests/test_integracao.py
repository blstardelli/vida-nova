"""Testes de INTEGRAÇÃO: as peças funcionando juntas, do dado bruto ao resultado do estudo.

O QUE GARANTE (camada 4 do plano):
  1. Camadas e estudo conversam: a camada gold tem o mesmo déficit que o estudo usa.
  2. O fluxo completo (camadas -> estudo -> resultados) roda sem erro e grava os arquivos.
  3. O mapa do DVC (`dvc.yaml`) está coerente: cada entrada existe no repositório ou é saída de
     uma etapa anterior, e as etapas estão na ordem raw -> silver -> gold -> estudo.
PROTEGE: a ligação entre dados.py, camadas.py, selecao.py, pipeline.py e dvc.yaml.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest
import yaml

from src import pipeline
from src.camadas import construir
from src.config import RAIZ, Config
from src.dados import carregar_diario


def _cfg_em(cfg: Config, pasta: Path) -> Config:
    novo = cfg.model_copy(deep=True)
    for nome in ("raw", "silver", "gold"):
        setattr(novo.dados.camadas, nome, pasta / "data" / nome)
    return novo


def test_gold_tem_o_mesmo_deficit_que_o_estudo_usa(cfg_semanal: Config, tmp_path: Path) -> None:
    cfg = _cfg_em(cfg_semanal, tmp_path)
    construir(cfg)
    gold = pd.read_csv(cfg.dados.camadas.gold / "diario.csv", index_col="dia", parse_dates=True)
    estudo = carregar_diario(
        cfg.dados.arquivo, cfg.dados.gasto_diario_kcal, cfg.dados.kcal_por_kg, cfg.dados.faixas
    )
    pd.testing.assert_series_equal(
        gold["deficit"], estudo["deficit"], check_freq=False, check_exact=False
    )
    assert list(gold.index) == list(estudo.index)


def test_fluxo_completo_camadas_e_estudo(
    cfg_semanal: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _cfg_em(cfg_semanal, tmp_path)
    construir(cfg)
    saida = tmp_path / "experimentos"
    monkeypatch.setattr(pipeline, "carregar_config", lambda: cfg)
    monkeypatch.setattr(pipeline, "PASTA", saida)
    pipeline.main()
    res = json.loads((saida / "resultados.json").read_text(encoding="utf-8"))
    gold = pd.read_csv(cfg.dados.camadas.gold / "diario.csv", index_col="dia", parse_dates=True)
    # os blocos do estudo cabem dentro dos dias da camada gold e não se sobrepõem
    periodo = res["periodo"]
    # o estudo usa só os 42 dias mais recentes (28+7+7), então o treino começa depois do dia 1
    assert str(gold.index[0].date()) <= periodo["treino"][0]
    assert len(gold) == 50
    assert periodo["teste"][1] == str(gold.index[-1].date())
    assert periodo["treino"][1] < periodo["validacao"][0] <= periodo["validacao"][1]
    assert periodo["validacao"][1] < periodo["teste"][0]


def _dvc() -> dict[str, dict[str, object]]:
    texto = (RAIZ / "dvc.yaml").read_text(encoding="utf-8")
    return dict(yaml.safe_load(texto)["stages"])


def _caminho(item: object) -> str:
    return next(iter(item)) if isinstance(item, dict) else str(item)


def test_dvc_yaml_esta_encadeado() -> None:
    etapas = _dvc()
    assert list(etapas) == ["raw", "silver", "gold", "estudo"]
    produzido: set[str] = set()
    for nome, etapa in etapas.items():
        for dep in etapa["deps"]:  # type: ignore[attr-defined]
            d = _caminho(dep)
            assert d in produzido or (RAIZ / d).exists(), f"{nome}: entrada {d} não existe"
        produzido |= {_caminho(o) for o in etapa["outs"]}  # type: ignore[attr-defined]


def test_cada_etapa_usa_a_saida_da_anterior() -> None:
    etapas = _dvc()
    ordem = list(etapas)
    for anterior, atual in zip(ordem, ordem[1:], strict=False):
        saidas = {_caminho(o) for o in etapas[anterior]["outs"]}  # type: ignore[attr-defined]
        entradas = {_caminho(d) for d in etapas[atual]["deps"]}  # type: ignore[attr-defined]
        assert saidas & entradas, f"{atual} não depende de nada produzido por {anterior}"
