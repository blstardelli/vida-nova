# Vida Nova: estudo de previsão com séries temporais

Projeto de estudo do Bruno Tardelli. A ideia é prever **quantas calorias de déficit** (e, por consequência,
quanta **gordura perdida**) ele terá nos próximos dias, comparando vários modelos de séries temporais
de forma honesta, sem se enganar com resultados bons demais.

> **Quer ver os números reais de cada etapa?** Leia também o [`docs/PASSO_A_PASSO.md`](docs/PASSO_A_PASSO.md)
> e rode `uv run python -m exemplos.passo_a_passo`.
>
> Se você é leigo (como o autor deste projeto no começo): leia na ordem. A seção 2 explica as palavras,
> a seção 3 mostra o fluxo em um desenho, a seção 4 conta o que acontece quando você roda o programa,
> e a seção 5 explica **cada arquivo**, para que serve e com quem ele conversa.

---

## 1. O problema em uma frase

Todo dia o site registra quantas kcal foram consumidas. Com isso calculamos:

- **déficit do dia** = 2.850 − kcal consumidas (2.850 é o gasto diário fixo);
- **gordura perdida (kg)** = soma dos déficits ÷ 7.700 (cada kg de gordura equivale a 7.700 kcal).

Pergunta do estudo: **qual modelo prevê melhor o déficit dos próximos dias?** E a pergunta mais importante:
**como saber se um modelo é realmente bom, e não apenas sortudo?** Quase todo o código deste projeto existe
para responder a essa segunda pergunta.

---

## 2. Glossário (as palavras que você vai ver)

| Termo | Significa |
|---|---|
| **Série temporal** | Uma sequência de valores ao longo do tempo, um por dia. O nosso é o déficit diário. |
| **Modelo** | Uma "receita" que olha o passado e chuta o futuro. Ex.: "amanhã será igual à média dos últimos 7 dias". |
| **Baseline** | O modelo mais simples possível, usado como régua. Se um modelo complicado não ganha dele, não vale a pena. O nosso é a **média dos últimos 7 dias**. |
| **Treino** | Os dias que o modelo usa para aprender (28 dias). |
| **Validação** | Dias separados para **escolher** entre modelos e ajustar detalhes (7 dias). |
| **Teste** | Dias guardados "no cofre", usados **uma única vez** no fim, para dar a nota final (7 dias). |
| **Backtesting** | Simular o passado como se fosse o futuro: "se eu estivesse no dia X, o que teria previsto para os dias seguintes? E o que aconteceu de verdade?" |
| **Janela expansiva** | No backtesting, a cada dia que passa o treino **cresce** com o dia novo. Parece o uso real: com o tempo temos mais dados. |
| **Horizonte** | Quantos dias à frente se prevê (de 1 a 7). |
| **MAE** | Erro médio em kcal. "Em média, errei 250 kcal por dia." Quanto menor, melhor. |
| **RMSE** | Parecido com o MAE, mas castiga mais os erros grandes. |
| **MASE** | Compara o erro do modelo com o de "repetir o último valor". Abaixo de 1 significa que ele é melhor que esse chute simples. |
| **Vazamento de dados** | Quando o modelo "espia o futuro" sem querer. Isso dá notas lindas e inúteis. Evitar isso é a regra número 1. |
| **Sobreajuste** | O modelo decorou o passado e falha no futuro. Sinal típico: vai muito bem na validação e mal no teste. |
| **Exploratório** | Resultado que já foi influenciado pelo teste. Serve como pista, não como prova. |
| **Previsão congelada** | Previsão gravada **antes** dos dias acontecerem. É a prova mais honesta que existe. |
| **Camadas raw / silver / gold** | Três "andares" dos dados. **raw**: cópia fiel do original. **silver**: limpo e validado. **gold**: pronto para os modelos (com déficit, dia da semana, festivo). |
| **pandera** | Biblioteca que confere os dados contra regras (tipo, faixa, sem vazio). Se algo estiver fora, o programa para e diz qual coluna. |
| **DVC** | "Git para dados": guarda o carimbo (hash) de cada camada e só refaz uma etapa se a entrada mudou. `uv run dvc repro` roda tudo. |
| **MLflow** | Ferramenta para registrar experimentos e modelos. Ainda não usamos (etapa 4 do plano). |

