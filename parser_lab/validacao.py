"""Validação e classificação de qualidade (ETAPA 5).

Classificação, por questão:

===========  ==========================================================
APROVADA     estrutura completa, sem alertas abertos
REVISAR      estrutura utilizável, mas com sinal que exige olho humano
INCOMPLETA   falta conteúdo essencial (enunciado, alternativas)
===========  ==========================================================

A classificação é **declarativa**: descreve o que foi observado no JSON
produzido, nunca inventa conteúdo e nunca altera a questão. Não há
afirmação de "precisão" aqui — precisão exige referência validada
(relatório da ETAPA 8).
"""

from __future__ import annotations

import re
from typing import Any

from .modelo import QuestaoNova

APROVADA = "APROVADA"
REVISAR = "REVISAR"
INCOMPLETA = "INCOMPLETA"

LETRAS = "ABCDE"

# Resíduos conhecidos de hifenização quebrada (evidência da ETAPA 1).
RESIDUOS_HIFEN = re.compile(r"\b(ape-nas|pesso-as|múltiplo-s|acessa-ção)\b", re.I)

# Caractere de substituição UTF-8 ou controle indevido no texto.
_RE_CARACTERES_INVALIDOS = re.compile("[\ufffd\u0000-\u0008\u000b\u000c\u000e-\u001f]")


def verificar(q: QuestaoNova) -> list[dict[str, Any]]:
    """Devolve a lista de problemas observados na questão."""
    achados: list[dict[str, Any]] = []

    def add(codigo: str, severidade: str, detalhe: str = "") -> None:
        achados.append({"codigo": codigo, "severidade": severidade, "detalhe": detalhe})

    texto_enunciado = q.texto_enunciado.strip()
    if not texto_enunciado:
        add("enunciado_vazio", "incompleta", "nenhum bloco de enunciado")

    letras = [a.letra for a in q.alternativas]
    if len(q.alternativas) < 2:
        add("poucas_alternativas", "incompleta", f"{len(q.alternativas)} alternativa(s)")
    elif all(not a.texto.strip() for a in q.alternativas):
        # Alternativas existem (marcadores A-E) mas sem texto = provável conteúdo gráfico
        add("alternativas_graficas", "revisar", "marcadores A-E presentes mas sem texto extraível")

    faltantes = [l for l in LETRAS if l not in letras]
    if q.alternativas and faltantes:
        add("alternativas_incompletas", "revisar", f"faltam {','.join(faltantes)}")

    # Alternativas duplicadas (mesmo texto normalizado).
    vistos: dict[str, str] = {}
    for a in q.alternativas:
        chave = re.sub(r"\s+", " ", a.texto).strip().lower()
        if not chave:
            continue
        if chave in vistos:
            add("alternativas_duplicadas", "revisar", f"{vistos[chave]} e {a.letra}")
        else:
            vistos[chave] = a.letra

    for a in q.alternativas:
        if not a.texto.strip() and not a.imagem_id:
            add("alternativa_sem_texto", "revisar", f"alternativa {a.letra}")
        if a.imagem_id:
            add("alternativa_grafica", "revisar", f"{a.letra} = {a.imagem_id}")

    if q.numero == 0:
        add("questao_sem_numero", "incompleta")

    # Qualidade da página de origem.
    if q.qualidade_pagina is not None and q.qualidade_pagina < 0.35:
        add("pagina_baixa_qualidade", "revisar", f"score={q.qualidade_pagina}")

    if q.imagens:
        add("elemento_visual", "revisar", f"{len(q.imagens)} imagem(ns) preservada(s)")

    # Resíduos observáveis no texto final.
    corpus = " ".join([texto_enunciado] + [a.texto for a in q.alternativas])
    if _RE_CARACTERES_INVALIDOS.search(corpus):
        add("caracteres_invalidos", "revisar")
    m = RESIDUOS_HIFEN.search(corpus)
    if m:
        add("hifenizacao_residual", "revisar", m.group(0))

    # Alertas já registrados pela extração entram na validação.
    for alerta in q.alertas:
        if alerta in ("enunciado_vazio", "questao_sem_numero"):
            continue
        achados.append({"codigo": alerta, "severidade": "revisar", "detalhe": ""})

    # Deduplica preservando a ordem.
    vistos_cod: set[tuple[str, str]] = set()
    unicos: list[dict[str, Any]] = []
    for a in achados:
        chave = (a["codigo"], a["detalhe"])
        if chave in vistos_cod:
            continue
        vistos_cod.add(chave)
        unicos.append(a)
    return unicos


def classificar(q: QuestaoNova) -> str:
    """Atribui `q.status` e devolve a classificação."""
    achados = verificar(q)
    if any(a["severidade"] == "incompleta" for a in achados):
        q.status = INCOMPLETA
    elif achados:
        q.status = REVISAR
    else:
        q.status = APROVADA
    return q.status


def resumo(questoes: list[QuestaoNova]) -> dict[str, Any]:
    """Contadores por status e por código de alerta."""
    por_status = {APROVADA: 0, REVISAR: 0, INCOMPLETA: 0}
    por_codigo: dict[str, int] = {}
    for q in questoes:
        por_status[q.status] = por_status.get(q.status, 0) + 1
        for a in verificar(q):
            por_codigo[a["codigo"]] = por_codigo.get(a["codigo"], 0) + 1
    return {
        "total": len(questoes),
        "por_status": por_status,
        "por_codigo": dict(sorted(por_codigo.items(), key=lambda kv: -kv[1])),
    }
