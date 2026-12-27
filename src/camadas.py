"""Camadas de dados (raw, silver, gold): grava cada etapa em disco para o DVC versionar.

O QUE FAZ: transforma o histórico em três camadas, cada uma com um papel:
  raw    cópia fiel do arquivo original (nunca é alterada)
  silver dados limpos e validados (dias em ordem, sem buraco, valores plausíveis), em CSV
  gold   tabela pronta para os modelos: silver + déficit, gordura acumulada, dia da semana,
         fim de semana e "dia festivo", em CSV, mais `resumo.json` (período, médias, faixas)
Cada camada é validada com as regras de esquemas.py antes de ser gravada.
POR QUE IMPORTA: o DVC guarda o "carimbo" (hash) de cada camada. Se o dado mudar, ele avisa
exatamente qual etapa precisa rodar de novo; se não mudar, nada é refeito.
QUEM USA: o DVC (`dvc.yaml`) e você, pela linha de comando. DE QUEM DEPENDE: dados, esquemas,
festivos, config.

Uso: uv run python -m src.camadas [raw|silver|gold|tudo]
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pandas as pd

from src.config import Config, carregar_config
from src.dados import adicionar_deficit, ler_raw, para_silver
from src.esquemas import esquema_gold, validar
from src.festivos import anos_cobertos, datas_festivas

NOME = "diario"


def para_gold(silver: pd.DataFrame, cfg: Config) -> pd.DataFrame:
    """Camada GOLD: silver + variáveis derivadas, conhecidas com antecedência (sem vazamento)."""
    df = adicionar_deficit(silver, cfg.dados.gasto_diario_kcal, cfg.dados.kcal_por_kg)
    indice = pd.DatetimeIndex(df.index)
    festivos = datas_festivas(
        cfg.calendario_festivo, anos_cobertos(indice[0].date(), indice[-1].date())
    )
    df["dia_semana"] = indice.day_of_week.astype(int)
    df["fim_de_semana"] = (indice.day_of_week >= 5).astype(int)
    df["festivo"] = [int(d.date() in festivos) for d in indice]
    esquema = esquema_gold(cfg.dados.gasto_diario_kcal, cfg.dados.kcal_por_kg)
    return validar(esquema, df, "gold")


def resumo(gold: pd.DataFrame) -> dict[str, object]:
    """Um retrato da camada gold, para conferir de relance (e ver mudanças no Git)."""
    indice = pd.DatetimeIndex(gold.index)
    return {
        "dias": len(gold),
        "primeiro_dia": str(indice[0].date()),
        "ultimo_dia": str(indice[-1].date()),
        "kcal_media": round(float(gold["kcal"].mean()), 1),
        "deficit_medio": round(float(gold["deficit"].mean()), 1),
        "gordura_acum_kg_final": round(float(gold["gordura_acum_kg"].iloc[-1]), 3),
        "dias_festivos": int(gold["festivo"].sum()),
        "faixas_observadas": {
            c: [float(gold[c].min()), float(gold[c].max())]
            for c in ("kcal", "proteina", "carbo", "gordura", "fibra")
        },
    }


def _csv(df: pd.DataFrame, caminho: Path) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    # saída determinística (mesmo dado = mesmos bytes = mesmo hash no DVC)
    df.to_csv(caminho, index_label="dia", float_format="%.6f", lineterminator="\n")


def gravar_raw(cfg: Config) -> Path:
    ler_raw(cfg.dados.arquivo)  # só confere; a cópia é byte a byte
    destino = cfg.dados.camadas.raw / f"{NOME}.json"
    destino.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(cfg.dados.arquivo, destino)
    return destino


def gravar_silver(cfg: Config) -> Path:
    silver = para_silver(ler_raw(cfg.dados.camadas.raw / f"{NOME}.json"), cfg.dados.faixas)
    destino = cfg.dados.camadas.silver / f"{NOME}.csv"
    _csv(silver, destino)
    return destino


def gravar_gold(cfg: Config) -> Path:
    leitura = pd.read_csv(
        cfg.dados.camadas.silver / f"{NOME}.csv", index_col="dia", parse_dates=True
    )
    silver = para_silver(_para_raw(leitura), cfg.dados.faixas)
    gold = para_gold(silver, cfg)
    destino = cfg.dados.camadas.gold / f"{NOME}.csv"
    _csv(gold, destino)
    (destino.parent / "resumo.json").write_text(
        json.dumps(resumo(gold), ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    return destino


def _para_raw(silver_csv: pd.DataFrame) -> pd.DataFrame:
    """Reconstrói o formato raw (coluna `dia` em texto) a partir do CSV da silver."""
    df = silver_csv.reset_index()
    df["dia"] = df["dia"].dt.strftime("%Y-%m-%d")
    return df


def construir(cfg: Config, etapa: str = "tudo") -> list[Path]:
    feitos: list[Path] = []
    if etapa in ("raw", "tudo"):
        feitos.append(gravar_raw(cfg))
    if etapa in ("silver", "tudo"):
        feitos.append(gravar_silver(cfg))
    if etapa in ("gold", "tudo"):
        feitos.append(gravar_gold(cfg))
    if not feitos:
        raise ValueError(f"etapa desconhecida: {etapa} (use raw, silver, gold ou tudo)")
    return feitos


def main() -> None:
    etapa = sys.argv[1] if len(sys.argv) > 1 else "tudo"
    for caminho in construir(carregar_config(), etapa):
        print(f"gravado: {caminho}")


if __name__ == "__main__":
    main()
