"""Apoio dos testes: cria dados de mentira e a configuração usada por vários testes.

O QUE FAZ: gera um histórico sintético com padrão semanal forte e pouco ruído (a `fixture`
`cfg_semanal`), para que os testes saibam de antemão qual modelo deveria vencer.
POR QUE IMPORTA: testar com dados reais seria instável (eles mudam todo dia). Com dados de
mentira, o resultado correto é conhecido e o teste pode afirmar.
QUEM USA: os outros arquivos de teste. DE QUEM DEPENDE: src/config.py.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from src.config import Config

PADRAO_SEMANAL = np.array(
    [200.0, 400.0, 300.0, 100.0, 500.0, 900.0, 0.0]
)  # déficit por dia da semana


def _config(arquivo: Path) -> Config:
    return Config.model_validate(
        {
            "dados": {"arquivo": str(arquivo), "gasto_diario_kcal": 2850, "kcal_por_kg": 7700},
            "divisao": {"modo": "fixo", "treino_dias": 28, "validacao_dias": 7, "teste_dias": 7},
            "backtesting": {"horizonte_max_dias": 7, "semente": 1},
            "selecao": {"finalistas": 3, "folga_minima_pct": 5, "baseline": "media_7d"},
            "grades": {
                "arima": {"p": [0, 1], "d": [0], "q": [0]},
                "sarima": {"p": [0], "d": [0], "q": [0], "P": [1], "D": [0], "Q": [0], "s": 7},
                "sarimax_calendario": {"p": [0], "d": [0], "q": [0]},
                "media_movel_janelas": [3],
            },
        }
    )


def escrever_historico(pasta: Path, deficits: list[float], nome: str = "diario.json") -> Path:
    linhas = []
    for i, d in enumerate(deficits):
        dia = (np.datetime64("2026-01-01") + i).astype(str)
        linhas.append(
            {
                "dia": dia,
                "kcal": 2850 - d,
                "proteina": 100,
                "carbo": 200,
                "gordura": 60,
                "fibra": 20,
            }
        )
    caminho = pasta / nome
    caminho.write_text(json.dumps(linhas), encoding="utf-8")
    return caminho


@pytest.fixture
def cfg_semanal(tmp_path: Path) -> Config:
    """50 dias com padrão semanal forte e ruído pequeno: o calendário deve vencer o baseline."""
    rng = np.random.default_rng(0)
    deficits = [float(PADRAO_SEMANAL[i % 7] + rng.normal(0, 20)) for i in range(50)]
    return _config(escrever_historico(tmp_path, deficits))
