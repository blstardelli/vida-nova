#!/bin/bash
# Traz do repositório o estado atual (dia aberto e dados fechados) para a pasta de trabalho.
set -e
cd /home/claude
R=/home/claude/vida-nova
git -C $R fetch -q --depth=1 origin main && git -C $R checkout -q main && git -C $R reset -q --hard origin/main
cp $R/backup/open_day.json open_day.json
for f in refeicoes diario ff_prato alimentos_dia alimentos_hora; do cp $R/backup/dados/$f.json out/$f.json; done
echo "sincronizado: $(python3 -c "import json;d=json.load(open('open_day.json'));print(d['label'],len(d['entries']),'itens')")"
