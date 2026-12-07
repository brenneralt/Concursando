import { useEffect, useMemo, useRef, useState } from 'react';
import { ChevronDown, Search, X, Check } from 'lucide-react';

const NORMALIZAR = (s) =>
  String(s)
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '');

const BOTAO_CLASS =
  'w-full flex items-center justify-between gap-2 text-sm bg-slate-50 border border-slate-200 rounded-lg px-3 py-3 text-left text-slate-700 hover:border-slate-300 focus:outline-none focus:ring-2 focus:ring-sky-500 focus:bg-white transition-all min-h-[44px]';

/**
 * Dropdown de múltipla seleção com busca (estilo Qconcursos/QConcursos):
 * - Lista as opções com checkbox; lista vazia = "todas".
 * - Busca por subcadeia ignorando acento.
 * - "Selecionar todos (visíveis)" e "Limpar" como ações rápidas.
 * - Fecha com clique fora ou Esc.
 * - No mobile, abre como bottom sheet para melhor usabilidade.
 *
 * `contagens` é opcional (valor → nº de questões) e só decora a lista;
 * o estado de seleção continua guardando strings puras.
 */
export function MultiSelect({ placeholder, opcoes, selecionados, onChange, contagens }) {
  const [aberto, setAberto] = useState(false);
  const [busca, setBusca] = useState('');
  const [isMobile, setIsMobile] = useState(false);
  const ref = useRef(null);
  const dropdownRef = useRef(null);

  // Detectar mobile
  useEffect(() => {
    const checkMobile = () => setIsMobile(window.innerWidth < 768);
    checkMobile();
    window.addEventListener('resize', checkMobile);
    return () => window.removeEventListener('resize', checkMobile);
  }, []);

  // Fechar ao clicar fora ou ESC
  useEffect(() => {
    if (!aberto) return;
    const fora = (e) => {
      if (ref.current && !ref.current.contains(e.target)) setAberto(false);
    };
    const esc = (e) => {
      if (e.key === 'Escape') setAberto(false);
    };
    document.addEventListener('mousedown', fora);
    document.addEventListener('keydown', esc);
    if (isMobile) document.body.style.overflow = 'hidden';
    return () => {
      document.removeEventListener('mousedown', fora);
      document.removeEventListener('keydown', esc);
      document.body.style.overflow = '';
    };
  }, [aberto, isMobile]);

  useEffect(() => {
    if (!aberto) setBusca('');
  }, [aberto]);

  const filtradas = useMemo(() => {
    const termo = NORMALIZAR(busca.trim());
    if (!termo) return opcoes;
    return opcoes.filter((o) => NORMALIZAR(o).includes(termo));
  }, [busca, opcoes]);

  const alternar = (valor) => {
    onChange(
      selecionados.includes(valor)
        ? selecionados.filter((v) => v !== valor)
        : [...selecionados, valor]
    );
  };

  const selecionarVisiveis = () => {
    onChange(Array.from(new Set([...selecionados, ...filtradas])));
  };

  const limparSelecao = () => onChange([]);

  const textoBotao =
    selecionados.length === 0
      ? placeholder
      : selecionados.length === 1
        ? selecionados[0]
        : `${selecionados.length} selecionados`;

  // Render dropdown content
  const renderDropdownContent = () => (
    <>
      {/* Busca */}
      <div className="flex items-center gap-2 px-3 py-3 border-b border-slate-100">
        <Search className="w-5 h-5 text-slate-400 flex-shrink-0" />
        <input
          autoFocus
          type="text"
          value={busca}
          onChange={(e) => setBusca(e.target.value)}
          placeholder="Buscar..."
          className="w-full text-sm bg-transparent focus:outline-none text-slate-700 placeholder-slate-400 min-h-[44px]"
        />
        {busca && (
          <button
            onClick={() => setBusca('')}
            className="text-slate-400 hover:text-slate-600 p-1"
            aria-label="Limpar busca"
          >
            <X className="w-5 h-5" />
          </button>
        )}
      </div>

      {/* Ações rápidas */}
      <div className="flex items-center justify-between px-3 py-2 border-b border-slate-100 text-xs">
        <button
          onClick={selecionarVisiveis}
          className="font-semibold text-sky-700 hover:text-sky-800 hover:underline min-h-[44px] flex items-center"
        >
          Selecionar {busca ? 'visíveis' : 'todos'} ({filtradas.length})
        </button>
        <button
          onClick={limparSelecao}
          className="text-slate-500 hover:text-slate-700 hover:underline min-h-[44px] flex items-center"
        >
          Limpar
        </button>
      </div>

      {/* Opções */}
      <div className="max-h-72 overflow-y-auto p-2">
        {filtradas.length === 0 ? (
          <div className="px-3 py-4 text-center text-sm text-slate-400">
            Nenhuma opção encontrada
          </div>
        ) : (
          filtradas.map((opcao) => {
            const marcado = selecionados.includes(opcao);
            const contagem = contagens?.[opcao];
            return (
              <label
                key={opcao}
                className="flex items-center gap-3 px-3 py-3 rounded-lg hover:bg-slate-50 cursor-pointer text-sm text-slate-700 min-h-[48px]"
              >
                <input
                  type="checkbox"
                  checked={marcado}
                  onChange={() => alternar(opcao)}
                  className="flex-shrink-0 w-5 h-5 rounded border-slate-300 text-sky-600 focus:ring-sky-500"
                />
                <span className="flex-1 leading-snug min-w-0 truncate">{opcao}</span>
                {contagem !== undefined && (
                  <span className="flex-shrink-0 text-xs font-semibold text-slate-400 tabular-nums leading-snug px-2 py-0.5 bg-slate-100 rounded">
                    {contagem}
                  </span>
                )}
                {marcado && <Check className="w-5 h-5 text-sky-600 flex-shrink-0" />}
              </label>
            );
          })
        )}
      </div>
    </>
  );

  if (isMobile && aberto) {
    // Bottom sheet no mobile
    return (
      <div className="relative" ref={ref}>
        <button
          type="button"
          onClick={() => setAberto(true)}
          className={BOTAO_CLASS}
          aria-haspopup="dialog"
          aria-expanded={aberto}
          title={selecionados.length > 1 ? selecionados.join(', ') : undefined}
        >
          <span className="truncate">{textoBotao}</span>
          <ChevronDown
            className={`w-5 h-5 flex-shrink-0 text-slate-400 transition-transform ${aberto ? 'rotate-180' : ''}`}
          />
        </button>

        {aberto && (
          <>
            <div
              className="fixed inset-0 z-40 bg-black/50 animate-fade-in"
              onClick={() => setAberto(false)}
              aria-hidden="true"
            />
            <div
              ref={dropdownRef}
              className="fixed bottom-0 left-0 right-0 z-50 bg-white rounded-t-2xl shadow-xl animate-slide-up safe-area-bottom max-h-[85vh] flex flex-col"
              role="dialog"
              aria-modal="true"
              aria-label={placeholder}
            >
              {/* Header */}
              <div className="flex items-center justify-between p-4 border-b border-slate-200 sticky top-0 bg-white rounded-t-2xl z-10">
                <h3 className="text-base font-semibold text-slate-900">{placeholder}</h3>
                <button
                  onClick={() => setAberto(false)}
                  className="p-2 text-slate-500 hover:text-slate-700 hover:bg-slate-100 rounded-lg transition-colors min-h-[44px] min-w-[44px]"
                  aria-label="Fechar"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>

              {/* Conteúdo */}
              <div className="flex-1 overflow-y-auto">
                {renderDropdownContent()}
              </div>

              {/* Handle */}
              <div className="flex justify-center px-4 pb-3 border-t border-slate-100">
                <div className="w-10 h-1 bg-slate-300 rounded-full" />
              </div>
            </div>
          </>
        )}
      </div>
    );
  }

  // Desktop: dropdown tradicional
  return (
    <div className="relative" ref={ref}>
      <button
        type="button"
        onClick={() => setAberto((v) => !v)}
        className={BOTAO_CLASS}
        aria-haspopup="listbox"
        aria-expanded={aberto}
        title={selecionados.length > 1 ? selecionados.join(', ') : undefined}
      >
        <span className="truncate">{textoBotao}</span>
        <ChevronDown
          className={`w-5 h-5 flex-shrink-0 text-slate-400 transition-transform ${aberto ? 'rotate-180' : ''}`}
        />
      </button>

      {aberto && (
        <div
          ref={dropdownRef}
          className="absolute z-20 mt-1 w-full min-w-[16rem] bg-white border border-slate-200 rounded-xl shadow-lg overflow-hidden"
          role="listbox"
          aria-multiselectable="true"
        >
          {renderDropdownContent()}
        </div>
      )}
    </div>
  );
}
