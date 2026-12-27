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
   **Feita**: pandera (`src/esquemas.py`), camadas (`src/camadas.py`), pipeline DVC (`dvc.yaml`)
   sem remote (reprodutível a partir do JSON no Git; remote local opcional).
3. **Exploração e seleção de modelos (antes do MLflow)**: script em `experimentos/` que
   compara vários modelos de séries temporais com divisão cronológica em três blocos
   (nunca embaralhar):
   - **Treino: 28 dias.** Ajuste dos parâmetros de cada modelo.
   - **Validação: 7 dias.** Backtesting em janela expansiva: a origem começa no fim do
     treino e avança dia a dia, o treino cresce junto (28, 29, ... 34 dias), o modelo é
     reajustado e prevê 1 a 7 dias à frente. Serve para escolher ordens e hiperparâmetros
     (ex.: p, d, q do ARIMA) e ranquear os modelos.
   - **Teste: 7 dias.** Bloco intocado, usado **uma única vez**, só com os 2 ou 3
     finalistas, para a nota final (mesmo backtesting expansivo, partindo de 35 dias).
     Se o teste for consultado para ajustar algo, ele deixa de ser teste.
   Divisão 28/7/7 = 42 dias, sempre sobre os **42 dias mais recentes** do histórico.
   Ao escolher o campeão, o modelo final é reajustado com **todos** os dados disponíveis,
   inclusive validação e teste (a nota do teste vale para a escolha, o de produção usa tudo).
   Os tamanhos ficam em configuração (YAML), para refazer o estudo quando houver mais dados.
   **Regra de crescimento:** a divisão acompanha o histórico, mantendo a proporção 4:1:1
   (treino ≈ 67%, validação ≈ 17%, teste ≈ 17%), com mínimos de 28 dias de treino, 7 de
   validação e 7 de teste. Exemplos: 42 dias → 28/7/7; 60 → 40/10/10; 90 → 60/15/15;
   120 → 80/20/20. O estudo é refeito (nova seleção de modelos) a cada 14 dias fechados
   novos, e a decisão fica registrada em `experimentos/RESULTADOS.md`. A partir de ~90 dias,
   avaliar também a sazonalidade mensal e mais de um bloco de teste (vários cortes no tempo).
   Regras anti-vazamento: sem informação do futuro nas variáveis (só dados até o dia
   anterior), normalizações ajustadas só no treino, nenhum ajuste de modelo com dados de
   validação ou teste. Métricas: MAE, RMSE e MASE (contra o naive), com comparação ao
   baseline da média de 7 dias nos três blocos, para apontar sobreajuste (bom na
   validação e ruim no teste).
   Candidatos, do mais simples ao mais complexo: naive (último valor), média de 7 dias
   (baseline oficial), naive sazonal (s=7), média móvel, suavização exponencial (ETS e
   Holt-Winters), Theta, ARIMA, SARIMA, SARIMAX com variáveis exógenas (dia da semana,
   fim de semana, kcal de ontem) e uma regressão simples com features de calendário.
   Alvos testados: déficit diário (kcal) e, a partir dele, a gordura acumulada (kg).
   Critério: só entram na etapa 4 os que superarem o baseline com folga na validação
   **e** no teste, com diagnóstico de resíduos (autocorrelação, normalidade). Resultado
   documentado em `experimentos/RESULTADOS.md`. Com ~45 dias os blocos são curtos (45 é o total de dias, não o treino):
   reportar intervalos de erro com cautela e, se houver mais dados no futuro, repetir a
   avaliação (backtesting contínuo).
4. **Treino reproduzível e rastreado**: seeds fixas, PySpark local para o tratamento,
   MLflow (parâmetros, métricas, artefatos, hash dos dados, commit do Git), backtesting
   em janela expansiva contra um baseline (média dos últimos 7 dias), Model Registry
   (staging → produção) só se superar o campeão.
5. **Testes em camadas**: unitários, de dados, de modelo (convergência, sem NaN, erro
   abaixo do limite) e de integração (pipeline ponta a ponta com dataset pequeno), pytest-cov.
   **Feita**: testes de dados, de modelo (vazamento em todos os modelos, erro abaixo do limite,
   falhas toleradas), de integração e do `congelar`; 164 testes, 98% de cobertura.
6. **Docker e orquestração**: Dockerfile multi-stage com `uv sync --frozen` e Java 17;
   orquestração com Prefect ou Airflow local (Docker Compose).
7. **CI/CD com GitHub Actions**: a cada push, ruff + mypy + pytest + build da imagem;
   na main, roda o pipeline e publica a previsão em JSON para o site. Segredos só em
   GitHub Secrets, branch protegida, pull requests.
8. **Monitoramento**: job envia métricas (MAE, p-valor do drift, duração, dias sem dados)
   ao Pushgateway; Prometheus coleta; Grafana mostra painéis e alerta por e-mail;
   Evidently para relatórios de drift; logs estruturados em JSON.
9. **Documentação**: README com arquitetura, runbook (o que fazer se o drift disparar),
   model card (dados, métricas, limites) e ADRs.
10. **(Depois) AWS**: infraestrutura como código (Terraform ou SAM) com Lambda, DynamoDB,
   EventBridge Scheduler, SNS e CloudWatch. Antes de tudo: AWS Budget de US$ 1 com alerta,
   usuário IAM (nunca root). Evitar SageMaker, EC2, RDS e NAT Gateway.

## Onde o modelo fica armazenado (sem AWS)

- MLflow local (`mlruns/` ou `mlartifacts/` + SQLite) é o registro oficial.
- No Git, versionar só os parâmetros (JSON), métricas e previsão, não `.pkl`.
- No GitHub Actions o ambiente é efêmero: reajustar a cada execução (segundos com ~40 dias).

## Ordem de estudo sugerida

Etapas 1 a 5 primeiro (a 3 define os modelos que vão para o MLflow), depois 6 e 7, por último o monitoramento (8) e a AWS (10).
