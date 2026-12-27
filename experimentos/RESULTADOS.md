# Resultados da seleção de modelos (gerado por `python -m src.pipeline`)

- Treino: 2026-11-14 a 2026-12-11 (28 dias)
- Validação: 2026-12-12 a 2026-12-18 (7 dias)
- Teste: 2026-12-19 a 2026-12-25 (7 dias)
- Alvo: deficit (kcal); baseline: media_7d; folga mínima: 5.0%

## Conclusão

EXPLORATÓRIO (este teste já foi consultado 1x antes): aprovados: sarimax_fest_100, regressao_calendario_festivo.

> O período de teste já foi usado em estudos anteriores. A nota do teste serve apenas como indício; a confirmação precisa de dados novos (previsões congeladas).

## Validação (top 10 por MAE, em kcal)

| modelo | familia | mae | rmse | mase |
|---|---|---|---|---|
| sarimax_fest_100 | sarimax_festivo | 196.27 | 343.96 | 0.45 |
| regressao_calendario_festivo | calendario_festivo | 196.59 | 340.50 | 0.45 |
| sarimax_fest_000 | sarimax_festivo | 197.17 | 341.10 | 0.46 |
| sarimax_fest_001 | sarimax_festivo | 199.45 | 343.53 | 0.46 |
| sarimax_cal_000 | sarimax_calendario | 206.36 | 343.75 | 0.48 |
| regressao_calendario | calendario | 206.40 | 343.79 | 0.48 |
| ets_hw | ets | 206.40 | 343.80 | 0.48 |
| sarimax_cal_100 | sarimax_calendario | 208.12 | 342.42 | 0.48 |
| sarimax_cal_001 | sarimax_calendario | 208.19 | 343.53 | 0.48 |
| arima_112 | arima | 211.85 | 292.66 | 0.49 |

## Teste (finalistas e baseline, em kcal)

| modelo | mae | rmse | mase |
|---|---|---|---|
| media_7d | 770.12 | 1085.93 | 1.78 |
| sarimax_fest_100 | 703.13 | 1055.14 | 1.63 |
| regressao_calendario_festivo | 710.62 | 1070.91 | 1.64 |
| sarimax_cal_000 | 766.82 | 1145.73 | 1.77 |

## Gordura acumulada (MAE em kg)

| bloco | modelo | mae_kg |
|---|---|---|
| validacao | media_7d | 0.11 |
| validacao | sarimax_fest_100 | 0.09 |
| validacao | regressao_calendario_festivo | 0.09 |
| validacao | sarimax_cal_000 | 0.09 |
| teste | media_7d | 0.23 |
| teste | sarimax_fest_100 | 0.20 |
| teste | regressao_calendario_festivo | 0.20 |
| teste | sarimax_cal_000 | 0.21 |
