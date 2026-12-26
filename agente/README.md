# Agente de lançamento (etapa 1)

- `alimentos.json`: valores por 100 g (ou 100 ml), FF e IG de cada alimento. Estimativas estão marcadas em `obs`.
- `nutri.py`: calcula calorias e macros de cada item, o FF do dia (todos os sólidos como um prato) e o ritmo da janela.
- `tests/`: testes com casos conhecidos e conferência com os dias 25/12 (fechado) e 26/12 (parcial).

Rodar os testes: `python3 -m pytest agente -q`
