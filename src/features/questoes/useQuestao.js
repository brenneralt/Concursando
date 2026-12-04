import { useState, useEffect, useMemo } from 'react';
import { carregarDados } from '../../services/banco.js';
import {
  filtrosIniciais,
  opcoesDeFiltro,
  aplicarFiltros
} from './filtros.js';
import { EDITAIS, buscarEdital, contagensDoEdital } from './editais.js';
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

  // Editais curados, com o total de questões do recorte de cada um.
  const editais = useMemo(
    () =>
      EDITAIS.map((edital) => ({
        ...edital,
        total: todasQuestoes.reduce(
          (n, q) => n + (edital.pertence(q) ? 1 : 0),
          0
        )
      })),
    [todasQuestoes]
  );

  // Edital salvo que não existe mais (id antigo, edital removido) volta para
  // "nenhum edital" em vez de exibir lista vazia.
  useEffect(() => {
    if (carregando) return;
    setFiltros((prev) =>
      prev.edital && !buscarEdital(prev.edital) ? { ...prev, edital: '' } : prev
    );
  }, [carregando]);

  // Contagens por categoria do edital escolhido (blocos do quadro de
  // questões) e por assunto/cargo/ano dentro do recorte dele.
  const contagensEdital = useMemo(() => {
    const edital = buscarEdital(filtros.edital);
    return edital ? contagensDoEdital(todasQuestoes, edital) : null;
  }, [todasQuestoes, filtros.edital]);

  const questoesFiltradas = useMemo(
    () => aplicarFiltros(todasQuestoes, filtros, progresso),
    [todasQuestoes, filtros, progresso]
  );

  const atualizarFiltro = (campo, valor) => {
    // Trocar de edital é trocar de "prova": as seleções antigas de
    // banca/órgão/categoria/assunto/cargo/ano não fazem sentido no novo,
    // então voltam ao padrão. Busca, status e exclusões são preferências
    // do leitor e continuam valendo.
    if (campo === 'edital' && valor !== filtros.edital) {
      setFiltros((prev) => ({
        ...prev,
        edital: valor,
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
    editais,
    contagensEdital,
    atualizarFiltro,
    limparFiltros
  };
}
