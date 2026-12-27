"""Divisão: separa os dias em treino, validação e teste, sempre em ordem cronológica.

O QUE FAZ: pega os dias mais recentes (42 por padrão) e corta em três blocos seguidos:
treino (28), validação (7) e teste (7). Também tem a regra de crescimento 4:1:1 (modo "auto"),
para quando houver mais dados.
POR QUE IMPORTA: embaralhar os dias deixaria o modelo "espiar o futuro" e daria notas
falsamente boas. A ordem cronológica é a base de toda avaliação honesta.
QUEM USA: selecao.py. DE QUEM DEPENDE: config.py (os tamanhos vêm do YAML).
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from src.config import Divisao

MIN_TREINO_AUTO = 28
MIN_BLOCO_AUTO = 7


@dataclass(frozen=True)
class Tamanhos:
    treino: int
    validacao: int
    teste: int

    @property
    def total(self) -> int:
        return self.treino + self.validacao + self.teste


@dataclass(frozen=True)
class Blocos:
    treino: pd.Series
    validacao: pd.Series
    teste: pd.Series


def tamanhos_auto(n_dias: int) -> Tamanhos:
    """Regra 4:1:1 (treino ≈ 67%), com mínimos de 28, 7 e 7 dias; usa todo o histórico."""
    if n_dias < MIN_TREINO_AUTO + 2 * MIN_BLOCO_AUTO:
        raise ValueError(f"histórico curto: {n_dias} dias (mínimo 42)")
    bloco = max(MIN_BLOCO_AUTO, n_dias // 6)
    return Tamanhos(treino=n_dias - 2 * bloco, validacao=bloco, teste=bloco)


def tamanhos_da_config(cfg: Divisao, n_dias: int) -> Tamanhos:
    if cfg.modo == "auto":
        return tamanhos_auto(n_dias)
    return Tamanhos(cfg.treino_dias, cfg.validacao_dias, cfg.teste_dias)


def dividir(serie: pd.Series, tamanhos: Tamanhos) -> Blocos:
    """Separa os `total` dias mais recentes em treino, validação e teste, nessa ordem."""
    if len(serie) < tamanhos.total:
        raise ValueError(f"histórico de {len(serie)} dias; precisa de {tamanhos.total}")
    recorte = serie.iloc[len(serie) - tamanhos.total :]
    a = tamanhos.treino
    b = a + tamanhos.validacao
    return Blocos(treino=recorte.iloc[:a], validacao=recorte.iloc[a:b], teste=recorte.iloc[b:])
