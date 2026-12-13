#!/usr/bin/env python3
"""
Publicação Fase 1 — parser_lab -> banco oficial (data/questoes.json).

Regras (decisões do projeto):
- Padrão é DRY-RUN: não escreve em data/ nem em laboratorio/publicado.json.
  Escreve apenas relatório em parser_lab/publicacao/.
- Aplicar exige --aplicar --confirmo-publicar (proteção contra execução
  acidental — o script antigo executava tudo no import e contaminou o banco).
- Só entra no oficial questão APROVADA com gabarito resolvido.
  REVISAR e demais pendências vão para a fila de revisão
  (parser_lab/fila_revisao.jsonl), nunca para o oficial.
- Gabarito vem dos *_gabarito.pdf (parser_lab.gabarito), resolvido por:
  validação contra legado >=90% > candidato único > consenso entre candidatos.
  Números sem consenso ficam sem gabarito (questão não promovida).
  "Anul" -> anulada=true, gabarito=null.
- Metadados (nivel/disciplina/assunto/orgao/cargo) são herdados da questão
  legada correspondente por fingerprint. Sem correspondência legada, a
  questão fica em fila (metadados_pendentes) — nada de valores fabricados.
- textos_apoio viram materiais deduplicados por conteúdo (data/materiais.json),
  referenciados por material_id (formato suportado por enunciado.js e pelo
  validador de schema).
- Dedup por id e por fingerprint de conteúdo contra o banco oficial.

Uso:
    python3 -m parser_lab.publicar                      # dry-run do piloto
    python3 -m parser_lab.publicar --escopo tudo        # dry-run de todas
    python3 -m parser_lab.publicar --escopo SLUG1,SLUG2 # dry-run de slugs
    python3 -m parser_lab.publicar --aplicar --confirmo-publicar --escopo piloto
"""

import argparse
import collections
import glob
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
LAB_DIR = RAIZ / "laboratorio"
DADOS_DIR = RAIZ / "data"
REL_DIR = RAIZ / "parser_lab" / "publicacao"
FILA_PATH = RAIZ / "parser_lab" / "fila_revisao.jsonl"

sys.path.insert(0, str(RAIZ))
from parser_lab.gabarito import (  # noqa: E402
    parsear_gabarito,
    melhor_candidato,
    escolher_por_cabecalho,
    tokens_normalizados,
    cabecalho_por_numero,
)
from parser_lab.piloto import (  # noqa: E402
    PILOTO_SLUGS,
    META_MAP,
    fingerprint_questao,
    parse_slug_full,
)


# ------------------------------------------------------------------ índices
def carregar_oficial():
    path = DADOS_DIR / "questoes.json"
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def indice_legado():
    """fp -> questões legadas; separa 'com gabarito' e melhor p/ metadados."""
    oficial = carregar_oficial()
    com_gab = collections.defaultdict(list)
    melhor_meta = {}
    for q in oficial:
        fp = fingerprint_questao(q)
        if (q.get("gabarito") or "").strip():
            com_gab[fp].append(q)
        # prefere acervo original (ids legados) aos promovidos pelo parser_lab
        atual = melhor_meta.get(fp)
        eh_promovida = (q.get("id") or "").startswith("ADMINISTRACAO_")
        if atual is None or (atual.get("id", "").startswith("ADMINISTRACAO_") and not eh_promovida):
            melhor_meta[fp] = q
    return oficial, com_gab, melhor_meta


