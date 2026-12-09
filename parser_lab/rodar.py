"""CLI comparativo: parser antigo × novo na mesma entrada (ETAPA 7).

    python3 -m parser_lab.rodar --pdf data/raw_pdfs/x_prova.pdf

Saídas (todas em `laboratorio/`, fora de `data/` e `public/dados/`):

    antigo.json     resultado do parser atual, na mesma entrada
    novo.json       resultado do novo pipeline, com rastreabilidade
    relatorio.json  métricas antes/depois (ETAPA 8)
    paginas.json    qualidade e método de extração por página
    bruto.json      linhas em ordem de leitura, com bbox e coluna
    paginas/        renderização das páginas (coluna C do laboratório)

Nada aqui escreve em `data/`, não executa o CLI completo do parser antigo
(o qual descarta questões sem gabarito) e não publica nada.
"""

from __future__ import annotations

import argparse
import json
import re
import time
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

from . import estrutura, legado, validacao
from .pdf_texto import extrair_paginas

RAIZ = Path(__file__).resolve().parent.parent
PADRAO_SAIDA = RAIZ / "laboratorio"


# ---------------------------------------------------------------------------
# Execução dos dois sistemas
# ---------------------------------------------------------------------------

def rodar_novo(pdf: Path, usar_ocr: bool, paginas_ocr: set[int], metadados: dict, verbose: bool):
    t0 = time.perf_counter()
    paginas = extrair_paginas(
        pdf, usar_ocr=usar_ocr, paginas_ocr=paginas_ocr, verbose=verbose
    )
    questoes, info = estrutura.analisar(paginas, source_pdf=pdf.name, metadados=metadados)
    for q in questoes:
        q.qualidade_pagina = next(
            (p.qualidade.get("score") for p in paginas if p.numero == q.pagina), None
        )
        q.metodo_extracao = next(
            (p.metodo for p in paginas if p.numero == q.pagina), "nativo"
        )
        validacao.classificar(q)
    info["tempo_s"] = round(time.perf_counter() - t0, 3)
    info["resumo"] = validacao.resumo(questoes)
    return paginas, questoes, info


def rodar_antigo(pdf: Path) -> dict[str, Any]:
    """Roda apenas a extração do parser atual, na mesma entrada.

    `parse_questions` é reaproveitada diretamente porque o CLI completo
    exige gabarito e descarta provas sem ele — o que inviabilizaria a
    comparação estrutural.
    """
    mod = legado.carregar()
    t0 = time.perf_counter()
    texto = mod.run_pdftotext(pdf, mode="raw")
    questoes = mod.parse_questions(texto)
    return {
        "questoes": questoes,
        "tempo_s": round(time.perf_counter() - t0, 3),
        "chars": len(texto),
        "linhas": len(texto.splitlines()),
    }


# ---------------------------------------------------------------------------
# Comparação (ETAPA 8 — métricas, não precisão)
# ---------------------------------------------------------------------------

def _sim(a: str, b: str) -> float:
    a, b = (a or "").strip(), (b or "").strip()
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a, b).ratio()


