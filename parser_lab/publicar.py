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
    hifen = slug.replace("_", "-")
    candidatos = sorted(
        glob.glob(str(DADOS_DIR / "raw_pdfs" / f"{hifen}_gabarito*.pdf"))
    )
    return candidatos[0] if candidatos else None


def taxa_da_ref(mapa, ref):
    comp = sum(1 for n in ref if n in mapa)
    if comp == 0:
        return 0.0
    ac = sum(1 for n, g in ref.items() if mapa.get(n) == g)
    return ac / comp


def resolver_gabarito(slug, questoes_novo, idx_com_gab):
    """Retorna (mapa {numero: letra|'ANUL'}, método, detalhe)."""
    pdf = localizar_gabarito_pdf(slug)
    if not pdf:
        return {}, "sem_pdf", {}
    try:
        info = parsear_gabarito(pdf)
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
        return escolhido, "legado_validado", {"acertos": ac, "comparados": comp}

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
        return distintos[0], "candidato_unico", {"comparados": comp}

    # primeiro candidato quando a referência o valida fortemente
    if distintos and comp >= 3 and taxa_da_ref(distintos[0], ref) >= 0.85:
        return distintos[0], "primeiro_validado", {"comparados": comp}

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
def metadados_oficiais(slug, q, legado_match):
    """(banca, ano, orgao, cargo, nivel, disciplina, assunto) ou None.

    Prioridade: questão legada correspondente (metadados reais do acervo).
    Sem legado: órgão/cargo/banca/ano do slug, mas nivel/disciplina/assunto
    ficam pendentes (None) — não fabricamos valores."""
    banca_slug, orgao_slug, cargo_slug, ano_slug = parse_slug_full(slug)
    if slug in META_MAP:
        orgao_slug, cargo_slug = META_MAP[slug]

    if legado_match:
        return (
            legado_match.get("banca") or banca_slug,
            int(legado_match.get("ano") or ano_slug or 0),
            legado_match.get("orgao") or orgao_slug,
            legado_match.get("cargo") or cargo_slug,
            legado_match.get("nivel"),
            legado_match.get("disciplina"),
            legado_match.get("assunto"),
        )
    # sem legado, só é promovível se a seção trouxer disciplina utilizável;
    # assunto/nivel continuam pendentes -> tratado pelo chamador
    return (banca_slug, ano_slug, orgao_slug, cargo_slug, None, None, None)


# ------------------------------------------------------------------ montagem
def montar_publicacao(slugs):
    oficial, idx_com_gab, melhor_meta = indice_legado()
    ids_oficial = {q["id"]: i for i, q in enumerate(oficial)}
    fps_oficial = {fingerprint_questao(q) for q in oficial}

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
            banca, ano, orgao, cargo, nivel, disciplina, assunto = metadados_oficiais(
                slug, q, legado_match
            )
            if not (nivel and disciplina and assunto):
                fila.append({**entrada_fila, "motivo": "metadados_pendentes"})
                cont["metadados_pendentes"] += 1
                continue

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
            if fp in fps_oficial:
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