---

## 3. O fluxo completo em um desenho

Leia de cima para baixo. As caixas são **arquivos ou pastas**, as setas dizem "entrega para".

```mermaid
flowchart TD
    A["backup/dados/diario.json<br/>(histórico: kcal, macros por dia)"] --> D
    A --> CAM
    ESQ["src/esquemas.py<br/>(regras de qualidade, pandera)"] --> D
    ESQ --> CAM
    CAM["src/camadas.py<br/>(raw → silver → gold em data/)"] --> DVC
    DVC["dvc.yaml + dvc.lock<br/>(mapa e carimbos do pipeline)"] -.->|roda e carimba| PIPE
    C["config/experimento.yaml<br/>(todas as regras e números)"] --> CF
    CF["src/config.py<br/>(lê e valida o YAML)"] --> D
    CF --> DIV
    CF --> ESQ
    CF --> CAM
    FES --> CAM
    CF --> FES
    CF --> MTS
    D["src/dados.py<br/>(raw → silver, calcula déficit e kg)"] --> SEL
    DIV["src/divisao.py<br/>(separa 28 / 7 / 7 dias)"] --> SEL
    FES["src/festivos.py<br/>(feriados e festas por regra)"] --> MTS
    MOD["src/modelos.py<br/>(baselines simples)"] --> MTS
    MOD --> BT
    MTS["src/modelos_ts.py<br/>(ETS, Theta, ARIMA, SARIMA,<br/>calendário, regimes)"] --> SEL
    BT["src/backtesting.py<br/>(simula o passado e mede o erro)"] --> SEL
    SEL["src/selecao.py<br/>(ranking, finalistas, teste único)"] --> PIPE
    PIPE["src/pipeline.py<br/>(o botão de ligar)"] --> R1["experimentos/RESULTADOS.md<br/>(relatório para ler)"]
    PIPE --> R2["experimentos/resultados.json<br/>(mesmos dados, para máquinas)"]
    PIPE --> R3["experimentos/consultas_ao_teste.json<br/>(caderno: quantas vezes olhamos o teste)"]
    R2 --> CG["src/congelar.py<br/>(grava previsões do futuro)"]
    CG --> FZ["experimentos/previsoes_congeladas/<br/>(previsão feita ANTES dos dias)"]
    FZ --> AV["python -m src.congelar --avaliar<br/>(compara com o que aconteceu)"]
    A --> AV
```

**Versão em texto, para quem não vê o desenho:**

```
diario.json ──► dados.py ─┐   (esquemas.py confere as regras de dados)
diario.json ──► camadas.py ──► data/raw, silver, gold ──► dvc.yaml / dvc.lock (carimbos)
experimento.yaml ► config.py ─┬► divisao.py ─┐
                              ├► festivos.py ─► modelos_ts.py ─┤
                              │   modelos.py ──► backtesting.py ┤
                              └─────────────────────────────────► selecao.py ─► pipeline.py
                                                                         │
                          RESULTADOS.md  ◄── resultados.json ◄───────────┘
                                                  │
                                          congelar.py ──► previsoes_congeladas/ ──► (--avaliar)
```

**Como ler:** `pipeline.py` é só o botão. O trio `esquemas.py` + `camadas.py` + `dvc.yaml` é o
"galpão" dos dados: guarda cada camada com carimbo e barra dado ruim na entrada.
`pipeline.py` é só o botão. Quem faz o trabalho pesado é `selecao.py`, que chama os outros
arquivos, um por um, na ordem do desenho.

---

## 4. Passo a passo: o que acontece quando você roda o programa

Comando: `uv run python -m src.pipeline`

1. **`src/pipeline.py`** começa. Ele só chama as funções dos outros arquivos, na ordem certa.
2. **`src/config.py`** lê o `config/experimento.yaml` e confere se os valores fazem sentido. Exemplo: se o
   treino for menor que 14 dias, o programa se recusa a continuar e explica o motivo. Nada de números fixos no código.
