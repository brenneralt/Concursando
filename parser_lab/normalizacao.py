"""Normalização rastreável de texto (ETAPA 4).

Princípios:

* **nunca** unir parágrafos com significado estrutural — parágrafos,
  alternativas, itens de lista e textos de apoio são blocos separados no
  modelo e continuam separados aqui;
* cada correção é registrada como um evento (`rastro`), para o laboratório
  mostrar *o que* mudou e *por quê*;
* nenhuma heurística ampla de "conserto de palavras": só se mexe no que é
  observável no texto (espaço colado, hífen de translineação, pontuação
  duplicada).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

_ESPACOS = re.compile(r"[ \t ]+")
_HIFEN_FIM = re.compile(r"([a-záéíóúâêôãõç])-\s*$", re.I)
_INICIO_MIN = re.compile(r"^[a-záéíóúâêôãõç]")
_PONTUACAO_DUP = re.compile(r"([.,;:!?])\1+")


@dataclass
class Evento:
    """Uma alteração aplicada pela normalização."""

    tipo: str
    antes: str
    depois: str
    motivo: str = ""

    def para_dict(self) -> dict:
        return {"tipo": self.tipo, "antes": self.antes, "depois": self.depois, "motivo": self.motivo}


@dataclass
class TextoNormalizado:
    texto: str
    eventos: list[Evento] = field(default_factory=list)


def colapsar_espacos(texto: str) -> TextoNormalizado:
    """Remove espaços duplicados e controles invisíveis, registrando o fato."""
    antes = texto
    limpo = _ESPACOS.sub(" ", texto)
    limpo = "".join(
        ch for ch in limpo if unicodedata.category(ch) != "Cc" or ch in "\n\t"
    )
    limpo = limpo.strip()
    eventos: list[Evento] = []
    if limpo != antes.strip():
        eventos.append(
            Evento(
                tipo="espacos",
                antes=antes.strip()[:120],
                depois=limpo[:120],
                motivo="espaços duplicados ou caracteres de controle removidos",
            )
        )
    return TextoNormalizado(texto=limpo, eventos=eventos)


def juntar_translineacao(linhas: list[str]) -> TextoNormalizado:
    """Junta palavra quebrada por hífen no fim de linha.

    Regras conservadoras (não usa dicionário, não adivinha palavra):

    * só junta quando a linha termina em hífen e a próxima começa com letra
      minúscula;
    * não toca em compostos legítimos como ``mão-de-obra`` quando o hífen
      interno está no meio da linha;
    * nunca une linhas de blocos diferentes (a chamada recebe apenas as
      linhas de um mesmo bloco).
    """
    saida: list[str] = []
    eventos: list[Evento] = []
    i = 0
    while i < len(linhas):
        atual = linhas[i].rstrip()
        if i + 1 < len(linhas):
            proxima = linhas[i + 1].strip()
            m = _HIFEN_FIM.search(atual)
            if m and proxima and _INICIO_MIN.match(proxima) and not proxima.startswith("-"):
                junta = atual[: m.start(1) + 1] + proxima
                eventos.append(
                    Evento(
                        tipo="hifenizacao",
                        antes=f"{atual[-40:]} / {proxima[:40]}",
                        depois=junta[-60:],
                        motivo="hífen de translineação no fim da linha",
                    )
                )
                saida.append(junta)
                i += 2
                continue
        saida.append(atual)
        i += 1

    texto = " ".join(s for s in saida if s.strip())
    return TextoNormalizado(texto=texto, eventos=eventos)


def normalizar_texto(linhas: list[str]) -> TextoNormalizado:
    """Pipeline completo de normalização de um bloco de linhas."""
    rascunho = [l for l in linhas if l is not None]
    passo1 = juntar_translineacao(rascunho)
    passo2 = colapsar_espacos(passo1.texto)

    texto = passo2.texto
    eventos = list(passo1.eventos) + list(passo2.eventos)

    dup = _PONTUACAO_DUP.search(texto)
    if dup:
        antes = texto
        texto = _PONTUACAO_DUP.sub(r"\1", texto)
        eventos.append(
            Evento(
                tipo="pontuacao",
                antes=antes[:120],
                depois=texto[:120],
                motivo="pontuação repetida colada pela diagramação",
            )
        )

    return TextoNormalizado(texto=texto, eventos=eventos)


def eh_tabela(texto: str) -> bool:
    """Sinaliza conteúdo tabular observável (sem inventar colunas)."""
    if texto.count("|") >= 2:
        return True
    linhas = [l for l in texto.split("\n") if l.strip()]
    if len(linhas) >= 2:
        celulas = [len(re.split(r"\s{2,}|\t", l.strip())) for l in linhas]
        if max(celulas) >= 3 and len(set(celulas)) == 1:
            return True
    return False


def eh_formula(texto: str) -> bool:
    """Sinaliza conteúdo matemático/quirúrgico de fórmula."""
    sinais = ("√", "²", "³", "∫", "≤", "≥", "≈", "≠", "±", "∞", "∑", "π", "√")
    if any(s in texto for s in sinais):
        return True
    return bool(re.search(r"\b(log|sen|cos|tan|ln)\s*\(", texto))


def eh_lista(texto: str) -> bool:
    """Sinaliza lista por marcador observável (•, -, –)."""
    linhas = [l for l in texto.split("\n") if l.strip()]
    if len(linhas) < 2:
        return False
    marcadas = sum(1 for l in linhas if re.match(r"^\s*[•▪–-]\s+\S", l))
    return marcadas >= 2 and marcadas >= len(linhas) / 2
