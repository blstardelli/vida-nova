"""Teste de ponta a ponta: o pipeline inteiro roda e grava os arquivos de resultado.

O QUE GARANTE: com dados de mentira, `pipeline.main()` termina sem erro e cria
`RESULTADOS.md` e `resultados.json`. É a rede de segurança final: se algum arquivo do fluxo
quebrar a conversa com outro, este teste acusa.
PROTEGE: src/pipeline.py e a integração entre todos os arquivos.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from src import pipeline
from src.config import Config


def test_main_grava_resultados(
    cfg_semanal: Config,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(pipeline, "carregar_config", lambda: cfg_semanal)
    monkeypatch.setattr(pipeline, "PASTA", tmp_path)
    pipeline.main()
    assert (tmp_path / "resultados.json").exists()
    assert (tmp_path / "RESULTADOS.md").read_text(encoding="utf-8").startswith("# Resultados")
    assert "Conclusão" in capsys.readouterr().out
