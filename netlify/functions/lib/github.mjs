// Leitura e escrita de arquivos do repositório pela API de conteúdo do GitHub.
export function criarGitHub({ token, repo = 'blstardelli/vida-nova', branch = 'main', fetchImpl = fetch }) {
  const base = `https://api.github.com/repos/${repo}/contents`;
  const h = {
    Authorization: `Bearer ${token}`,
    Accept: 'application/vnd.github+json',
    'User-Agent': 'vida-nova-chat',
    'X-GitHub-Api-Version': '2022-11-28',
  };

  async function ler(path) {
    const r = await fetchImpl(`${base}/${path}?ref=${encodeURIComponent(branch)}`, { headers: h });
    if (r.status === 404) return null;
    if (!r.ok) throw new Error(`GitHub leitura falhou (${r.status})`);
    const j = await r.json();
    return { sha: j.sha, texto: Buffer.from(j.content, 'base64').toString('utf8') };
  }

  async function gravar(path, texto, mensagem, sha) {
    const corpo = { message: mensagem, content: Buffer.from(texto, 'utf8').toString('base64'), branch };
    if (sha) corpo.sha = sha;
    const r = await fetchImpl(`${base}/${path}`, { method: 'PUT', headers: { ...h, 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) });
    if (r.status === 409 || r.status === 422) throw Object.assign(new Error('conflito ao gravar'), { conflito: true });
    if (!r.ok) throw new Error(`GitHub gravação falhou (${r.status})`);
    return r.json();
  }

  return { ler, gravar };
}
