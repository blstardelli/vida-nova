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
