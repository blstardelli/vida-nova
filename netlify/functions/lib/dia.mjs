// Operações sobre o dia aberto (backup/open_day.json). Funções puras, sem rede.
import { calcItem, calcEstimado, recalcular, ffDia, total, ritmo } from './nutri.mjs';

export function agoraSP(data = new Date(), fuso = 'America/Sao_Paulo') {
  const p = Object.fromEntries(
    new Intl.DateTimeFormat('en-CA', { timeZone: fuso, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' })
      .formatToParts(data).map((x) => [x.type, x.value]),
  );
  return { data: `${p.year}-${p.month}-${p.day}`, hora: Number(p.hour), min: Number(p.minute), hhmm: `${p.hour}:${p.minute}` };
}

export const diasEntre = (a, b) => Math.round((Date.parse(b) - Date.parse(a)) / 86400000);

function somarHoras(hhmm, h) {
  const [hh, mm] = hhmm.split(':').map(Number);
  const t = (((hh * 60 + mm + Math.round(h * 60)) % 1440) + 1440) % 1440;
  return `${String(Math.floor(t / 60)).padStart(2, '0')}:${String(t % 60).padStart(2, '0')}`;
}

export function recalcDia(dia) {
  dia.ff = ffDia(dia.entries);
  return dia;
}

export function ajustarJanela(dia, fim, cfg) {
  dia.janela_fim = fim;
  let dur = (Number(fim.slice(0, 2)) * 60 + Number(fim.slice(3))) - (Number(dia.inicio.slice(0, 2)) * 60 + Number(dia.inicio.slice(3)));
  if (dur <= 0) dur += 1440;
  dia.ritmo_kcal_h = Math.round(((cfg.meta_kcal - cfg.base_kcal) / (dur / 60)) * 10) / 10;
  return dia;
}

export function adicionar(dia, itens, agora, cfg) {
  const desloc = 24 * Math.max(0, diasEntre(dia.dia, agora.data));
  const novos = itens.map((it) => ({ h: agora.hora + desloc, ...it }));
  if (!dia.entries.length) {
    dia.inicio = agora.hhmm;
    ajustarJanela(dia, somarHoras(agora.hhmm, cfg.janela_horas), cfg);
  }
  dia.entries.push(...novos);
  return recalcDia(dia);
}

const idx = (dia, i) => {
  const k = Number(i) - 1;
  if (!Number.isInteger(k) || k < 0 || k >= dia.entries.length) throw new Error(`não existe o item ${i}`);
  return k;
};

export function corrigir(dia, i, qtd, tabela) {
  const k = idx(dia, i);
  const antigo = dia.entries[k];
  dia.entries[k] = { h: antigo.h, ...recalcular(tabela, antigo, qtd) };
  return recalcDia(dia);
}

export function remover(dia, i) {
  dia.entries.splice(idx(dia, i), 1);
  return recalcDia(dia);
}

export function resumo(dia, agora, cfg) {
  const t = total(dia.entries);
  const base = { consumido: t.k, p: t.p, c: t.c, g: t.g, fibra: t.f, ff: dia.ff, meta: cfg.meta_kcal };
  if (!dia.inicio) return { ...base, esperado: cfg.base_kcal, diferenca: t.k - cfg.base_kcal, falta: cfg.meta_kcal - t.k };
  const r = ritmo(dia.inicio, dia.janela_fim, agora.hhmm, cfg.meta_kcal, cfg.base_kcal);
  return { ...base, janela: `${dia.inicio} → ${dia.janela_fim}`, decorrido_h: r.decorrido_h, esperado: r.esperado, diferenca: t.k - r.esperado, falta: cfg.meta_kcal - t.k };
}

export function listar(dia) {
  return dia.entries.map((e, i) => `${i + 1}. ${e.n} ${e.q ?? ''}${e.u ?? ''} = ${e.k} kcal${e.est ? ' (estimado)' : ''}`).join('\n') || '(nenhum item ainda)';
}

export { calcItem, calcEstimado };
