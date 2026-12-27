# CLAUDE.md

Projeto de estudo: previsão de perda de gordura com SARIMA e boas práticas de MLOps.
O plano completo está em `PLANO_SARIMA.md`. Leia-o antes de começar qualquer etapa.

## Contexto

- Dono: Bruno Tardelli. Responda sempre em **português do Brasil**, de forma direta.
- Dados: `backup/dados/diario.json` (uma linha por dia: kcal, proteína, carbo, gordura, fibra).
- Fórmulas: déficit = 2.850 − kcal; gordura perdida (kg) = soma dos déficits ÷ 7.700.
- O site (`index.html`) é gerado por scripts em `backup/scripts/`. Não editar o `index.html` à mão.

## Regras do repositório

- O repositório é **público**: nada de segredos, tokens ou dados sensíveis.
- Não fazer force-push. Manter o histórico.
- Não mexer em `peso.html`.
- Não commitar `.venv`, `mlruns/`, `mlartifacts/` nem arquivos `.pkl`.

## Convenções técnicas

- Dependências com **uv**: `uv add <pacote>`, `uv sync --frozen`, executar com `uv run ...`.
  Versionar `pyproject.toml`, `uv.lock` e `.python-version`.
- Python 3.11. Java 17 para o PySpark (modo local, `master('local[*]')`).
- Qualidade: `ruff check` e `ruff format`, `mypy`, `pre-commit`.
- Testes: `uv run pytest --cov`. Nenhuma publicação de previsão se os testes falharem.
- Modelo: SARIMAX (`statsmodels`), validar com backtesting em janela expansiva e comparar
  com baseline de média de 7 dias. Registrar tudo no MLflow local (SQLite).
- Guardar no Git só parâmetros do modelo em JSON, métricas e a previsão.
- Configurações em YAML ou pydantic-settings, nada fixo no código.

## Comandos úteis (preencher conforme o projeto avançar)

- Instalar o ambiente: `uv sync`
- Rodar o pipeline: `uv run python -m src.pipeline`
- Testes: `uv run pytest`
- Camadas de dados: `uv run python -m src.camadas` (raw → silver → gold em `data/`, fora do Git)
- Pipeline versionado: `uv run dvc repro` (refaz só o que mudou) e `uv run dvc status`
- MLflow UI: `uv run mlflow ui --backend-store-uri sqlite:///mlflow.db`

## Escopo

- Sem custo: tudo local ou no GitHub Actions. **A AWS está fora por ora**; só entra como
  última etapa, depois de um AWS Budget com alerta e com Terraform ou SAM.
- Prometheus e Grafana entram na etapa de monitoramento, via Docker Compose.
