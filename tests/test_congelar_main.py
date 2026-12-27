"""Testes da linha de comando de `congelar.py`: congelar a previsão e avaliar depois.

O QUE GARANTE: `main()` lê o veredito do estudo, grava a previsão congelada do dia, recusa
rodar duas vezes no mesmo dia, e `--avaliar` mostra a tabela ou avisa que ainda não há dia real.
PROTEGE: src/congelar.py (parte que o usuário executa no terminal).
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

import pytest

from src import congelar
from src.config import Config
from src.selecao import executar


@pytest.fixture
def ambiente(
    cfg_semanal: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[Config, Path]:
    res = executar(cfg_semanal)
    resultados = tmp_path / "resultados.json"
    resultados.write_text(json.dumps({"veredito": res.veredito}, default=str), encoding="utf-8")
    pasta = tmp_path / "congeladas"
    monkeypatch.setattr(congelar, "carregar_config", lambda: cfg_semanal)
    monkeypatch.setattr(congelar, "RESULTADOS", resultados)
    monkeypatch.setattr(congelar, "PASTA", pasta)
    return cfg_semanal, pasta


def test_main_congela_e_nao_roda_duas_vezes(
    ambiente: tuple[Config, Path],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _, pasta = ambiente
    monkeypatch.setattr(sys, "argv", ["congelar"])
    congelar.main()
    arquivo = pasta / f"{dt.date.today().isoformat()}.json"
    gravado = json.loads(arquivo.read_text(encoding="utf-8"))
    assert len(gravado["dias"]) == congelar.HORIZONTE
    assert "media_7d" in gravado["previsoes_deficit_kcal"]
    assert "congelado_em" in capsys.readouterr().out
    with pytest.raises(FileExistsError):
        congelar.main()


def test_avaliar_sem_dia_real_avisa(
    ambiente: tuple[Config, Path],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(sys, "argv", ["congelar", "--avaliar"])
    congelar.main()
    assert "nenhum dia avaliável" in capsys.readouterr().out


def test_avaliar_compara_previsao_com_o_real(
    ambiente: tuple[Config, Path],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    cfg, pasta = ambiente
    # previsão congelada que cobre o ÚLTIMO dia já conhecido: dá para avaliar de verdade
    ultimo = json.loads(cfg.dados.arquivo.read_text(encoding="utf-8"))[-1]["dia"]
    pasta.mkdir()
    (pasta / "2026-01-01.json").write_text(
        json.dumps(
            {
                "congelado_em": "2026-01-01",
                "dias": [ultimo],
                "previsoes_deficit_kcal": {"modelo_x": [0.0]},
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(sys, "argv", ["congelar", "--avaliar"])
    congelar.main()
    saida = capsys.readouterr().out
    assert "modelo_x" in saida and "dias_avaliados" in saida
