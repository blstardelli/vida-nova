"""Cálculo nutricional do Vida Nova: calorias, macros, FF do prato e ritmo do dia.

Sem dependências externas. A tabela de alimentos fica em alimentos.json.
"""
from __future__ import annotations

import json
import unicodedata
from datetime import datetime
from pathlib import Path

TABELA_PADRAO = Path(__file__).with_name("alimentos.json")
CAMPOS = ("k", "p", "c", "g", "f")


def _norm(texto: str) -> str:
    sem = unicodedata.normalize("NFD", texto)
    return "".join(c for c in sem if unicodedata.category(c) != "Mn").lower().strip()


def carregar_tabela(caminho: Path = TABELA_PADRAO) -> dict[str, dict]:
    return json.loads(Path(caminho).read_text(encoding="utf-8"))["alimentos"]


def achar(tabela: dict[str, dict], nome: str) -> str:
    """Devolve o nome canônico do alimento; ignora maiúsculas e acentos."""
    alvo = _norm(nome)
    for n in tabela:
        if _norm(n) == alvo:
            return n
    raise KeyError(f"alimento fora da tabela: {nome!r}")


def item(tabela: dict[str, dict], nome: str, qtd: float, un: str = "g") -> dict:
    """Calcula uma entrada. un: 'g', 'ml' ou 'un' (unidades, exige unidade_g)."""
    n = achar(tabela, nome)
    a = tabela[n]
    if a.get("combo"):
        fator = qtd if un == "un" else 1.0
        r = {"n": n, "k": a["kcal"] * fator, "p": a["p"] * fator, "c": a["c"] * fator,
             "g": a["g"] * fator, "f": a["f"] * fator}
        pr = a["prato"]
        r["prato"] = {"gramas": pr["gramas"] * fator, "k": pr["kcal"] * fator,
                      "p": pr["p"] * fator, "g": pr["g"] * fator, "f": pr["f"] * fator}
        return _arredondar(r)
    if un == "un":
        if "unidade_g" not in a:
            raise ValueError(f"{n} não tem unidade_g; informe em gramas")
        gramas = qtd * a["unidade_g"]
    elif un in ("g", "ml"):
        gramas = qtd
    else:
        raise ValueError(f"unidade inválida: {un!r}")
    f = gramas / 100
    r = {"n": n, "k": a["kcal"] * f, "p": a["p"] * f, "c": a["c"] * f, "g": a["g"] * f, "f": a["f"] * f}
    if not a.get("liquido"):
        r["prato"] = {"gramas": gramas, "k": r["k"], "p": r["p"], "g": r["g"], "f": r["f"]}
    return _arredondar(r)


def _arredondar(r: dict) -> dict:
    out = dict(r)
    out["k"] = round(r["k"])
    for c in ("p", "c", "g", "f"):
        out[c] = round(r[c], 1)
    return out


def total(entradas: list[dict]) -> dict:
    return {c: round(sum(e[c] for e in entradas), 1) for c in CAMPOS} | {"k": round(sum(e["k"] for e in entradas))}


def ff_formula(kcal: float, prot: float, gord: float, fibra: float, gramas: float) -> float:
    """FF de um prato; os valores entram em totais e são normalizados por 100 g."""
    if gramas <= 0:
        return 0.0
    k = kcal / gramas * 100
    p = prot / gramas * 100
    g = gord / gramas * 100
    f = fibra / gramas * 100
    ff = 0.6167 + 41.67 * k ** -0.7 + 0.05 * p + f ** 3 / 1620 - g ** 3 / 138000
    return round(max(0.5, min(5.0, ff)), 2)


def ff_dia(entradas: list[dict]) -> float | None:
    """FF do dia: todos os sólidos somados como um só prato."""
    pratos = [e["prato"] for e in entradas if "prato" in e]
    if not pratos:
        return None
    return ff_formula(sum(x["k"] for x in pratos), sum(x["p"] for x in pratos),
                      sum(x["g"] for x in pratos), sum(x["f"] for x in pratos),
                      sum(x["gramas"] for x in pratos))


def _horas(hhmm: str) -> float:
    h, m = hhmm.split(":")
    return int(h) + int(m) / 60


def ritmo(inicio: str, janela_fim: str, agora: str, meta: float = 2100, base: float = 450) -> dict:
    """Esperado no ritmo. Horários 'HH:MM'; passar da meia-noite soma 24 h ao fim/agora."""
    i = _horas(inicio)
    fim = _horas(janela_fim)
    if fim <= i:
        fim += 24
    ag = _horas(agora)
    if ag < i:
        ag += 24
    horas = fim - i
    kcal_h = (meta - base) / horas
    decorrido = min(max(ag - i, 0), horas)
    esperado = meta if ag >= fim else base + kcal_h * decorrido
    return {"kcal_h": round(kcal_h, 1), "decorrido_h": round(decorrido, 3), "esperado": round(esperado)}


def hora_agora() -> str:
    return datetime.now().strftime("%H:%M")
