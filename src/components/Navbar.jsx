import { useState, useRef, useEffect } from 'react';
import { BookOpen, BarChart2, CheckCircle, RotateCcw, Users, LogOut, Timer, ShieldCheck, Menu, X } from 'lucide-react';
import { Link, useNavigate } from 'react-router-dom';

export function Navbar({ stats, onOpenStats, onReset, user, onLogout, isAdmin }) {
  const navigate = useNavigate();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const menuRef = useRef(null);

  useEffect(() => {
    const handleClickOutside = (e) => {
      if (mobileMenuOpen && menuRef.current && !menuRef.current.contains(e.target)) {
        setMobileMenuOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [mobileMenuOpen]);

  return (
    <header className="bg-white border-b border-slate-200 sticky top-0 z-30 shadow-sm">
      {/* Barra principal */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
        {/* Logo */}
        <div className="flex items-center space-x-3 flex-shrink-0">
          <div className="bg-sky-600 text-white p-2 rounded-xl shadow-sm flex-shrink-0">
            <BookOpen className="w-5 h-5" />
          </div>
          <div className="min-w-0">
            <h1 className="font-bold text-lg sm:text-xl text-slate-900 tracking-tight flex items-center gap-1.5 truncate">
              Concurso<span className="text-sky-600 font-extrabold">Questões</span>
            </h1>
            <p className="text-xs text-slate-500 hidden sm:block truncate">Plataforma focada em concurso público</p>
          </div>
        </div>

        {/* Ações principais - Desktop */}
        <div className="hidden md:flex items-center space-x-2">
          <div className="flex items-center bg-slate-100 rounded-full px-4 py-1.5 text-xs font-medium text-slate-700 space-x-3">
            <span className="flex items-center gap-1">
              <CheckCircle className="w-3.5 h-3.5 text-emerald-600" />
              {stats.totalResolvidas} resolvidas
            </span>
            <span className="text-slate-300">|</span>
            <span className="flex items-center gap-1">
              Taxa: <strong className={stats.taxaAcerto >= 70 ? 'text-emerald-600' : stats.taxaAcerto >= 50 ? 'text-amber-600' : 'text-slate-600'}>
                {stats.taxaAcerto}%
              </strong>
            </span>
          </div>

          <Link
            to="/simulado"
            className="flex items-center gap-1.5 px-3 py-1.5 text-sm font-semibold text-white bg-sky-600 hover:bg-sky-700 rounded-lg transition-colors shadow-sm"
            title="Montar um simulado cronometrado"
          >
            <Timer className="w-4 h-4" />
            <span>Simulado</span>
          </Link>

          <button
            onClick={() => navigate('/ranking')}
            className="flex items-center gap-1.5 px-3 py-1.5 text-sm font-medium text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-lg transition-colors"
            title="Ver ranque de questões resolvidas"
          >
            <Users className="w-4 h-4 text-sky-600" />
            <span>Ranque</span>
          </button>

          {isAdmin && (
            <button
              onClick={() => navigate('/admin')}
              className="flex items-center gap-1.5 px-3 py-1.5 text-sm font-medium text-sky-700 bg-sky-50 hover:bg-sky-100 rounded-lg transition-colors"
              title="Painel administrativo"
            >
              <ShieldCheck className="w-4 h-4 text-sky-600" />
              <span>Admin</span>
            </button>
          )}

          <button
            onClick={onOpenStats}
            className="flex items-center gap-1.5 px-3 py-1.5 text-sm font-medium text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-lg transition-colors"
            title="Ver estatísticas detalhadas"
          >
            <BarChart2 className="w-4 h-4 text-sky-600" />
            <span>Desempenho</span>
          </button>
        </div>

        {/* Botão menu mobile */}
        <button
          onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
          className="md:hidden p-2 text-slate-600 hover:text-slate-900 hover:bg-slate-100 rounded-lg transition-colors"
          aria-label={mobileMenuOpen ? 'Fechar menu' : 'Abrir menu'}
          aria-expanded={mobileMenuOpen}
        >
          {mobileMenuOpen ? <X className="w-6 h-6" /> : <Menu className="w-6 h-6" />}
        </button>
      </div>

      {/* Menu mobile expansível */}
      {mobileMenuOpen && (
        <div
          ref={menuRef}
          className="md:hidden border-t border-slate-200 bg-white animate-slide-down"
          role="navigation"
          aria-label="Menu principal"
        >
          <div className="px-4 py-3 space-y-2">
            {/* Stats mobile */}
            <div className="bg-slate-50 rounded-lg p-3 text-center text-xs font-medium text-slate-700 space-y-1">
              <div className="flex items-center justify-center gap-4">
                <span className="flex items-center gap-1">
                  <CheckCircle className="w-3.5 h-3.5 text-emerald-600" />
                  {stats.totalResolvidas} resolvidas
                </span>
                <span className="flex items-center gap-1">
                  Taxa: <strong className={stats.taxaAcerto >= 70 ? 'text-emerald-600' : stats.taxaAcerto >= 50 ? 'text-amber-600' : 'text-slate-600'}>
                    {stats.taxaAcerto}%
                  </strong>
                </span>
              </div>
            </div>

            {/* Links principais */}
            <Link
              to="/simulado"
              onClick={() => setMobileMenuOpen(false)}
              className="flex items-center gap-3 px-4 py-3 text-sm font-semibold text-white bg-sky-600 hover:bg-sky-700 rounded-lg transition-colors shadow-sm"
            >
              <Timer className="w-5 h-5" />
              Simulado cronometrado
            </Link>

            <button
              onClick={() => { navigate('/ranking'); setMobileMenuOpen(false); }}
              className="w-full flex items-center gap-3 px-4 py-3 text-sm font-medium text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-lg transition-colors"
            >
              <Users className="w-5 h-5 text-sky-600" />
              Ranque de questões
            </button>

            {isAdmin && (
              <button
                onClick={() => { navigate('/admin'); setMobileMenuOpen(false); }}
                className="w-full flex items-center gap-3 px-4 py-3 text-sm font-medium text-sky-700 bg-sky-50 hover:bg-sky-100 rounded-lg transition-colors"
              >
                <ShieldCheck className="w-5 h-5 text-sky-600" />
                Painel administrativo
              </button>
            )}

            <button
              onClick={() => { onOpenStats(); setMobileMenuOpen(false); }}
              className="w-full flex items-center gap-3 px-4 py-3 text-sm font-medium text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-lg transition-colors"
            >
              <BarChart2 className="w-5 h-5 text-sky-600" />
              Desempenho detalhado
            </button>

            {stats.totalResolvidas > 0 && (
              <button
                onClick={onReset}
                className="w-full flex items-center justify-center gap-2 px-4 py-3 text-sm font-medium text-rose-600 bg-rose-50 hover:bg-rose-100 rounded-lg transition-colors"
              >
                <RotateCcw className="w-5 h-5" />
                Zerar progresso
              </button>
            )}

            {user && (
              <button
                onClick={() => { onLogout(); setMobileMenuOpen(false); }}
                className="w-full flex items-center justify-center gap-2 px-4 py-3 text-sm font-medium text-rose-600 bg-rose-50 hover:bg-rose-100 rounded-lg transition-colors"
              >
                <LogOut className="w-5 h-5" />
                Sair ({user.email})
              </button>
            )}
          </div>
        </div>
      )}
    </header>
  );
}