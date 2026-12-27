"""Testes da divisão treino/validação/teste.

O QUE GARANTE: a regra de crescimento 4:1:1 (42 -> 28/7/7, 60 -> 40/10/10, 90 -> 60/15/15...),
que a divisão é cronológica, sem sobreposição, pega os dias mais recentes e recusa histórico curto.
PROTEGE: src/divisao.py.
"""

from __future__ import annotations

import pandas as pd
import pytest

from src.config import Divisao
from src.divisao import Tamanhos, dividir, tamanhos_auto, tamanhos_da_config


def _serie(n: int) -> pd.Series:
    return pd.Series(range(n), index=pd.date_range("2026-01-01", periods=n, freq="D"), dtype=float)


@pytest.mark.parametrize(
    ("n", "esperado"),
    [
        (42, (28, 7, 7)),
        (45, (31, 7, 7)),
        (60, (40, 10, 10)),
        (90, (60, 15, 15)),
        (120, (80, 20, 20)),
    ],
)
def test_regra_de_crescimento(n: int, esperado: tuple[int, int, int]) -> None:
    t = tamanhos_auto(n)
    assert (t.treino, t.validacao, t.teste) == esperado
    assert t.total == n


def test_auto_recusa_historico_curto() -> None:
    with pytest.raises(ValueError, match="curto"):
        tamanhos_auto(41)


def test_modo_fixo_ignora_o_tamanho_do_historico() -> None:
    cfg = Divisao(modo="fixo", treino_dias=28, validacao_dias=7, teste_dias=7)
    assert tamanhos_da_config(cfg, 500) == Tamanhos(28, 7, 7)


def test_modo_auto_usa_a_regra() -> None:
    cfg = Divisao(modo="auto", treino_dias=28, validacao_dias=7, teste_dias=7)
    assert tamanhos_da_config(cfg, 90) == Tamanhos(60, 15, 15)


def test_divisao_cronologica_pega_os_dias_mais_recentes() -> None:
    b = dividir(_serie(45), Tamanhos(28, 7, 7))
    assert (len(b.treino), len(b.validacao), len(b.teste)) == (28, 7, 7)
    assert b.treino.iloc[0] == 3  # os 3 dias mais antigos ficam de fora
    assert b.treino.index[-1] < b.validacao.index[0]
    assert b.validacao.index[-1] < b.teste.index[0]
    assert b.teste.iloc[-1] == 44


def test_divisao_sem_sobreposicao() -> None:
    b = dividir(_serie(42), Tamanhos(28, 7, 7))
    todos = [*b.treino.index, *b.validacao.index, *b.teste.index]
    assert len(todos) == len(set(todos)) == 42


def test_divisao_recusa_historico_curto() -> None:
    with pytest.raises(ValueError, match="precisa de 42"):
        dividir(_serie(41), Tamanhos(28, 7, 7))
