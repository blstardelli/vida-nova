"""Pipeline da etapa 3 (esqueleto): compara os baselines na validação e imprime o ranking.

Uso: uv run python -m src.pipeline
"""

from __future__ import annotations

import pandas as pd

from src.backtesting import backtest, escala_naive, metricas
from src.config import carregar_config
from src.dados import carregar_diario
from src.divisao import dividir, tamanhos_da_config
from src.modelos import BASELINES


def comparar_validacao(alvo: str = "deficit") -> pd.DataFrame:
    cfg = carregar_config()
    df = carregar_diario(cfg.dados.arquivo, cfg.dados.gasto_diario_kcal, cfg.dados.kcal_por_kg)
    tam = tamanhos_da_config(cfg.divisao, len(df))
    blocos = dividir(df[alvo], tam)
    recorte = pd.concat([blocos.treino, blocos.validacao, blocos.teste])
    escala = escala_naive(blocos.treino)
    ini, fim = tam.treino, tam.treino + tam.validacao  # o teste fica intocado
    linhas = []
    for modelo in BASELINES:
        prev = backtest(recorte, ini, fim, modelo, cfg.backtesting.horizonte_max_dias)
        linhas.append({"modelo": modelo.nome, **metricas(prev, escala)})
    return pd.DataFrame(linhas).sort_values("mae").reset_index(drop=True)


if __name__ == "__main__":
    print(comparar_validacao().round(2).to_string(index=False))