def comparar(antigo: dict, novos: list, info_novo: dict) -> dict[str, Any]:
    antigos = {q["numero"]: q for q in antigo["questoes"]}
    novos_n = {q.numero: q for q in novos}

    comuns = sorted(set(antigos) & set(novos_n))
    so_antigo = sorted(set(antigos) - set(novos_n))
    so_novo = sorted(set(novos_n) - set(antigos))

    sims: list[float] = []
    alts_antigo: list[int] = []
    alts_novo: list[int] = []
    enunciado_antigo_vazio = 0
    enunciado_novo_vazio = 0

    for n in comuns:
        a = antigos[n]
        b = novos_n[n]
        ea = a.get("enunciado") or ""
        eb = b.texto_enunciado
        sims.append(_sim(ea, eb))
        if not ea.strip():
            enunciado_antigo_vazio += 1
        if not eb.strip():
            enunciado_novo_vazio += 1
        alts_antigo.append(sum(1 for v in (a.get("alternativas") or {}).values() if str(v).strip()))
        alts_novo.append(sum(1 for al in b.alternativas if al.texto.strip()))

    sims_ordenadas = sorted(sims)
    mediana = sims_ordenadas[len(sims_ordenadas) // 2] if sims_ordenadas else 0.0
    return {
        "entrada": {"arquivo": info_novo.get("source_pdf"), "paginas": info_novo.get("paginas")},
        "contagem": {
            "antigo": len(antigos),
            "novo": len(novos_n),
            "comuns": len(comuns),
            "so_no_antigo": so_antigo,
            "so_no_novo": so_novo,
        },
        "enunciado": {
            "similarity_mediana": round(mediana, 3),
            "similarity_min": round(min(sims), 3) if sims else 0.0,
            "similarity_max": round(max(sims), 3) if sims else 0.0,
            "iguais_acima_0_90": sum(1 for s in sims if s >= 0.90),
            "entre_0_60_e_0_90": sum(1 for s in sims if 0.60 <= s < 0.90),
            "abaixo_0_60": sum(1 for s in sims if s < 0.60),
            "vazios_no_antigo": enunciado_antigo_vazio,
            "vazios_no_novo": enunciado_novo_vazio,
        },
        "alternativas": {
            "media_com_texto_antigo": round(sum(alts_antigo) / len(alts_antigo), 2) if alts_antigo else 0,
            "media_com_texto_novo": round(sum(alts_novo) / len(alts_novo), 2) if alts_novo else 0,
            "completas_A_E_antigo": sum(1 for q in antigos.values() if len([v for v in (q.get("alternativas") or {}).values() if str(v).strip()]) >= 5),
            "completas_A_E_novo": sum(1 for q in novos if q.tem_estrutura_completa()),
        },
        "tempos_s": {"antigo": antigo.get("tempo_s"), "novo": info_novo.get("tempo_s")},
        "qualidade_novo": info_novo.get("resumo"),
        "observacao": (
            "Métricas de comparação estrutural na mesma entrada. "
            "Não representam precisão: precisão exige referência validada "
            "contra o PDF (ETAPA 8)."
        ),
    }


# ---------------------------------------------------------------------------
# Renderização das páginas (coluna C do laboratório)
# ---------------------------------------------------------------------------

def renderizar_paginas(pdf: Path, destino: Path, paginas: list, dpi: int = 110) -> list[str]:
    import pymupdf

    destino.mkdir(parents=True, exist_ok=True)
    salvas: list[str] = []
    doc = pymupdf.open(pdf)
    for p in paginas:
        pix = doc[p.numero - 1].get_pixmap(dpi=dpi)
        nome = f"p{p.numero:03d}.png"
        pix.save(destino / nome)
        salvas.append(nome)
    doc.close()
    return salvas


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def slug_base(pdf: Path) -> str:
    nome = re.sub(r"_(prova|gabarito)(_\d+)?\.pdf$", "", pdf.name, flags=re.I)
    return re.sub(r"[^A-Za-z0-9]+", "_", nome).strip("_").upper()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="python3 -m parser_lab.rodar",
        description="Executa o parser atual e o novo na mesma entrada e grava a comparação.",
    )
    ap.add_argument("--pdf", required=True, help="PDF de prova a processar")
    ap.add_argument("--out", default=None, help="diretório de saída (padrão: laboratorio/<slug>)")
    ap.add_argument("--meta", default=None, help="JSON com metadados (banca, ano, orgao, cargo...)")
    ap.add_argument("--sem-ocr", action="store_true", help="desativa o OCR local")
    ap.add_argument("--paginas-ocr", default="", help="lista de páginas forçadas a OCR, ex.: 3,5")
    ap.add_argument("--sem-render", action="store_true", help="não renderiza as páginas em PNG")
    ap.add_argument("--verbose", action="store_true", help="mostra a qualidade de cada página")
    args = ap.parse_args(argv)

    pdf = Path(args.pdf).expanduser().resolve()
    if not pdf.exists():
        ap.error(f"PDF não encontrado: {pdf}")

    slug = slug_base(pdf)
    out = Path(args.out).expanduser().resolve() if args.out else PADRAO_SAIDA / slug.lower()
    out.mkdir(parents=True, exist_ok=True)

    metadados: dict[str, Any] = {"base_id": slug}
    if args.meta:
        metadados.update(json.loads(Path(args.meta).read_text(encoding="utf-8")))

    paginas_ocr = {int(x) for x in re.findall(r"\d+", args.paginas_ocr)}

    print(f"[1/4] novo pipeline: {pdf.name}")
    paginas, novos, info_novo = rodar_novo(
        pdf, usar_ocr=not args.sem_ocr, paginas_ocr=paginas_ocr,
        metadados=metadados, verbose=args.verbose,
    )
    print(
        f"      {len(novos)} questões | "
        + " ".join(f"{k}={v}" for k, v in info_novo["resumo"]["por_status"].items())
    )

    print("[2/4] parser atual (mesma entrada)")
    antigo = rodar_antigo(pdf)
    print(f"      {len(antigo['questoes'])} questões")

    print("[3/4] comparação e gravação")
    relatorio = comparar(antigo, novos, info_novo)

    (out / "novo.json").write_text(
        json.dumps(
            {"fonte": str(pdf), "info": info_novo, "questoes": [q.para_dict() for q in novos]},
            ensure_ascii=False, indent=2,
        ),
        encoding="utf-8",
    )
    (out / "antigo.json").write_text(
        json.dumps({"fonte": str(pdf), **antigo}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (out / "relatorio.json").write_text(
        json.dumps(relatorio, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (out / "paginas.json").write_text(
        json.dumps(
            [
                {
                    "numero": p.numero,
                    "metodo": p.metodo,
                    "qualidade": p.qualidade,
                    "linhas": len(p.linhas),
                    "imagens": p.imagens,
                    "largura": p.largura,
                    "altura": p.altura,
                }
                for p in paginas
            ],
            ensure_ascii=False, indent=2,
        ),
        encoding="utf-8",
    )
    linhas_brutas = []
    from .blocos import ordenar_linhas

    for p in paginas:
        for l in ordenar_linhas(p.linhas, p.largura):
            linhas_brutas.append(
                {
                    "pagina": l.pagina, "texto": l.texto, "coluna": l.coluna,
                    "bbox": [round(l.x0, 2), round(l.y0, 2), round(l.x1, 2), round(l.y1, 2)],
                    "metodo": l.metodo,
                }
            )
    (out / "bruto.json").write_text(
        json.dumps(linhas_brutas, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    if not args.sem_render:
        renderizar_paginas(pdf, out / "paginas", paginas)

    print(f"[4/4] saída em {out}")
    print(
        f"      enunciado: mediana={relatorio['enunciado']['similarity_mediana']} | "
        f"comuns={relatorio['contagem']['comuns']} | "
        f"só_antigo={len(relatorio['contagem']['so_no_antigo'])} | "
        f"só_novo={len(relatorio['contagem']['so_no_novo'])}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
