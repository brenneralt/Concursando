#!/usr/bin/env python3
"""
Piloto Revisado — Seleção estratificada + Conjunto-Ouro para validação visual.

Seleciona ~20 provas representativas (~250 questões) do laboratorio/ e gera:
- piloto_questoes.jsonl: questões com fingerprint, status, alertas, bbox
- piloto_comparacao.jsonl: novo vs legado (quando legado existe)
- piloto_relatorio.md: resumo para revisão humana lado a lado no /laboratorio-parser
"""

import json
import glob
import os
import re
import hashlib
import collections
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
LAB_DIR = RAIZ / "laboratorio"
DADOS_DIR = RAIZ / "data"
SAIDA_DIR = RAIZ / "parser_lab" / "piloto"
SAIDA_DIR.mkdir(parents=True, exist_ok=True)

# ============================================================
# SLUGS DO PILOTO (estratificados)
# ============================================================
PILOTO_SLUGS = [
    # --- 12 REGRESSÃO (META do publicar.py) ---
    "administracao_bndes_cesgranrio_2008",           # 70q - BNDES Admin
    "administracao_bndes_cesgranrio_2013",           # 70q - BNDES Admin (ano diferente)
    "administracao_chesf_cesgranrio_2012",           # 33q - ALTA DIVERGÊNCIA (legado 26 vs novo 33)
    "administracao_escolar_ibge_cesgranrio_2013",    # 70q - IBGE Admin Escolar
    "administracao_geral_epe_cesgranrio_2006",       # 50q - EPE Admin (Q43 deferred-enunciado)
    "administracao_junior_petrobras_distribuidora_cesgranrio_2011",  # 70q - Petrobras Q55 INCOMPLETA
    "administracao_transpetro_cesgranrio_2023",      # 70q - Transpetro Admin (recente)
    "advocacia_transpetro_cesgranrio_2023",          # 70q - Transpetro Advocacia
    "agente_administrativo_funasa_cesgranrio_2009",  # 40q - Funasa Q18 INCOMPLETA
    "agente_administrativo_tce_ro_cesgranrio_2007",  # 50q - TCE/RO
    "agente_censitario_administrativo_ibge_cesgranrio_2009",  # 50q - IBGE Censitário Admin
    "agente_censitario_de_informatica_ibge_cesgranrio_2009",    # 50q - IBGE Informática Q44 INCOMPLETA
    "agente_censitario_municipal_e_supervisor_ibge_cesgranrio_2010",  # 60q - IBGE Municipal (legado 0)

    # --- DIVERSIDADE ADICIONAL ---
    "engenharia_eletrica_eletronica_ou_em_telecomunicacoes_chesf_cesgranrio_2012",  # CHESF Engenharia (divergência)
    "tecnico_em_mecanica_chesf_cesgranrio_2012",       # CHESF Técnico
    "apoio_administrativo_epe_cesgranrio_2006",        # EPE Apoio (cargo diferente)
    "tecnico_em_contabilidade_funasa_cesgranrio_2009", # Funasa Técnico Contabilidade
    "escriturario_banrisul_cesgranrio_2023",           # Banrisul 2023 (recente, bancário)
    "tecnico_bancario_iii_suporte_banese_cesgranrio_2025",  # Banese 2025 (mais recente)
    "diretor_de_escola_see_sp_cesgranrio_2007",        # SEE/SP Diretor (estadual)
    "especialista_em_regulacao_direito_anp_cesgranrio_2008",  # ANP 2008 (regulação)
    "escriturario_agente_comercial_banco_do_brasil_s_a_cesgranrio_2021",  # BB 2021
    "profissional_de_vendas_junior_liquigas_cesgranrio_2018",  # Liquigás 2018
]