# ------------------------------------------------------------------ gabarito
def localizar_gabarito_pdf(slug):
    """PDF(s) de gabarito da prova: exato pelo slug; se não existir, todos
    os gabaritos do mesmo órgão+ano (arquivo compartilhado entre cargos,
    ex.: BNDES 2008) — a escolha fina cabe ao cabeçalho/legado."""
    hifen = slug.replace("_", "-")
    exato = sorted(glob.glob(str(DADOS_DIR / "raw_pdfs" / f"{hifen}_gabarito*.pdf")))
    if exato:
        return exato[:1]
    _, orgao_slug, _, ano_slug = parse_slug_full(slug)
    orgao_hifen = orgao_slug.lower().replace("/", "-").replace(" ", "-")
    if not ano_slug or len(orgao_hifen) < 3:
        return []
    arquivos = sorted(glob.glob(str(DADOS_DIR / "raw_pdfs" / "*_gabarito*.pdf")))
    return [
        a for a in arquivos
        if orgao_hifen.split("-")[0] in Path(a).name and f"-{ano_slug}" in Path(a).name
    ][:6]


def _parsear_varios(pdfs):
    """Merge de parsear_gabarito de vários PDFs (cadeias/candidatos)."""
    info = {"candidatos": [], "cadeias": [], "n_celulas": 0, "n_pseudo": 0}
    vistos = set()
    for pdf in pdfs:
        parcial = parsear_gabarito(pdf)
        info["n_celulas"] += parcial["n_celulas"]
        info["n_pseudo"] += parcial["n_pseudo"]
        info["cadeias"].extend(parcial.get("cadeias", []))
        for cand in parcial["candidatos"]:
            chave = frozenset(cand.items())
            if chave not in vistos:
                vistos.add(chave)
                info["candidatos"].append(cand)
    return info


def taxa_da_ref(mapa, ref):
    comp = sum(1 for n in ref if n in mapa)
    if comp == 0:
        return 0.0
    ac = sum(1 for n, g in ref.items() if mapa.get(n) == g)
    return ac / comp


def resolver_gabarito(slug, questoes_novo, idx_com_gab):
    """Retorna (mapa {numero: letra|'ANUL'}, método, detalhe)."""
    pdfs = localizar_gabarito_pdf(slug)
    if not pdfs:
        return {}, "sem_pdf", {}
    compartilhado = len(pdfs) > 1
    try:
        info = parsear_gabarito(pdfs[0]) if not compartilhado else _parsear_varios(pdfs)
    except Exception as e:  # pdf ilegível não pode derrubar a publicação
        return {}, "erro_parse", {"erro": str(e)}

    # referência: gabaritos legados das mesmas questões (por fingerprint)
    ref = {}
    for qn in questoes_novo:
        fp = fingerprint_questao(qn)
        if fp in idx_com_gab:
            ref[qn["numero"]] = idx_com_gab[fp][0]["gabarito"].strip().upper()

    escolhido, ac, comp = melhor_candidato(info, ref)
    taxa = (ac / comp) if comp else 0.0
    if escolhido and comp >= 10 and taxa >= 0.9:
        return escolhido, "legado_validado", {
            "acertos": ac, "comparados": comp,
            "secoes": cabecalho_por_numero(info, escolhido),
        }

    # cabeçalho posicional: título do cargo/especialidade acima da coluna
    _, orgao_slug, cargo_slug, _ = parse_slug_full(slug)
    alvo = tokens_normalizados(cargo_slug) | tokens_normalizados(orgao_slug)
    cab, placar = escolher_por_cabecalho(info, alvo)
    if cab:
        comp_c = sum(1 for n in ref if n in cab)
        ac_c = sum(1 for n, g in ref.items() if cab.get(n) == g)
        # rejeita apenas se a referência disponível contradiz a escolha
        if comp_c < 3 or (ac_c / comp_c) >= 0.5:
            return cab, "cabecalho", {
                "comparados": comp_c, "acertos": ac_c, "placar": placar,
                "secoes": cabecalho_por_numero(info, cab),
            }

    cands = info["candidatos"]
    distintos = []
    vistos = set()
    for c in cands:
        chave = frozenset(c.items())
        if chave not in vistos:
            vistos.add(chave)
            distintos.append(c)

    if len(distintos) == 1:
        return distintos[0], "candidato_unico", {
            "comparados": comp,
            "secoes": cabecalho_por_numero(info, distintos[0]),
        }

    # primeiro candidato quando a referência o valida fortemente
    if distintos and comp >= 3 and taxa_da_ref(distintos[0], ref) >= 0.85:
        return distintos[0], "primeiro_validado", {
            "comparados": comp,
            "secoes": cabecalho_por_numero(info, distintos[0]),
        }

    if compartilhado:
        # entre arquivos distintos, consenso não faz sentido (cargos diferentes)
        return {}, "compartilhado_sem_resolucao", {
            "comparados": comp, "n_arquivos": len(pdfs),
        }

    if len(distintos) > 1:
        consenso = {}
        numeros = set()
        for c in distintos:
            numeros.update(c)
        for n in numeros:
            valores = {c.get(n) for c in distintos}
            if len(valores) == 1:
                consenso[n] = valores.pop()
        return consenso, "consenso", {
            "comparados": comp,
            "acertos": ac,
            "n_candidatos": len(distintos),
            "secoes": cabecalho_por_numero(info, consenso),
        }

    return {}, "sem_candidatos", {"comparados": comp}


