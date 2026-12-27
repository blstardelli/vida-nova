"""Festivos: monta a lista de dias festivos por regra, conhecida com antecedência.

O QUE FAZ: devolve o conjunto de datas festivas a partir do YAML: feriados nacionais (biblioteca
`holidays`), véspera e dia seguinte do Natal e do Ano Novo, e as datas extras que você escrever.
POR QUE IMPORTA: dias festivos fogem do padrão semanal (ex.: o Natal). Como a lista é definida por
regra, e não olhando o resultado, usá-la nos modelos não é vazamento de dados.
QUEM USA: modelos_ts.py, selecao.py e congelar.py. DE QUEM DEPENDE: config.py.
"""

from __future__ import annotations

import datetime as dt

import holidays

from src.config import CalendarioFestivo


def datas_festivas(cfg: CalendarioFestivo, anos: list[int]) -> frozenset[dt.date]:
    """Conjunto de dias festivos nos `anos` pedidos. Conhecido com antecedência (sem vazamento)."""
    dias: set[dt.date] = set()
    if cfg.feriados_nacionais:
        dias |= set(holidays.country_holidays(cfg.pais, years=anos).keys())
    for mmdd in cfg.entorno_um_dia_de:
        mes, dia = (int(x) for x in mmdd.split("-"))
        for ano in anos:
            centro = dt.date(ano, mes, dia)
            dias |= {centro - dt.timedelta(days=1), centro, centro + dt.timedelta(days=1)}
    dias |= {dt.date.fromisoformat(d) for d in cfg.datas_extras}
    return frozenset(dias)


def anos_cobertos(inicio: dt.date, fim: dt.date, folga_anos: int = 1) -> list[int]:
    return list(range(inicio.year - 1, fim.year + 1 + folga_anos))
