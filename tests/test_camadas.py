"""Testes das camadas de dados (raw, silver, gold) e dos esquemas de validação.

O QUE GARANTE: raw é cópia fiel; silver barra valor fora da faixa, vazio e buracos; gold traz as
variáveis certas (déficit, acumulado, dia da semana, fim de semana, festivo) e as contas batem;
as camadas são gravadas de forma determinística (mesmo dado = mesmos bytes = mesmo hash no DVC).
PROTEGE: src/esquemas.py, src/camadas.py e as funções de camada de src/dados.py.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from src.camadas import construir, para_gold, resumo
from src.config import Config
from src.dados import DadosInvalidosError, ler_raw, para_silver
from src.esquemas import esquema_gold, validar
from tests.conftest import escrever_historico


def _cfg(cfg: Config, tmp: Path) -> Config:
    novo = cfg.model_copy(deep=True)
    for nome in ("raw", "silver", "gold"):
        setattr(novo.dados.camadas, nome, tmp / "data" / nome)
    return novo


def test_raw_e_copia_fiel(cfg_semanal: Config, tmp_path: Path) -> None:
    cfg = _cfg(cfg_semanal, tmp_path)
    construir(cfg, "raw")
    copia = cfg.dados.camadas.raw / "diario.json"
    assert copia.read_bytes() == cfg.dados.arquivo.read_bytes()


def test_silver_recusa_valor_fora_da_faixa(tmp_path: Path) -> None:
    arq = escrever_historico(tmp_path, [100.0] * 3, "r.json")
    linhas = json.loads(arq.read_text(encoding="utf-8"))
    linhas[1]["proteina"] = 5000
    arq.write_text(json.dumps(linhas), encoding="utf-8")
    with pytest.raises(DadosInvalidosError, match="proteina"):
        para_silver(ler_raw(arq))


def test_silver_recusa_vazio(tmp_path: Path) -> None:
    arq = escrever_historico(tmp_path, [100.0] * 3, "r.json")
    linhas = json.loads(arq.read_text(encoding="utf-8"))
    linhas[0]["carbo"] = None
    arq.write_text(json.dumps(linhas), encoding="utf-8")
    with pytest.raises(DadosInvalidosError):
        para_silver(ler_raw(arq))


def test_silver_tem_indice_de_dias_em_ordem(cfg_semanal: Config) -> None:
    silver = para_silver(ler_raw(cfg_semanal.dados.arquivo))
    assert silver.index.is_monotonic_increasing and silver.index.is_unique
    assert silver.index.name == "dia"
    assert silver.isna().sum().sum() == 0


def test_gold_variaveis_derivadas(tmp_path: Path) -> None:
    # 2026-12-24 (quinta, festivo) a 2026-12-27 (domingo)
    linhas = [
        {
            "dia": f"2026-12-{d}",
            "kcal": 2850 - x,
            "proteina": 100,
            "carbo": 200,
            "gordura": 60,
            "fibra": 20,
        }
        for d, x in zip(["24", "25", "26", "27"], [-1000, -100, 800, 400], strict=True)
    ]
    arq = tmp_path / "r.json"
    arq.write_text(json.dumps(linhas), encoding="utf-8")
    cfg = Config.model_validate(
        {
            "dados": {"arquivo": str(arq), "gasto_diario_kcal": 2850, "kcal_por_kg": 7700},
            "divisao": {"modo": "fixo", "treino_dias": 28, "validacao_dias": 7, "teste_dias": 7},
            "calendario_festivo": {
                "pais": "BR",
                "feriados_nacionais": True,
                "entorno_um_dia_de": ["12-25", "01-01"],
            },
            "backtesting": {"horizonte_max_dias": 7, "semente": 1},
            "selecao": {"finalistas": 3, "folga_minima_pct": 5, "baseline": "media_7d"},
            "grades": {
                "arima": {"p": [0], "d": [0], "q": [0]},
                "sarima": {"p": [0], "d": [0], "q": [0], "P": [1], "D": [0], "Q": [0], "s": 7},
                "sarimax_calendario": {"p": [0], "d": [0], "q": [0]},
                "media_movel_janelas": [3],
            },
        }
    )
    gold = para_gold(para_silver(ler_raw(arq)), cfg)
    assert gold["deficit"].tolist() == [-1000, -100, 800, 400]
    assert gold["gordura_acum_kg"].iloc[-1] == pytest.approx(100 / 7700)
    assert gold["dia_semana"].tolist() == [3, 4, 5, 6]
    assert gold["fim_de_semana"].tolist() == [0, 0, 1, 1]
    assert gold["festivo"].tolist() == [1, 1, 1, 0]  # 24, 25 e 26/12 pela regra; 27 não


def test_gold_barra_conta_errada(cfg_semanal: Config) -> None:
    gold = para_gold(para_silver(ler_raw(cfg_semanal.dados.arquivo)), cfg_semanal)
    esquema = esquema_gold(cfg_semanal.dados.gasto_diario_kcal, cfg_semanal.dados.kcal_por_kg)
    adulterado = gold.copy()
    adulterado.loc[adulterado.index[3], "deficit"] += 50.0
    with pytest.raises(DadosInvalidosError, match="déficit não bate"):
        validar(esquema, adulterado, "gold")


def test_construir_grava_tudo_e_e_deterministico(cfg_semanal: Config, tmp_path: Path) -> None:
    cfg = _cfg(cfg_semanal, tmp_path)
    arquivos = construir(cfg)
    assert [a.name for a in arquivos] == ["diario.json", "diario.csv", "diario.csv"]
    antes = {a: a.read_bytes() for a in arquivos}
    construir(cfg)  # repetir não pode mudar nenhum byte
    assert all(a.read_bytes() == antes[a] for a in arquivos)
    gold = pd.read_csv(cfg.dados.camadas.gold / "diario.csv", index_col="dia", parse_dates=True)
    assert {"deficit", "gordura_acum_kg", "dia_semana", "fim_de_semana", "festivo"} <= set(
        gold.columns
    )
    r = json.loads((cfg.dados.camadas.gold / "resumo.json").read_text(encoding="utf-8"))
    assert r["dias"] == 50 and r["primeiro_dia"] == "2026-01-01"


def test_resumo_tem_faixas(cfg_semanal: Config) -> None:
    gold = para_gold(para_silver(ler_raw(cfg_semanal.dados.arquivo)), cfg_semanal)
    r = resumo(gold)
    assert r["dias"] == 50
    assert set(r["faixas_observadas"]) == {"kcal", "proteina", "carbo", "gordura", "fibra"}  # type: ignore[call-overload]


def test_etapa_desconhecida(cfg_semanal: Config, tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="desconhecida"):
        construir(_cfg(cfg_semanal, tmp_path), "platina")


def _raw_com(tmp_path: Path, linha: int, campo: str, valor: object) -> Path:
    arq = escrever_historico(tmp_path, [100.0] * 5, "r.json")
    linhas = json.loads(arq.read_text(encoding="utf-8"))
    linhas[linha][campo] = valor
    arq.write_text(json.dumps(linhas), encoding="utf-8")
    return arq


def test_raw_recusa_numero_escrito_como_texto(tmp_path: Path) -> None:
    with pytest.raises(DadosInvalidosError, match="kcal"):
        ler_raw(_raw_com(tmp_path, 2, "kcal", "abc"))


def test_raw_recusa_dia_vazio(tmp_path: Path) -> None:
    with pytest.raises(DadosInvalidosError, match="dia"):
        ler_raw(_raw_com(tmp_path, 2, "dia", None))


def test_silver_recusa_data_em_formato_errado(tmp_path: Path) -> None:
    arq = _raw_com(tmp_path, 2, "dia", "27/12/2026")
    with pytest.raises(DadosInvalidosError, match="AAAA-MM-DD"):
        para_silver(ler_raw(arq))


def test_silver_recusa_dia_duplicado_e_buraco(tmp_path: Path) -> None:
    with pytest.raises(DadosInvalidosError, match="repetidos"):
        para_silver(ler_raw(_raw_com(tmp_path, 3, "dia", "2026-01-03")))
    with pytest.raises(DadosInvalidosError, match="sem dados"):
        para_silver(ler_raw(_raw_com(tmp_path, 3, "dia", "2026-01-09")))


def test_valor_no_limite_da_faixa_e_aceito_e_acima_nao(tmp_path: Path) -> None:
    assert para_silver(ler_raw(_raw_com(tmp_path, 1, "kcal", 10000)))["kcal"].iloc[1] == 10000
    with pytest.raises(DadosInvalidosError, match="kcal"):
        para_silver(ler_raw(_raw_com(tmp_path, 1, "kcal", 10001)))
    with pytest.raises(DadosInvalidosError, match="kcal"):  # kcal zero é dia sem registro
        para_silver(ler_raw(_raw_com(tmp_path, 1, "kcal", 0)))
