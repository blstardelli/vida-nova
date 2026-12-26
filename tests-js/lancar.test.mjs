import test from 'node:test';
import assert from 'node:assert/strict';
import { processar } from '../netlify/functions/lancar.mjs';

const b64 = (o) => Buffer.from(typeof o === 'string' ? o : JSON.stringify(o), 'utf8').toString('base64');
const ENV = { CHAT_PASSWORD: 'segredo', GITHUB_TOKEN: 'ghp_teste', ANTHROPIC_API_KEY: 'sk-teste' };
const AGORA = { data: '2026-12-27', hora: 9, min: 5, hhmm: '09:05' };

function fabricar({ dia, flag = false, roteiro }) {
  const gravacoes = [];
  let i = 0;
  const fetchImpl = async (url, opts = {}) => {
    const u = String(url);
    if (u.includes('api.anthropic.com')) {
      const corpo = JSON.parse(opts.body);
      assert.equal(corpo.model, 'claude-haiku-5-5');
      assert.ok(!JSON.stringify(corpo).includes('sk-teste'));
      return { ok: true, status: 200, json: async () => roteiro[i++] };
    }
    if (u.includes('/contents/') && (opts.method ?? 'GET') === 'GET') {
      if (u.includes('fechar.flag')) return flag ? { ok: true, status: 200, json: async () => ({ sha: 'f', content: b64('x') }) } : { ok: false, status: 404 };
      if (u.includes('open_day.json')) return { ok: true, status: 200, json: async () => ({ sha: 's1', content: b64(dia) }) };
      if (u.includes('diario.json')) return { ok: true, status: 200, json: async () => ({ sha: 'd', content: b64([{ dia: '2026-12-26', kcal: 2000 }]) }) };
    }
    if (opts.method === 'PUT') {
      const c = JSON.parse(opts.body);
      gravacoes.push({ url: u, ...c, texto: Buffer.from(c.content, 'base64').toString('utf8') });
      return { ok: true, status: 200, json: async () => ({}) };
    }
    throw new Error(`chamada inesperada: ${u}`);
  };
  return { fetchImpl, gravacoes };
}

const diaVazio = () => ({ dia: '2026-12-27', label: '27/12', ff: null, entries: [] });

test('senha errada não chama ninguém', async () => {
  const f = async () => { throw new Error('não devia chamar'); };
  const r = await processar({ body: { senha: 'x', mensagem: 'arroz' }, env: ENV, fetchImpl: f, agora: AGORA });
  assert.equal(r.status, 401);
});

test('mensagem longa é recusada', async () => {
  const r = await processar({ body: { senha: 'segredo', mensagem: 'a'.repeat(601) }, env: ENV, fetchImpl: async () => { throw new Error('x'); }, agora: AGORA });
  assert.equal(r.status, 400);
});

test('lançar: o modelo escolhe a ferramenta, o código calcula e grava', async () => {
  const roteiro = [
    { stop_reason: 'tool_use', content: [{ type: 'tool_use', id: 't1', name: 'lancar', input: { itens: [{ nome: 'arroz branco', qtd: 120, un: 'g' }, { nome: 'Ovos', qtd: 3, un: 'un' }] } }] },
    { stop_reason: 'end_turn', content: [{ type: 'text', text: 'Lancei arroz e ovos.' }] },
  ];
  const { fetchImpl, gravacoes } = fabricar({ dia: diaVazio(), roteiro });
  const r = await processar({ body: { senha: 'segredo', mensagem: '120g de arroz e 3 ovos' }, env: ENV, fetchImpl, agora: AGORA });
  assert.equal(r.status, 200);
  assert.equal(r.json.texto, 'Lancei arroz e ovos.');
  assert.equal(r.json.resumo.consumido, 154 + 215);
  assert.equal(gravacoes.length, 1);
  const salvo = JSON.parse(gravacoes[0].texto);
  assert.equal(salvo.entries.length, 2);
  assert.equal(salvo.inicio, '09:05');
  assert.equal(gravacoes[0].sha, 's1');
});

test('alimento fora da tabela vira estimativa marcada', async () => {
  const roteiro = [
    { stop_reason: 'tool_use', content: [{ type: 'tool_use', id: 't1', name: 'lancar', input: { itens: [{ nome: 'Pastel de queijo', qtd: 1, un: 'un', por100: { kcal: 300, p: 8, c: 30, g: 16, f: 1, unidade_g: 100 } }] } }] },
    { stop_reason: 'end_turn', content: [{ type: 'text', text: 'Estimei o pastel.' }] },
  ];
  const { fetchImpl, gravacoes } = fabricar({ dia: diaVazio(), roteiro });
  const r = await processar({ body: { senha: 'segredo', mensagem: '1 pastel de queijo' }, env: ENV, fetchImpl, agora: AGORA });
  assert.equal(r.json.resumo.consumido, 300);
  assert.equal(JSON.parse(gravacoes[0].texto).entries[0].est, true);
});

test('ferramenta com erro volta para o modelo e nada é gravado', async () => {
  const roteiro = [
    { stop_reason: 'tool_use', content: [{ type: 'tool_use', id: 't1', name: 'remover', input: { indice: 5 } }] },
    { stop_reason: 'end_turn', content: [{ type: 'text', text: 'Esse item não existe.' }] },
  ];
  const { fetchImpl, gravacoes } = fabricar({ dia: diaVazio(), roteiro });
  const r = await processar({ body: { senha: 'segredo', mensagem: 'tira o item 5' }, env: ENV, fetchImpl, agora: AGORA });
  assert.equal(r.status, 200);
  assert.equal(gravacoes.length, 0);
});

test('Bom dia: grava o dia e pede o fechamento', async () => {
  const dia = { ...diaVazio(), inicio: '09:00', janela_fim: '00:00', ritmo_kcal_h: 110, ff: 2, entries: [{ h: 9, n: 'Arroz branco', q: 100, u: 'g', k: 2100, p: 0, c: 0, g: 0, f: 0, pr: null }] };
  const roteiro = [
    { stop_reason: 'tool_use', content: [{ type: 'tool_use', id: 't1', name: 'fechar_dia', input: {} }] },
    { stop_reason: 'end_turn', content: [{ type: 'text', text: 'Bom dia!' }] },
  ];
  const { fetchImpl, gravacoes } = fabricar({ dia, roteiro });
  const r = await processar({ body: { senha: 'segredo', mensagem: 'Bom dia' }, env: ENV, fetchImpl, agora: AGORA });
  assert.equal(r.json.fechado.kcal, 2100);
  assert.equal(r.json.fechado.saldo, 750);
  assert.equal(gravacoes.length, 1);
  assert.ok(gravacoes[0].url.includes('fechar.flag'));
});

test('dia antigo aberto: pergunta qual dia usar', async () => {
  const { fetchImpl } = fabricar({ dia: { ...diaVazio(), dia: '2026-12-25', label: '25/12' }, roteiro: [] });
  const r = await processar({ body: { senha: 'segredo', mensagem: 'arroz 100g' }, env: ENV, fetchImpl, agora: AGORA });
  assert.equal(r.json.escolha_dia, true);
});

test('fechamento em andamento bloqueia lançamentos', async () => {
  const { fetchImpl } = fabricar({ dia: diaVazio(), flag: true, roteiro: [] });
  const r = await processar({ body: { senha: 'segredo', mensagem: 'arroz' }, env: ENV, fetchImpl, agora: AGORA });
  assert.equal(r.status, 409);
});
