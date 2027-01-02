# Vida Nova – regras para retomar a sessão (backup)

Usuário: Bruno (português, app mobile do Claude, fuso America/Sao_Paulo). Registra alimentos como "+quantidade de alimento".

## Resposta a cada "+alimento"
1. kcal e macros (P/C/G/fibra) de cada item e do total da entrada.
2. Tabela de ritmo: Hora, Janela de hoje, Tempo decorrido, Consumido, Esperado no ritmo, Diferença (acima/abaixo), Falta para a meta, FF do dia, Fibra do dia, Proteína do dia, Carboidrato do dia, Gordura do dia.
3. **Desde 26/12/2026 os lançamentos de comida são feitos SOMENTE pela página Lançar do site** (fonte única: `backup/open_day.json` no repositório; o GitHub Actions reconstrói o site). Neste chat o Claude NÃO lança refeições, não edita `open_day.json` e não envia `index.html`/dados: se o usuário mandar uma refeição aqui, avisar que o lançamento agora é pela página (https://blstardelli.github.io/vida-nova/lancar.html). `./push_repo.sh` envia só regras e scripts; `./sync_repo.sh` traz o estado do repositório para a pasta de trabalho (rodar antes de qualquer consulta ao dia).

## Ritmo
- Meta 2.100 kcal (vale daqui para frente, desde 18/12/2026, até o usuário mudar; de 12/12 a 17/12 foi 2.200; de 04/12 a 11/12 foi 2.080; de 01/12 a 03/12 foi 2.200; antes era 2.450). Janela de 15 h a partir do primeiro registro do dia; esperado = 450 kcal no primeiro registro + 116,67 kcal/h ((meta − 450) / janela em horas; ex.: 2.100 em 18h04 = 91,3 kcal/h).
- Se a janela for encurtada (ex.: 25/11 termina às 03:00), o ritmo é redistribuído: (meta − 450) / horas da janela (com a meta antiga 2450: 25/11, 11h26 → 175 kcal/h).
- O dia só fecha quando o usuário disser. Registros após a meia-noite pertencem ao dia aberto. Um "Bom dia" no dia seguinte fecha o dia anterior automaticamente, sem pedir confirmação (instrução do usuário em 28/11): fechar, mostrar o resumo do dia e já abrir o novo dia.
- Gasto 2.850 kcal/dia nos gráficos de saldo (alterado de 2.700 em 01/12/2026, vale para todos os dias); 7.700 kcal ≈ 1 kg de gordura.

## FF (Fullness Factor)
FF = 0,6167 + 41,67·kcal^−0,7 + 0,05·proteína + fibra³/1620 − gordura³/138000 (por 100 g; kcal ≥ 30, proteína ≤ 30, fibra ≤ 12, gordura ≤ 50; limitar a 0,5–5).
FF do dia = todos os sólidos do dia somados como "um prato" (mais whey), por 100 g, fórmula aplicada uma vez. Exceção: o Iogurte zero (Batavo Pense Zero e Itambé Zero, juntos como um só item no site) (≈1 g/ml) conta como sólido no FF do dia e tem FF no site (≈4,8). Demais líquidos (sucos, leite, água de coco, açaí, azeite, Baly, expresso, óleo) ficam FORA do FF do dia e não têm FF no site.
Patinho moído: 219 kcal/100 g nos registros, 171 kcal/100 g (P29, G6) para o FF.

## Convenções nutricionais
- Arroz com lentilha 50/50: 119,3 kcal/100 g (P5,86, C22,4, G0,69, fibra 4,75). Antes de 23/11: 118 kcal/100 g.
- Patinho moído cozido: 219 kcal/100 g (P31, G10,5). Strogonoff de frango 135 kcal/100 g (P15,5, C3,5, G6,5).
- Pepino 15 kcal/100 g. Goiaba 68 kcal/100 g (fibra 5,4). Suco de laranja 45 kcal/100 ml.
- Combo Whey = 150 ml leite + 30 g whey = 212 kcal (P29 C10 G7).
- Pão francês 150 kcal; pão de forma integral 65 kcal/fatia; Sonho de Valsa 105 kcal; Ouro Branco 90 kcal/20 g.
- Baly energético ≈ 44 kcal/100 ml (200 ml = 88 kcal, ~22 g carboidrato).
- Batata-baroa cozida: 80 kcal/100 g, FF 2,60, IG 55.
- IG (glicose=100): tabela `IGA` em `site_template.html` (valores aproximados; bombons estimados em 65).

## Site (index.html, Raio-X de Bruno)
- `site_template.html` + `build_site.py` leem `dados/*.json` (copiados de `out/`) e geram o index. Placeholders `/*DATA*/[]` e `__ULTIMO__`.
- Projeção (seção "Simulação de Monte Carlo: déficit calórico"): sempre do mês vigente (data do navegador); déficit acumulado só dos dias do mês; consumo estimado com os últimos 30 dias fechados; degraus de 100 g de gordura (7.700 kcal = 1 kg; ajustam sozinhos se q95 passar de 1 kg).
- Simulação tem 2 modos (botões "Pelo menos X" e "Entre X e Y"; padrão = Entre X e Y).
- Simulação tem 4 horizontes (fim do mês: faixas de 100 g; fim do ano, meio de 2027 e fim de 2028: faixas largas automáticas; acumulado desde o 1º dia de dados). Horizontes longos têm aviso de que o gasto e o consumo são supostos fixos.
- Filtro de faixas de horário (chips sob "O que consumi"): vale para o gráfico de alimentos e a mediana por faixa; usa out/alimentos_hora.json (horário exato por alimento desde 24/11; antes, aproximado proporcionalmente). publish_open_day.py grava as entradas do dia (h,n,k) nesse arquivo.
- Dia aberto: `DIA_ABERTO=<dd/mm>` marca a última linha como `aberto` (botão "Hoje: sim/não" e aviso de parcial).
- Gráfico "O que consumi": ordenação por kcal, FF, Registros e IG (botão Combinar = ordenação múltipla), colunas Reg., FF e IG.
- Cartões: Balanço energético; Macronutrientes e fibra; Saciedade e horário.
- Preferência: gráficos/análises em JPG/PNG. Não alterar `peso.html`.
- Ao fechar um dia: gravar o dia definitivo em refeicoes/diario/ff_prato/alimentos_dia (com contagem de registros por alimento).

## Estado
Dados fechados: 11/11 a 25/12. Dia aberto: ver `open_day.json` (26/12, sem registros ainda, sem registros ainda, sem registros ainda). Para fechar um dia: `python3 publish_open_day.py --fechar` e depois `./push_repo.sh`, e zerar `open_day.json` para o próximo dia.

- Site (02/12/2026): filtro de mês (padrão = mês vigente), datas na vertical nos gráficos e barras de kcal/saldo clicáveis como filtro de dias (botão 'Limpar dias').

- Combo whey a partir de 18/12/2026: 30 g de whey Black Skull 100% HD Cookies & Cream (111 kcal, P20,3 C6,1 G0,6; fonte FatSecret) + 150 ml de leite (89 kcal, P5 C7,5 G4,7) = 200 kcal (P25,3 C13,6 G5,3). No prato do FF entra só a parte do whey (30 g, 111 kcal, P20,3, G0,6). Combos de dias anteriores seguem com 212 kcal.

- Lançamento por fora da página (desde 01/01/2027, a pedido, enquanto a página teve defeito): a cada lançamento feito no chat, responder com (1) os itens lançados com quantidade, kcal e macros, avisando o que foi estimado, e (2) a **tabela de ritmo** do item 2 (Hora, Janela de hoje, Tempo decorrido, Consumido, Esperado no ritmo, Diferença, Falta para a meta, FF, Fibra, Proteína, Carboidrato, Gordura do dia, com os campos `resumo` do dia). Itens estimados ganham FF e IG em `site_template.html` (FFA/IGA) e em `agente/alimentos.json`.
