import { useState, useEffect, useRef } from 'react';
import { Search, X, CheckCircle, XCircle, HelpCircle, Star, AlertTriangle, Filter, SlidersHorizontal } from 'lucide-react';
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

// Breakpoint para considerar mobile (tailwind md = 768px)
const MOBILE_BREAKPOINT = 768;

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
  const [isMobile, setIsMobile] = useState(false);
  const [mobileSheetOpen, setMobileSheetOpen] = useState(false);
  const sheetRef = useRef(null);

  // Detectar mobile
  useEffect(() => {
    const checkMobile = () => setIsMobile(window.innerWidth < MOBILE_BREAKPOINT);
    checkMobile();
    window.addEventListener('resize', checkMobile);
    return () => window.removeEventListener('resize', checkMobile);
  }, []);

  // Fechar sheet ao clicar fora ou ESC
  useEffect(() => {
    if (!mobileSheetOpen) return;
    const handleClickOutside = (e) => {
      if (sheetRef.current && !sheetRef.current.contains(e.target)) {
        setMobileSheetOpen(false);
      }
    };
    const handleEsc = (e) => {
      if (e.key === 'Escape') setMobileSheetOpen(false);
    };
    document.addEventListener('mousedown', handleClickOutside);
    document.addEventListener('keydown', handleEsc);
    // Prevenir scroll do body
    document.body.style.overflow = 'hidden';
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
      document.removeEventListener('keydown', handleEsc);
      document.body.style.overflow = '';
    };
  }, [mobileSheetOpen]);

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
    ? [`Banca: ${edital.banca}`, `Órgão: ${edital.orgao}`].join(' · ')
    : '';

  const renderFiltrosContent = () => (
    <div className="space-y-4">
      {/* Busca por palavra-chave */}
      <div className="flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            placeholder="Palavra-chave no enunciado, alternativa, cargo, órgão ou assunto..."
            value={filtros.busca}
            onChange={(e) => atualizarFiltro('busca', e.target.value)}
            className="w-full pl-10 pr-4 py-3 bg-slate-50 border border-slate-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-sky-500 focus:bg-white transition-all"
            autoComplete="off"
          />
          {filtros.busca && (
            <button
              onClick={() => atualizarFiltro('busca', '')}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 p-1"
              aria-label="Limpar busca"
            >
              <X className="w-5 h-5" />
            </button>
          )}
        </div>

        {filtrosAtivos > 0 && (
          <button
            onClick={limparFiltros}
            className="flex items-center justify-center gap-1.5 px-4 py-3 text-sm font-medium text-rose-600 bg-rose-50 hover:bg-rose-100 rounded-lg transition-colors whitespace-nowrap min-h-[44px]"
          >
            <X className="w-4 h-4" />
            <span className="hidden sm:inline">Limpar filtros ({filtrosAtivos})</span>
            <span className="sm:hidden">Limpar ({filtrosAtivos})</span>
          </button>
        )}
      </div>

      {/* Edital: preset curado (banca + órgão + categorias oficiais) */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div>
          <label className={LABEL_CLASS}>Edital</label>
          <select
            value={filtros.edital}
            onChange={(e) => atualizarFiltro('edital', e.target.value)}
            className="w-full text-sm bg-slate-50 border border-slate-200 rounded-lg px-3 py-3 text-slate-700 hover:border-slate-300 focus:outline-none focus:ring-2 focus:ring-sky-500 focus:bg-white transition-all cursor-pointer min-h-[44px]"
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
            <p className="text-xs leading-snug text-slate-600">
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
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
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
          <div className="flex flex-col gap-2 pt-1">
            <label className="inline-flex items-center gap-2 text-sm text-slate-600 cursor-pointer min-h-[44px]">
              <input
                type="checkbox"
                checked={filtros.ocultarAnuladas}
                onChange={(e) => atualizarFiltro('ocultarAnuladas', e.target.checked)}
                className="rounded border-slate-300 text-sky-600 focus:ring-sky-500 w-5 h-5"
              />
              Anuladas pela banca
            </label>
            <label className="inline-flex items-center gap-2 text-sm text-slate-600 cursor-pointer min-h-[44px]">
              <input
                type="checkbox"
                checked={filtros.somenteComGabarito}
                onChange={(e) => atualizarFiltro('somenteComGabarito', e.target.checked)}
                className="rounded border-slate-300 text-sky-600 focus:ring-sky-500 w-5 h-5"
              />
              Sem gabarito oficial
            </label>
          </div>
        </div>
      </div>

      {/* Status chips */}
      <div className="pt-3 border-t border-slate-100">
        <label className={LABEL_CLASS}>Status</label>
        <div className="flex flex-wrap gap-2">
          {STATUS_CHIPS.map((chip) => {
            const ativo = filtros.status === chip.id;
            const Icon = chip.icon;
            return (
              <button
                key={chip.id}
                onClick={() => atualizarFiltro('status', chip.id)}
                className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-full text-sm font-medium transition-all min-h-[44px] ${
                  ativo
                    ? 'bg-sky-600 text-white shadow-sm'
                    : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                }`}
              >
                {Icon && <Icon className={`w-4 h-4 ${ativo ? 'text-white' : chip.color || 'text-slate-500'}`} />}
                <span>{chip.label}</span>
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );

  // Desktop: render inline
  if (!isMobile) {
    return (
      <div className="bg-white rounded-xl shadow-sm border border-slate-200 p-4 sm:p-5 mb-6">
        {renderFiltrosContent()}
        {/* Contador */}
        <div className="pt-3 border-t border-slate-100 text-sm text-slate-500 font-medium text-right">
          Exibindo <span className="font-bold text-slate-800">{totalFiltradas}</span> de{' '}
          <span className="font-bold text-slate-800">{totalQuestoes}</span> questões
        </div>
      </div>
    );
  }

  // Mobile: botão para abrir bottom sheet
  return (
    <>
      {/* Botão flutuante para abrir filtros */}
      <button
        onClick={() => setMobileSheetOpen(true)}
        className="fixed bottom-4 right-4 z-40 flex items-center gap-2 px-4 py-3 bg-sky-600 text-white rounded-full shadow-lg hover:bg-sky-700 transition-all min-h-[48px] min-w-[48px]"
        aria-label={`Abrir filtros (${filtrosAtivos} ativos)`}
      >
        <Filter className="w-5 h-5" />
        <span className="hidden sm:inline font-medium">Filtros</span>
        {filtrosAtivos > 0 && (
          <span className="bg-white/20 text-white text-xs font-bold px-2 py-0.5 rounded-full min-w-[20px] text-center">
            {filtrosAtivos}
          </span>
        )}
      </button>

      {/* Bottom Sheet Modal */}
      {mobileSheetOpen && (
        <div
          className="fixed inset-0 z-50 bg-black/50 animate-fade-in"
          onClick={() => setMobileSheetOpen(false)}
          aria-hidden="true"
        />
      )}
      {mobileSheetOpen && (
        <div
          ref={sheetRef}
          className="fixed bottom-0 left-0 right-0 z-50 bg-white rounded-t-2xl shadow-xl animate-slide-up safe-area-bottom max-h-[90vh] flex flex-col"
          role="dialog"
          aria-modal="true"
          aria-label="Filtros de busca"
        >
          {/* Header do sheet */}
          <div className="flex items-center justify-between p-4 border-b border-slate-200 sticky top-0 bg-white rounded-t-2xl z-10">
            <h2 className="text-lg font-semibold text-slate-900 flex items-center gap-2">
              <SlidersHorizontal className="w-5 h-5 text-sky-600" />
              Filtros
            </h2>
            <div className="flex items-center gap-2">
              {filtrosAtivos > 0 && (
                <button
                  onClick={() => { limparFiltros(); }}
                  className="px-3 py-1.5 text-xs font-medium text-rose-600 bg-rose-50 hover:bg-rose-100 rounded-lg transition-colors"
                >
                  Limpar ({filtrosAtivos})
                </button>
              )}
              <button
                onClick={() => setMobileSheetOpen(false)}
                className="p-2 text-slate-500 hover:text-slate-700 hover:bg-slate-100 rounded-lg transition-colors min-h-[44px] min-w-[44px]"
                aria-label="Fechar filtros"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
          </div>

          {/* Conteúdo scrollável */}
          <div className="flex-1 overflow-y-auto p-4 pb-8">
            {renderFiltrosContent()}

            {/* Contador */}
            <div className="pt-4 border-t border-slate-100 text-sm text-slate-500 font-medium">
              Exibindo <span className="font-bold text-slate-800">{totalFiltradas}</span> de{' '}
              <span className="font-bold text-slate-800">{totalQuestoes}</span> questões
            </div>
          </div>

          {/* Handle de arrastar */}
          <div className="flex justify-center px-4 pb-3 border-t border-slate-100">
            <div className="w-10 h-1 bg-slate-300 rounded-full" />
          </div>
        </div>
      )}
    </>
  );
}
