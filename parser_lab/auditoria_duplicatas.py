#!/usr/bin/env python3
"""Auditoria de duplicatas: PDFs, saídas do laboratório e banco oficial.

Saídas (apenas em laboratorio/, nunca em data/):
    laboratorio/auditoria_duplicatas.json
    laboratorio/auditoria_duplicatas.md

Uso: python3 -m parser_lab.auditoria_duplicatas
"""
import collections
import glob
import hashlib
import json
import os
import re
import unicodedata
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
LAB = RAIZ / "laboratorio"


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " ".join(s.split())


def fingerprint(enunciado: str, alternativas) -> str:
    if isinstance(alternativas, dict):
        alts = [alternativas[k] for k in sorted(alternativas)]
    else:
        alts = [a.get("texto", "") for a in sorted(alternativas or [],
                                                    key=lambda y: y.get("letra", ""))]
    conteudo = norm(enunciado) + "::" + "|".join(norm(a) for a in alts)
    return hashlib.sha256(conteudo.encode()).hexdigest()[:16]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def auditar_pdfs() -> dict:
    pdfs = sorted((RAIZ / "data/raw_pdfs").glob("*.pdf"))
    por_hash: dict[str, list[str]] = collections.defaultdict(list)
    for p in pdfs:
        por_hash[sha256(p)].append(p.name)
    grupos = [v for v in por_hash.values() if len(v) > 1]
    return {
        "total_pdfs": len(pdfs),
        "hashes_unicos": len(por_hash),
        "grupos_conteudo_repetido": len(grupos),
        "arquivos_em_grupos_repetidos": sum(len(g) for g in grupos),
        "grupos": grupos,
    }


def auditar() -> dict:
    oficial = json.loads((RAIZ / "data/questoes.json").read_text(encoding="utf-8"))
    ids_oficial = [q["id"] for q in oficial]
    fp_oficial: dict[str, list[str]] = collections.defaultdict(list)
    for q in oficial:
        if norm(q.get("enunciado", "")):
            fp_oficial[fingerprint(q.get("enunciado", ""),
                                    q.get("alternativas") or {})].append(q["id"])

    stats: collections.Counter = collections.Counter()
    ids_lab: collections.Counter = collections.Counter()
    fps_novos: set[str] = set()
    exemplos_repetidos: list[dict] = []
    por_status_total: collections.Counter = collections.Counter()

    labs = sorted(LAB.glob("*/novo.json"))
    base_dirs = [p.parent for p in labs
                 if not re.search(r"_prova_\d+$", p.parent.name)]
    comp_dirs = [p.parent for p in labs
                 if re.search(r"_prova_\d+$", p.parent.name)]

    for novo in labs:
        slug = novo.parent.name
        dados = json.loads(novo.read_text(encoding="utf-8"))
        for q in dados.get("questoes", []):
            por_status_total[q.get("status")] += 1
            ids_lab[q["id"]] += 1
            en = " ".join(b.get("texto", "") for b in (q.get("enunciado") or []))
            if not norm(en):
                stats[f"{q.get('status')}:enunciado_vazio"] += 1
                continue
            fp = fingerprint(en, q.get("alternativas") or [])
            if fp in fp_oficial:
                stats[f"{q.get('status')}:conteudo_ja_no_oficial"] += 1
            elif fp in fps_novos:
                stats[f"{q.get('status')}:conteudo_repetido_no_laboratorio"] += 1
                if len(exemplos_repetidos) < 20:
                    exemplos_repetidos.append(
                        {"slug": slug, "id": q["id"], "status": q.get("status")})
            else:
                fps_novos.add(fp)
                stats[f"{q.get('status')}:conteudo_novo_unico"] += 1

    return {
        "pdfs": auditar_pdfs(),
        "laboratorio": {
            "provas_processadas": len(labs),
            "provas_base": len(base_dirs),
            "provas_complementares_prova_n": len(comp_dirs),
            "questoes_total": sum(por_status_total.values()),
            "por_status": dict(por_status_total),
            "ids_unicos": len(ids_lab),
            "ids_duplicados": sum(1 for c in ids_lab.values() if c > 1),
        },
        "oficial": {
            "questoes": len(oficial),
            "ids_unicos": len(set(ids_oficial)),
            "ids_duplicados": len(ids_oficial) - len(set(ids_oficial)),
            "fingerprints_unicos_nao_vazios": len(fp_oficial),
            "fingerprints_repetidos_internamente": sum(
                1 for v in fp_oficial.values() if len(v) > 1),
            "questoes_em_fingerprints_repetidos_internamente": sum(
                len(v) for v in fp_oficial.values() if len(v) > 1),
        },
        "laboratorio_vs_oficial_por_conteudo": dict(sorted(stats.items())),
        "exemplos_repetidos_no_laboratorio": exemplos_repetidos,
    }


def main() -> int:
    rel = auditar()
    (LAB / "auditoria_duplicatas.json").write_text(
        json.dumps(rel, ensure_ascii=False, indent=2), encoding="utf-8")
    linhas = [
        "# Auditoria de duplicatas (parser_lab)",
        "",
        f"- PDFs em data/raw_pdfs/: {rel['pdfs']['total_pdfs']} "
        f"({rel['pdfs']['hashes_unicos']} hashes únicos; "
        f"{rel['pdfs']['grupos_conteudo_repetido']} grupos repetidos por conteúdo)",
        f"- Laboratório: {rel['laboratorio']['provas_processadas']} provas "
        f"({rel['laboratorio']['provas_base']} base + "
        f"{rel['laboratorio']['provas_complementares_prova_n']} _prova_N), "
        f"{rel['laboratorio']['questoes_total']} questões",
        f"- IDs duplicados no laboratório: {rel['laboratorio']['ids_duplicados']}",
        f"- Banco oficial: {rel['oficial']['questoes']} questões, "
        f"IDs duplicados: {rel['oficial']['ids_duplicados']}",
        f"- Fingerprints repetidos DENTRO do oficial (legado, cargos com "
        f"questões comuns): {rel['oficial']['fingerprints_repetidos_internamente']} grupos / "
        f"{rel['oficial']['questoes_em_fingerprints_repetidos_internamente']} questões",
        "",
        "## Laboratório vs. oficial (por fingerprint de conteúdo)",
        "",
    ]
    for k, v in rel["laboratorio_vs_oficial_por_conteudo"].items():
        linhas.append(f"- {k}: {v}")
    linhas += [
        "",
        "Regra para publicação: questão só entra se ID **e** fingerprint forem "
        "novos. Repetição de conteúdo entre cargos do mesmo concurso é "
        "esperada (questões comuns); na publicação ela conta uma única vez.",
        "",
    ]
    (LAB / "auditoria_duplicatas.md").write_text(
        "\n".join(linhas), encoding="utf-8")
    print("\n".join(linhas))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
