# Resultados da seleção de modelos (gerado por `python -m src.pipeline`)

- Treino: 2026-11-15 a 2026-12-12 (28 dias)
- Validação: 2026-12-13 a 2026-12-19 (7 dias)
- Teste: 2026-12-20 a 2026-12-26 (7 dias)
- Alvo: deficit (kcal); baseline: media_7d; folga mínima: 5.0%

## Conclusão

EXPLORATÓRIO (este teste já foi consultado 2x antes): nenhum finalista manteve a vantagem sobre o baseline no teste.

> O período de teste já foi usado em estudos anteriores. A nota do teste serve apenas como indício; a confirmação precisa de dados novos (previsões congeladas).

## Validação (top 10 por MAE, em kcal)

| modelo | familia | mae | rmse | mase |
|---|---|---|---|---|
| sarimax_fest_000 | sarimax_festivo | 217.75 | 328.51 | 0.53 |
| regressao_calendario_festivo | calendario_festivo | 218.29 | 328.89 | 0.53 |
| sarimax_fest_100 | sarimax_festivo | 218.56 | 329.57 | 0.53 |
| sarimax_fest_001 | sarimax_festivo | 219.05 | 331.17 | 0.53 |
| sarimax_cal_100 | sarimax_calendario | 226.44 | 328.07 | 0.55 |
| regressao_calendario | calendario | 227.03 | 331.82 | 0.55 |
| ets_hw | ets | 227.03 | 331.83 | 0.55 |
| sarimax_cal_000 | sarimax_calendario | 227.10 | 331.97 | 0.55 |
| sarimax_cal_001 | sarimax_calendario | 227.99 | 331.89 | 0.55 |
| sarimax_fest_101 | sarimax_festivo | 259.37 | 342.27 | 0.63 |

## Teste (finalistas e baseline, em kcal)

| modelo | mae | rmse | mase |
|---|---|---|---|
| media_7d | 751.37 | 1024.47 | 1.82 |
| sarimax_fest_000 | 821.90 | 1103.50 | 1.99 |
| sarimax_cal_100 | 804.80 | 1103.23 | 1.95 |
| regressao_calendario | 778.57 | 1089.07 | 1.88 |

## Gordura acumulada (MAE em kg)

| bloco | modelo | mae_kg |
|---|---|---|
| validacao | media_7d | 0.11 |
| validacao | sarimax_fest_000 | 0.08 |
| validacao | sarimax_cal_100 | 0.08 |
| validacao | regressao_calendario | 0.08 |
| teste | media_7d | 0.24 |
| teste | sarimax_fest_000 | 0.22 |
| teste | sarimax_cal_100 | 0.23 |
| teste | regressao_calendario | 0.23 |
