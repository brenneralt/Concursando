import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { filtrosIniciais, sanitizarFiltros } from '../features/questoes/filtros.js';
import { carregarFiltros, salvarFiltros } from '../features/questoes/persistencia.js';

/** localStorage falso em memória (o ambiente de teste é node, sem navegador). */
function criarStorage() {
  const mapa = new Map();
  return {
    getItem: (chave) => (mapa.has(chave) ? mapa.get(chave) : null),
    setItem: (chave, valor) => {
      mapa.set(chave, String(valor));
    },
    removeItem: (chave) => {
      mapa.delete(chave);
    },
    clear: () => mapa.clear()
  };
}

let storage;

beforeEach(() => {
  storage = criarStorage();
  globalThis.localStorage = storage;
});

afterEach(() => {
  delete globalThis.localStorage;
});

describe('sanitizarFiltros', () => {
  it('devolve os padrões para lixo que não é objeto', () => {
    expect(sanitizarFiltros(null)).toEqual(filtrosIniciais());
    expect(sanitizarFiltros('')).toEqual(filtrosIniciais());
    expect(sanitizarFiltros(42)).toEqual(filtrosIniciais());
  });

  it('mantém os campos válidos e completa os ausentes', () => {
    const salvo = { disciplina: ['Português'], status: 'ERROS' };
    const limpo = sanitizarFiltros(salvo);

    expect(limpo.disciplina).toEqual(['Português']);
    expect(limpo.status).toBe('ERROS');
    expect(limpo.banca).toEqual([]);
    expect(limpo.busca).toBe('');
    expect(limpo.ocultarAnuladas).toBe(false);
  });

  it('aceita edital salvo e descarta o que não é string', () => {
    expect(sanitizarFiltros({ edital: 'ibge-recenseador-03-2026' }).edital).toBe(
      'ibge-recenseador-03-2026'
    );
    expect(sanitizarFiltros({ edital: 99 }).edital).toBe('');
    expect(sanitizarFiltros({}).edital).toBe('');
  });

  it('descarta o campo "concurso" salvo por uma versão intermediária', () => {
    const limpo = sanitizarFiltros({ concurso: 'CESGRANRIO|IBGE' });
    expect(limpo).not.toHaveProperty('concurso');
    expect(limpo.edital).toBe('');
  });

  it('descarta status fora da lista e itens que não são string', () => {
    const limpo = sanitizarFiltros({
      status: 'HACKED',
      banca: ['FGV', 7, null, 'CESPE', 'FGV'],
      ocultarAnuladas: 'sim',
      busca: 123
    });

    expect(limpo.status).toBe('TODAS');
    expect(limpo.banca).toEqual(['FGV', 'CESPE']);
    expect(limpo.ocultarAnuladas).toBe(false);
    expect(limpo.busca).toBe('');
  });

  it('aceita booleanos verdadeiros e a busca textual', () => {
    const limpo = sanitizarFiltros({
      ocultarAnuladas: true,
      somenteComGabarito: true,
      busca: 'ética'
    });

    expect(limpo.ocultarAnuladas).toBe(true);
    expect(limpo.somenteComGabarito).toBe(true);
    expect(limpo.busca).toBe('ética');
  });
});

describe('persistência dos filtros', () => {
  it('sem nada salvo, devolve os filtros iniciais', () => {
    expect(carregarFiltros()).toEqual(filtrosIniciais());
  });

  it('só grava o que existe e recupera igual', () => {
    const filtros = {
      ...filtrosIniciais(),
      edital: 'ibge-recenseador-03-2026',
      disciplina: ['Português', 'Direito'],
      ano: ['2024'],
      status: 'ERROS',
      busca: 'lei 8.112'
    };

    salvarFiltros(filtros);

    expect(carregarFiltros()).toEqual(filtros);
  });

  it('JSON corrompido volta para os padrões sem lançar erro', () => {
    const aviso = vi.spyOn(console, 'warn').mockImplementation(() => {});
    storage.setItem('concurso_questoes_filtros_v1', '{ não é json');

    expect(() => carregarFiltros()).not.toThrow();
    expect(carregarFiltros()).toEqual(filtrosIniciais());
    expect(aviso).toHaveBeenCalled();
    aviso.mockRestore();
  });

  it('conteúdo salvo por uma versão antiga é sanitizado ao carregar', () => {
    storage.setItem(
      'concurso_questoes_filtros_v1',
      JSON.stringify({ status: 'QUALQUER', assunto: ['Ética'], versao: 99 })
    );

    const carregado = carregarFiltros();
    expect(carregado.status).toBe('TODAS');
    expect(carregado.assunto).toEqual(['Ética']);
    expect(carregado.versao).toBeUndefined();
  });

  it('funciona sem localStorage (ambiente node) sem lançar erro', () => {
    delete globalThis.localStorage;

    expect(() => salvarFiltros(filtrosIniciais())).not.toThrow();
    expect(carregarFiltros()).toEqual(filtrosIniciais());
  });
});
