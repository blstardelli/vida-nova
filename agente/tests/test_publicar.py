import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import publicar  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]


def _copia(tmp_path, monkeypatch):
    r = tmp_path / "repo"
    (r / "backup").mkdir(parents=True)
    shutil.copytree(RAIZ / "backup" / "dados", r / "backup" / "dados")
    shutil.copytree(RAIZ / "backup" / "scripts", r / "backup" / "scripts")
    shutil.copy(RAIZ / "backup" / "open_day.json", r / "backup" / "open_day.json")
    monkeypatch.setattr(publicar, "RAIZ", r)
    monkeypatch.setattr(publicar, "DADOS", r / "backup" / "dados")
    monkeypatch.setattr(publicar, "SCRIPTS", r / "backup" / "scripts")
    monkeypatch.setattr(publicar, "ABERTO", r / "backup" / "open_day.json")
    return r


def test_reconstroi_site_com_o_dia_aberto(tmp_path, monkeypatch):
    r = _copia(tmp_path, monkeypatch)
    aberto = json.loads((r / "backup" / "open_day.json").read_text(encoding="utf-8"))
    publicar.executar()
    primeiro = (r / "index.html").read_text(encoding="utf-8")
    assert aberto["label"] in primeiro and "dia em andamento" in primeiro
    publicar.executar()
    assert (r / "index.html").read_text(encoding="utf-8") == primeiro


def test_fechar_dia_grava_dados_e_abre_o_proximo(tmp_path, monkeypatch):
    r = _copia(tmp_path, monkeypatch)
    aberto = json.loads((r / "backup" / "open_day.json").read_text(encoding="utf-8"))
    publicar.executar(fechar=True)
    diario = json.loads((r / "backup" / "dados" / "diario.json").read_text(encoding="utf-8"))
    assert diario[-1]["dia"] == aberto["dia"]
    assert diario[-1]["kcal"] == round(sum(e["k"] for e in aberto["entries"]))
    novo = json.loads((r / "backup" / "open_day.json").read_text(encoding="utf-8"))
    assert novo["entries"] == [] and novo["dia"] > aberto["dia"]
