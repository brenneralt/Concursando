#!/usr/bin/env python3
"""Publica questões APROVADA + REVISAR (tagged) em laboratorio/publicado.json e data/questoes.json."""
import json, glob, os, re, shutil

# Mapeamento slug -> (orgao, cargo)
META = {
 'administracao_bndes_cesgranrio_2008': ('BNDES', 'Administrador'),
 'administracao_bndes_cesgranrio_2013': ('BNDES', 'Administrador'),
 'administracao_chesf_cesgranrio_2012': ('CHESF', 'Administrador'),
 'administracao_escolar_ibge_cesgranrio_2013': ('IBGE', 'Administrador Escolar'),
 'administracao_geral_epe_cesgranrio_2006': ('EPE', 'Administrador'),
 'administracao_junior_petrobras_distribuidora_cesgranrio_2011': ('PETROBRAS DISTRIBUIDORA', 'Administrador Júnior'),
 'administracao_transpetro_cesgranrio_2023': ('TRANSPETRO', 'Administrador'),
 'advocacia_transpetro_cesgranrio_2023': ('TRANSPETRO', 'Advogado'),
 'agente_administrativo_funasa_cesgranrio_2009': ('FUNASA', 'Agente Administrativo'),
 'agente_administrativo_tce_ro_cesgranrio_2007': ('TCE/RO', 'Agente Administrativo'),
 'agente_censitario_administrativo_ibge_cesgranrio_2009': ('IBGE', 'Agente Censitário Administrativo'),
 'agente_censitario_de_informatica_ibge_cesgranrio_2009': ('IBGE', 'Agente Censitário de Informática'),
 'agente_censitario_municipal_e_supervisor_ibge_cesgranrio_2010': ('IBGE', 'Agente Censitário Municipal e Supervisor'),
}

publicadas = []
novas_oficiais = []
base_oficial = json.load(open('data/questoes.json'))
ids_existentes = {q['id'] for q in base_oficial}

for f in sorted(glob.glob('laboratorio/*/novo.json')):
    slug = os.path.basename(os.path.dirname(f))
    d = json.load(open(f))
    orgao, cargo = META.get(slug, ('CESGRANRIO', slug.replace('_',' ').title()))
    for q in d['questoes']:
        if q.get('status') not in ('APROVADA', 'REVISAR'):
            continue
        qid = q['id']
        m = re.search(r'_(\d{4})_Q\d+$', qid)
        ano = int(m.group(1)) if m else 2000
        enunciado = ' '.join(b.get('texto','') for b in (q.get('enunciado') or []))
        alts = sorted(q.get('alternativas') or [], key=lambda x: x['letra'])
        alternativas = {a['letra']: a['texto'] for a in alts}
        tag = 'REVISAR' if q['status'] == 'REVISAR' else 'APROVADA'

        registro_pub = {
            'slug': slug, 'id': qid, 'numero': q['numero'], 'status': q['status'],
            'tag': tag, 'pagina': q.get('pagina'), 'enunciado': enunciado,
            'comando': q.get('comando',''), 'alternativas': alternativas,
            'alertas': q.get('alertas', []), 'source_pdf': q.get('source_pdf'),
        }
        publicadas.append(registro_pub)

        # Validar contiguidade A..E antes de promover
        letras = sorted(alternativas.keys())
        esperadas = [chr(ord('A') + i) for i in range(len(letras))]
        if letras != esperadas:
            continue  # pula questões com alternativas não-contíguas

        if qid not in ids_existentes:
            oficial = {
                'id': qid, 'banca': 'CESGRANRIO', 'ano': ano, 'orgao': orgao,
                'cargo': cargo, 'nivel': 'Médio', 'disciplina': 'Administração',
                'assunto': 'Administração', 'enunciado': enunciado,
                'alternativas': alternativas, 'gabarito': None, 'anulada': False,
                'tag': tag,
            }
            novas_oficiais.append(oficial)
            ids_existentes.add(qid)

os.makedirs('laboratorio', exist_ok=True)
with open('laboratorio/publicado.json','w',encoding='utf-8') as fh:
    json.dump({'total': len(publicadas), 'questoes': publicadas}, fh, ensure_ascii=False, indent=2)

# Backup do original antes de modificar
shutil.copy2('data/questoes.json', 'data/questoes.json.bak')
base_oficial.extend(novas_oficiais)
with open('data/questoes.json','w',encoding='utf-8') as fh:
    json.dump(base_oficial, fh, ensure_ascii=False, indent=2)

from collections import Counter
print('Total publicadas (laboratorio/publicado.json):', len(publicadas))
print(Counter(q['tag'] for q in publicadas))
print('Novas inseridas em data/questoes.json:', len(novas_oficiais))
print('Total data/questoes.json agora:', len(base_oficial))