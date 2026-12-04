/**
 * Editais curados: presets de estudo com as categorias oficiais da prova.
 *
 * Diferente dos "concursos" derivados do catálogo (banca|órgão, dezenas de
 * combinações), um edital é uma lista fechada escrita à mão a partir do
 * edital publicado. Selecionar um edital:
 *
 *  - restringe o catálogo às questões da banca/órgão do edital;
 *  - expõe as categorias da prova (os blocos do quadro de questões) como
 *    filtro, com a contagem de cada uma.
 *
 * A classificação é por disciplina do catálogo: `regras` mapeia a disciplina
 * original para a categoria do edital. Disciplina sem regra → `null`
 * (a questão continua no edital, mas fora das categorias).
 */

/** IBGE – Recenseador, edital nº 03/2026 (Cesgranrio), prova 31/01/2027. */
const REGRAS_IBGE_RECRUTADOR = {
  'Língua Portuguesa': 'Língua Portuguesa',
  // O quadro do edital cobra Matemática; as questões de Raciocínio Lógico do
  // catálogo (aritmética, geometria, proporção, porcentagem, álgebra) são o
  // material mais próximo existente.
  'Raciocínio Lógico': 'Matemática',
  'Conhecimentos Específicos': 'Conhecimentos Técnicos',
  'Conhecimentos Gerais': 'Conhecimentos Técnicos',
  'Atualidades': 'Conhecimentos Técnicos'
};

function definirEdital({ id, nome, banca, orgao, categorias, regras }) {
  return {
    id,
    nome,
    banca,
    orgao,
    categorias,
    /** A questão pertence ao recorte banca+órgão deste edital? */
    pertence: (q) => q.banca === banca && q.orgao === orgao,
    /** Categoria do edital para a questão, ou `null` se não classificar. */
    categoriaDe: (q) =>
      q.banca === banca && q.orgao === orgao ? (regras[q.disciplina] ?? null) : null
  };
}

/** Lista fechada de editais disponíveis no app. */
export const EDITAIS = [
  definirEdital({
    id: 'ibge-recenseador-03-2026',
    nome: 'IBGE – Recenseador (03/2026)',
    banca: 'CESGRANRIO',
    orgao: 'IBGE',
    // Ordem do quadro de questões do edital.
    categorias: ['Língua Portuguesa', 'Matemática', 'Conhecimentos Técnicos'],
    regras: REGRAS_IBGE_RECRUTADOR
  })
];

/** Edital pelo id, ou `null` (id salvo em versão antiga, edital removido...). */
export function buscarEdital(id) {
  if (!id) return null;
  return EDITAIS.find((e) => e.id === id) || null;
}

/**
 * Contagem de questões por categoria do edital, na ordem do quadro do
 * edital. Categoria sem questão aparece com zero.
 */
export function categoriasComContagem(questoes, edital) {
  const contagem = new Map(edital.categorias.map((nome) => [nome, 0]));
  for (const q of questoes) {
    const categoria = edital.categoriaDe(q);
    if (categoria && contagem.has(categoria)) {
      contagem.set(categoria, contagem.get(categoria) + 1);
    }
  }
  return edital.categorias.map((nome) => ({ nome, total: contagem.get(nome) }));
}

/**
 * Contagens por valor dentro do recorte do edital — alimenta os dropdowns
 * escopados (assunto, cargo, ano) e as categorias com "(410)" ao lado.
 * Ano vem como string para casar com os filtros.
 */
export function contagensDoEdital(questoes, edital) {
  const contagens = {
    categoria: Object.fromEntries(edital.categorias.map((nome) => [nome, 0])),
    assunto: {},
    cargo: {},
    ano: {}
  };

  for (const q of questoes) {
    if (!edital.pertence(q)) continue;

    const categoria = edital.categoriaDe(q);
    if (categoria && categoria in contagens.categoria) {
      contagens.categoria[categoria] += 1;
    }
    for (const campo of ['assunto', 'cargo']) {
      const valor = q[campo];
      if (valor) contagens[campo][valor] = (contagens[campo][valor] || 0) + 1;
    }
    if (q.ano) {
      const ano = String(q.ano);
      contagens.ano[ano] = (contagens.ano[ano] || 0) + 1;
    }
  }

  return contagens;
}