# META mapeamento (do publicar.py)
META_MAP = {
    "administracao_bndes_cesgranrio_2008": ("BNDES", "Administrador"),
    "administracao_bndes_cesgranrio_2013": ("BNDES", "Administrador"),
    "administracao_chesf_cesgranrio_2012": ("CHESF", "Administrador"),
    "administracao_escolar_ibge_cesgranrio_2013": ("IBGE", "Administrador Escolar"),
    "administracao_geral_epe_cesgranrio_2006": ("EPE", "Administrador"),
    "administracao_junior_petrobras_distribuidora_cesgranrio_2011": ("PETROBRAS DISTRIBUIDORA", "Administrador Júnior"),
    "administracao_transpetro_cesgranrio_2023": ("TRANSPETRO", "Administrador"),
    "advocacia_transpetro_cesgranrio_2023": ("TRANSPETRO", "Advogado"),
    "agente_administrativo_funasa_cesgranrio_2009": ("FUNASA", "Agente Administrativo"),
    "agente_administrativo_tce_ro_cesgranrio_2007": ("TCE/RO", "Agente Administrativo"),
    "agente_censitario_administrativo_ibge_cesgranrio_2009": ("IBGE", "Agente Censitário Administrativo"),
    "agente_censitario_de_informatica_ibge_cesgranrio_2009": ("IBGE", "Agente Censitário de Informática"),
    "agente_censitario_municipal_e_supervisor_ibge_cesgranrio_2010": ("IBGE", "Agente Censitário Municipal e Supervisor"),
}

# ============================================================
# UTILITÁRIOS
# ============================================================
# Órgãos reconhecidos por substring do slug (mais específico primeiro).
# O cargo é tudo que sobra do slug antes da banca após remover o órgão.
ORGAOS_CONHECIDOS = [
    ('prefeitura_teodoro_sampaio_sp', 'PREFEITURA TEODORO SAMPAIO/SP'),
    ('prefeitura_salvador_ba', 'PREFEITURA SALVADOR/BA'),
    ('prefeitura_manaus_am', 'PREFEITURA MANAUS/AM'),
    ('assembleia_legislativa_to', 'ASSEMBLEIA LEGISLATIVA/TO'),
    ('ministerio_da_defesa', 'MINISTÉRIO DA DEFESA'),
    ('fafen_energia_rj', 'FAFEN ENERGIA/RJ'),
    ('petroquimicasuape', 'PETROQUÍMICA SUAPE'),
    ('fundacao_osorio', 'FUNDAÇÃO OSÓRIO'),
    ('banco_central', 'BANCO CENTRAL'),
    ('prominp_rj', 'PROMINP/RJ'),
    ('cefet_rj', 'CEFET/RJ'),
    ('termomacae', 'TERMO MACAÉ'),
    ('termobahia', 'TERMOBAHIA'),
    ('termoceara', 'TERMOCEARÁ'),
    ('termoacu', 'TERMOAÇU'),
    ('termorio', 'TERMORIO'),
    ('prominp', 'PROMINP'),
    ('refap', 'REFAP'),
    ('comlurb', 'COMLURB'),
    ('unirio', 'UNIRIO'),
    ('dnpm', 'DNPM'),
    ('soph', 'SOPH'),
    ('tj_ro', 'TJ/RO'),
    ('sfe_rj', 'SFE/RJ'),
    ('_cnu', 'CNU'),
    ('banco_do_brasil_s_a', 'BANCO DO BRASIL S.A.'),
    ('banco_do_brasil', 'BANCO DO BRASIL'),
    ('banco_da_amazonia', 'BANCO DA AMAZÔNIA'),
    ('banco_do_nordeste', 'BANCO DO NORDESTE'),
    ('petrobras_distribuidora', 'PETROBRAS DISTRIBUIDORA'),
    ('br_distribuidora', 'BR DISTRIBUIDORA'),
    ('petrobras', 'PETROBRAS'),
    ('tce_ro', 'TCE/RO'),
    ('tce_pe', 'TCE/PE'),
    ('see_sp', 'SEE/SP'),
    ('sead_am', 'SEAD/AM'),
    ('secad_to', 'SECAD/TO'),
    ('casa_da_moeda', 'CASA DA MOEDA'),
    ('detran_ac', 'DETRAN/AC'),
    ('bndes', 'BNDES'),
    ('ibge', 'IBGE'),
    ('chesf', 'CHESF'),
    ('epe', 'EPE'),
    ('funasa', 'FUNASA'),
    ('transpetro', 'TRANSPETRO'),
    ('banrisul', 'BANRISUL'),
    ('banese', 'BANESE'),
    ('anp', 'ANP'),
    ('liquigas', 'LIQUIGÁS'),
    ('eletronuclear', 'ELETRONUCLEAR'),
    ('decea', 'DECEA'),
]


