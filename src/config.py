"""Configuração do estudo: lê o YAML e barra valores inválidos.

O QUE FAZ: transforma o arquivo `config/experimento.yaml` em objetos Python (via pydantic) e
confere se os valores fazem sentido (treino pequeno demais, número negativo, horizonte maior
que a validação...). Se algo estiver errado, o programa para aqui, com uma mensagem clara.
POR QUE IMPORTA: é o que mantém números como 28/7/7, 2.850 kcal e 7.700 kcal/kg fora do código.
Para mudar o estudo você edita o YAML, não este arquivo.
QUEM USA: quase todos os arquivos de `src/`. DE QUEM DEPENDE: só do YAML.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field, model_validator

RAIZ = Path(__file__).resolve().parents[1]
CONFIG_PADRAO = RAIZ / "config" / "experimento.yaml"

MIN_TREINO = 14
MIN_BLOCO = 3


class Dados(BaseModel):
    arquivo: Path
    gasto_diario_kcal: float = Field(gt=0)
    kcal_por_kg: float = Field(gt=0)


class Divisao(BaseModel):
    modo: Literal["fixo", "auto"] = "fixo"
    treino_dias: int = Field(ge=MIN_TREINO)
    validacao_dias: int = Field(ge=MIN_BLOCO)
    teste_dias: int = Field(ge=MIN_BLOCO)


class Backtesting(BaseModel):
    horizonte_max_dias: int = Field(ge=1, le=30)
    semente: int = 42

    @model_validator(mode="after")
    def _horizonte(self) -> Backtesting:
        return self


class Selecao(BaseModel):
    finalistas: int = Field(ge=1, le=5)
    folga_minima_pct: float = Field(ge=0, lt=100)
    baseline: str
    equivalencia_pct: float = Field(default=2.0, ge=0, lt=100)


class CalendarioFestivo(BaseModel):
    pais: str = "BR"
    feriados_nacionais: bool = True
    entorno_um_dia_de: list[str] = []
    datas_extras: list[str] = []


class GradeArima(BaseModel):
    p: list[int]
    d: list[int]
    q: list[int]


class GradeSarima(GradeArima):
    P: list[int]  # noqa: N815
    D: list[int]  # noqa: N815
    Q: list[int]  # noqa: N815
    s: int = Field(ge=2)


class Grades(BaseModel):
    arima: GradeArima
    sarima: GradeSarima
    sarimax_calendario: GradeArima
    media_movel_janelas: list[int]


class Config(BaseModel):
    dados: Dados
    divisao: Divisao
    backtesting: Backtesting
    selecao: Selecao
    grades: Grades
    calendario_festivo: CalendarioFestivo = CalendarioFestivo()

    @model_validator(mode="after")
    def _coerente(self) -> Config:
        if self.backtesting.horizonte_max_dias > self.divisao.validacao_dias:
            raise ValueError("horizonte_max_dias não pode passar de validacao_dias")
        return self


def carregar_config(caminho: Path = CONFIG_PADRAO) -> Config:
    bruto = yaml.safe_load(Path(caminho).read_text(encoding="utf-8"))
    cfg = Config.model_validate(bruto)
    if not cfg.dados.arquivo.is_absolute():
        cfg.dados.arquivo = RAIZ / cfg.dados.arquivo
    return cfg
