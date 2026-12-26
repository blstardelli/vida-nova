import test from 'node:test';
import assert from 'node:assert/strict';
import tabelaJson from '../agente/alimentos.json' with { type: 'json' };
import cfg from '../agente/config.json' with { type: 'json' };
import { calcItem, ffFormula, ffDia, total, ritmo } from '../netlify/functions/lib/nutri.mjs';
import { adicionar, corrigir, remover, resumo, agoraSP } from '../netlify/functions/lib/dia.mjs';

const T = tabelaJson.alimentos;
const k = (n, q, u = 'g') => calcItem(T, n, q, u).k;

test('calorias conhecidas (mesmos casos do Python)', () => {
  const casos = [['Ovos', 3, 'un', 215], ['Ovos', 2, 'un', 143], ['Pão francês', 1, 'un', 150], ['Iogurte zero', 300, 'ml', 84],
    ['Queijo canastra', 62, 'g', 229], ['Biscoito cream cracker', 5, 'un', 108], ['Biscoito de polvilho', 25, 'g', 208],
    ['Arroz branco', 120, 'g', 154], ['Goiaba', 255, 'g', 173], ['Pão de queijo', 1, 'un', 254], ['Sonho de Valsa', 3, 'un', 315],
    ['Whey + leite', 1, 'un', 200], ['Azeite', 20, 'g', 176], ['Vinho tinto', 450, 'ml', 383]];
  for (const [n, q, u, e] of casos) assert.ok(Math.abs(k(n, q, u) - e) <= 1, `${n}: ${k(n, q, u)} != ${e}`);
});

test('FF conhecido e limites', () => {
  assert.equal(ffFormula(1353, 67.8, 38.6, 15.3, 1908), 2.9);
  assert.ok(ffFormula(10, 0, 0, 0, 1000) <= 5);
  assert.ok(ffFormula(5000, 0, 400, 0, 100) >= 0.5);
});

test('dia 26/12 bate com o Python', () => {
  const lista = [['Sonho de Valsa', 2, 'un'], ['Iogurte zero', 300, 'ml'], ['Morango', 150, 'g'], ['Biscoito de maizena', 10, 'g'],
    ['Frango à milanesa', 125, 'g'], ['Batata inglesa', 213, 'g'], ['Arroz cremoso', 120, 'g'], ['Iogurte zero', 600, 'ml'], ['Morango', 350, 'g']];
  const e = lista.map(([n, q, u]) => calcItem(T, n, q, u));
  assert.ok(Math.abs(total(e).k - 1353) <= 5);
  assert.ok(Math.abs(ffDia(e) - 2.9) <= 0.05);
});

test('ritmo', () => {
  assert.equal(ritmo('09:03', '00:03', '14:28').esperado, 1046);
  assert.equal(ritmo('09:45', '04:00', '09:46').kcal_h, 90.4);
  assert.equal(ritmo('09:03', '00:03', '00:37').esperado, 2100);
});

test('dia: adicionar, corrigir, remover e resumo', () => {
  const dia = { dia: '2026-12-27', label: '27/12', ff: null, entries: [] };
  const agora = { data: '2026-12-27', hora: 9, min: 0, hhmm: '09:00' };
  adicionar(dia, [calcItem(T, 'Arroz branco', 100), calcItem(T, 'Frango grelhado', 100)], agora, cfg);
  assert.equal(dia.inicio, '09:00');
  assert.equal(dia.janela_fim, '00:00');
  assert.equal(dia.ritmo_kcal_h, 110);
  assert.equal(total(dia.entries).k, 293);
  corrigir(dia, 1, 150, T);
  assert.equal(dia.entries[0].k, 192);
  remover(dia, 2);
  assert.equal(dia.entries.length, 1);
  const r = resumo(dia, { ...agora, hhmm: '09:00' }, cfg);
  assert.equal(r.esperado, 450);
  assert.throws(() => remover(dia, 9));
});

test('madrugada continua no dia aberto (hora 24+)', () => {
  const dia = { dia: '2026-12-27', label: '27/12', ff: null, entries: [], inicio: '09:00', janela_fim: '00:00', ritmo_kcal_h: 110 };
  adicionar(dia, [calcItem(T, 'Tomate', 50)], { data: '2026-12-28', hora: 0, min: 40, hhmm: '00:40' }, cfg);
  assert.equal(dia.entries[0].h, 24);
});

test('horário de São Paulo', () => {
  const r = agoraSP(new Date('2026-12-26T21:45:00Z'));
  assert.equal(r.hhmm, '18:45');
  assert.equal(r.data, '2026-12-26');
});
