import React from 'react';
import { Search, X, CheckCircle, XCircle, HelpCircle, Star, AlertTriangle } from 'lucide-react';
import { MultiSelect } from '../../components/MultiSelect';

const STATUS_CHIPS = [
  { id: 'TODAS', label: 'Todas', icon: null },
  { id: 'NAO_RESOLVIDAS', label: 'Não resolvidas', icon: HelpCircle },
  { id: 'ACERTOS', label: 'Acertos', icon: CheckCircle, color: 'text-emerald-600' },
  { id: 'ERROS', label: 'Erros', icon: XCircle, color: 'text-rose-600' },
  { id: 'FAVORITAS', label: 'Salvas', icon: Star, color: 'text-amber-500' },
  { id: 'ANULADAS', label: 'Anuladas', icon: AlertTriangle, color: 'text-amber-600' }
];

const LABEL_CLASS = 'block text-xs font-semibold text-slate-600 mb-1';

export function Filtros({
  filtros,
  opcoesFiltro,
  editais,
  contagensEdital,
  atualizarFiltro,
  limparFiltros,
  totalQuestoes,
  totalFiltradas
}) {
  const filtrosAtivos =
    (filtros.busca.trim() ? 1 : 0) +
    (filtros.edital ? 1 : 0) +
    (filtros.disciplina.length > 0 ? 1 : 0) +
    (filtros.assunto.length > 0 ? 1 : 0) +
    (filtros.banca.length > 0 ? 1 : 0) +
    (filtros.orgao.length > 0 ? 1 : 0) +
    (filtros.ano.length > 0 ? 1 : 0) +
    (filtros.cargo.length > 0 ? 1 : 0) +
    (filtros.nivel.length > 0 ? 1 : 0) +
    (filtros.status !== 'TODAS' ? 1 : 0) +
    (filtros.ocultarAnuladas ? 1 : 0) +
    (filtros.somenteComGabarito ? 1 : 0);

  const edital = editais?.find((e) => e.id === filtros.edital) || null;
  // Com um edital escolhido, o dropdown de "Disciplina" vira o de CATEGORIAS
  // do edital (os blocos do quadro de questões), com a contagem de cada uma,
  // e assunto/cargo/ano são escopados ao recorte do edital.
  const cont = edital ? contagensEdital : null;

  const bancas = opcoesFiltro.bancas || [];
  const categorias = cont ? Object.keys(cont.categoria) : null;
  const disciplinas = categorias || opcoesFiltro.disciplinas || [];
  const assuntos = cont
    ? Object.keys(cont.assunto).sort((a, b) => a.localeCompare(b, 'pt-BR'))
    : opcoesFiltro.assuntos || [];
  const cargos = cont
    ? Object.keys(cont.cargo).sort((a, b) => a.localeCompare(b, 'pt-BR'))
    : opcoesFiltro.cargos || [];
  const orgaos = opcoesFiltro.orgaos || [];
  const anos = cont
    ? Object.keys(cont.ano).sort((a, b) => b - a)
    : opcoesFiltro.anos || [];
  const niveis = opcoesFiltro.niveis || [];

  const resumoEdital = edital
    ? [
        `Banca: ${edital.banca}`,
        `Órgão: ${edital.orgao}`
      ].join(' · ')
    : '';

  return (
    <div className="bg-white rounded-xl shadow-sm border border-slate-200 p-4 sm:p-5 mb-6">
      {/* Busca por palavra-chave */}
      <div className="flex flex-col sm:flex-row gap-3 mb-4">
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            placeholder="Palavra-chave no enunciado, alternativa, cargo, órgão ou assunto..."
            value={filtros.busca}
            onChange={(e) => atualizarFiltro('busca', e.target.value)}
            className="w-full pl-10 pr-4 py-2.5 bg-slate-50 border border-slate-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-sky-500 focus:bg-white transition-all"
          />
          {filtros.busca && (
            <button
              onClick={() => atualizarFiltro('busca', '')}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
              aria-label="Limpar busca"
            >
              <X className="w-4 h-4" />
            </button>
          )}
        </div>

        {filtrosAtivos > 0 && (
          <button
            onClick={limparFiltros}
            className="flex items-center justify-center gap-1.5 px-4 py-2.5 text-xs sm:text-sm font-medium text-rose-600 bg-rose-50 hover:bg-rose-100 rounded-lg transition-colors whitespace-nowrap"
          >
            <X className="w-4 h-4" />
            Limpar filtros ({filtrosAtivos})
          </button>
        )}
      </div>

      {/* Edital: preset curado (banca + órgão + categorias oficiais) */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 mb-3">
        <div>
          <label className={LABEL_CLASS}>Edital</label>
          <select
            value={filtros.edital}
            onChange={(e) => atualizarFiltro('edital', e.target.value)}
            className="w-full text-xs sm:text-sm bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 text-slate-700 hover:border-slate-300 focus:outline-none focus:ring-2 focus:ring-sky-500 focus:bg-white transition-all cursor-pointer"
          >
            <option value="">Nenhum (todo o catálogo)</option>
            {(editais || []).map((e) => (
              <option key={e.id} value={e.id}>
                {e.nome} ({e.total.toLocaleString('pt-BR')})
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className={LABEL_CLASS}>{edital ? 'Categoria' : 'Disciplina'}</label>
          <MultiSelect
            placeholder={edital ? 'Todas as categorias' : 'Todas as disciplinas'}
            opcoes={disciplinas}
            selecionados={filtros.disciplina}
            onChange={(v) => atualizarFiltro('disciplina', v)}
            contagens={cont?.categoria}
          />
        </div>

        <div>
          <label className={LABEL_CLASS}>Assunto</label>
          <MultiSelect
            placeholder="Todos os assuntos"
            opcoes={assuntos}
            selecionados={filtros.assunto}
            onChange={(v) => atualizarFiltro('assunto', v)}
            contagens={cont?.assunto}
          />
        </div>

        {edital ? (
          <div className="rounded-lg bg-sky-50 border border-sky-100 px-3 py-2 self-end">
            <p className="text-[11px] leading-snug text-slate-600">
              <span className="font-bold text-sky-800">{edital.nome}</span>{' '}
              <span className="font-semibold text-sky-700">
                ({edital.total.toLocaleString('pt-BR')} questões)
              </span>
              {resumoEdital && <span className="block">{resumoEdital}</span>}
            </p>
          </div>
        ) : (
          <>
            <div>
              <label className={LABEL_CLASS}>Banca</label>
              <MultiSelect
                placeholder="Todas as bancas"
                opcoes={bancas}
                selecionados={filtros.banca}
                onChange={(v) => atualizarFiltro('banca', v)}
              />
            </div>

            <div>
              <label className={LABEL_CLASS}>Instituição / Órgão</label>
              <MultiSelect
                placeholder="Todos os órgãos"
                opcoes={orgaos}
                selecionados={filtros.orgao}
                onChange={(v) => atualizarFiltro('orgao', v)}
              />
            </div>
          </>
        )}
      </div>

      {/* Linha 2: Ano, Cargo, Nível, Exclusões */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 mb-4">
        <div>
          <label className={LABEL_CLASS}>Ano</label>
          <MultiSelect
            placeholder="Todos os anos"
            opcoes={anos}
            selecionados={filtros.ano}
            onChange={(v) => atualizarFiltro('ano', v)}
            contagens={cont?.ano}
          />
        </div>

        <div>
          <label className={LABEL_CLASS}>Cargo</label>
          <MultiSelect
            placeholder="Todos os cargos"
            opcoes={cargos}
            selecionados={filtros.cargo}
            onChange={(v) => atualizarFiltro('cargo', v)}
            contagens={cont?.cargo}
          />
        </div>

        <div>
          <label className={LABEL_CLASS}>Nível</label>
          <MultiSelect
            placeholder="Todos os níveis"
            opcoes={niveis}
            selecionados={filtros.nivel}
            onChange={(v) => atualizarFiltro('nivel', v)}
          />
        </div>

        <div>
          <label className={LABEL_CLASS}>Excluir questões</label>
          <div className="flex flex-col gap-1.5 pt-1">
            <label className="inline-flex items-center gap-2 text-xs text-slate-600 cursor-pointer">
              <input
                type="checkbox"
                checked={filtros.ocultarAnuladas}
                onChange={(e) => atualizarFiltro('ocultarAnuladas', e.target.checked)}
                className="rounded border-slate-300 text-sky-600 focus:ring-sky-500"
              />
              Anuladas pela banca
            </label>
            <label className="inline-flex items-center gap-2 text-xs text-slate-600 cursor-pointer">
              <input
                type="checkbox"
                checked={filtros.somenteComGabarito}
                onChange={(e) => atualizarFiltro('somenteComGabarito', e.target.checked)}
                className="rounded border-slate-300 text-sky-600 focus:ring-sky-500"
              />
              Sem gabarito oficial
            </label>
          </div>
        </div>
      </div>

      {/* Status chips & contador */}
      <div className="flex flex-wrap items-center justify-between gap-3 pt-3 border-t border-slate-100">
        <div className="flex flex-wrap gap-2">
          {STATUS_CHIPS.map((chip) => {
            const ativo = filtros.status === chip.id;
            const Icon = chip.icon;
            return (
              <button
                key={chip.id}
                onClick={() => atualizarFiltro('status', chip.id)}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium transition-all ${
                  ativo
                    ? 'bg-sky-600 text-white shadow-sm'
                    : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                }`}
              >
                {Icon && <Icon className={`w-3.5 h-3.5 ${ativo ? 'text-white' : chip.color || 'text-slate-500'}`} />}
                <span>{chip.label}</span>
              </button>
            );
          })}
        </div>

        <div className="text-xs text-slate-500 font-medium">
          Exibindo <span className="font-bold text-slate-800">{totalFiltradas}</span> de{' '}
          <span className="font-bold text-slate-800">{totalQuestoes}</span> questões
        </div>
      </div>
    </div>
  );
}