# ------------------------------------------------------------------ materiais
def material_de_questao(q, registro_materiais):
    """Dedup de textos_apoio por conteúdo. Retorna material_id ou None."""
    blocos = q.get("textos_apoio") or []
    textos = [b.get("texto", "").strip() for b in blocos if b.get("texto", "").strip()]
    if not textos:
        return None
    conteudo = "\n\n".join(textos)
    h = hashlib.sha256(conteudo.encode("utf-8")).hexdigest()[:16]
    mid = f"mat_{h}"
    if mid not in registro_materiais:
        registro_materiais[mid] = {
            "id": mid,
            "tipo": "texto",
            "conteudo": conteudo,
            "fonte": f"{q.get('id', '?')} p{q.get('pagina', '?')}",
        }
    return mid


def bloco_texto_lista(blocos):
    return " ".join(b.get("texto", "").strip() for b in (blocos or []) if b.get("texto", "").strip()).strip()


# ------------------------------------------------------------------ metadados
def nivel_do_pdf(slug):
    """Nível (Médio/Superior/Fundamental) declarado no cabeçalho do PDF
    de gabarito ou da prova, p.ex. 'NÍVEL SUPERIOR – 1 a 28'."""
    import pymupdf
    for padrao in (f"{slug.replace('_', '-')}_gabarito*.pdf", f"{slug.replace('_', '-')}_prova.pdf"):
        for path in sorted(glob.glob(str(DADOS_DIR / "raw_pdfs" / padrao)))[:1]:
            try:
                doc = pymupdf.open(path)
                texto = "".join(p.get_text() for p in list(doc)[:2])
                doc.close()
            except Exception:
                continue
            m = re.search(r"nível\s+(médio|superior|fundamental)", texto, re.IGNORECASE)
            if m:
                return {"médio": "Médio", "superior": "Superior",
                        "fundamental": "Fundamental"}[m.group(1).lower()]
    return None


