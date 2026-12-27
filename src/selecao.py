"""Seleção: o "juiz" do estudo. Ranqueia, escolhe finalistas e abre o teste uma única vez.

O QUE FAZ, NA ORDEM:
  1. testa todos os candidatos na validação (backtesting) e monta o ranking por MAE;
  2. escolhe os finalistas: precisam ganhar do baseline com folga, 1 por família, sem cópias;
  3. só então abre o teste, uma vez, com os finalistas e o baseline (uma trava recusa a 2ª);
  4. converte o erro do déficit em erro de gordura acumulada (kg);
  5. gera o relatório e anota no caderno que o teste foi consultado (resultado "exploratório"
     se o mesmo período já foi usado antes).
POR QUE IMPORTA: concentra as regras que protegem o estudo contra autoengano.
QUEM USA: pipeline.py. DE QUEM DEPENDE: dados, divisao, festivos, modelos_ts, backtesting, config.
"""

from __future__ import annotations

import hashlib
import json
import warnings
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from src.backtesting import backtest, escala_naive, metricas
from src.config import Config
from src.dados import carregar_diario
from src.divisao import Blocos, Tamanhos, dividir, tamanhos_da_config
from src.festivos import anos_cobertos, datas_festivas
from src.modelos_ts import Candidato, montar_candidatos


class ConsultaAoTesteError(RuntimeError):
    """O bloco de teste só pode ser consultado uma vez."""


@dataclass
class BlocoDeTeste:
    """Guarda o teste: a primeira consulta passa, a segunda é recusada."""

    _usado: bool = field(default=False, init=False)

    def consumir(self) -> None:
        if self._usado:
            raise ConsultaAoTesteError("o teste já foi consultado; ele não pode orientar ajustes")
        self._usado = True


def acumular_em_kg(previsoes: pd.DataFrame, deficit: pd.Series, kcal_por_kg: float) -> pd.DataFrame:
    """Converte previsões de déficit diário em gordura acumulada (kg) no dia-alvo.

    previsto_acum(alvo) = acumulado real até a véspera da origem + soma dos déficits previstos
    da origem até o alvo. real_acum(alvo) = soma real dos déficits até o alvo.
    """
    acum = deficit.cumsum() / kcal_por_kg
    saida = previsoes.copy()
    novo_prev: list[float] = []
    novo_real: list[float] = []
    for _, grupo in saida.groupby("origem", sort=False):
        base = float(acum.loc[: grupo["origem"].iloc[0]].iloc[-2])  # véspera da origem
        soma = grupo.sort_values("passo")["previsto"].cumsum() / kcal_por_kg
        novo_prev += (base + soma).tolist()
        novo_real += [float(acum.loc[a]) for a in grupo.sort_values("passo")["alvo"]]
    saida = saida.sort_values(["origem", "passo"]).reset_index(drop=True)
    saida["previsto"], saida["real"] = novo_prev, novo_real
    return saida


def _avaliar(
    candidato: Candidato,
    serie: pd.Series,
    ini: int,
    fim: int,
    horizonte: int,
    escala: float,
) -> tuple[dict[str, float], pd.DataFrame] | None:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            prev = backtest(serie, ini, fim, candidato.modelo, horizonte)
    except Exception:  # modelo que não converge sai do páreo, sem derrubar o estudo
        return None
    if not np.isfinite(prev["previsto"]).all():
        return None
    return metricas(prev, escala), prev


@dataclass
class Resultado:
    tamanhos: Tamanhos
    periodo: dict[str, list[str]]
    validacao: pd.DataFrame
    finalistas: list[str]
    teste: pd.DataFrame
    veredito: dict[str, object]
    kg: pd.DataFrame


def _escolher_finalistas(
    elegiveis: pd.DataFrame, prevs: dict[str, pd.DataFrame], base_mae: float, cfg: Config
) -> list[str]:
    """Melhor de cada família; descarta quem prevê quase o mesmo que um finalista já escolhido."""
    tolerancia = base_mae * cfg.selecao.equivalencia_pct / 100
    escolhidos: list[str] = []
    familias: set[str] = set()
    for _, r in elegiveis.iterrows():
        nome, familia = str(r["modelo"]), str(r["familia"])
        if familia in familias:
            continue
        parecido = any(
            float(
                np.abs(prevs[nome]["previsto"].to_numpy() - prevs[o]["previsto"].to_numpy()).mean()
            )
            < tolerancia
            for o in escolhidos
        )
        if parecido:
            continue
        escolhidos.append(nome)
        familias.add(familia)
        if len(escolhidos) == cfg.selecao.finalistas:
            break
    return escolhidos


