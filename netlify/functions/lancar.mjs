import { createHash, timingSafeEqual } from 'node:crypto';
import tabelaJson from '../../agente/alimentos.json' with { type: 'json' };
import cfg from '../../agente/config.json' with { type: 'json' };
import { criarGitHub } from './lib/github.mjs';
import { agoraSP, diasEntre, resumo, listar } from './lib/dia.mjs';
import { montarSistema, rodarAgente } from './lib/agente.mjs';
import { total } from './lib/nutri.mjs';

const tabela = tabelaJson.alimentos;
const hash = (s) => createHash('sha256').update(String(s)).digest();
const senhaOk = (a, b) => !!b && timingSafeEqual(hash(a), hash(b));
const MAX_MSG = 600;

async function acumulado(gh, dia, t) {
  const arq = await gh.ler('backup/dados/diario.json');
  const lista = arq ? JSON.parse(arq.texto) : [];
  const soma = lista.filter((x) => x.dia >= '2026-11-11' && x.dia !== dia.dia).reduce((a, x) => a + (cfg.gasto_kcal - x.kcal), 0) + (cfg.gasto_kcal - t.k);
  return { kcal: soma, kg: Math.round((soma / cfg.kcal_por_kg) * 100) / 100 };
}

export async function processar({ body, env, fetchImpl = fetch, agora = agoraSP(new Date(), cfg.fuso) }) {
  if (!senhaOk(body?.senha ?? '', env.CHAT_PASSWORD)) return { status: 401, json: { texto: 'Senha incorreta.' } };
  const msg = typeof body.mensagem === 'string' ? body.mensagem.trim() : '';
  if (!msg || msg.length > MAX_MSG) return { status: 400, json: { texto: `Escreva uma mensagem de até ${MAX_MSG} caracteres.` } };

  const gh = criarGitHub({ token: env.GITHUB_TOKEN, branch: env.GITHUB_BRANCH || 'main', fetchImpl });
  if (await gh.ler('backup/fechar.flag')) {
    return { status: 409, json: { texto: 'Estou fechando o dia anterior. Aguarde cerca de 1 minuto e envie de novo.' } };
  }
  const arq = await gh.ler('backup/open_day.json');
  if (!arq) return { status: 500, json: { texto: 'Não encontrei o dia aberto.' } };
  const dia = JSON.parse(arq.texto);

  const atrasado = diasEntre(dia.dia, agora.data) >= 1 && agora.hora >= 5;
  if (atrasado && body.escolha !== 'manter') {
    if (body.escolha === 'fechar') {
      await gh.gravar('backup/fechar.flag', `${new Date().toISOString()}\n`, `Pedido de fechamento do dia ${dia.label}`);
      return { status: 200, json: { texto: `Fechando o ${dia.label}. Em cerca de 1 minuto, envie o lançamento de novo.`, fechando: true } };
    }
    return { status: 200, json: { escolha_dia: true, texto: `O dia ${dia.label} ainda está aberto. Quer fechá-lo e lançar no dia de hoje, ou lançar nele mesmo?`, opcoes: [{ id: 'fechar', rotulo: `Fechar ${dia.label}` }, { id: 'manter', rotulo: `Lançar em ${dia.label}` }] } };
  }

  const estado = { dia, tabela, agora, cfg, mudou: false, fechar: false };
  const sistema = montarSistema(tabela, dia, `Agora: ${agora.hhmm}. Janela: ${dia.inicio ?? 'ainda não começou'} → ${dia.janela_fim ?? '-'}.`);
  const texto = await rodarAgente({ apiKey: env.ANTHROPIC_API_KEY, fetchImpl, mensagem: msg, estado, sistema });

  if (estado.mudou) {
    await gh.gravar('backup/open_day.json', `${JSON.stringify(dia, null, 1)}\n`, `${dia.label}: lançamento pelo chat`, arq.sha);
  }
  const t = total(dia.entries);
  const saida = { texto, itens: listar(dia), resumo: resumo(dia, agora, cfg) };
  if (estado.fechar) {
    await gh.gravar('backup/fechar.flag', `${new Date().toISOString()}\n`, `Pedido de fechamento do dia ${dia.label}`);
    saida.fechado = { label: dia.label, kcal: t.k, vs_meta: t.k - cfg.meta_kcal, saldo: cfg.gasto_kcal - t.k, p: t.p, c: t.c, g: t.g, fibra: t.f, ff: dia.ff, acumulado: await acumulado(gh, dia, t) };
  }
  return { status: 200, json: saida };
}

export default async (req) => {
  const origem = process.env.ALLOWED_ORIGIN || 'https://blstardelli.github.io';
  const cors = { 'Access-Control-Allow-Origin': origem, 'Access-Control-Allow-Headers': 'content-type', 'Access-Control-Allow-Methods': 'POST, OPTIONS', Vary: 'Origin' };
  if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: cors });
  if (req.method !== 'POST') return new Response('Método não permitido', { status: 405, headers: cors });
  let body;
  try { body = await req.json(); } catch { return Response.json({ texto: 'Pedido inválido.' }, { status: 400, headers: cors }); }
  try {
    const r = await processar({ body, env: process.env });
    return Response.json(r.json, { status: r.status, headers: cors });
  } catch (err) {
    console.error('erro no chat', err.message);
    return Response.json({ texto: 'Algo deu errado. Tente de novo em instantes.' }, { status: 500, headers: cors });
  }
};
