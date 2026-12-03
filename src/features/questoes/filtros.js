/**
 * Regras de filtragem do catálogo.
 *
 * Tudo aqui é função pura para poder ser testado sem React nem navegador.
 */

import { idDoConcurso } from './concursos.js';

/** Lista vazia = "todas". Cada campo é um array de valores selecionados. */
export function filtrosIniciais() {
  return {
    concurso: '', // "banca|orgao" — preset do edital; vazio = todos
    banca: [],
    disciplina: [],
    assunto: [],
    cargo: [],
    orgao: [],
    ano: [],
    nivel: [],
    status: 'TODAS', // TODAS, ACERTOS, ERROS, NAO_RESOLVIDAS, FAVORITAS, ANULADAS
    ocultarAnuladas: false,
    somenteComGabarito: false,
    busca: ''
  };
}

/** Status aceitos pelos chips. Qualquer outro valor salvo é descartado. */
const STATUS_VALIDOS = new Set([
  'TODAS',
  'ACERTOS',
  'ERROS',
  'NAO_RESOLVIDAS',
  'FAVORITAS',
  'ANULADAS'
]);

const CAMPOS_LISTA = ['banca', 'disciplina', 'assunto', 'cargo', 'orgao', 'ano', 'nivel'];

/**
 * Valida um objeto vindo do localStorage e o completa com os padrões.
 *
 * Aceita só o que for do tipo esperado: o restante (lixo, versões antigas,
 * JSON corrompido parcialmente) volta ao padrão em vez de quebrar a tela.
 */
export function sanitizarFiltros(salvo) {
  const base = filtrosIniciais();
  if (!salvo || typeof salvo !== 'object') return base;

  const limpos = { ...base };

  if (typeof salvo.concurso === 'string') {
    limpos.concurso = salvo.concurso;
  }

  for (const campo of CAMPOS_LISTA) {
    const valor = salvo[campo];
    if (Array.isArray(valor)) {
      limpos[campo] = Array.from(
        new Set(valor.filter((item) => typeof item === 'string' && item.length > 0))
      );
    }
  }

  if (typeof salvo.status === 'string' && STATUS_VALIDOS.has(salvo.status)) {
    limpos.status = salvo.status;
  }
  if (typeof salvo.ocultarAnuladas === 'boolean') {
    limpos.ocultarAnuladas = salvo.ocultarAnuladas;
  }
  if (typeof salvo.somenteComGabarito === 'boolean') {
    limpos.somenteComGabarito = salvo.somenteComGabarito;
  }
  if (typeof salvo.busca === 'string') {
    limpos.busca = salvo.busca;
  }

  return limpos;
}

/** Opções dinâmicas que alimentam os dropdowns, sempre em ordem estável. */
export function opcoesDeFiltro(questoes) {
  const bancas = new Set();
  const disciplinas = new Set();
  const assuntos = new Set();
  const cargos = new Set();
  const orgaos = new Set();
  const anos = new Set();
  const niveis = new Set();

  for (const q of questoes) {
    if (q.banca) bancas.add(q.banca);
    if (q.disciplina) disciplinas.add(q.disciplina);
    if (q.assunto) assuntos.add(q.assunto);
    if (q.cargo) cargos.add(q.cargo);
    if (q.orgao) orgaos.add(q.orgao);
    if (q.ano) anos.add(String(q.ano));
    if (q.nivel) niveis.add(q.nivel);
  }

  return {
    bancas: Array.from(bancas).sort(),
    disciplinas: Array.from(disciplinas).sort(),
    assuntos: Array.from(assuntos).sort(),
    cargos: Array.from(cargos).sort(),
    orgaos: Array.from(orgaos).sort(),
    anos: Array.from(anos).sort((a, b) => b - a),
    niveis: Array.from(niveis).sort()
  };
}

function correspondeAosCampos(questao, filtros) {
  // O concurso (preset banca|orgao) é um corte firme: se não bater, não adianta
  // olhar os demais campos.
  if (filtros.concurso && idDoConcurso(questao) !== filtros.concurso) return false;

  const campos = ['banca', 'disciplina', 'assunto', 'cargo', 'orgao', 'nivel'];
  for (const campo of campos) {
    const selecionados = filtros[campo];
    if (selecionados.length > 0 && !selecionados.includes(questao[campo])) return false;
  }
  if (filtros.ano.length > 0 && !filtros.ano.includes(String(questao.ano))) return false;
  return true;
}

function correspondeAoStatus(questao, filtros, progresso) {
  const respostaInfo = progresso.respostas[questao.id];
  const resolvida = Boolean(respostaInfo);
  const acertou = Boolean(respostaInfo?.acertou);
  const ehFavorita = progresso.favoritos.includes(questao.id);

  if (filtros.status === 'ANULADAS' && !questao.anulada) return false;
  if (filtros.status === 'ACERTOS' && (!resolvida || !acertou)) return false;
  if (filtros.status === 'ERROS' && (!resolvida || acertou)) return false;
  if (filtros.status === 'NAO_RESOLVIDAS' && resolvida) return false;
  if (filtros.status === 'FAVORITAS' && !ehFavorita) return false;
  return true;
}

function correspondeABusca(questao, termoBruto) {
  const termo = termoBruto.trim().toLowerCase();
  if (!termo) return true;
  const textoCompleto = [
    questao.enunciado,
    questao.orgao,
    questao.cargo,
    questao.assunto,
    questao.disciplina,
    questao.banca,
    questao.id,
    ...Object.values(questao.alternativas || {})
  ]
    .filter(Boolean)
    .join(' ')
    .toLowerCase();
  return textoCompleto.includes(termo);
}

/** Aplica todos os filtros e a busca textual, preservando a ordem original. */
export function aplicarFiltros(questoes, filtros, progresso) {
  return questoes.filter((questao) => {
    if (!correspondeAosCampos(questao, filtros)) return false;

    if (filtros.ocultarAnuladas && questao.anulada) return false;
    if (
      filtros.somenteComGabarito &&
      (questao.gabarito === null || questao.gabarito === undefined)
    ) {
      return false;
    }

    if (!correspondeAoStatus(questao, filtros, progresso)) return false;
    if (!correspondeABusca(questao, filtros.busca)) return false;

    return true;
  });
}