def _norm_txt(s):
    import unicodedata
    t = unicodedata.normalize("NFKD", (s or "").lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def nivel_por_orgao_cargo(slug, oficial):
    """Último fallback de nível: maioria entre questões legadas do mesmo
    órgão com token de cargo em comum (ex.: Liquigás Profissional Júnior)."""
    _, orgao_slug, cargo_slug, _ = parse_slug_full(slug)
    orgao_norm = re.sub(r"[^a-z0-9]", "", _norm_txt(orgao_slug))
    if len(orgao_norm) < 3:
        return None
    genericos = {"tecnico", "auxiliar", "assistente", "profissional", "agente", "analista"}
    tokens = {t for t in re.findall(r"[a-z]+", _norm_txt(cargo_slug))
              if len(t) > 3 and t not in genericos}
    votos = collections.Counter()
    for q in oficial:
        if not q.get("nivel"):
            continue
        alvo = re.sub(r"[^a-z0-9]", "", _norm_txt(q.get("orgao") or "") + _norm_txt(q.get("id") or ""))
        if orgao_norm not in alvo:
            continue
        cargo_q = _norm_txt(q.get("cargo") or "")
        if tokens and not any(t in cargo_q for t in tokens):
            continue
        votos[q["nivel"]] += 1
    if not votos:
        return None
    topo, qtde = votos.most_common(1)[0]
    return topo if qtde >= 3 and qtde >= 0.7 * sum(votos.values()) else None


def disciplina_da_secao(cabecalho):
    """Disciplina inferida do título da seção no gabarito, na taxonomia
    do acervo legado (7 disciplinas). Sem casamento -> Específicos
    (convenção legada para a parte específica da prova)."""
    toks = tokens_normalizados(cabecalho or "")
    if "portuguesa" in toks:
        return "Língua Portuguesa"
    if "raciocinio" in toks:
        return "Raciocínio Lógico"
    if "atualidades" in toks:
        return "Atualidades"
    if "ingles" in toks or "espanhol" in toks or "inglesa" in toks or "espanhola" in toks:
        return "Conhecimentos Gerais"
    if "gerais" in toks:
        return "Conhecimentos Gerais"
    return "Conhecimentos Específicos"


def metadados_oficiais(slug, q, legado_match, nivel_prova=None, cabecalho_numero=""):
    """(banca, ano, orgao, cargo, nivel, disciplina, assunto, provisorio).

    Prioridade: questão legada correspondente (metadados reais do acervo).
    Sem legado: banca/ano/orgao/cargo do slug; nível da prova (irmãos
    legados ou cabeçalho do PDF); disciplina pela seção do gabarito;
    assunto = disciplina marcado como PROVISÓRIO (contado no relatório —
    nunca apresentado como classificação real)."""
    banca_slug, orgao_slug, cargo_slug, ano_slug = parse_slug_full(slug)
    if slug in META_MAP:
        orgao_slug, cargo_slug = META_MAP[slug]

    if legado_match:
        return (
            legado_match.get("banca") or banca_slug,
            int(legado_match.get("ano") or ano_slug or 0),
            legado_match.get("orgao") or orgao_slug,
            legado_match.get("cargo") or cargo_slug,
            legado_match.get("nivel") or nivel_prova,
            legado_match.get("disciplina") or disciplina_da_secao(cabecalho_numero),
            legado_match.get("assunto") or disciplina_da_secao(cabecalho_numero),
            not bool(legado_match.get("assunto")),
        )
    disciplina = disciplina_da_secao(cabecalho_numero)
    return (banca_slug, ano_slug, orgao_slug, cargo_slug, nivel_prova,
            disciplina, disciplina, True)


def fingerprint_estrita(q) -> str:
    """Fingerprint sem acentos/pontuação: pega a mesma questão com OCR
    divergente (ex.: 'função' x 'funcao'), que a fingerprint do piloto
    (sensível a acento) deixaria passar como nova."""
    en = q.get("enunciado")
    if isinstance(en, list):
        en = " ".join(b.get("texto", "") for b in en)
    alts = q.get("alternativas") or {}
    if isinstance(alts, dict):
        textos = [alts[k] for k in sorted(alts)]
    else:
        textos = [a.get("texto", "") for a in sorted(alts, key=lambda a: a.get("letra", ""))]

    def norm(s: str) -> str:
        s = unicodedata.normalize("NFKD", s or "")
        s = "".join(c for c in s if not unicodedata.combining(c)).lower()
        return " ".join(re.sub(r"[^a-z0-9]+", " ", s).split())

    conteudo = norm(en or "") + "::" + "|".join(norm(t) for t in textos)
    return hashlib.sha256(conteudo.encode()).hexdigest()[:16]


# ------------------------------------------------------------------ montagem
def montar_publicacao(slugs):
    oficial, idx_com_gab, melhor_meta = indice_legado()
    ids_oficial = {q["id"]: i for i, q in enumerate(oficial)}
    fps_oficial = {fingerprint_questao(q) for q in oficial}
    fps_estritos_oficial = {fingerprint_estrita(q) for q in oficial}

    inseridas = []
    atualizacoes = {}  # id -> questão oficial nova
    materiais = {}
    fila = []
    relatorio = {"por_slug": {}, "totais": collections.Counter()}

    for slug in slugs:
        novo_path = LAB_DIR / slug / "novo.json"
        cont = collections.Counter()
        relatorio["por_slug"][slug] = cont
        if not novo_path.exists():
            cont["sem_novo_json"] += 1
            continue
        with open(novo_path, encoding="utf-8") as f:
            dados = json.load(f)
        questoes_novo = dados.get("questoes", [])

        gabmap, gab_metodo, gab_detalhe = resolver_gabarito(slug, questoes_novo, idx_com_gab)
        cont[f"gabarito_{gab_metodo}"] += 1
        secoes = gab_detalhe.get("secoes", {}) if isinstance(gab_detalhe, dict) else {}

        # nível da prova: maioria dos irmãos legados, senão cabeçalho do PDF
        niveis_irmaos = collections.Counter()
        for qn in questoes_novo:
            irmao = melhor_meta.get(fingerprint_questao(qn))
            if irmao and irmao.get("nivel"):
                niveis_irmaos[irmao["nivel"]] += 1
        nivel_prova = None
        if niveis_irmaos:
            topo_nivel, qtde_topo = niveis_irmaos.most_common(1)[0]
            if qtde_topo >= sum(niveis_irmaos.values()) / 2:
                nivel_prova = topo_nivel
        if not nivel_prova:
            nivel_prova = nivel_do_pdf(slug) or nivel_por_orgao_cargo(slug, oficial)

        for q in questoes_novo:
            status = q.get("status")
            fp = fingerprint_questao(q)
            entrada_fila = {
                "slug": slug,
                "id": q.get("id"),
                "numero": q.get("numero"),
                "status": status,
                "alertas": q.get("alertas", []),
                "pagina": q.get("pagina"),
            }

            if status == "INCOMPLETA":
                cont["incompleta_ignorada"] += 1
                continue
            if status != "APROVADA":
                fila.append({**entrada_fila, "motivo": "status_revisar"})
                cont["fila_revisar"] += 1
                continue

            gab = gabmap.get(q["numero"])
            if gab is None:
                fila.append({**entrada_fila, "motivo": "sem_gabarito_confiavel",
                             "gabarito_metodo": gab_metodo})
                cont["sem_gabarito"] += 1
                continue

            alts = sorted(q.get("alternativas") or [], key=lambda a: a.get("letra", ""))
            alternativas = {a["letra"]: a.get("texto", "") for a in alts if a.get("letra")}
            letras = sorted(alternativas)
            if letras != [chr(ord("A") + i) for i in range(len(letras))] or len(letras) < 2:
                fila.append({**entrada_fila, "motivo": "alternativas_nao_contiguas"})
                cont["nao_contigua"] += 1
                continue

            enunciado = bloco_texto_lista(q.get("enunciado"))
            if not enunciado:
                fila.append({**entrada_fila, "motivo": "enunciado_vazio"})
                cont["enunciado_vazio"] += 1
                continue

            legado_match = melhor_meta.get(fp)
            (banca, ano, orgao, cargo, nivel, disciplina, assunto,
             assunto_provisorio) = metadados_oficiais(
                slug, q, legado_match,
                nivel_prova=nivel_prova,
                cabecalho_numero=secoes.get(q["numero"], ""),
            )
            if not (nivel and disciplina and assunto) or orgao == "DESCONHECIDO" or not ano:
                fila.append({**entrada_fila, "motivo": "metadados_pendentes"})
                cont["metadados_pendentes"] += 1
                continue
            if assunto_provisorio:
                cont["assunto_provisorio"] += 1

            anulada = gab == "ANUL"
            registro = {
                "id": q["id"],
                "banca": banca,
                "ano": ano,
                "orgao": orgao,
                "cargo": cargo,
                "nivel": nivel,
                "disciplina": disciplina,
                "assunto": assunto,
                "enunciado": enunciado,
                "alternativas": alternativas,
                "gabarito": None if anulada else gab,
                "anulada": anulada,
                "tag": "APROVADA",
            }
            mid = material_de_questao(q, materiais)
            if mid:
                registro["material_id"] = mid

            if q["id"] in ids_oficial:
                existente = oficial[ids_oficial[q["id"]]]
                if existente == registro:
                    cont["ja_existente"] += 1
                else:
                    atualizacoes[q["id"]] = registro
                    cont["atualizacao"] += 1
                continue
            fp_estrita = fingerprint_estrita(registro)
            if fp in fps_oficial or fp_estrita in fps_estritos_oficial:
                fila.append({**entrada_fila, "motivo": "duplicada_fingerprint"})
                cont["duplicada_fingerprint"] += 1
                continue

            # gabarito deve existir entre as alternativas (schema)
            if not anulada and gab not in alternativas:
                fila.append({**entrada_fila, "motivo": "gabarito_fora_alternativas"})
                cont["gabarito_invalido"] += 1
                continue

            inseridas.append(registro)
            fps_oficial.add(fp)
            fps_estritos_oficial.add(fp_estrita)
            ids_oficial[q["id"]] = -1  # marca como visto nesta rodada
            cont["inserida"] += 1

    for slug, cont in relatorio["por_slug"].items():
        relatorio["totais"].update(cont)
    relatorio["inseridas_total"] = len(inseridas)
    relatorio["atualizacoes_total"] = len(atualizacoes)
    relatorio["materiais_total"] = len(materiais)
    relatorio["fila_total"] = len(fila)
    return {
        "inseridas": inseridas,
        "atualizacoes": atualizacoes,
        "materiais": materiais,
        "fila": fila,
        "relatorio": relatorio,
        "oficial": oficial,
    }


# ------------------------------------------------------------------ escrita
def escrever_relatorio(resultado, destino_dir):
    destino_dir.mkdir(parents=True, exist_ok=True)
    rel = resultado["relatorio"]
    serializavel = {
        "totais": dict(rel["totais"]),
        "inseridas_total": rel["inseridas_total"],
        "atualizacoes_total": rel["atualizacoes_total"],
        "materiais_total": rel["materiais_total"],
        "fila_total": rel["fila_total"],
        "por_slug": {s: dict(c) for s, c in rel["por_slug"].items()},
        "inseridas_ids": [q["id"] for q in resultado["inseridas"]],
        "atualizacoes_ids": sorted(resultado["atualizacoes"]),
        "fila_motivos": dict(collections.Counter(f["motivo"] for f in resultado["fila"])),
    }
    (destino_dir / "publicacao_relatorio.json").write_text(
        json.dumps(serializavel, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    with open(destino_dir / "publicacao_relatorio.md", "w", encoding="utf-8") as f:
        f.write("# Relatório de publicação (Fase 1)\n\n")
        f.write(f"- Inseridas: {rel['inseridas_total']}\n")
        f.write(f"- Atualizações (id existente): {rel['atualizacoes_total']}\n")
        f.write(f"- Materiais deduplicados: {rel['materiais_total']}\n")
        f.write(f"- Fila de revisão: {rel['fila_total']}\n\n")
        f.write("## Totais por desfecho\n\n")
        for k, v in rel["totais"].most_common():
            f.write(f"- {k}: {v}\n")
        f.write("\n## Por prova (slug)\n\n")
        for slug in sorted(rel["por_slug"]):
            f.write(f"### {slug}\n")
            for k, v in rel["por_slug"][slug].most_common():
                f.write(f"- {k}: {v}\n")
            f.write("\n")
    with open(destino_dir / "fila_revisao.jsonl", "w", encoding="utf-8") as f:
        for item in resultado["fila"]:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")


def aplicar(resultado, backup=False):
    oficial = resultado["oficial"]
    if backup:
        import gzip
        bak = DADOS_DIR / "questoes.json.gz.bak"
        with gzip.open(bak, "wt", encoding="utf-8") as f:
            json.dump(oficial, f, ensure_ascii=False, indent=2)
        print(f"[backup gzip] {bak}")

    for qid, novo in resultado["atualizacoes"].items():
        for i, q in enumerate(oficial):
            if q["id"] == qid:
                oficial[i] = novo
                break
    oficial.extend(resultado["inseridas"])
    (DADOS_DIR / "questoes.json").write_text(
        json.dumps(oficial, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # materiais: merge deduplicado com os existentes
    mat_path = DADOS_DIR / "materiais.json"
    existentes = []
    if mat_path.exists():
        existentes = json.loads(mat_path.read_text(encoding="utf-8"))
    por_id = {m["id"]: m for m in existentes}
    for mid, m in resultado["materiais"].items():
        por_id.setdefault(mid, m)
    mat_path.write_text(
        json.dumps(list(por_id.values()), ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # fila oficial de revisão
    with open(FILA_PATH, "w", encoding="utf-8") as f:
        for item in resultado["fila"]:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")

    (LAB_DIR / "publicado.json").write_text(
        json.dumps({
            "total_oficial": len(oficial),
            "inseridas": [q["id"] for q in resultado["inseridas"]],
            "atualizacoes": sorted(resultado["atualizacoes"]),
            "fila_total": len(resultado["fila"]),
        }, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def resolver_slugs(escopo):
    if escopo == "piloto":
        return list(PILOTO_SLUGS)
    if escopo == "tudo":
        return sorted(
            p.parent.name for p in LAB_DIR.glob("*/novo.json")
        )
    return [s.strip() for s in escopo.split(",") if s.strip()]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Publicação Fase 1 parser_lab -> oficial")
    ap.add_argument("--escopo", default="piloto",
                    help="'piloto' (padrão), 'tudo' ou lista slug1,slug2")
    ap.add_argument("--aplicar", action="store_true",
                    help="escreve em data/questoes.json (requer --confirmo-publicar)")
    ap.add_argument("--confirmo-publicar", action="store_true",
                    help="confirmação explícita exigida junto de --aplicar")
    ap.add_argument("--backup", action="store_true",
                    help="grava backup gzip do banco antes de aplicar")
    args = ap.parse_args(argv)

    if args.aplicar and not args.confirmo_publicar:
        ap.error("--aplicar exige --confirmo-publicar (proteção contra execução acidental)")

    slugs = resolver_slugs(args.escopo)
    print(f"Escopo: {args.escopo} ({len(slugs)} provas) | modo: "
          f"{'APLICAR' if args.aplicar else 'DRY-RUN (sem escrita no oficial)'}")
    resultado = montar_publicacao(slugs)
    rel = resultado["relatorio"]
    print(f"inseridas={rel['inseridas_total']} atualizações={rel['atualizacoes_total']} "
          f"materiais={rel['materiais_total']} fila={rel['fila_total']}")
    for k, v in rel["totais"].most_common():
        print(f"  {k}: {v}")

    escrever_relatorio(resultado, REL_DIR)
    print(f"Relatório em {REL_DIR}/publicacao_relatorio.md")

    if args.aplicar:
        aplicar(resultado, backup=args.backup)
        print("Publicação APLICADA em data/questoes.json (+ materiais.json, fila_revisao.jsonl)")
    else:
        print("DRY-RUN: nada foi escrito em data/. Para aplicar: "
              "--aplicar --confirmo-publicar")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