def _periodo(b: Blocos) -> dict[str, list[str]]:
    def f(s: pd.Series) -> list[str]:
        return [str(s.index[0].date()), str(s.index[-1].date())]

    return {"treino": f(b.treino), "validacao": f(b.validacao), "teste": f(b.teste)}


def executar(cfg: Config, alvo: str = "deficit") -> Resultado:
    df = carregar_diario(cfg.dados.arquivo, cfg.dados.gasto_diario_kcal, cfg.dados.kcal_por_kg)
    tam = tamanhos_da_config(cfg.divisao, len(df))
    blocos = dividir(df[alvo], tam)
    serie = pd.concat([blocos.treino, blocos.validacao, blocos.teste])
    h = cfg.backtesting.horizonte_max_dias
    a, b = tam.treino, tam.treino + tam.validacao
    escala = escala_naive(blocos.treino)

    # 1) Validação: todos os candidatos; o teste (serie[b:]) não é lido aqui.
    anos = anos_cobertos(serie.index[0].date(), serie.index[-1].date())
    festivos = datas_festivas(cfg.calendario_festivo, anos)
    cands = {c.modelo.nome: c for c in montar_candidatos(cfg.grades, festivos)}
    linhas = []
    prevs_val: dict[str, pd.DataFrame] = {}
    for nome, c in cands.items():
        r = _avaliar(c, serie.iloc[:b], a, b, h, escala)
        if r is None:
            linhas.append({"modelo": nome, "familia": c.familia, "falhou": True})
            continue
        prevs_val[nome] = r[1]
        linhas.append({"modelo": nome, "familia": c.familia, "falhou": False, **r[0]})
    val = pd.DataFrame(linhas)
    ok = val[~val["falhou"]].sort_values("mae").reset_index(drop=True)

    # 2) Finalistas: ganham do baseline com folga, no máximo 1 por família, até K.
    base_mae = float(ok.loc[ok["modelo"] == cfg.selecao.baseline, "mae"].iloc[0])
    limite = base_mae * (1 - cfg.selecao.folga_minima_pct / 100)
    elegiveis = ok[(ok["familia"] != "baseline") & (ok["mae"] <= limite)]
    finalistas = _escolher_finalistas(elegiveis, prevs_val, base_mae, cfg)

    # 3) Teste, uma única vez: finalistas + baseline de referência.
    guarda = BlocoDeTeste()
    guarda.consumir()
    linhas_t = []
    prevs_teste: dict[str, pd.DataFrame] = {}
    for nome in [cfg.selecao.baseline, *finalistas]:
        r = _avaliar(cands[nome], serie, b, len(serie), h, escala)
        if r is None:
            linhas_t.append({"modelo": nome, "falhou": True})
            continue
        prevs_teste[nome] = r[1]
        linhas_t.append({"modelo": nome, "falhou": False, **r[0]})
    teste = pd.DataFrame(linhas_t)
    mae_t = teste[~teste["falhou"]].set_index("modelo")["mae"]
    base_t = float(mae_t[cfg.selecao.baseline])
    aprovados = [
        n
        for n in finalistas
        if n in mae_t.index and mae_t[n] <= base_t * (1 - cfg.selecao.folga_minima_pct / 100)
    ]
    veredito: dict[str, object] = {
        "alvo": alvo,
        "baseline": cfg.selecao.baseline,
        "mae_baseline_validacao": base_mae,
        "mae_baseline_teste": base_t,
        "folga_minima_pct": cfg.selecao.folga_minima_pct,
        "finalistas": finalistas,
        "aprovados_para_mlflow": aprovados,
        "conclusao": (
            "nenhum modelo superou o baseline com folga na validação"
            if not finalistas
            else ("aprovados: " + ", ".join(aprovados))
            if aprovados
            else "nenhum finalista manteve a vantagem sobre o baseline no teste"
        ),
    }
    kg = _tabela_kg(cfg, serie, prevs_val, prevs_teste, [cfg.selecao.baseline, *finalistas])
    return Resultado(tam, _periodo(blocos), ok, finalistas, teste, veredito, kg)


def _tabela_kg(
    cfg: Config,
    deficit: pd.Series,
    prevs_val: dict[str, pd.DataFrame],
    prevs_teste: dict[str, pd.DataFrame],
    nomes: list[str],
) -> pd.DataFrame:
    """Erro da gordura acumulada (kg) dos finalistas e do baseline, derivada do déficit previsto."""
    linhas = []
    for bloco, prevs in (("validacao", prevs_val), ("teste", prevs_teste)):
        for nome in nomes:
            if nome not in prevs:
                continue
            kg = acumular_em_kg(prevs[nome], deficit, cfg.dados.kcal_por_kg)
            erro = (kg["previsto"] - kg["real"]).abs()
            linhas.append({"bloco": bloco, "modelo": nome, "mae_kg": float(erro.mean())})
    return pd.DataFrame(linhas)


