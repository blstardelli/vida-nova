# Resultados da seleção de modelos (gerado por `python -m src.pipeline`)

- Treino: 2026-11-14 a 2026-12-11 (28 dias)
- Validação: 2026-12-12 a 2026-12-18 (7 dias)
- Teste: 2026-12-19 a 2026-12-25 (7 dias, consultado uma vez)
- Alvo: deficit (kcal); baseline: media_7d; folga mínima: 5.0%

## Conclusão

nenhum finalista manteve a vantagem sobre o baseline no teste.

## Validação (top 10 por MAE, em kcal)

| modelo | familia | mae | rmse | mase |
|---|---|---|---|---|
| sarimax_cal_000 | sarimax_calendario | 206.36 | 343.75 | 0.48 |
| regressao_calendario | calendario | 206.40 | 343.80 | 0.48 |
| ets_hw | ets | 206.40 | 343.80 | 0.48 |
| sarimax_cal_100 | sarimax_calendario | 208.12 | 342.42 | 0.48 |
| sarimax_cal_001 | sarimax_calendario | 208.19 | 343.53 | 0.48 |
| arima_112 | arima | 211.85 | 292.66 | 0.49 |
| media_14d | media_movel | 215.11 | 291.59 | 0.50 |
| ets_holt | ets | 218.20 | 291.13 | 0.50 |
| arima_212 | arima | 219.76 | 297.97 | 0.51 |
| arima_102 | arima | 230.61 | 301.57 | 0.53 |

## Teste (finalistas e baseline, em kcal)

| modelo | mae | rmse | mase |
|---|---|---|---|
| media_7d | 770.12 | 1085.93 | 1.78 |
| sarimax_cal_000 | 766.82 | 1145.73 | 1.77 |
| regressao_calendario | 766.80 | 1145.72 | 1.77 |
| ets_hw | 785.94 | 1154.92 | 1.82 |

## Gordura acumulada (MAE em kg)

| bloco | modelo | mae_kg |
|---|---|---|
| validacao | media_7d | 0.11 |
| validacao | sarimax_cal_000 | 0.09 |
| validacao | regressao_calendario | 0.09 |
| validacao | ets_hw | 0.09 |
| teste | media_7d | 0.23 |
| teste | sarimax_cal_000 | 0.21 |
| teste | regressao_calendario | 0.21 |
| teste | ets_hw | 0.21 |
