"""Pipeline da etapa 3: ranking na validação, finalistas e nota única no teste.

Uso: uv run python -m src.pipeline
Grava experimentos/resultados.json e experimentos/RESULTADOS.md.
"""

from __future__ import annotations

import datetime as dt

from src.config import RAIZ, carregar_config
from src.selecao import executar, registrar_consulta, relatorio_md, salvar

PASTA = RAIZ / "experimentos"


def main() -> None:
    cfg = carregar_config()
    res = executar(cfg)
    registrar_consulta(res, cfg, PASTA, dt.date.today().isoformat())
    salvar(res, PASTA)
    texto = relatorio_md(res)
    (PASTA / "RESULTADOS.md").write_text(texto, encoding="utf-8")
    print(texto)


if __name__ == "__main__":
    main()
