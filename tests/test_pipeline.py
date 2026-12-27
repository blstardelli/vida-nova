from __future__ import annotations

from src.pipeline import comparar_validacao


def test_pipeline_ranqueia_os_baselines() -> None:
    r = comparar_validacao()
    assert set(r["modelo"]) == {"naive", "media_7d", "naive_sazonal_7"}
    assert r["mae"].is_monotonic_increasing
    assert (r["n"] == 28).all()  # 7 origens com horizonte decrescente: 7+6+...+1
    assert r["mae"].notna().all()
