import React, { useState, useEffect, useMemo } from 'react';

const SLUGS = [
  'administracao_bndes_cesgranrio_2008',
  'administracao_bndes_cesgranrio_2013',
  'administracao_chesf_cesgranrio_2012',
  'administracao_escolar_ibge_cesgranrio_2013',
  'administracao_geral_epe_cesgranrio_2006',
  'administracao_junior_petrobras_distribuidora_cesgranrio_2011',
  'administracao_transpetro_cesgranrio_2023',
  'advocacia_transpetro_cesgranrio_2023',
  'agente_administrativo_funasa_cesgranrio_2009',
  'agente_administrativo_tce_ro_cesgranrio_2007',
  'agente_censitario_administrativo_ibge_cesgranrio_2009',
  'agente_censitario_de_informatica_ibge_cesgranrio_2009',
  'agente_censitario_municipal_e_supervisor_ibge_cesgranrio_2010',
  'engenharia_eletrica_eletronica_ou_em_telecomunicacoes_chesf_cesgranrio_2012',
  'tecnico_em_mecanica_chesf_cesgranrio_2012',
  'apoio_administrativo_epe_cesgranrio_2006',
  'tecnico_em_contabilidade_funasa_cesgranrio_2009',
  'escriturario_banrisul_cesgranrio_2023',
  'tecnico_bancario_iii_suporte_banese_cesgranrio_2025',
  'diretor_de_escola_see_sp_cesgranrio_2007',
  'especialista_em_regulacao_direito_anp_cesgranrio_2008',
  'escriturario_agente_comercial_banco_do_brasil_s_a_cesgranrio_2021',
  'profissional_de_vendas_junior_liquigas_cesgranrio_2018',
];

const STATUS_COLOR = {
  APROVADA: 'bg-emerald-100 text-emerald-800 border-emerald-300',
  REVISAR: 'bg-amber-100 text-amber-800 border-amber-300',
  INCOMPLETA: 'bg-rose-100 text-rose-800 border-rose-300',
};

function normalizarAntigo(qAntigo) {
  if (!qAntigo) return null;
  // antigo has { numero, enunciado, alternativas: {A: text, ...} }
  return {
    numero: qAntigo.numero,
    enunciado: qAntigo.enunciado,
    alternativas: Object.entries(qAntigo.alternativas || {}).map(([letra, texto]) => ({ letra, texto })),
  };
}

function normalizarNovo(qNovo) {
  if (!qNovo) return null;
  return {
    numero: qNovo.numero,
    enunciado: (qNovo.enunciado || []).map(b => b.texto).join('\n'),
    comando: qNovo.comando || '',
    status: qNovo.status,
    alertas: qNovo.alertas || [],
    alternativas: (qNovo.alternativas || []).map(a => ({ letra: a.letra, texto: a.texto, alertas: a.alertas || [] })),
  };
}

