# Passo a passo com números reais

Este guia acompanha o `README.md`. Lá você vê o mapa dos arquivos. Aqui você vê **o que sai de cada um**, com os
números reais do estudo. Os valores abaixo foram gerados em **27/12/2026**, com os dados fechados até 25/12.
Eles vão mudar quando o histórico crescer; o que não muda é a forma de ler cada etapa.

Para ver tudo isso aparecer na sua tela, rode:

```bash
uv run python -m exemplos.passo_a_passo
```

O script `exemplos/passo_a_passo.py` não grava nada e imprime cada etapa na ordem abaixo.

> Uma observação de honestidade: o passo 7 abre o bloco de teste, como faz o pipeline. Como é exatamente o mesmo
> estudo e a mesma configuração, ele devolve os mesmos números e **não traz informação nova**. Use-o para aprender,
> nunca para ajustar modelos olhando o resultado do teste.

---

## Passo 1. Ler as regras do estudo

**Arquivos:** `config/experimento.yaml` → `src/config.py`

O YAML é o painel de controle, e o `config.py` é o porteiro que confere se os valores fazem sentido.

```
divisão: 28 treino / 7 validação / 7 teste
gasto diário: 2850 kcal; 7700 kcal/kg
baseline: media_7d; folga mínima: 5.0%
```

**Como ler:** tudo o que o estudo vai fazer depende desses números. Se você mudar `treino_dias` para `35`, o resto do
fluxo se ajusta sozinho. Se colocar um valor inválido (como `treino_dias: 5`), o programa **para aqui**, antes de
gastar tempo com o resto.

**Teste que cuida disso:** `tests/test_dados_config.py`.

---

## Passo 2. Carregar e conferir os dados

**Arquivos:** `backup/dados/diario.json` → `src/dados.py`

O programa lê o histórico, confere (dia repetido? dia faltando? kcal absurda?) e calcula duas colunas novas:
`deficit` e `gordura_acum_kg`.

```
45 dias, de 2026-11-11 a 2026-12-25
              kcal  deficit  gordura_acum_kg
dia
2026-12-22  2395.0    455.0             2.06
2026-12-23  3255.0   -405.0             2.01
2026-12-24  4566.0  -1716.0             1.78
2026-12-25  2953.0   -103.0             1.77
```

**Como ler:** a conta é `déficit = 2.850 − kcal`. Em 24/12 você consumiu 4.566 kcal, então o déficit foi
**−1.716**: deu superávit e você ganhou calorias. A coluna `gordura_acum_kg` é a soma dos déficits dividida por 7.700,
e por isso caiu de 2,01 para 1,78 kg nesse dia.

Repare que, no fim de dezembro, o gráfico "quebra" por causa do Natal. É exatamente esse tipo de dia que vai dar
trabalho aos modelos.

**Teste que cuida disso:** `tests/test_dados_config.py` (dia repetido, buraco, coluna faltando, kcal fora da faixa).

---

## Passo 3. Separar treino, validação e teste

**Arquivo:** `src/divisao.py`

O programa pega os **42 dias mais recentes** e os corta em três pedaços, **em ordem cronológica**:

```
treino    : 28 dias, 2026-11-14 a 2026-12-11
validação :  7 dias, 2026-12-12 a 2026-12-18
teste     :  7 dias, 2026-12-19 a 2026-12-25
(ficaram de fora os 3 dias mais antigos)
```

**Como ler:** pense em uma prova.
- O **treino** é o material de estudo.
- A **validação** é o simulado: serve para você escolher o jeito de estudar que dá melhor resultado.
- O **teste** é a prova de verdade, e só se faz **uma vez**.

Nunca embaralhamos os dias, porque o futuro não pode ajudar a prever o passado.

**Teste que cuida disso:** `tests/test_divisao.py` (sem sobreposição, sempre os dias mais recentes).

---

## Passo 4. Marcar os dias festivos

**Arquivo:** `src/festivos.py`

A lista é montada por **regra**: feriados nacionais, a véspera e o dia seguinte do Natal e do Ano Novo, e as datas
extras que você colocar no YAML.

```
festivos dentro dos 42 dias do estudo: ['2026-11-15', '2026-11-20', '2026-12-24', '2026-12-25']
```

**Como ler:** 15/11 e 20/11 são feriados, e 24 e 25/12 são Natal. Perceba que o 26/12 também é festivo pela regra,
mas ele ainda não está no histórico fechado.

Essa lista é conhecida **com antecedência**, e por isso usá-la não é "espiar o futuro". Já o ato de **escolher quais
datas entram na lista olhando o resultado** seria trapaça, e é por isso que ela foi definida por regra.

**Teste que cuida disso:** `tests/test_festivos_regimes_congelar.py`.

---

## Passo 5. Montar os candidatos

