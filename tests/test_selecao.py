"""Testes da seleção de modelos.

O QUE GARANTE: o teste só abre uma vez; a gordura acumulada em kg é calculada corretamente; em dados
com padrão semanal o modelo de calendário vence o baseline; os períodos não se sobrepõem; TROCAR OS
VALORES DO TESTE NÃO MUDA A VALIDAÇÃO NEM OS FINALISTAS; sem padrão nos dados, ninguém é aprovado;
e o relatório é gerado.
PROTEGE: src/selecao.py.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.config import Config
from src.selecao import (
    BlocoDeTeste,
    ConsultaAoTesteError,
    acumular_em_kg,
    executar,
    relatorio_md,
    salvar,
)
from tests.conftest import _config, escrever_historico


def test_teste_so_pode_ser_consultado_uma_vez() -> None:
    g = BlocoDeTeste()
    g.consumir()
    with pytest.raises(ConsultaAoTesteError):
        g.consumir()


def test_gordura_acumulada_a_partir_do_deficit_previsto() -> None:
    idx = pd.date_range("2026-01-01", periods=6, freq="D")
    deficit = pd.Series([100.0, 200.0, 300.0, 400.0, 500.0, 600.0], index=idx)
    prev = pd.DataFrame(
        {
            "origem": [idx[3]] * 2,
            "alvo": [idx[3], idx[4]],
            "passo": [1, 2],
            "previsto": [1000.0, 1000.0],
            "real": [400.0, 500.0],
        }
    )
    r = acumular_em_kg(prev, deficit, kcal_por_kg=100.0)
    # acumulado real até a véspera da origem (dia 3) = (100+200+300)/100 = 6 kg
    assert r["previsto"].tolist() == [6 + 10, 6 + 20]
    assert r["real"].tolist() == [10.0, 15.0]  # (…+400)/100 e (…+500)/100


def test_calendario_vence_o_baseline_em_serie_semanal(cfg_semanal: Config) -> None:
    res = executar(cfg_semanal)
    assert res.finalistas, res.veredito
    assert res.veredito["aprovados_para_mlflow"]
    assert res.validacao.iloc[0]["mae"] < 60
    nomes = res.teste["modelo"].tolist()
    assert nomes[0] == "media_7d" and set(nomes[1:]) == set(res.finalistas)
    assert (res.kg["mae_kg"] >= 0).all()


def test_periodos_nao_se_sobrepoem(cfg_semanal: Config) -> None:
    p = executar(cfg_semanal).periodo
    assert p["treino"][1] < p["validacao"][0] <= p["validacao"][1] < p["teste"][0]


def test_validacao_e_finalistas_nao_dependem_do_teste(tmp_path: Path) -> None:
    """Trocar os valores do bloco de teste não pode mudar a validação nem os finalistas."""
    rng = np.random.default_rng(3)
    base = [float(rng.normal(300, 150)) for _ in range(42)]
    alterado = base.copy()
    alterado[35:] = [float(x) * 0.2 + 1000 for x in alterado[35:]]
    c1 = _config(escrever_historico(tmp_path, base, "a.json"))
    c2 = _config(escrever_historico(tmp_path, alterado, "b.json"))
    r1, r2 = executar(c1), executar(c2)
    pd.testing.assert_frame_equal(r1.validacao, r2.validacao)
    assert r1.finalistas == r2.finalistas


def test_sem_vencedor_o_baseline_fica_e_nada_vai_para_o_mlflow(tmp_path: Path) -> None:
    rng = np.random.default_rng(5)
    ruido = [float(rng.normal(300, 200)) for _ in range(42)]  # sem padrão: ninguém ganha com folga
    cfg = _config(escrever_historico(tmp_path, ruido))
    cfg.selecao.folga_minima_pct = 60.0
    res = executar(cfg)
    assert res.finalistas == []
    assert res.veredito["aprovados_para_mlflow"] == []
    assert "nenhum modelo superou" in str(res.veredito["conclusao"])


def test_relatorio_e_json(cfg_semanal: Config, tmp_path: Path) -> None:
    res = executar(cfg_semanal)
    salvar(res, tmp_path)
    assert (tmp_path / "resultados.json").read_text(encoding="utf-8").startswith("{")
    md = relatorio_md(res)
    assert "## Conclusão" in md and "media_7d" in md
