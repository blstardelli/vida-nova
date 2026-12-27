"""Pipeline: o "botão de ligar" da etapa 3.

O QUE FAZ: roda o estudo inteiro chamando selecao.py e grava os resultados em `experimentos/`:
RESULTADOS.md (para ler), resultados.json (para máquinas) e consultas_ao_teste.json (o caderno
que registra cada vez que o teste foi aberto).
POR QUE IMPORTA: é o ponto de entrada único; quem quiser refazer o estudo roda só este comando.
QUEM USA: você, pela linha de comando. DE QUEM DEPENDE: config.py e selecao.py.

Uso: uv run python -m src.pipeline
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
