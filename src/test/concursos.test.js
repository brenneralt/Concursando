import { describe, expect, it } from 'vitest';
import {
  listarConcursos,
  contagensDoConcurso,
  idDoConcurso
} from '../features/questoes/concursos.js';
import { criarQuestao } from './fixtures.js';

const questoes = [
  criarQuestao({ id: 'Q1', banca: 'CESGRANRIO', orgao: 'IBGE', ano: 2016, disciplina: 'Português', assunto: 'Crase', cargo: 'Analista' }),
  criarQuestao({ id: 'Q2', banca: 'CESGRANRIO', orgao: 'IBGE', ano: 2016, disciplina: 'Português', assunto: 'Crase', cargo: 'Técnico' }),
  criarQuestao({ id: 'Q3', banca: 'CESGRANRIO', orgao: 'IBGE', ano: 2014, disciplina: 'Raciocínio Lógico', assunto: 'Conjuntos', cargo: 'Analista' }),
  criarQuestao({ id: 'Q4', banca: 'FGV', orgao: 'IBGE', ano: 2026, disciplina: 'Estatística', assunto: 'Amostragem', cargo: 'Analista' }),
  // Questão sem órgão: cai no concurso da própria banca
  criarQuestao({ id: 'Q5', banca: 'FGV', orgao: '', ano: 2026, disciplina: 'Direito', assunto: 'Constitucional', cargo: 'Carteria' })
];

describe('idDoConcurso', () => {
  it('combina banca e órgão mesmo com campos ausentes', () => {
    expect(idDoConcurso({ banca: 'CESGRANRIO', orgao: 'IBGE' })).toBe('CESGRANRIO|IBGE');
    expect(idDoConcurso({ banca: 'FGV' })).toBe('FGV|');
    expect(idDoConcurso({})).toBe('|');
  });
});

describe('listarConcursos', () => {
  it('agrupa por banca|órgão e soma totais', () => {
    const lista = listarConcursos(questoes);
    expect(lista).toHaveLength(3);

    const ibge = lista.find((c) => c.id === 'CESGRANRIO|IBGE');
    expect(ibge.total).toBe(3);
    expect(ibge.rotulo).toBe('IBGE');
    expect(ibge.anos).toEqual(['2016', '2014']);
    expect(ibge.cargos).toEqual(['Analista', 'Técnico']);
    expect(ibge.disciplinas).toEqual(['Português', 'Raciocínio Lógico']);
  });

  it('usa a banca como rótulo quando não há órgão', () => {
    const lista = listarConcursos(questoes);
    const fgv = lista.find((c) => c.id === 'FGV|');
    expect(fgv.rotulo).toBe('FGV');
    expect(fgv.total).toBe(1);
  });

  it('ordena pelo rótulo em pt-BR e banca em empates', () => {
    const lista = listarConcursos(questoes);
    expect(lista.map((c) => c.id)).toEqual(['FGV|', 'CESGRANRIO|IBGE', 'FGV|IBGE']);
  });
});

describe('contagensDoConcurso', () => {
  it('conta questões por disciplina, assunto, cargo e ano dentro do concurso', () => {
    const cont = contagensDoConcurso(questoes, 'CESGRANRIO|IBGE');
    expect(cont.disciplina).toEqual({ Português: 2, 'Raciocínio Lógico': 1 });
    expect(cont.assunto).toEqual({ Crase: 2, Conjuntos: 1 });
    expect(cont.cargo).toEqual({ Analista: 2, Técnico: 1 });
    expect(cont.ano).toEqual({ '2016': 2, '2014': 1 });
  });

  it('ignora questões de outros concursos', () => {
    const cont = contagensDoConcurso(questoes, 'FGV|IBGE');
    expect(cont.disciplina).toEqual({ Estatística: 1 });
  });

  it('devolve contagens vazias quando não há concurso escolhido', () => {
    const cont = contagensDoConcurso(questoes, '');
    expect(cont.disciplina).toEqual({});
  });
});