3. **`src/dados.py`** abre o `backup/dados/diario.json` (camada **raw**) e passa pelas regras de
   **`src/esquemas.py`** (pandera): sem dia repetido, dia faltando, vazio, data errada ou valor fora da faixa
   (camada **silver**). Depois calcula o **déficit** e a **gordura acumulada**.
4. **`src/divisao.py`** separa os **42 dias mais recentes** em treino (28), validação (7) e teste (7), **sempre
   em ordem cronológica** (nunca embaralhados, pois isso seria "espiar o futuro").
5. **`src/festivos.py`** monta a lista de dias festivos (feriados nacionais, véspera e dia seguinte do Natal e do Ano Novo,
   e as datas pessoais que você colocar no YAML). Essa lista é conhecida com antecedência, então não é vazamento.
6. **`src/modelos.py`** e **`src/modelos_ts.py`** fornecem os **candidatos**: cerca de 50 modelos, dos mais simples
   (repetir o último valor) aos mais sofisticados (SARIMAX com variáveis de calendário).
   Todos seguem **a mesma regra**: recebem só o passado e devolvem a previsão.
7. **`src/backtesting.py`** testa cada candidato na **validação**: dia a dia, ele ajusta o modelo só com o que
   havia até aquele dia, prevê até 7 dias à frente e compara com o que realmente aconteceu. Daí saem MAE, RMSE e MASE.
8. **`src/selecao.py`** monta o **ranking** pela validação e escolhe os **finalistas**:
   - precisam ganhar do baseline (média de 7 dias) com folga de pelo menos 5%;
   - no máximo um por "família" de modelo;
   - quem prevê quase igual a um finalista já escolhido é descartado (para não termos 3 cópias do mesmo modelo).
9. Ainda em **`selecao.py`**: só agora o **teste** é aberto, **uma única vez**, com os finalistas e o baseline.
   Uma trava no código recusa uma segunda consulta na mesma execução.
10. **`selecao.py`** anota no caderno (`consultas_ao_teste.json`) que o teste foi usado. Se o mesmo período já foi
    usado antes, o relatório sai marcado como **EXPLORATÓRIO**.
11. O resultado é gravado em **`experimentos/RESULTADOS.md`** (para ler) e **`resultados.json`** (para máquinas).

Em paralelo, para versionar os dados: `uv run dvc repro` roda o mapa de `dvc.yaml` (raw → silver → gold →
estudo) usando **`src/camadas.py`**, grava `data/` e anota o carimbo de cada etapa no `dvc.lock`. Só refaz o que mudou.

Depois, para confirmar de verdade:

12. `uv run python -m src.congelar` (**`src/congelar.py`**) ajusta os modelos aprovados com todos os dados e **grava a previsão
    dos próximos dias** em `experimentos/previsoes_congeladas/AAAA-MM-DD.json`. Esse arquivo **não pode ser reescrito**.
13. Quando os dias passam e são fechados no site, `uv run python -m src.congelar --avaliar` compara o que foi previsto
    com o que aconteceu. Essa é a nota que ninguém consegue enviesar.

---

## 5. Cada arquivo, para que serve e com quem conversa

Legenda de importância: ★★★ essencial (o projeto quebra sem ele), ★★ importante, ★ de apoio.

### 5.1 Dados e configuração

