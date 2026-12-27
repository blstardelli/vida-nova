"""Pacote `src`: o código do estudo de séries temporais do Vida Nova.

O QUE FAZ: reúne, em arquivos pequenos, cada etapa do estudo (dados, divisão, modelos,
backtesting, seleção, previsões congeladas). Este arquivo fica vazio de propósito: ele só
avisa ao Python que a pasta `src` é um pacote, para que `python -m src.pipeline` funcione.
POR QUE IMPORTA: sem ele, os imports `from src.dados import ...` não funcionariam.
O mapa completo de quem chama quem está no README.md (seção 3).
"""
