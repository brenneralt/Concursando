import { describe, expect, it } from 'vitest';
import {
  EDITAIS,
  buscarEdital,
  categoriasComContagem,
  contagensDoEdital
} from '../features/questoes/editais.js';
import { criarQuestao } from './fixtures.js';

const edital = buscarEdital('ibge-recenseador-03-2026');

const questoes = [
  // Recorte do edital IBGE/CESGRANRIO
  criarQuestao({ id: 'Q1', banca: 'CESGRANRIO', orgao: 'IBGE', disciplina: 'Língua Portuguesa', assunto: 'Crase', cargo: 'Recenseador', ano: 2016 }),
  criarQuestao({ id: 'Q2', banca: 'CESGRANRIO', orgao: 'IBGE', disciplina: 'Raciocínio Lógico', assunto: 'Porcentagem', cargo: 'Recenseador', ano: 2016 }),
  criarQuestao({ id: 'Q3', banca: 'CESGRANRIO', orgao: 'IBGE', disciplina: 'Conhecimentos Específicos', assunto: 'Rotinas Administrativas', cargo: 'Agente Censitário', ano: 2010 }),
  criarQuestao({ id: 'Q4', banca: 'CESGRANRIO', orgao: 'IBGE', disciplina: 'Conhecimentos Gerais', assunto: 'Atualidades Gerais', cargo: 'Recenseador', ano: 2010 }),
  // Fora do recorte do edital
  criarQuestao({ id: 'Q5', banca: 'CESGRANRIO', orgao: 'TRANSPETRO', disciplina: 'Língua Portuguesa', ano: 2023 }),
  criarQuestao({ id: 'Q6', banca: 'FGV', orgao: 'IBGE', disciplina: 'Língua Portuguesa', ano: 2021 })
];

describe('editais', () => {
  it('tem o edital do IBGE Recenseador com as três categorias do quadro', () => {
    expect(EDITAIS).toHaveLength(1);
    expect(edital.id).toBe('ibge-recenseador-03-2026');
    expect(edital.banca).toBe('CESGRANRIO');
    expect(edital.orgao).toBe('IBGE');
    expect(edital.categorias).toEqual([
      'Língua Portuguesa',
      'Matemática',
      'Conhecimentos Técnicos'
    ]);
  });

  it('buscarEdital devolve null para id desconhecido ou vazio', () => {
    expect(buscarEdital('outra-coisa')).toBeNull();
    expect(buscarEdital('')).toBeNull();
    expect(buscarEdital(undefined)).toBeNull();
  });

  it('pertence recorta por banca E órgão do edital', () => {
    expect(edital.pertence(questoes[0])).toBe(true);
    expect(edital.pertence(questoes[4])).toBe(false); // outro órgão
    expect(edital.pertence(questoes[5])).toBe(false); // outra banca
  });

  it('categoriaDe classifica pelas regras do edital', () => {
    expect(edital.categoriaDe(questoes[0])).toBe('Língua Portuguesa');
    expect(edital.categoriaDe(questoes[1])).toBe('Matemática');
    expect(edital.categoriaDe(questoes[2])).toBe('Conhecimentos Técnicos');
    expect(edital.categoriaDe(questoes[3])).toBe('Conhecimentos Técnicos');
    // Fora do recorte não classifica
    expect(edital.categoriaDe(questoes[4])).toBeNull();
    expect(edital.categoriaDe(questoes[5])).toBeNull();
  });

  it('categoriasComContagem segue a ordem do quadro e conta só o recorte', () => {
    expect(categoriasComContagem(questoes, edital)).toEqual([
      { nome: 'Língua Portuguesa', total: 1 },
      { nome: 'Matemática', total: 1 },
      { nome: 'Conhecimentos Técnicos', total: 2 }
    ]);
  });

  it('contagensDoEdital escopa assunto, cargo e ano ao recorte', () => {
    const cont = contagensDoEdital(questoes, edital);
    expect(cont.categoria).toEqual({
      'Língua Portuguesa': 1,
      Matemática: 1,
      'Conhecimentos Técnicos': 2
    });
    expect(cont.assunto).toEqual({
      Crase: 1,
      Porcentagem: 1,
      'Rotinas Administrativas': 1,
      'Atualidades Gerais': 1
    });
    expect(cont.cargo).toEqual({ Recenseador: 3, 'Agente Censitário': 1 });
    expect(cont.ano).toEqual({ '2016': 2, '2010': 2 });
  });
});