| Arquivo | Para que serve | Conversa com | Importância |
|---|---|---|---|
| `backup/dados/diario.json` | O **histórico**: uma linha por dia (kcal, proteína, carbo, gordura, fibra). Alimentado automaticamente quando você fecha o dia no site. | Lido por `dados.py` | ★★★ |
| `config/experimento.yaml` | O **painel de controle**: tamanhos 28/7/7, 2.850 kcal, 7.700 kcal/kg, grades de hiperparâmetros, regras de seleção, calendário festivo. Para mudar o estudo, mexa aqui, não no código. | Lido por `config.py` | ★★★ |
| `src/config.py` | O **porteiro** do YAML: transforma o texto em objetos e **barra valores inválidos** (treino pequeno demais, número negativo...). | Usado por quase todos | ★★★ |
| `src/dados.py` | A **porta de entrada dos dados**: lê o JSON (raw), valida com `esquemas.py` (silver: dia repetido, buraco, data errada, valor fora da faixa) e calcula déficit e gordura acumulada. | Usado por `selecao.py` e `congelar.py` | ★★★ |
| `src/esquemas.py` | As **regras de qualidade** (pandera) de cada camada: tipos, faixas (ex.: kcal 0–10.000), sem vazio, dias únicos e em ordem, e na gold confere que déficit e gordura acumulada batem. As faixas ficam no YAML. | Usa `config.py`; usado por `dados.py` e `camadas.py` | ★★★ |
| `src/camadas.py` | **Fabrica as camadas** raw → silver → gold em `data/` (CSV determinístico) e um `resumo.json`. `uv run python -m src.camadas`. | Usa `dados.py`, `esquemas.py`, `festivos.py`; chamado pelo DVC | ★★ |
| `dvc.yaml` / `dvc.lock` | A **receita do pipeline** (raw → silver → gold → estudo) e os carimbos de cada resultado. `uv run dvc repro` refaz só o que mudou. `data/` não vai para o Git; só os carimbos. | Chama `camadas.py` e `pipeline.py` | ★★ |
| `src/festivos.py` | Fabrica a **lista de dias festivos** por regra (feriados + entorno do Natal/Ano Novo + datas suas). | Usa `config.py`; usado por `modelos_ts.py` e `selecao.py` | ★★ |

### 5.2 O coração do estudo (`src/`)

| Arquivo | Para que serve | Conversa com | Importância |
|---|---|---|---|
| `src/divisao.py` | Separa **treino / validação / teste** em ordem cronológica. Tem a regra de crescimento 4:1:1 para quando houver mais dados. | Usa `config.py`; usado por `selecao.py` | ★★★ |
| `src/modelos.py` | Define o que é "um modelo" (recebe o passado, devolve a previsão) e traz os **baselines**: repetir o último valor, média de 7 dias, repetir o mesmo dia da semana passada. | Usado por `backtesting.py` e `modelos_ts.py` | ★★★ |
| `src/modelos_ts.py` | Os **modelos de verdade** (suavização exponencial, Theta, ARIMA, SARIMA, SARIMAX, regressão por dia da semana, regimes) e a função que monta a lista de candidatos a partir das grades do YAML. | Usa `modelos.py`, `config.py`, `festivos.py` | ★★★ |
| `src/backtesting.py` | O **simulador do passado** (janela expansiva) e as **métricas** MAE, RMSE e MASE. É onde se garante que o modelo só vê dias anteriores à data da previsão. | Usa `modelos.py`; usado por `selecao.py` | ★★★ |
| `src/selecao.py` | O **juiz**: rankeia na validação, escolhe finalistas, abre o teste uma única vez, calcula o erro em kg, escreve o relatório e anota no caderno de consultas ao teste. | Usa quase todos os acima | ★★★ |
| `src/pipeline.py` | O **botão de ligar**: roda tudo e grava os arquivos de resultado. | Usa `config.py` e `selecao.py` | ★★ |
| `src/congelar.py` | O **cofre do futuro**: grava previsões antes dos dias acontecerem e as compara depois com o real. | Usa `config.py`, `dados.py`, `festivos.py`, `modelos_ts.py` | ★★★ |

### 5.3 Resultados (`experimentos/`)

| Arquivo | O que é | Importância |
|---|---|---|
| `RESULTADOS.md` | Relatório legível: períodos, conclusão, ranking da validação, notas do teste e erro em kg. **Comece por aqui.** | ★★★ |
| `resultados.json` | Os mesmos números em formato de máquina (usado por `congelar.py` para saber quem foi aprovado). | ★★ |
| `consultas_ao_teste.json` | O **caderno de honestidade**: cada vez que o teste foi aberto, com data e finalistas. | ★★★ |
| `previsoes_congeladas/*.json` | Previsões feitas **antes** dos dias. Nunca são reescritas. | ★★★ |

### 5.4 Testes (`tests/`)

Os testes são o **seguro de vida** do projeto: cada vez que você muda algo, eles dizem se quebrou alguma coisa.