**Arquivos:** `src/modelos.py` e `src/modelos_ts.py`

Cada candidato é um modelo com uma configuração específica. A função `montar_candidatos` combina as grades do YAML:

```
52 candidatos em 11 famílias:
arima                 18
sarima                12
media_movel            4
sarimax_calendario     4
sarimax_festivo        4
baseline               3
ets                    3
theta                  1
calendario             1
regimes                1
calendario_festivo     1
```

**Como ler:** uma **família** é um tipo de modelo, e os candidatos dentro dela diferem nos detalhes
(por exemplo, os 18 ARIMAs variam em `p`, `d` e `q`). Todos seguem a mesma regra de uso:
`modelo.prever(historico, horizonte)`. É isso que permite colocar um modelo novo na fila sem mexer no resto.

**Por que não escolher "o melhor" de cara?** Porque não sabemos qual é. Com poucos dados, a única forma honesta é
testar todos com a mesma régua.

**Testes que cuidam disso:** `tests/test_modelos_ts.py` (previsão sempre válida, nomes únicos).

---

## Passo 6. Backtesting de um modelo (o coração do estudo)

**Arquivo:** `src/backtesting.py`

Exemplo com a média de 7 dias na validação. Para cada dia da validação, o programa pergunta ao modelo:
"com tudo o que existia **até o dia anterior**, quanto você prevê para os próximos dias?". Depois compara com o real.

```
cada linha: com dados até o dia ANTES da <origem>, previ o <alvo> (<passo>º dia):
    origem       alvo  passo  previsto   real
2026-12-12 2026-12-12      1     267.0   59.0
2026-12-12 2026-12-13      2     267.0  405.0
2026-12-12 2026-12-14      3     267.0  736.0
2026-12-12 2026-12-15      4     267.0 1038.0
2026-12-12 2026-12-16      5     267.0  402.0
2026-12-12 2026-12-17      6     267.0  618.0
2026-12-12 2026-12-18      7     267.0  293.0
2026-12-13 2026-12-13      1     228.0  405.0
... 28 previsões no total
MAE=277 kcal | RMSE=361 kcal | MASE=0.64
```

**Como ler a tabela:**
- A **origem 12/12** significa: o modelo viu os dados só até 11/12. A média dos 7 dias anteriores deu **267 kcal**, e ele
  prevê 267 para todos os 7 dias seguintes.
- A realidade foi de 59 a 1.038 kcal. O erro em cada dia é `|previsto − real|`.
- Na **origem 13/12** o modelo já vê o 12/12, então a média muda para **228**. É a "janela expansiva": a cada dia, o
  modelo ganha um dado novo. O horizonte vai encurtando porque a validação só tem 7 dias (7 + 6 + … + 1 = 28 previsões).

**Como ler as métricas:**
- **MAE = 277:** em média, o modelo erra 277 kcal por dia.
- **RMSE = 361:** parecido, mas pune mais os erros grandes (o dia de 1.038 pesou).
- **MASE = 0,64:** o modelo errou 36% menos que o chute "amanhã será igual a hoje". Abaixo de 1 é bom.

**Testes que cuidam disso (os mais importantes do projeto):** `tests/test_backtesting.py`.
- O treino **cresce** a cada origem (28, 29, 30...).
- **Mudar o futuro não altera a previsão** feita antes dele. Isso prova que não há vazamento.
- As métricas batem com contas feitas à mão.

---

## Passo 7. Ranking, finalistas e nota do teste

**Arquivo:** `src/selecao.py`

O passo 6 é repetido para os 52 candidatos, e o resultado vira um ranking.

**7a. Ranking pela validação (top 5, MAE em kcal):**

```
                      modelo            familia    mae  mase
            sarimax_fest_100    sarimax_festivo 196.27  0.45
regressao_calendario_festivo calendario_festivo 196.59  0.45
            sarimax_fest_000    sarimax_festivo 197.17  0.46
            sarimax_fest_001    sarimax_festivo 199.45  0.46
             sarimax_cal_000 sarimax_calendario 206.36  0.48
```

**7b. Finalistas** (só entram os que ganham do baseline com folga de 5%, no máximo um por família, sem cópias):

```
finalistas: ['sarimax_fest_100', 'regressao_calendario_festivo', 'sarimax_cal_000']
```

Por que `sarimax_fest_000` e `_001` não entraram, se estão no top 5? Porque cada família só manda um representante, e
a família `sarimax_festivo` já está representada pelo `_100`.

**7c. Nota do teste** (aberto uma única vez):

```
                      modelo    mae  mase
                    media_7d 770.12  1.78
            sarimax_fest_100 703.13  1.63
regressao_calendario_festivo 710.62  1.64
             sarimax_cal_000 766.82  1.77
```

