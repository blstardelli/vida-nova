"""Testes de dados e configuração: dado ruim e YAML inválido precisam ser recusados.

O QUE GARANTE: o cálculo de déficit e de gordura acumulada; a ordenação por data; a recusa de dia
repetido, dia faltando, coluna ausente, kcal absurda e histórico vazio; e a validação do YAML
(treino pequeno, horizonte maior que a validação, valor negativo).
PROTEGE: src/dados.py e src/config.py.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from src.config import Config, carregar_config
from src.dados import DadosInvalidosError, carregar_diario


def _escrever(tmp: Path, linhas: list[dict[str, object]]) -> Path:
    p = tmp / "diario.json"
    p.write_text(json.dumps(linhas), encoding="utf-8")
    return p


def _dia(dia: str, kcal: float = 2000) -> dict[str, object]:
    return {"dia": dia, "kcal": kcal, "proteina": 100, "carbo": 200, "gordura": 60, "fibra": 20}


def test_deficit_e_gordura_acumulada(tmp_path: Path) -> None:
    p = _escrever(tmp_path, [_dia("2026-01-01", 2000), _dia("2026-01-02", 2850)])
    df = carregar_diario(p, 2850, 7700)
    assert df["deficit"].tolist() == [850, 0]
    assert df["gordura_acum_kg"].iloc[-1] == pytest.approx(850 / 7700)


def test_ordena_por_data(tmp_path: Path) -> None:
    p = _escrever(tmp_path, [_dia("2026-01-02"), _dia("2026-01-01")])
    assert str(carregar_diario(p, 2850, 7700).index[0].date()) == "2026-01-01"


def test_dia_repetido(tmp_path: Path) -> None:
    p = _escrever(tmp_path, [_dia("2026-01-01"), _dia("2026-01-01")])
    with pytest.raises(DadosInvalidosError, match="repetidos"):
        carregar_diario(p, 2850, 7700)


def test_dia_faltando(tmp_path: Path) -> None:
    p = _escrever(tmp_path, [_dia("2026-01-01"), _dia("2026-01-03")])
    with pytest.raises(DadosInvalidosError, match="2026-01-02"):
        carregar_diario(p, 2850, 7700)


def test_coluna_ausente(tmp_path: Path) -> None:
    ruim = _dia("2026-01-01")
    del ruim["fibra"]
    with pytest.raises(DadosInvalidosError, match="fibra"):
        carregar_diario(_escrever(tmp_path, [ruim]), 2850, 7700)


def test_kcal_implausivel(tmp_path: Path) -> None:
    with pytest.raises(DadosInvalidosError, match="kcal"):
        carregar_diario(_escrever(tmp_path, [_dia("2026-01-01", 50000)]), 2850, 7700)


def test_historico_vazio(tmp_path: Path) -> None:
    with pytest.raises(DadosInvalidosError, match="vazio"):
        carregar_diario(_escrever(tmp_path, []), 2850, 7700)


def test_config_padrao_valida() -> None:
    cfg = carregar_config()
    assert (cfg.divisao.treino_dias, cfg.divisao.validacao_dias, cfg.divisao.teste_dias) == (
        28,
        7,
        7,
    )
    assert cfg.dados.arquivo.is_absolute()


def _base() -> dict[str, object]:
    return {
        "dados": {"arquivo": "x.json", "gasto_diario_kcal": 2850, "kcal_por_kg": 7700},
        "divisao": {"modo": "fixo", "treino_dias": 28, "validacao_dias": 7, "teste_dias": 7},
        "backtesting": {"horizonte_max_dias": 7, "semente": 1},
        "selecao": {"finalistas": 3, "folga_minima_pct": 5, "baseline": "media_7d"},
        "grades": {
            "arima": {"p": [0], "d": [0], "q": [0]},
            "sarima": {"p": [0], "d": [0], "q": [0], "P": [1], "D": [0], "Q": [0], "s": 7},
            "sarimax_calendario": {"p": [0], "d": [0], "q": [0]},
            "media_movel_janelas": [3],
        },
    }


def test_config_recusa_treino_pequeno() -> None:
    b = _base()
    b["divisao"] = {"modo": "fixo", "treino_dias": 5, "validacao_dias": 7, "teste_dias": 7}
    with pytest.raises(ValidationError):
        Config.model_validate(b)


def test_config_recusa_horizonte_maior_que_validacao() -> None:
    b = _base()
    b["backtesting"] = {"horizonte_max_dias": 8, "semente": 1}
    with pytest.raises(ValidationError, match="horizonte"):
        Config.model_validate(b)


def test_config_recusa_valor_negativo() -> None:
    b = _base()
    b["dados"] = {"arquivo": "x.json", "gasto_diario_kcal": -1, "kcal_por_kg": 7700}
    with pytest.raises(ValidationError):
        Config.model_validate(b)