def parse_slug_full(slug):
    partes = slug.split('_')
    banca_idx = -1
    banca = 'CESGRANRIO'
    for i, p in enumerate(partes):
        if p.lower() in ('cesgranrio', 'contemax', 'igecap'):
            banca = p.upper()
            banca_idx = i
            break
    if banca_idx >= 0 and banca_idx + 1 < len(partes):
        try:
            ano = int(partes[banca_idx + 1])
        except:
            ano = 0
    else:
        ano = 0

    # Prefixo do slug antes da banca (cargo + órgão)
    prefixo = '_'.join(partes[:banca_idx]) if banca_idx >= 0 else slug

    # Órgão: substring conhecida mais específica dentro do prefixo
    orgao = 'DESCONHECIDO'
    orgao_slug = ''
    for padrao, nome in ORGAOS_CONHECIDOS:
        if padrao in prefixo:
            orgao, orgao_slug = nome, padrao
            break

    # Cargo: prefixo sem o órgão
    if orgao_slug:
        prefixo = prefixo.replace(orgao_slug, '').strip('_')
    cargo = prefixo.replace('_', ' ').title() or 'DESCONHECIDO'
    return banca, orgao, cargo, ano


def normalizar_texto(texto):
    """Normaliza para fingerprint: minúsculas, espaços, pontuação básica.
    Aceita string (legado) ou lista de blocos (novo)."""
    if not texto:
        return ""
    if isinstance(texto, list):
        txt = ' '.join(b.get('texto', '') for b in texto)
    else:
        txt = str(texto)
    t = txt.lower()
    t = re.sub(r'\s+', ' ', t)
    t = re.sub(r'[.,;:!?]{2,}', '.', t)
    return t.strip()


def fingerprint_questao(q):
    """Fingerprint estável por CONTEÚDO: enunciado + alternativas ordenadas.

    NOTA: o gabarito NÃO entra no fingerprint. O parser novo não extrai
    gabarito (ele vem dos *_gabarito.pdf, consumidos na publicação), então
    incluí-lo impediria todo match com o legado. A igualdade de gabarito é
    reportada como coluna separada na comparação."""
    # enunciado pode ser lista de blocos (novo) ou string (legado)
    en = q.get('enunciado')
    if isinstance(en, list):
        en_txt = ' '.join(b.get('texto', '') for b in en)
    else:
        en_txt = str(en or '')

    alts = q.get('alternativas')
    if isinstance(alts, dict):
        alt_txt = ''.join(sorted(alts.values()))
    elif isinstance(alts, list):
        alt_txt = ''.join(sorted(a.get('texto', '') for a in alts))
    else:
        alt_txt = ''

    base = f"{normalizar_texto(en_txt)}|{normalizar_texto(alt_txt)}"
    return hashlib.sha256(base.encode()).hexdigest()[:16]


def carregar_legado_index():
    """Indexa questões legadas por fingerprint."""
    idx = {}
    path = DADOS_DIR / "questoes.json"
    if path.exists():
        with open(path, encoding='utf-8') as f:
            dados = json.load(f)
        for q in dados:
            fp = fingerprint_questao(q)
            idx.setdefault(fp, []).append(q)
    return idx


