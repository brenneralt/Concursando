#!/usr/bin/env python3
"""Gera relatório comparativo markdown a partir dos relatorio.json do laboratório."""
import json, glob, os

ROTULOS = {
    'administracao_bndes_cesgranrio_2008': 'BNDES Administração 2008',
    'administracao_bndes_cesgranrio_2013': 'BNDES Administração 2013',
    'administracao_chesf_cesgranrio_2012': 'CHESF Administração 2012',
    'administracao_escolar_ibge_cesgranrio_2013': 'IBGE Escolar 2013',
    'administracao_geral_epe_cesgranrio_2006': 'EPE Administração 2006',
    'administracao_junior_petrobras_distribuidora_cesgranrio_2011': 'Petrobras Distribuidora (Admin. Júnior) 2011',
    'administracao_transpetro_cesgranrio_2023': 'Transpetro Administração 2023',
    'advocacia_transpetro_cesgranrio_2023': 'Transpetro Advocacia 2023',
    'agente_administrativo_funasa_cesgranrio_2009': 'Funasa Agente Administrativo 2009',
    'agente_administrativo_tce_ro_cesgranrio_2007': 'TCE-RO Agente Administrativo 2007',
    'agente_censitario_administrativo_ibge_cesgranrio_2009': 'IBGE Censitário Administrativo 2009',
    'agente_censitario_de_informatica_ibge_cesgranrio_2009': 'IBGE Censitário Informática 2009',
    'agente_censitario_municipal_e_supervisor_ibge_cesgranrio_2010': 'IBGE Municipal e Supervisor 2010',
    'agente_da_autoridade_de_transito_detran_ac_cesgranrio_2009': 'DETRAN-AC 2009 (digitalizado, sem texto)',
}

relatorios = []
for f in sorted(glob.glob('laboratorio/*/relatorio.json')):
    d = json.load(open(f))
    slug = os.path.basename(os.path.dirname(f))
    total = d['contagem']['novo']
    aprov = d['qualidade_novo']['por_status'].get('APROVADA', 0)
    revis = d['qualidade_novo']['por_status'].get('REVISAR', 0)
    incompl = d['qualidade_novo']['por_status'].get('INCOMPLETA', 0)
    media_text = d['alternativas']['media_com_texto_novo']
    mediana = d['enunciado']['similarity_mediana']
    antigo = d['contagem']['antigo']
    comuns = d['contagem']['comuns']
    completas = d['alternativas'].get('completas_A_E_novo', 0)
    relatorios.append((slug, total, antigo, comuns, aprov, revis, incompl, media_text, mediana, completas))

lines = [
    '# Relatório Comparativo do Parser Lab (branch `feat/parser-novo`)',
    '',
    'Gerado por `parser_lab/gerar_relatorio.py` a partir dos `relatorio.json` de cada PDF em `laboratorio/<slug>/`.',
    '',
    'Métricas observáveis da execução lado a lado (parser novo vs. parser legado na mesma entrada).',
    'Não há alegação de acurácia: os números descrevem o que cada pipeline extraiu, e a conferência',
    'visual caso a caso deve ser feita na UI `/laboratorio-parser` (colunas A: antigo, B: novo, C: PDF).',
    '',
    '## Resumo por PDF',
    '',
    '| Prova | Novo | Legado | Comuns | Aprovada | Revisar | Incompleta | A–E completas | Similarid. enunciado (mediana) |',
    '|---|---:|---:|---:|---:|---:|---:|---:|---:|'
]
for slug, total, antigo, comuns, aprov, revis, incompl, media_text, mediana, completas in relatorios:
    nome = ROTULOS.get(slug, slug)
    sem_comparavel = comuns == 0
    mediana_s = '— (sem comuns)' if sem_comparavel else f'{mediana:.3f}'
    lines.append(f'| {nome} | {total} | {antigo} | {comuns} | {aprov} | {revis} | {incompl} | {completas} | {mediana_s} |')

lines.extend([
    '',
    '## Leituras dos dados',
    '',
    '- **Estabilidade de texto:** nas 12 provas com pares comparáveis, a similaridade mediana de enunciado fica entre 0,980 e 0,987 — o texto dos enunciados comuns permanece estável entre os dois parsers.',
    '- **Cobertura:** o parser novo recupera mais questões nas provas de layout antigo (EPE 2006: 50 vs. 35; IBGE Censitário 2009: 50 vs. 23; IBGE Informática 2009: 60 vs. 23; IBGE Municipal 2010: 60 vs. 0). Parte da diferença vem do parser legado descartar questões sem gabarito em `build_dataset`.',
    '- **CHESF 2012 (33 vs. 26, comuns=9):** os dois pipelines divergem na detecção de início de questão; conferir as 24 exclusivas do novo e as 17 exclusivas do antigo na UI antes de qualquer decisão.',
    '- **Casos INCOMPLETA conhecidos (não são defeitos de extração):**',
    '  - Petrobras 2011 Q55 — alternativas ausentes do PDF (enunciado é continuação de texto de apoio).',
    '  - Funasa 2009 Q18 — alternativas caem na página seguinte, fora do intervalo da questão.',
    '  - IBGE Informática 2009 Q44 — alternativas gráficas (marcadores presentes, texto não extraível).',
    '- **DETRAN-AC 2009:** PDF digitalizado (imagem), 0 questões nos dois parsers; exigiria OCR para qualquer avaliação.',
    '- **Limitações herdadas do legado** (ver Etapa 1 acima): sem `page`/`bbox`/`source_pdf`, 61 gabaritos nulos, 58 pares de alternativas duplicadas no banco oficial.',
    '',
    '## Como reproduzir',
    '',
    '```bash',
    '# Regenerar um PDF específico (grava em laboratorio/<slug>/):',
    'python3 -m parser_lab.rodar --pdf data/raw_pdfs/<arquivo>.pdf',
    '',
    '# Suíte de regressão:',
    'python3 -m pytest parser_lab/testes/test_regression.py -v',
    '',
    '# Regenerar este relatório:',
    'python3 parser_lab/gerar_relatorio.py > docs/RELATORIO_LAB.md',
    '```',
    ''
])
print('\n'.join(lines))