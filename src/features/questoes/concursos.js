/**
 * Agrupamento do catálogo por concurso.
 *
 * "Concurso" aqui é a dupla banca + órgão (CESGRANRIO|IBGE, por exemplo).
 * Selecionar um concurso funciona como um preset do edital: aplica banca e
 * órgão de uma vez e permite escopar os demais dropdowns (disciplina,
 * assunto, cargo, ano) só às categorias que existem naquele concurso,
 * com contagem de questões.
 *
 * Tudo é derivado do próprio catálogo — nenhuma lista manual para manter.
 */

/** Identificador estável do concurso de uma questão. */
export function idDoConcurso(questao) {
  return `${questao.banca ?? ''}|${questao.orgao ?? ''}`;
}

/**
 * Lista de concursos presentes no catálogo, ordenada pelo rótulo em pt-BR.
 * Cada item traz os valores existentes de ano/cargo/disciplina dentro dele.
 */
export function listarConcursos(questoes) {
  const mapa = new Map();

  for (const q of questoes) {
    const id = idDoConcurso(q);
    let c = mapa.get(id);
    if (!c) {
      c = {
        id,
        banca: q.banca || '',
        orgao: q.orgao || '',
        rotulo: '',
        anos: new Set(),
        cargos: new Set(),
        disciplinas: new Set(),
        total: 0
      };
      mapa.set(id, c);
    }
    c.total += 1;
    if (q.ano) c.anos.add(String(q.ano));
    if (q.cargo) c.cargos.add(q.cargo);
    if (q.disciplina) c.disciplinas.add(q.disciplina);
  }

  const lista = Array.from(mapa.values()).map((c) => ({
    ...c,
    anos: Array.from(c.anos).sort((a, b) => b - a),
    cargos: Array.from(c.cargos).sort((a, b) => a.localeCompare(b, 'pt-BR')),
    disciplinas: Array.from(c.disciplinas).sort((a, b) => a.localeCompare(b, 'pt-BR'))
  }));

  for (const c of lista) {
    c.rotulo = c.orgao || c.banca || 'Sem órgão';
  }

  return lista.sort(
    (a, b) =>
      a.rotulo.localeCompare(b.rotulo, 'pt-BR') ||
      a.banca.localeCompare(b.banca, 'pt-BR')
  );
}

const CAMPOS_DE_CONTAGEM = ['disciplina', 'assunto', 'cargo', 'ano'];

/**
 * Contagem de questões por valor dentro de um concurso — alimenta os
 * dropdowns escopados com "(410)" ao lado de cada categoria do edital.
 * Ano vem como string para casar com os filtros.
 */
export function contagensDoConcurso(questoes, concursoId) {
  const contagens = {
    disciplina: {},
    assunto: {},
    cargo: {},
    ano: {}
  };

  if (!concursoId) return contagens;

  for (const q of questoes) {
    if (idDoConcurso(q) !== concursoId) continue;
    for (const campo of CAMPOS_DE_CONTAGEM) {
      const valor = campo === 'ano' ? String(q.ano) : q[campo];
      if (!valor) continue;
      contagens[campo][valor] = (contagens[campo][valor] || 0) + 1;
    }
  }

  return contagens;
}