| Arquivo | O que garante |
|---|---|
| `conftest.py` | Cria **dados de mentira** (um padrão semanal com ruído) para os testes. Quem precisa de dados falsos pede a ele. |
| `test_dados_config.py` | Dados ruins são recusados (dia repetido, buraco, coluna faltando, kcal absurda); o YAML inválido é recusado. |
| `test_divisao.py` | A divisão é cronológica, sem sobreposição, e a regra de crescimento dá 28/7/7, 40/10/10, 60/15/15... |
| `test_backtesting.py` | O treino **cresce** a cada origem; **mudar o futuro não altera a previsão** (prova de que não há vazamento); as métricas batem com contas à mão. |
| `test_modelos_ts.py` | Cada modelo devolve previsão válida; os de calendário **recuperam um padrão semanal conhecido**. |
| `test_selecao.py` | O teste só abre uma vez; **mudar os valores do teste não muda a validação nem os finalistas**; sem padrão nos dados, nenhum modelo é aprovado. |
| `test_festivos_regimes_congelar.py` | O calendário festivo segue a regra; previsões congeladas não são reescritas; consulta repetida ao teste vira "exploratório". |
| `test_pipeline.py` | O programa inteiro roda de ponta a ponta e grava os arquivos. |
| `test_camadas.py` | **Dados:** raw/silver/gold, dado ruim recusado (texto no lugar de número, data errada, dia repetido, buraco, fora da faixa) e camadas idênticas a cada execução. |
| `test_modelos_qualidade.py` | **Modelo:** nenhum modelo espia o futuro, previsão finita e plausível, erro baixo e vitória sobre o baseline em dado de mentira, série constante ou curta não derruba o estudo. |
| `test_integracao.py` | **Integração:** gold bate com o que o estudo usa, fluxo completo camadas → estudo e `dvc.yaml` coerente. |
| `test_congelar_main.py` | A linha de comando de `congelar`: congela uma vez por dia e avalia contra o real. |

### 5.4b Aprendizado

| Arquivo | Para que serve |
|---|---|
| `docs/PASSO_A_PASSO.md` | O estudo explicado **com números reais** em cada etapa, mais exercícios e uma tabela de erros comuns. |
| `exemplos/passo_a_passo.py` | Roda o estudo em câmera lenta e imprime o que sai de cada arquivo. Não grava nada. |

### 5.5 Ambiente e qualidade

| Arquivo | Para que serve |
|---|---|
| `pyproject.toml` | A **ficha técnica** do projeto: nome, versão do Python, bibliotecas (pandas, statsmodels...) e regras de ruff, mypy e pytest. |
| `uv.lock` | A **lista exata** de versões instaladas. Garante que o programa funcione igual em qualquer máquina. **Não edite à mão.** |
| `.python-version` | Fixa o Python 3.11. |
| `.pre-commit-config.yaml` | Roda ruff, mypy e outras checagens **antes de cada commit** (e os testes antes de cada push). Evita enviar código quebrado. |
| `.gitignore` | Lista do que **não** vai para o GitHub (ambiente virtual, `mlruns/`, arquivos `.pkl`...). |
| `CLAUDE.md` | As **regras do projeto** (o repositório é público, não editar o `index.html` à mão, etc.). |
| `PLANO_SARIMA.md` | O **plano completo em etapas** e as decisões já tomadas. |

---

## 6. As ideias que protegem o estudo contra autoengano

1. **Divisão cronológica.** Treino vem antes da validação, que vem antes do teste. Nunca embaralhar.
2. **O modelo só vê o passado.** Em cada previsão, ele recebe só os dias anteriores à data. Há teste automático para isso.
3. **Baseline obrigatório.** Um modelo só importa se ganhar da média de 7 dias **com folga** (5%).
4. **O teste é aberto uma vez.** E o programa anota quando isso acontece. Se o mesmo período já foi usado, o resultado vira **exploratório**.
5. **Provas do futuro.** Previsões congeladas antes dos dias são a única confirmação sem viés.
6. **Pouca amostra, pouca certeza.** Com 7 dias por bloco, as notas oscilam bastante. Um modelo simples vencer não é fracasso, é resultado.
7. **Nada fixo no código.** Tamanhos, grades e regras estão no YAML. O estudo se refaz sozinho conforme os dados crescem
   (regra do plano: refazer a cada 14 dias fechados novos).