def salvar(res: Resultado, pasta: Path) -> None:
    pasta.mkdir(parents=True, exist_ok=True)
    payload = {
        "tamanhos": {
            "treino": res.tamanhos.treino,
            "validacao": res.tamanhos.validacao,
            "teste": res.tamanhos.teste,
        },
        "periodo": res.periodo,
        "validacao": json.loads(res.validacao.round(4).to_json(orient="records")),
        "teste": json.loads(res.teste.round(4).to_json(orient="records")),
        "gordura_acumulada_kg": json.loads(res.kg.round(4).to_json(orient="records")),
        "veredito": res.veredito,
    }
    (pasta / "resultados.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )


def relatorio_md(res: Resultado, topo: int = 10) -> str:
    v = res.veredito
    p = res.periodo

    def tabela(df: pd.DataFrame, cols: list[str]) -> str:
        cab = "| " + " | ".join(cols) + " |\n|" + "---|" * len(cols) + "\n"
        corpo = ""
        for _, r in df.iterrows():
            corpo += (
                "| "
                + " | ".join(f"{r[c]:.2f}" if isinstance(r[c], float) else str(r[c]) for c in cols)
                + " |\n"
            )
        return cab + corpo

    return (
        "# Resultados da seleção de modelos (gerado por `python -m src.pipeline`)\n\n"
        f"- Treino: {p['treino'][0]} a {p['treino'][1]} ({res.tamanhos.treino} dias)\n"
        f"- Validação: {p['validacao'][0]} a {p['validacao'][1]} "
        f"({res.tamanhos.validacao} dias)\n"
        f"- Teste: {p['teste'][0]} a {p['teste'][1]} "
        f"({res.tamanhos.teste} dias)\n"
        f"- Alvo: {v['alvo']} (kcal); baseline: {v['baseline']}; "
        f"folga mínima: {v['folga_minima_pct']}%\n\n"
        f"## Conclusão\n\n{v['conclusao']}.\n\n"
        + (
            "> O período de teste já foi usado em estudos anteriores. A nota do teste serve"
            " apenas como indício; a confirmação precisa de dados novos (previsões congeladas)."
            "\n\n"
            if v.get("exploratorio")
            else ""
        )
        + f"## Validação (top {topo} por MAE, em kcal)\n\n"
        + tabela(res.validacao.head(topo), ["modelo", "familia", "mae", "rmse", "mase"])
        + "\n## Teste (finalistas e baseline, em kcal)\n\n"
        + tabela(res.teste, ["modelo", "mae", "rmse", "mase"])
        + "\n## Gordura acumulada (MAE em kg)\n\n"
        + tabela(res.kg, ["bloco", "modelo", "mae_kg"])
    )


def _sobrepoe(a: object, b: list[str]) -> bool:
    """Dois períodos [início, fim] (datas ISO) têm algum dia em comum?

    Basta um dia em comum para o teste atual não ser mais virgem: a janela anda com o tempo,
    mas os dias já vistos continuam vistos.
    """
    if not isinstance(a, list) or len(a) != 2:
        return False
    return str(a[0]) <= b[1] and b[0] <= str(a[1])


def registrar_consulta(res: Resultado, cfg: Config, pasta: Path, data: str) -> int:
    """Anota cada consulta ao teste. Devolve quantas consultas anteriores tocaram o teste atual.

    Se for maior que zero, o resultado é exploratório: o teste já orientou a escolha de modelos.
    """
    pasta.mkdir(parents=True, exist_ok=True)
    arquivo = pasta / "consultas_ao_teste.json"
    historico: list[dict[str, object]] = (
        json.loads(arquivo.read_text(encoding="utf-8")) if arquivo.exists() else []
    )
    teste = res.periodo["teste"]
    assinatura = hashlib.sha256(cfg.model_dump_json().encode()).hexdigest()[:12]
    # repetir a mesma configuração no mesmo dia não é uma nova consulta (é só reexecução)
    outras = [
        c
        for c in historico
        if _sobrepoe(c.get("teste"), teste)
        and not (c.get("data") == data and c.get("config") == assinatura)
    ]
    anteriores = len(outras)
    if not any(c.get("data") == data and c.get("config") == assinatura for c in historico):
        historico.append(
            {"data": data, "teste": teste, "config": assinatura, "finalistas": res.finalistas}
        )
    arquivo.write_text(json.dumps(historico, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    res.veredito["consultas_anteriores_ao_mesmo_teste"] = anteriores
    res.veredito["exploratorio"] = anteriores > 0
    if anteriores > 0:
        res.veredito["conclusao"] = (
            f"EXPLORATÓRIO (este teste já foi consultado {anteriores}x antes): "
            + str(res.veredito["conclusao"])
        )
    return anteriores
