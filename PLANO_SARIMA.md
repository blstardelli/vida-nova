# Plano: previsão de perda de gordura com SARIMA (projeto de estudo)

Objetivo: prever o déficit calórico diário e a gordura perdida acumulada a partir
de `backup/dados/diario.json`, seguindo as melhores práticas de MLOps do mercado.
O foco é a engenharia ao redor do modelo, não o SARIMA em si.

## Dados e fórmulas

- Fonte: `backup/dados/diario.json` (uma linha por dia: kcal, proteína, carbo, gordura, fibra).
- Gasto diário fixo: 2.850 kcal.
- Déficit do dia = 2.850 − kcal consumidas.
- Gordura perdida acumulada (kg) = soma dos déficits ÷ 7.700.
- Limitação: ~40 dias de dados. Sazonalidade semanal (s=7) tem poucos ciclos,
  então use modelos simples e trate intervalos de confiança com cautela.

## Decisões já tomadas

- Sem custo: tudo local ou no GitHub Actions (repo público).
- Gerenciador de ambiente: **uv** (`pyproject.toml` + `uv.lock` versionados, `uv sync --frozen` no CI).
- Tratamento: **PySpark em modo local** (`local[*]`), com Java 17 fixado.
- Modelo: **SARIMAX** (`statsmodels`), ponto de partida order=(1,0,1), seasonal_order=(1,0,0,7).
- Rastreamento e registro: **MLflow local** (SQLite).
- Monitoramento: drift (KS ou Evidently), MAE real contra previsto, **Prometheus + Grafana** via Docker Compose.
- **AWS fica fora por ora** (conta passou de 12 meses de free tier). Extensão futura.

## Etapas

1. **Estrutura e qualidade de código**: uv, layout `src/` (dados, features, treino,
   previsão, monitoramento), configs em YAML ou pydantic-settings, ruff, mypy, pre-commit.
2. **Dados versionados e validados**: DVC, validação de esquema e faixas (pandera ou
   Great Expectations), camadas raw / silver / gold.
3. **Treino reproduzível e rastreado**: seeds fixas, PySpark local para o tratamento,
   MLflow (parâmetros, métricas, artefatos, hash dos dados, commit do Git), backtesting
   em janela expansiva contra um baseline (média dos últimos 7 dias), Model Registry
   (staging → produção) só se superar o campeão.
4. **Testes em camadas**: unitários, de dados, de modelo (convergência, sem NaN, erro
   abaixo do limite) e de integração (pipeline ponta a ponta com dataset pequeno), pytest-cov.
5. **Docker e orquestração**: Dockerfile multi-stage com `uv sync --frozen` e Java 17;
   orquestração com Prefect ou Airflow local (Docker Compose).
6. **CI/CD com GitHub Actions**: a cada push, ruff + mypy + pytest + build da imagem;
   na main, roda o pipeline e publica a previsão em JSON para o site. Segredos só em
   GitHub Secrets, branch protegida, pull requests.
7. **Monitoramento**: job envia métricas (MAE, p-valor do drift, duração, dias sem dados)
   ao Pushgateway; Prometheus coleta; Grafana mostra painéis e alerta por e-mail;
   Evidently para relatórios de drift; logs estruturados em JSON.
8. **Documentação**: README com arquitetura, runbook (o que fazer se o drift disparar),
   model card (dados, métricas, limites) e ADRs.
9. **(Depois) AWS**: infraestrutura como código (Terraform ou SAM) com Lambda, DynamoDB,
   EventBridge Scheduler, SNS e CloudWatch. Antes de tudo: AWS Budget de US$ 1 com alerta,
   usuário IAM (nunca root). Evitar SageMaker, EC2, RDS e NAT Gateway.

## Onde o modelo fica armazenado (sem AWS)

- MLflow local (`mlruns/` ou `mlartifacts/` + SQLite) é o registro oficial.
- No Git, versionar só os parâmetros (JSON), métricas e previsão, não `.pkl`.
- No GitHub Actions o ambiente é efêmero: reajustar a cada execução (segundos com ~40 dias).

## Ordem de estudo sugerida

Etapas 1 a 4 primeiro, depois 5 e 6, por último o monitoramento (7) e a AWS (9).