---

## 7. Como usar

Requisitos: [uv](https://docs.astral.sh/uv/) instalado. O resto ele instala.

```bash
uv sync                                  # instala o ambiente (uma vez)
uv run python -m src.pipeline            # roda o estudo e gera o relatório
uv run python -m src.congelar            # congela a previsão dos próximos dias
uv run python -m src.congelar --avaliar  # compara previsões congeladas com o real
uv run pytest --cov                      # roda os testes
uv run ruff check src tests              # confere o estilo do código
uv run mypy                              # confere os tipos
```

Depois de rodar o pipeline, abra **`experimentos/RESULTADOS.md`**.

### Receitas rápidas (sem quebrar nada)

- **Mudar os tamanhos do treino/validação/teste:** edite `divisao:` no YAML. Ou troque `modo: fixo` por `modo: auto` para seguir a regra 4:1:1.
- **Incluir uma data festiva sua:** adicione em `calendario_festivo.datas_extras` no YAML, no formato `"2027-03-14"`.
  Importante: **decida a data antes de ver o resultado**, senão você contamina o teste.
- **Testar mais combinações de um modelo:** aumente as listas em `grades:` no YAML (mais candidatos = mais tempo de execução e mais risco de achar um modelo "sortudo").
- **Adicionar um modelo novo:**
  1. crie uma classe com `nome`, `familia` e o método `prever(historico, horizonte)` em `src/modelos_ts.py`;
  2. inclua-a na função `montar_candidatos`;
  3. escreva um teste em `tests/test_modelos_ts.py` e rode `uv run pytest`.
  O resto do fluxo (backtesting, ranking, relatório) funciona sem mudança.

---

## 8. Outras partes deste repositório (resumo)

Este repositório também guarda o **site** e o **chat de lançamento de refeições**. Eles alimentam o `diario.json`,
que é a matéria-prima do estudo.

| Pasta ou arquivo | O que é |
|---|---|
| `index.html` | O painel do site. **Gerado por scripts**, nunca editar à mão. |
| `lancar.html` | Página de chat onde as refeições são lançadas. |
| `netlify/functions/` | A função na nuvem que entende a frase com o Claude Haiku e grava no repositório. |
| `agente/` | Tabela de alimentos, cálculo nutricional em Python e o script que reconstrói o site (veja `agente/README.md`). |
| `.github/workflows/publicar.yml` | Reconstrói o site automaticamente a cada lançamento e fecha o dia no "Bom dia". |
| `backup/` | Cópia de dados, scripts e regras (fonte dos dados do estudo). |

Caminho dos dados: **você lança na página `lancar.html` → função Netlify grava `backup/open_day.json` → GitHub Actions
reconstrói o site → ao fechar o dia, o dia entra em `backup/dados/diario.json` → o estudo lê esse arquivo.**

---

## 9. Onde estamos no plano

| Etapa do `PLANO_SARIMA.md` | Situação |
|---|---|
| 1. Estrutura e qualidade (uv, ruff, mypy, pre-commit, config em YAML) | Feita |
| 2. Dados versionados e validados (DVC, pandera, camadas raw/silver/gold) | Feita (`esquemas.py`, `camadas.py`, `dvc.yaml`) |
| 3. Exploração e seleção de modelos (treino, validação, teste, backtesting) | Feita, com uma rodada exploratória e previsões congeladas aguardando os dias |
| 4. Treino reproduzível com MLflow | A fazer (só depois da confirmação com os dados congelados) |
| 5. Testes em camadas | Feita (unitários, de dados, de modelo e de integração; 164 testes, 98% de cobertura) |
| 6 a 10. Docker, CI/CD, monitoramento, documentação, AWS | A fazer |

A versão deste README acompanha o código. Se você mudar um arquivo e o fluxo mudar, atualize a seção 3 e a seção 5.