def extrair_questoes_piloto():
    """Extrai questões dos slugs do piloto com metadados enriquecidos."""
    legado_idx = carregar_legado_index()
    resultados = []
    comparacoes = []

    for slug in PILOTO_SLUGS:
        novo_path = LAB_DIR / slug / "novo.json"
        if not novo_path.exists():
            print(f"[AVISO] {slug}: novo.json não encontrado")
            continue

        with open(novo_path, encoding='utf-8') as f:
            data = json.load(f)

        info = data.get('info', {})
        questoes = data.get('questoes', [])

        banca, orgao_meta, cargo_meta, ano_slug = None, None, None, 0
        if slug in META_MAP:
            orgao_meta, cargo_meta = META_MAP[slug]
            banca = 'CESGRANRIO'
            _, _, _, ano_slug = parse_slug_full(slug)
        else:
            banca, orgao_meta, cargo_meta, ano_slug = parse_slug_full(slug)

        for q in questoes:
            fp = fingerprint_questao(q)

            # Enriquecer com metadados
            q_enriquecida = dict(q)
            q_enriquecida['_piloto'] = {
                'slug': slug,
                'banca': banca,
                'orgao': orgao_meta,
                'cargo': cargo_meta,
                'ano': ano_slug,
                'fingerprint': fp,
                'status': q.get('status'),
                'alertas': q.get('alertas', []),
                'bbox': q.get('bbox'),
                'pagina': q.get('pagina'),
                'metodo_extracao': q.get('metodo_extracao'),
                'secao': q.get('secao'),
                'tem_textos_apoio': bool(q.get('textos_apoio')),
                'tem_formulas': bool(q.get('formulas')),
                'tem_imagens': bool(q.get('imagens')),
                'tem_tabelas': bool(q.get('tabelas')),
                'tem_listas': bool(q.get('listas')),
            }

            resultados.append(q_enriquecida)

            # Comparação com legado
            legados = legado_idx.get(fp, [])
            if legados:
                for ql in legados:
                    comparacoes.append({
                        'fingerprint': fp,
                        'slug': slug,
                        'novo_id': q.get('id'),
                        'legado_id': ql.get('id'),
                        'novo_status': q.get('status'),
                        'legado_tag': ql.get('tag'),
                        'novo_gabarito': q.get('gabarito'),
                        'legado_gabarito': ql.get('gabarito'),
                        'enunciado_igual': normalizar_texto(q_enriquecida.get('enunciado', '')) == normalizar_texto(ql.get('enunciado', '')),
                        'diff': {
                            'enunciado_novo': normalizar_texto(q_enriquecida.get('enunciado', ''))[:200],
                            'enunciado_legado': normalizar_texto(ql.get('enunciado', ''))[:200],
                        }
                    })
            else:
                comparacoes.append({
                    'fingerprint': fp,
                    'slug': slug,
                    'novo_id': q.get('id'),
                    'legado_id': None,
                    'novo_status': q.get('status'),
                    'legado_tag': None,
                    'novo_gabarito': q.get('gabarito'),
                    'legado_gabarito': None,
                    'enunciado_igual': False,
                    'diff': {'novo_apenas': True}
                })

    return resultados, dedup_comparacoes(comparacoes)


def dedup_comparacoes(comparacoes):
    """Colapsa uma linha por fingerprint: mantém a melhor correspondência
    legado (enunciado_igual > gabarito_igual > primeira)."""
    por_fp = collections.OrderedDict()
    for c in comparacoes:
        por_fp.setdefault(c['fingerprint'], []).append(c)

    dedup = []
    for fp, grupo in por_fp.items():
        com_legado = [c for c in grupo if c['legado_id']]
        if not com_legado:
            dedup.append(grupo[0])
            continue
        melhor = max(com_legado, key=lambda c: c['enunciado_igual'])
        melhor = dict(melhor)
        melhor['n_legado_duplicatas'] = len(com_legado)
        dedup.append(melhor)
    return dedup


