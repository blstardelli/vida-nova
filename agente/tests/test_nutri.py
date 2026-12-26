import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nutri  # noqa: E402

T = nutri.carregar_tabela()


def k(nome, qtd, un="g"):
    return nutri.item(T, nome, qtd, un)["k"]


@pytest.mark.parametrize(
    "nome,qtd,un,esperado",
    [
        ("Ovos", 3, "un", 215),
        ("Ovos", 2, "un", 143),
        ("Pão francês", 1, "un", 150),
        ("Iogurte zero", 300, "ml", 84),
        ("Iogurte zero", 400, "ml", 112),
        ("Queijo canastra", 62, "g", 229),
        ("Biscoito cream cracker", 5, "un", 108),
        ("Biscoito cream cracker", 4, "un", 86),
        ("Biscoito de polvilho", 25, "g", 208),
        ("Castanha de caju", 25, "g", 138),
        ("Morango", 150, "g", 48),
        ("Arroz branco", 120, "g", 154),
        ("Goiaba", 255, "g", 173),
        ("Pão de queijo", 1, "un", 254),
        ("Sonho de Valsa", 3, "un", 315),
        ("Whey + leite", 1, "un", 200),
        ("Azeite", 20, "g", 176),
        ("Vinho tinto", 450, "ml", 383),
    ],
)
def test_calorias_conhecidas(nome, qtd, un, esperado):
    assert abs(k(nome, qtd, un) - esperado) <= 1


def test_nome_ignora_acento_e_caixa():
    assert nutri.achar(T, "pao frances") == "Pão francês"
    with pytest.raises(KeyError):
        nutri.achar(T, "alimento inexistente")


def test_unidade_sem_peso_da_erro():
    with pytest.raises(ValueError):
        nutri.item(T, "Arroz branco", 2, "un")


def test_liquido_fica_fora_do_prato():
    assert "prato" not in nutri.item(T, "Azeite", 10)
    assert "prato" not in nutri.item(T, "Vinho tinto", 150, "ml")
    assert "prato" in nutri.item(T, "Iogurte zero", 300, "ml")


def test_combo_whey_so_whey_no_prato():
    r = nutri.item(T, "Whey + leite", 1, "un")
    assert r["prato"]["gramas"] == 30 and r["prato"]["k"] == 111


def test_ff_formula_valor_conhecido():
    # prato de 26/12 às 18:08 (1.908 g): FF 2,90
    assert nutri.ff_formula(1353, 67.8, 38.6, 15.3, 1908) == 2.90


def test_ff_limites():
    assert nutri.ff_formula(10, 0, 0, 0, 1000) <= 5.0
    assert nutri.ff_formula(5000, 0, 400, 0, 100) >= 0.5


def test_ritmo_padrao_15h():
    r = nutri.ritmo("09:03", "00:03", "14:28")
    assert r["kcal_h"] == 110.0 and r["esperado"] == 1046


def test_ritmo_janela_curta_e_apos_o_fim():
    assert nutri.ritmo("09:45", "04:00", "09:46")["kcal_h"] == 90.4
    assert nutri.ritmo("13:10", "00:00", "22:06")["esperado"] == 1811
    assert nutri.ritmo("09:03", "00:03", "00:37")["esperado"] == 2100


DIA_26 = [
    ("Sonho de Valsa", 2, "un"), ("Iogurte zero", 300, "ml"), ("Morango", 150, "g"),
    ("Biscoito de maizena", 10, "g"), ("Frango à milanesa", 125, "g"), ("Batata inglesa", 213, "g"),
    ("Arroz cremoso", 120, "g"), ("Iogurte zero", 600, "ml"), ("Morango", 350, "g"),
]

DIA_25 = [
    ("Pão de queijo", 80, "g"), ("Mini pão recheado com frios", 2, "un"), ("Torta floresta negra", 120, "g"),
    ("Mini churros", 1, "un"), ("Suco de laranja", 350, "ml"), ("Alcatra", 180, "g"),
    ("Cuscuz marroquino", 30, "g"), ("Tomate", 20, "g"), ("BK Chicken", 10, "un"),
    ("Frango grelhado", 138, "g"), ("Cebola", 32, "g"), ("Tomate", 90, "g"),
    ("Arroz branco", 150, "g"), ("Feijão preto", 115, "g"), ("Sonho de Valsa", 3, "un"),
]


def _dia(lista):
    return [nutri.item(T, n, q, u) for n, q, u in lista]


def test_paridade_dia_26_parcial():
    e = _dia(DIA_26)
    assert abs(nutri.total(e)["k"] - 1353) <= 5
    assert abs(nutri.ff_dia(e) - 2.90) <= 0.05


def test_paridade_dia_25_fechado():
    e = _dia(DIA_25)
    assert abs(nutri.total(e)["k"] - 2953) <= 10
    assert abs(nutri.ff_dia(e) - 2.21) <= 0.08
