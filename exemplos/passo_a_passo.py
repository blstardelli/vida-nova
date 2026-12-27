"""Exemplo didático: roda o estudo em câmera lenta e imprime o que sai de cada etapa.

O QUE FAZ: percorre os mesmos passos do pipeline (config, dados, divisão, festivos, candidatos,
backtesting de um modelo, ranking e teste), mostrando números reais na tela. Não grava nada.
POR QUE IMPORTA: serve para você entender o fluxo vendo os dados passarem de um arquivo para outro.
Acompanha o texto de `docs/PASSO_A_PASSO.md`.
NOTA: o passo final abre o bloco de teste com a mesma configuração do pipeline, então não traz
informação nova e NÃO deve ser usado para ajustar modelos.

Uso: uv run python -m exemplos.passo_a_passo
"""

from __future__ import annotations

import pandas as pd

from src.backtesting import backtest, escala_naive, metricas
from src.config import carregar_config
from src.dados import carregar_diario
from src.divisao import dividir, tamanhos_da_config
from src.festivos import anos_cobertos, datas_festivas
from src.modelos import MediaMovel
from src.modelos_ts import montar_candidatos
from src.selecao import executar

pd.set_option("display.width", 120)


def titulo(n: int, texto: str, arquivo: str) -> None:
    print(f"\n{'=' * 78}\nPASSO {n}: {texto}   [{arquivo}]\n{'=' * 78}")


def main() -> None:
    titulo(1, "ler as regras do estudo", "src/config.py <- config/experimento.yaml")
    cfg = carregar_config()
    d = cfg.divisao
    print(f"divisão: {d.treino_dias} treino / {d.validacao_dias} validação / {d.teste_dias} teste")
    print(
        f"gasto diário: {cfg.dados.gasto_diario_kcal:.0f} kcal; {cfg.dados.kcal_por_kg:.0f} kcal/kg"
    )
    print(f"baseline: {cfg.selecao.baseline}; folga mínima: {cfg.selecao.folga_minima_pct}%")

    titulo(2, "carregar e conferir os dados", "src/dados.py <- backup/dados/diario.json")
    df = carregar_diario(cfg.dados.arquivo, cfg.dados.gasto_diario_kcal, cfg.dados.kcal_por_kg)
    print(f"{len(df)} dias, de {df.index[0].date()} a {df.index[-1].date()}")
    print(df[["kcal", "deficit", "gordura_acum_kg"]].tail(4).round(2).to_string())

    titulo(3, "separar treino, validação e teste", "src/divisao.py")
    tam = tamanhos_da_config(cfg.divisao, len(df))
    blocos = dividir(df["deficit"], tam)
    for nome, bloco in (
        ("treino", blocos.treino),
        ("validação", blocos.validacao),
        ("teste", blocos.teste),
    ):
        print(
            f"{nome:10s}: {len(bloco):2d} dias, {bloco.index[0].date()} a {bloco.index[-1].date()}"
        )
    print(f"(ficaram de fora os {len(df) - tam.total} dias mais antigos)")

    titulo(4, "marcar os dias festivos", "src/festivos.py")
    anos = anos_cobertos(df.index[0].date(), df.index[-1].date())
    festivos = datas_festivas(cfg.calendario_festivo, anos)
    no_estudo = sorted(x for x in festivos if df.index[-42].date() <= x <= df.index[-1].date())
    print("festivos dentro dos 42 dias do estudo:", [x.isoformat() for x in no_estudo])

    titulo(5, "montar os candidatos", "src/modelos.py + src/modelos_ts.py")
    cands = montar_candidatos(cfg.grades, festivos)
    familias = pd.Series([c.familia for c in cands]).value_counts()
    print(f"{len(cands)} candidatos em {len(familias)} famílias:")
    print(familias.to_string())

    titulo(6, "backtesting de UM modelo (média de 7 dias) na validação", "src/backtesting.py")
    serie = pd.concat([blocos.treino, blocos.validacao, blocos.teste])
    ini, fim = tam.treino, tam.treino + tam.validacao
    prev = backtest(serie, ini, fim, MediaMovel(7), cfg.backtesting.horizonte_max_dias)
    mostrar = prev.head(8).copy()
    mostrar["origem"] = mostrar["origem"].dt.date
    mostrar["alvo"] = mostrar["alvo"].dt.date
    print("cada linha: com dados até o dia ANTES da <origem>, previ o <alvo> (<passo>º dia):")
    print(mostrar[["origem", "alvo", "passo", "previsto", "real"]].round(0).to_string(index=False))
    print(f"... {len(prev)} previsões no total")
    m = metricas(prev, escala_naive(blocos.treino))
    print(f"MAE={m['mae']:.0f} kcal | RMSE={m['rmse']:.0f} kcal | MASE={m['mase']:.2f}")

    titulo(7, "ranking, finalistas e nota do teste", "src/selecao.py")
    res = executar(cfg)
    print("top 5 da validação:")
    print(
        res.validacao.head(5)[["modelo", "familia", "mae", "mase"]].round(2).to_string(index=False)
    )
    print("\nfinalistas:", res.finalistas)
    print("\nnota do teste (só finalistas e baseline):")
    print(res.teste[["modelo", "mae", "mase"]].round(2).to_string(index=False))
    print("\nconclusão:", res.veredito["conclusao"])
    print("(este exemplo não registra a consulta ao teste; o registro oficial é do pipeline)")


if __name__ == "__main__":
    main()