def gerar_relatorio_md(questoes, comparacoes):
    """Gera relatório Markdown para revisão humana."""
    from collections import Counter

    total = len(questoes)
    por_status = Counter(q['_piloto']['status'] for q in questoes)
    por_slug = Counter(q['_piloto']['slug'] for q in questoes)
    por_orgao = Counter(q['_piloto']['orgao'] for q in questoes)
    por_ano = Counter(q['_piloto']['ano'] for q in questoes)
    fingerprints_com_legado = {
        c['fingerprint'] for c in comparacoes if c['legado_id']
    }
    fingerprints_novo = {q['_piloto']['fingerprint'] for q in questoes}
    com_legado = len(fingerprints_com_legado & fingerprints_novo)
    so_novo = len(fingerprints_novo - fingerprints_com_legado)
    alertas_total = sum(len(q['_piloto']['alertas']) for q in questoes)
    q_com_alertas = sum(1 for q in questoes if q['_piloto']['alertas'])

    lines = []
    lines.append("# Relatório do Piloto Revisado")
    lines.append("")
    lines.append(f"**Total questões:** {total}")
    lines.append(f"**Provas:** {len(PILOTO_SLUGS)}")
    lines.append(f"**Com correspondência no legado:** {com_legado}")
    lines.append(f"**Somente no novo:** {so_novo}")
    lines.append(f"**Questões com alertas:** {q_com_alertas} ({alertas_total} alertas total)")
    lines.append("")

    lines.append("## Por Status")
    for st, cnt in por_status.most_common():
        lines.append(f"- {st}: {cnt}")
    lines.append("")

    lines.append("## Por Órgão")
    for org, cnt in por_orgao.most_common():
        lines.append(f"- {org}: {cnt}")
    lines.append("")

    lines.append("## Por Ano")
    for ano, cnt in sorted(por_ano.items()):
        lines.append(f"- {ano}: {cnt}")
    lines.append("")

    lines.append("## Por Prova (slug)")
    for slug, cnt in por_slug.most_common():
        qslug = [q for q in questoes if q['_piloto']['slug'] == slug]
        st = Counter(q['_piloto']['status'] for q in qslug)
        lines.append(f"- {slug}: {cnt} q | {dict(st)}")
    lines.append("")

    lines.append("## Comparação Novo vs Legado")
    lines.append("")
    lines.append("| Fingerprint | Slug | Novo ID | Legado ID | Status Novo | Tag Legado | Enunc. Igual? | Gab. Novo | Gab. Legado |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for c in comparacoes[:100]:  # limitar no MD
        lines.append(f"| {c['fingerprint']} | {c['slug']} | {c['novo_id'] or '-'} | {c['legado_id'] or '-'} | {c['novo_status']} | {c['legado_tag'] or '-'} | {'✓' if c['enunciado_igual'] else '✗'} | {c['novo_gabarito'] or '—'} | {c['legado_gabarito'] or '—'} |")
    lines.append("")

    lines.append("## Questões INCOMPLETA conhecidas (devem permanecer)")
    for q in questoes:
        if q['_piloto']['status'] == 'INCOMPLETA':
            lines.append(f"- {q['_piloto']['slug']} | {q.get('id')} | alertas={q['_piloto']['alertas']}")
    lines.append("")

    lines.append("## Questões REVISAR (amostra para revisão visual)")
    revisar = [q for q in questoes if q['_piloto']['status'] == 'REVISAR'][:30]
    for q in revisar:
        lines.append(f"- {q['_piloto']['slug']} | {q.get('id')} | alertas={q['_piloto']['alertas']} | bbox={q['_piloto']['bbox']}")
    lines.append("")

    return '\n'.join(lines)


def main():
    print("=== PILOTO REVISADO ===")
    print(f"Slugs selecionados: {len(PILOTO_SLUGS)}")
    for s in PILOTO_SLUGS:
        print(f"  - {s}")

    questoes, comparacoes = extrair_questoes_piloto()
    print(f"\nExtraídas: {len(questoes)} questões")
    print(f"Comparações: {len(comparacoes)}")

    # Salvar JSONL
    with open(SAIDA_DIR / "piloto_questoes.jsonl", 'w', encoding='utf-8') as f:
        for q in questoes:
            f.write(json.dumps(q, ensure_ascii=False) + '\n')

    with open(SAIDA_DIR / "piloto_comparacao.jsonl", 'w', encoding='utf-8') as f:
        for c in comparacoes:
            f.write(json.dumps(c, ensure_ascii=False) + '\n')

    # Relatório MD
    md = gerar_relatorio_md(questoes, comparacoes)
    with open(SAIDA_DIR / "piloto_relatorio.md", 'w', encoding='utf-8') as f:
        f.write(md)

    print(f"\nArquivos gerados em {SAIDA_DIR}:")
    print(f"  - piloto_questoes.jsonl ({len(questoes)} linhas)")
    print(f"  - piloto_comparacao.jsonl ({len(comparacoes)} linhas)")
    print(f"  - piloto_relatorio.md")

    # Estatísticas finais
    from collections import Counter
    st = Counter(q['_piloto']['status'] for q in questoes)
    print(f"\nDistribuição de status: {dict(st)}")


if __name__ == "__main__":
    main()