export default function LaboratorioParser() {
  const [slug, setSlug] = useState(() => {
    const params = new URLSearchParams(window.location.search);
    return params.get('slug') || SLUGS[0];
  });
  const [statusFiltro, setStatusFiltro] = useState('todos');
  const [numeroFiltro, setNumeroFiltro] = useState('');
  const [atual, setAtual] = useState(0);
  const [antigo, setAntigo] = useState(null);
  const [novo, setNovo] = useState(null);
  const [relatorio, setRelatorio] = useState(null);
  const [carregando, setCarregando] = useState(false);
  const [erro, setErro] = useState(null);

  useEffect(() => {
    let cancelado = false;
    setCarregando(true);
    setErro(null);
    (async () => {
      try {
        const [rAntigo, rNovo, rRel] = await Promise.all([
          fetch(`/laboratorio/${slug}/antigo.json`),
          fetch(`/laboratorio/${slug}/novo.json`),
          fetch(`/laboratorio/${slug}/relatorio.json`),
        ]);
        if (!rAntigo.ok || !rNovo.ok) throw new Error('Arquivo não encontrado');
        const a = await rAntigo.json();
        const n = await rNovo.json();
        const rel = rRel.ok ? await rRel.json() : null;
        if (cancelado) return;
        setAntigo(a);
        setNovo(n);
        setRelatorio(rel);
        setAtual(0);
      } catch (e) {
        if (!cancelado) setErro(e.message);
      } finally {
        if (!cancelado) setCarregando(false);
      }
    })();
    return () => { cancelado = true; };
  }, [slug]);

  const questoesNovo = useMemo(() => novo?.questoes || [], [novo]);
  const questoesAntigo = useMemo(() => {
    const qs = antigo?.questoes || [];
    const map = new Map();
    qs.forEach(q => map.set(q.numero, q));
    return map;
  }, [antigo]);

  const filtradas = useMemo(() => {
    return questoesNovo.filter(q => {
      if (statusFiltro !== 'todos' && q.status !== statusFiltro) return false;
      if (numeroFiltro && String(q.numero) !== numeroFiltro) return false;
      return true;
    });
  }, [questoesNovo, statusFiltro, numeroFiltro]);

  const qAtual = filtradas[atual] || null;
  const qAntigo = qAtual ? questoesAntigo.get(qAtual.numero) : null;
  const n = qAtual ? normalizarNovo(qAtual) : null;
  const a = qAntigo ? normalizarAntigo(qAntigo) : null;

  return (
    <div className="min-h-screen bg-slate-100/60 font-sans text-slate-800">
      <header className="border-b border-slate-200 bg-white px-4 py-3">
        <div className="max-w-7xl mx-auto flex flex-wrap items-center gap-3">
          <h1 className="text-lg font-bold text-slate-800">Laboratório Parser</h1>
          <select
            value={slug}
            onChange={e => setSlug(e.target.value)}
            className="text-xs border border-slate-300 rounded-md px-2 py-1"
          >
            {SLUGS.map(s => <option key={s} value={s}>{s}</option>)}
          </select>
          <select
            value={statusFiltro}
            onChange={e => { setStatusFiltro(e.target.value); setAtual(0); }}
            className="text-xs border border-slate-300 rounded-md px-2 py-1"
          >
            <option value="todos">Todos os status</option>
            <option value="APROVADA">APROVADA</option>
            <option value="REVISAR">REVISAR</option>
            <option value="INCOMPLETA">INCOMPLETA</option>
          </select>
          <input
            type="number"
            placeholder="Nº questão"
            value={numeroFiltro}
            onChange={e => { setNumeroFiltro(e.target.value); setAtual(0); }}
            className="text-xs border border-slate-300 rounded-md px-2 py-1 w-24"
          />
          <div className="ml-auto text-xs text-slate-500">
            {relatorio && (
              <span>
                {relatorio.contagem?.novo || 0} questões · mediana {relatorio.enunciado?.similarity_mediana?.toFixed(3) ?? '—'}
              </span>
            )}
          </div>
        </div>
      </header>

      {carregando && (
        <div className="flex items-center justify-center py-20">
          <span className="text-sm text-slate-500">Carregando...</span>
        </div>
      )}
      {erro && (
        <div className="max-w-7xl mx-auto p-4 text-rose-700 text-sm">{erro}</div>
      )}

      {!carregando && !erro && qAtual && (
        <main className="max-w-7xl mx-auto px-4 py-4">
          <div className="flex items-center justify-between mb-3">
            <button
              onClick={() => setAtual(a => Math.max(0, a - 1))}
              disabled={atual === 0}
              className="px-3 py-1 text-xs bg-white border border-slate-200 rounded-lg disabled:opacity-40"
            >
              ← Anterior
            </button>
            <div className="text-sm font-semibold text-slate-700">
              Questão {qAtual.numero} / {filtradas.length} filtradas
              <span className={`ml-2 px-2 py-0.5 text-xs rounded border ${STATUS_COLOR[qAtual.status]}`}>
                {qAtual.status}
              </span>
            </div>
            <button
              onClick={() => setAtual(a => Math.min(filtradas.length - 1, a + 1))}
              disabled={atual >= filtradas.length - 1}
              className="px-3 py-1 text-xs bg-white border border-slate-200 rounded-lg disabled:opacity-40"
            >
              Próxima →
            </button>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
            {/* Coluna A: antigo */}
            <div className="bg-white rounded-xl border border-slate-200 p-4">
              <h2 className="text-sm font-bold text-slate-600 mb-2">A — Parser legado</h2>
              {a ? (
                <>
                  <p className="text-sm text-slate-700 whitespace-pre-wrap mb-3">{a.enunciado}</p>
                  <div className="space-y-1">
                    {a.alternativas.map(alt => (
                      <div key={alt.letra} className="text-sm text-slate-600">
                        <span className="font-bold">{alt.letra})</span> {alt.texto}
                      </div>
                    ))}
                  </div>
                  {a.alternativas.length === 0 && (
                    <p className="text-xs italic text-slate-400">(sem alternativas)</p>
                  )}
                </>
              ) : (
                <p className="text-xs italic text-slate-400">(questão não detectada pelo parser legado)</p>
              )}
            </div>

            {/* Coluna B: novo */}
            <div className="bg-white rounded-xl border border-slate-200 p-4">
              <h2 className="text-sm font-bold text-slate-600 mb-2">B — Parser novo</h2>
              {n && (
                <>
                  <p className="text-sm text-slate-700 whitespace-pre-wrap mb-3">{n.enunciado}</p>
                  {n.comando && <p className="text-xs text-slate-500 italic mb-2">{n.comando}</p>}
                  <div className="space-y-1">
                    {n.alternativas.map(alt => (
                      <div key={alt.letra} className="text-sm text-slate-600">
                        <span className="font-bold">{alt.letra})</span> {alt.texto}
                        {alt.alertas?.length > 0 && (
                          <span className="ml-1 text-xs text-amber-600">[{alt.alertas.join(', ')}]</span>
                        )}
                      </div>
                    ))}
                  </div>
                  {n.alertas?.length > 0 && (
                    <div className="mt-2 text-xs text-amber-600">
                      Alertas da questão: {n.alertas.join(', ')}
                    </div>
                  )}
                </>
              )}
            </div>

            {/* Coluna C: PDF original */}
            <div className="bg-white rounded-xl border border-slate-200 p-4">
              <h2 className="text-sm font-bold text-slate-600 mb-2">C — PDF original</h2>
              <p className="text-xs text-slate-500 mb-2">
                Página {qAtual.pagina} · bbox {qAtual.bbox?.map(v => Math.round(v)).join(', ')}
              </p>
              <img
                src={`/laboratorio/${slug}/paginas/p${String(qAtual.pagina).padStart(3, '0')}.png`}
                alt={`Página ${qAtual.pagina}`}
                className="w-full border border-slate-200 rounded"
              />
            </div>
          </div>

          <details className="mt-4 bg-white rounded-xl border border-slate-200 p-4">
            <summary className="text-sm font-bold text-slate-600 cursor-pointer">JSON bruto (novo)</summary>
            <pre className="mt-2 text-xs overflow-auto max-h-96 bg-slate-50 p-2 rounded">
              {JSON.stringify(qAtual, null, 2)}
            </pre>
          </details>
        </main>
      )}
    </div>
  );
}