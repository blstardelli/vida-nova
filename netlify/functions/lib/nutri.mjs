// Cálculo nutricional (espelha agente/nutri.py; os testes usam os mesmos casos).
export const CAMPOS = ['k', 'p', 'c', 'g', 'f'];

const norm = (s) => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().trim();
const r1 = (x) => Math.round(x * 10) / 10;

export function achar(tabela, nome) {
  const alvo = norm(nome);
  const n = Object.keys(tabela).find((k) => norm(k) === alvo);
  if (!n) throw new Error(`alimento fora da tabela: ${nome}`);
  return n;
}

function montar(n, q, u, gramas, por100, liquido) {
  const f = gramas / 100;
  const r = { n, q, u, k: Math.round(por100.kcal * f), p: r1(por100.p * f), c: r1(por100.c * f), g: r1(por100.g * f), f: r1(por100.f * f), pr: null };
  if (!liquido) r.pr = [gramas, r.k, r.p, r.g, r.f];
  return r;
}

export function calcItem(tabela, nome, qtd, un = 'g') {
  const n = achar(tabela, nome);
  const a = tabela[n];
  if (a.combo) {
    const m = un === 'un' ? qtd : 1;
    const pr = a.prato;
    return { n, q: qtd, u: un, k: Math.round(a.kcal * m), p: r1(a.p * m), c: r1(a.c * m), g: r1(a.g * m), f: r1(a.f * m),
      pr: [pr.gramas * m, Math.round(pr.kcal * m), r1(pr.p * m), r1(pr.g * m), r1(pr.f * m)] };
  }
  let gramas;
  if (un === 'un') {
    if (!a.unidade_g) throw new Error(`${n} não tem peso por unidade; informe em gramas`);
    gramas = qtd * a.unidade_g;
  } else if (un === 'g' || un === 'ml') gramas = qtd;
  else throw new Error(`unidade inválida: ${un}`);
  return montar(n, qtd, un, gramas, a, !!a.liquido);
}

// Alimento fora da tabela: o modelo estima os valores por 100 g/ml e o lançamento fica marcado como estimado.
export function calcEstimado(nome, qtd, un, por100) {
  let gramas = qtd;
  if (un === 'un') {
    if (!por100.unidade_g) throw new Error('informe unidade_g para lançar por unidade');
    gramas = qtd * por100.unidade_g;
  }
  const r = montar(nome, qtd, un, gramas, por100, !!por100.liquido);
  return { ...r, est: true, por100 };
}

export function recalcular(tabela, e, qtd) {
  if (e.est) return { ...calcEstimado(e.n, qtd, e.u, e.por100) };
  return calcItem(tabela, e.n, qtd, e.u);
}

export function ffFormula(kcal, prot, gord, fibra, gramas) {
  if (gramas <= 0) return 0;
  const k = (kcal / gramas) * 100, p = (prot / gramas) * 100, g = (gord / gramas) * 100, f = (fibra / gramas) * 100;
  const ff = 0.6167 + 41.67 * k ** -0.7 + 0.05 * p + f ** 3 / 1620 - g ** 3 / 138000;
  return Math.round(Math.max(0.5, Math.min(5, ff)) * 100) / 100;
}

export function ffDia(entradas) {
  const pr = entradas.filter((e) => e.pr).map((e) => e.pr);
  if (!pr.length) return null;
  const s = (i) => pr.reduce((a, x) => a + x[i], 0);
  return ffFormula(s(1), s(2), s(3), s(4), s(0));
}

export function total(entradas) {
  const o = {};
  for (const c of CAMPOS) o[c] = r1(entradas.reduce((a, e) => a + e[c], 0));
  o.k = Math.round(entradas.reduce((a, e) => a + e.k, 0));
  return o;
}

const horas = (hhmm) => {
  const [h, m] = hhmm.split(':').map(Number);
  return h + m / 60;
};

export function ritmo(inicio, janelaFim, agora, meta = 2100, base = 450) {
  const i = horas(inicio);
  let fim = horas(janelaFim);
  if (fim <= i) fim += 24;
  let ag = horas(agora);
  if (ag < i) ag += 24;
  const dur = fim - i;
  const kcalH = (meta - base) / dur;
  const decorrido = Math.min(Math.max(ag - i, 0), dur);
  const esperado = ag >= fim ? meta : base + kcalH * decorrido;
  return { kcal_h: r1(kcalH), decorrido_h: decorrido, esperado: Math.round(esperado) };
}
