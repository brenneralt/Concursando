import { useState, useEffect, useMemo } from 'react';
import { carregarDados } from '../../services/banco.js';
import {
  filtrosIniciais,
  opcoesDeFiltro,
  aplicarFiltros
} from './filtros.js';
import { listarConcursos, contagensDoConcurso } from './concursos.js';
import { carregarFiltros, salvarFiltros } from './persistencia.js';

export function useQuestao(progresso) {
  const [todasQuestoes, setTodasQuestoes] = useState([]);
  const [materiais, setMateriais] = useState([]);
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState(null);

  // Restaura os filtros da última sessão (trocar de aba/rota não zera mais).
  const [filtros, setFiltros] = useState(() => carregarFiltros());

  useEffect(() => {
    salvarFiltros(filtros);
  }, [filtros]);

  useEffect(() => {
    let ativo = true;
    (async () => {
      try {
        setCarregando(true);
        const dados = await carregarDados();
        if (!ativo) return;
        setTodasQuestoes(dados.questoes);
        setMateriais(dados.materiais);
      } catch (err) {
        console.error(err);
        if (ativo) setErro(err.message);
      } finally {
        if (ativo) setCarregando(false);
      }
    })();
    return () => {
      ativo = false;
    };
  }, []);

  const opcoesFiltro = useMemo(() => opcoesDeFiltro(todasQuestoes), [todasQuestoes]);

  const concursos = useMemo(() => listarConcursos(todasQuestoes), [todasQuestoes]);

  const concursosPorId = useMemo(
    () => new Map(concursos.map((c) => [c.id, c])),
    [concursos]
  );

  // Concurso salvo que deixou de existir no catálogo (ou de outra sessão)
  // volta para "todos os concursos" em vez de exibir lista vazia.
  useEffect(() => {
    if (carregando) return;
    setFiltros((prev) =>
      prev.concurso && !concursosPorId.has(prev.concurso)
        ? { ...prev, concurso: '' }
        : prev
    );
  }, [carregando, concursosPorId]);

  // Contagens por categoria dentro do concurso escolhido (disciplinas do
  // edital, assuntos, cargos e anos), escopando os dropdowns.
  const contagensConcurso = useMemo(
    () => (filtros.concurso ? contagensDoConcurso(todasQuestoes, filtros.concurso) : null),
    [todasQuestoes, filtros.concurso]
  );

  const questoesFiltradas = useMemo(
    () => aplicarFiltros(todasQuestoes, filtros, progresso),
    [todasQuestoes, filtros, progresso]
  );

  const atualizarFiltro = (campo, valor) => {
    // Trocar de concurso é trocar de "edital": as seleções antigas de
    // banca/órgão/disciplina/assunto/cargo/ano não fazem sentido no novo,
    // então voltam ao padrão. Busca, status e exclusões são preferências
    // do leitor e continuam valendo.
    if (campo === 'concurso' && valor !== filtros.concurso) {
      setFiltros((prev) => ({
        ...prev,
        concurso: valor,
        banca: [],
        orgao: [],
        disciplina: [],
        assunto: [],
        cargo: [],
        nivel: [],
        ano: []
      }));
      return;
    }
    setFiltros((prev) => ({ ...prev, [campo]: valor }));
  };

  const limparFiltros = () => {
    setFiltros(filtrosIniciais());
  };

  return {
    questoes: questoesFiltradas,
    materiais,
    totalOriginal: todasQuestoes.length,
    carregando,
    erro,
    filtros,
    opcoesFiltro,
    concursos,
    contagensConcurso,
    atualizarFiltro,
    limparFiltros
  };
}
