"""Reconstrói o site a partir dos dados do repositório (roda local ou no GitHub Actions).

Uso:
  python agente/publicar.py            reconstrói index.html com o dia aberto
  python agente/publicar.py --fechar   fecha o dia aberto, abre o dia seguinte e reconstrói
"""
from __future__ import annotations

import datetime as dt
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DADOS = RAIZ / "backup" / "dados"
SCRIPTS = RAIZ / "backup" / "scripts"
ABERTO = RAIZ / "backup" / "open_day.json"
LISTAS = ["refeicoes", "diario", "ff_prato", "alimentos_dia", "alimentos_hora"]


def executar(fechar: bool = False) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        w = Path(tmp)
        (w / "out").mkdir()
        (w / "bak").mkdir()
        (w / "site").mkdir()
        for f in LISTAS:
            shutil.copy(DADOS / f"{f}.json", w / "out" / f"{f}.json")
        shutil.copy(ABERTO, w / "open_day.json")
        for f in ("build_site.py", "publish_open_day.py", "site_template.html"):
            shutil.copy(SCRIPTS / f, w / f)
        cmd = [sys.executable, "publish_open_day.py"] + (["--fechar"] if fechar else [])
        subprocess.run(cmd, cwd=w, check=True, stdout=subprocess.DEVNULL)
        shutil.copy(w / "site" / "index.html", RAIZ / "index.html")
        if fechar:
            for f in LISTAS:
                shutil.copy(w / "out" / f"{f}.json", DADOS / f"{f}.json")
            aberto = json.loads(ABERTO.read_text(encoding="utf-8"))
            prox = dt.date.fromisoformat(aberto["dia"]) + dt.timedelta(days=1)
            novo = {"dia": prox.isoformat(), "label": prox.strftime("%d/%m"), "ff": None, "entries": []}
            ABERTO.write_text(json.dumps(novo, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    executar("--fechar" in sys.argv)
