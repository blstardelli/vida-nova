"""Previsões congeladas: grava a previsão ANTES dos dias acontecerem e confere depois.

O QUE FAZ: com os dados fechados até hoje, ajusta os modelos aprovados (e o baseline), grava a
previsão dos próximos 8 dias em `experimentos/previsoes_congeladas/AAAA-MM-DD.json` (arquivo que
não pode ser reescrito) e, com a opção `--avaliar`, compara essas previsões com o que aconteceu.
POR QUE IMPORTA: é a única nota sem viés. O teste normal pode ter orientado a escolha dos modelos;
uma previsão feita antes dos dados existirem, não.
QUEM USA: você, pela linha de comando. DE QUEM DEPENDE: config, dados, festivos, modelos_ts.

Uso:
  uv run python -m src.congelar              congela a previsão com os dados disponíveis
  uv run python -m src.congelar --avaliar    compara as previsões congeladas com o realizado
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

import pandas as pd

from src.config import RAIZ, Config, carregar_config
from src.dados import carregar_diario
from src.festivos import anos_cobertos, datas_festivas
from src.modelos_ts import montar_candidatos

PASTA = RAIZ / "experimentos" / "previsoes_congeladas"
RESULTADOS = RAIZ / "experimentos" / "resultados.json"
HORIZONTE = 8


def congelar(cfg: Config, nomes: list[str], pasta: Path, hoje: dt.date, horizonte: int) -> Path:
    """Ajusta cada modelo com todos os dados fechados e grava a previsão dos próximos dias."""
    df = carregar_diario(cfg.dados.arquivo, cfg.dados.gasto_diario_kcal, cfg.dados.kcal_por_kg)
    serie = df["deficit"]
    festivos = datas_festivas(
        cfg.calendario_festivo, anos_cobertos(serie.index[0].date(), serie.index[-1].date())
    )
    cands = {c.modelo.nome: c.modelo for c in montar_candidatos(cfg.grades, festivos)}
    inicio = pd.Timestamp(serie.index[-1]) + pd.Timedelta(days=1)
    dias = pd.date_range(inicio, periods=horizonte, freq="D")
    previsoes: dict[str, list[float]] = {}
    for nome in nomes:
        previsoes[nome] = [float(x) for x in cands[nome].prever(serie, horizonte)]
    saida = {
        "congelado_em": hoje.isoformat(),
        "dados_ate": str(serie.index[-1].date()),
        "dias": [str(d.date()) for d in dias],
        "festivos_no_periodo": sorted(str(d.date()) for d in dias if d.date() in festivos),
        "previsoes_deficit_kcal": previsoes,
    }
    pasta.mkdir(parents=True, exist_ok=True)
    caminho = pasta / f"{hoje.isoformat()}.json"
    if caminho.exists():
        raise FileExistsError(f"{caminho.name} já existe: previsão congelada não se reescreve")
    caminho.write_text(json.dumps(saida, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return caminho


def avaliar(cfg: Config, pasta: Path) -> pd.DataFrame:
    """MAE de cada previsão congelada nos dias que já têm dado real."""
    df = carregar_diario(cfg.dados.arquivo, cfg.dados.gasto_diario_kcal, cfg.dados.kcal_por_kg)
    real = df["deficit"]
    linhas = []
    for arq in sorted(pasta.glob("*.json")):
        c = json.loads(arq.read_text(encoding="utf-8"))
        dias = pd.to_datetime(c["dias"])
        ok = [d in real.index for d in dias]
        for nome, prev in c["previsoes_deficit_kcal"].items():
            erros = [
                abs(p - float(real.loc[d])) for p, d, f in zip(prev, dias, ok, strict=True) if f
            ]
            if erros:
                linhas.append(
                    {
                        "congelado_em": c["congelado_em"],
                        "modelo": nome,
                        "dias_avaliados": len(erros),
                        "mae": sum(erros) / len(erros),
                    }
                )
    return pd.DataFrame(linhas)


def main() -> None:
    cfg = carregar_config()
    if "--avaliar" in sys.argv:
        tabela = avaliar(cfg, PASTA)
        print(
            tabela.round(1).to_string(index=False) if len(tabela) else "nenhum dia avaliável ainda"
        )
        return
    res = json.loads(RESULTADOS.read_text(encoding="utf-8"))
    nomes = [res["veredito"]["baseline"], *res["veredito"]["aprovados_para_mlflow"]]
    caminho = congelar(cfg, nomes, PASTA, dt.date.today(), HORIZONTE)
    print(caminho.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
