/**
 * Persistência dos filtros do catálogo.
 *
 * Os filtros moravam só em `useState`, então trocar de aba/rota (ou o
 * navegador descartar a aba) zerava tudo. Aqui eles são gravados no
 * localStorage e restaurados na montagem, no mesmo padrão do progresso.
 *
 * A chave é única (não por usuário): filtro é preferência de leitura do
 * dispositivo, não dado pessoal.
 */

import { filtrosIniciais, sanitizarFiltros } from './filtros.js';

const CHAVE_FILTROS = 'concurso_questoes_filtros_v1';

/** Devolve os filtros salvos, ou os padrões se não houver nada aproveitável. */
export function carregarFiltros() {
  try {
    if (typeof localStorage === 'undefined') return filtrosIniciais();
    const raw = localStorage.getItem(CHAVE_FILTROS);
    if (!raw) return filtrosIniciais();
    return sanitizarFiltros(JSON.parse(raw));
  } catch (e) {
    console.warn('Falha ao ler filtros salvos:', e);
    return filtrosIniciais();
  }
}

/** Grava os filtros atuais. Falha de armazenamento nunca derruba o app. */
export function salvarFiltros(filtros) {
  try {
    if (typeof localStorage === 'undefined') return;
    localStorage.setItem(CHAVE_FILTROS, JSON.stringify(filtros));
  } catch (e) {
    console.warn('Falha ao salvar filtros:', e);
  }
}