**Como ler:** na validação, o melhor tinha erro de 196, contra 277 do baseline. No teste, o erro de **todos** subiu muito
(para a faixa de 700), porque a semana de 19 a 25/12 inclui o Natal, que é um comportamento fora do padrão.
Mesmo assim, os dois modelos com variável festiva ficaram cerca de 8 a 9% melhores que o baseline, acima da folga de 5%.
O `sarimax_cal_000` (sem variável festiva) ficou colado no baseline e não foi aprovado.

**Como não se enganar com isso:**
1. Este teste **já foi consultado antes** (na primeira rodada, sem a variável festiva). O relatório oficial
   marca o resultado como **EXPLORATÓRIO**.
2. A confirmação de verdade virá das **previsões congeladas** para 26/12 a 02/01, feitas antes dos dias acontecerem.

**Testes que cuidam disso:** `tests/test_selecao.py`.
- O teste só abre uma vez por execução.
- **Trocar os valores do teste não muda a validação nem os finalistas**, prova de que o ranking não olha o teste.
- Em dados sem padrão, nenhum modelo é aprovado.

---

## Passo 8. Gravar os resultados e o caderno de honestidade

**Arquivos:** `src/pipeline.py` → `experimentos/`

O pipeline grava três coisas:
- `RESULTADOS.md`: o relatório para você ler.
- `resultados.json`: os mesmos números, para o programa seguinte.
- `consultas_ao_teste.json`: uma linha por vez em que o teste foi aberto (data, período e finalistas).

**Como ler o caderno:** se o mesmo período de teste aparece mais de uma vez, o relatório ganha a etiqueta
**EXPLORATÓRIO**. Reexecutar o mesmo estudo no mesmo dia com a mesma configuração não conta como nova consulta.

---

## Passo 9. Congelar o futuro e conferir depois

**Arquivo:** `src/congelar.py`

```bash
uv run python -m src.congelar              # grava a previsão dos próximos 8 dias
uv run python -m src.congelar --avaliar    # compara com o real, quando os dias fecharem
```

Em 27/12, os modelos aprovados e o baseline gravaram a previsão de 26/12 a 02/01 em
`experimentos/previsoes_congeladas/2026-12-27.json`. Os dias festivos nesse intervalo são 26/12, 31/12, 01/01 e 02/01.

**Como ler:** o arquivo congelado **não pode ser reescrito** (o programa recusa). Quando 26/12, 31/12 e os outros dias
forem fechados no site, o `--avaliar` mostra o erro de cada modelo nesses dias. Essa nota ninguém consegue enviesar:
as previsões foram feitas antes de existirem os dados.

---

## Exercícios para fazer você mesmo

Cada um muda **uma coisa** e mostra o efeito. Depois de cada um, volte ao valor original (`git checkout config/experimento.yaml`).

1. **Mude o tamanho do treino.** No YAML, troque `treino_dias: 28` por `31` (31 + 7 + 7 = 45, todos os dias que
   existem hoje) e rode `exemplos.passo_a_passo`. O passo 3 mostra os períodos deslocados, e o ranking do passo 7
   muda. Pergunta: quem continua no topo? Se você usar `35`, o programa recusa: faltam dias (35 + 7 + 7 = 49 > 45).
2. **Exija mais folga.** Troque `folga_minima_pct: 5` por `15`. Rode de novo. Pergunta: sobra algum finalista?
3. **Veja a trava do teste funcionando.** No Python, chame `BlocoDeTeste().consumir()` duas vezes seguidas:
   a segunda dá erro `ConsultaAoTesteError`.
4. **Quebre a regra de propósito.** Em `tests/test_backtesting.py`, localize `test_sem_vazamento_do_futuro`.
   Imagine (ou tente) fazer um modelo que lê `serie` inteira em vez de `historico`: o teste falha, e é para isso que ele existe.
5. **Inclua uma data sua.** Coloque uma data futura em `calendario_festivo.datas_extras` e rode `uv run python -m src.congelar`
   no dia seguinte: o campo `festivos_no_periodo` do arquivo congelado mostra se ela foi reconhecida.

---

## Se algo der errado

| Sintoma | Provável causa | O que fazer |
|---|---|---|
| `DadosInvalidosError: dias sem dados` | Falta um dia no `diario.json` | Conferir se todos os dias foram fechados no site |
| `ValidationError` ao iniciar | Valor inválido no YAML | Ler a mensagem: ela diz qual campo |
| `FileExistsError` ao congelar | Já existe previsão congelada para a data | É de propósito. Espere o dia seguinte |
| `ConsultaAoTesteError` | O teste já foi aberto nesta execução | É de propósito. Nunca ajuste modelos pelo teste |
| Testes lentos (cerca de 1 min) | Os modelos de regimes e ARIMA são ajustados várias vezes | Normal; use `uv run pytest -k nome_do_teste` para um só |
