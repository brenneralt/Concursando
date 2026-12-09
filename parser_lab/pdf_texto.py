"""Extração híbrida de texto por página.

Decisão de projeto (ETAPA 2.1 / 2.2):

* a extração **nativa** é avaliada **por página**, não por documento;
* páginas com qualidade textual insuficiente podem passar por **OCR local**
  (Tesseract com dicionário `por+eng`), que é opcional e desligável;
* páginas que já têm texto nativo confiável **nunca** passam por OCR;
* todo resultado carrega a origem (`nativo` / `ocr`) para rastreabilidade.

Nada aqui depende de rede, serviço pago ou modelo externo.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf

# Limiar de qualidade abaixo do qual a página é considerada sem texto
# suficiente e passa a candidatar-se a OCR.
LIMIAR_QUALIDADE_PADRAO = 0.35

IDIOMAS_OCR = "por+eng"
DPI_OCR = 300
TIMEOUT_OCR = 180  # segundos por página


@dataclass
class Linha:
    """Uma linha de texto posicionada na página."""

    texto: str
    x0: float
    y0: float
    x1: float
    y1: float
    pagina: int
    metodo: str = "nativo"
    coluna: int = 0

    @property
    def largura(self) -> float:
        return max(0.0, self.x1 - self.x0)

    @property
    def altura(self) -> float:
        return max(0.0, self.y1 - self.y0)


@dataclass
class Pagina:
    """Página processada, com linhas, método de extração e qualidade."""

    numero: int
    largura: float
    altura: float
    linhas: list[Linha] = field(default_factory=list)
    metodo: str = "nativo"
    qualidade: dict = field(default_factory=dict)
    imagens: list[dict] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Qualidade do texto
# ---------------------------------------------------------------------------

def _clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, v))


def avaliar_qualidade(texto: str, imagens: int = 0) -> dict:
    """Pontua a qualidade do texto de uma página, de 0 a 1.

    O score combina quatro sinais observáveis sem depender de heurística
    externa:

    ============  =====================================================
    sinal         significado
    ============  =====================================================
    ``alfa``      fração de caracteres alfabéticos (texto digitalizado
                  costuma gerar muita pontuação/símbolo solto)
    ``volume``    quantidade de texto em relação a uma página comum
    ``palavras``  tamanho médio das palavras (OCR quebrado gera palavras
                  curtas e aleatórias)
    ``limpeza``   ausência de caracteres de substituição e de controle
    ============  =====================================================
    """
    t = texto or ""
    chars = len(t)
    substituicoes = t.count("\ufffd")
    controle = sum(1 for c in t if ord(c) < 32 and c not in "\n\t\r")

    if chars < 80:
        motivo = "vazio" if chars == 0 else "texto_insuficiente"
        return {
            "score": 0.0,
            "chars": chars,
            "alfa": 0.0,
            "media_palavra": 0.0,
            "substituicoes": substituicoes,
            "controle": controle,
            "imagens": imagens,
            "motivo": motivo,
        }

    alfa = sum(1 for c in t if c.isalpha()) / chars
    palavras = re.findall(r"[A-Za-zÀ-ÿ]{2,}", t)
    media_palavra = (sum(len(p) for p in palavras) / len(palavras)) if palavras else 0.0

    s_alfa = _clamp((alfa - 0.35) / 0.45)
    s_volume = _clamp((chars - 120) / 600)
    s_palavra = _clamp((media_palavra - 3.0) / 3.0)
    s_limpeza = 1.0 - _clamp((substituicoes + controle) / max(1.0, chars / 200.0))

    score = 0.35 * s_alfa + 0.30 * s_volume + 0.25 * s_palavra + 0.10 * s_limpeza

    motivo = None
    if s_alfa < 0.25:
        motivo = "baixa_proporcao_letras"
    elif s_volume < 0.25:
        motivo = "pouco_texto"
    elif s_limpeza < 0.7:
        motivo = "caracteres_invalidos"

    return {
        "score": round(score, 3),
        "chars": chars,
        "alfa": round(alfa, 3),
        "media_palavra": round(media_palavra, 2),
        "substituicoes": substituicoes,
        "controle": controle,
        "imagens": imagens,
        "motivo": motivo,
    }


# ---------------------------------------------------------------------------
# Extração nativa (PyMuPDF) com coordenadas
# ---------------------------------------------------------------------------

def _juntar_spans(spans: list[dict]) -> str:
    """Junta spans de uma linha preservando os espaços reais do PDF.

    O parser antigo perdia espaços porque `pdftotext -raw` devolve uma
    cadeia única. Aqui a distância entre spans decide: vão juntos apenas
    quando estão colados de verdade (kerning de uma mesma palavra).
    """
    saida = ""
    x1_anterior: float | None = None
    for span in spans:
        texto = span.get("text") or ""
        if not texto:
            continue
        bbox = span.get("bbox") or (0.0, 0.0, 0.0, 0.0)
        x0, x1 = float(bbox[0]), float(bbox[2])
        if x1_anterior is None:
            saida = texto
        else:
            folga = x0 - x1_anterior
            tamanho = float(span.get("size") or 10.0)
            if folga > max(1.0, tamanho * 0.18):
                saida += " " + texto
            else:
                saida += texto
        x1_anterior = x1
    return saida


def linhas_nativas(page, pagina: int) -> tuple[list[Linha], list[dict]]:
    """Devolve as linhas posicionadas da página e a lista de imagens."""
    linhas: list[Linha] = []
    imagens: list[dict] = []
    dados = page.get_text("dict")

    for bloco in dados.get("blocks", []):
        if bloco.get("type") == 1:
            bb = bloco.get("bbox") or (0.0, 0.0, 0.0, 0.0)
            imagens.append(
                {
                    "x0": round(bb[0], 2),
                    "y0": round(bb[1], 2),
                    "x1": round(bb[2], 2),
                    "y1": round(bb[3], 2),
                }
            )
            continue

        for linha in bloco.get("lines", []):
            texto = _juntar_spans(linha.get("spans", [])).strip()
            if not texto:
                continue
            bb = linha.get("bbox") or (0.0, 0.0, 0.0, 0.0)
            linhas.append(
                Linha(
                    texto=texto,
                    x0=float(bb[0]),
                    y0=float(bb[1]),
                    x1=float(bb[2]),
                    y1=float(bb[3]),
                    pagina=pagina,
                    metodo="nativo",
                )
            )

    return linhas, imagens


def texto_nativo(page) -> str:
    """Texto simples da página, usado apenas para avaliar a qualidade."""
    return page.get_text("text") or ""


# ---------------------------------------------------------------------------
# OCR local opcional
# ---------------------------------------------------------------------------

def tesseract_disponivel() -> bool:
    return shutil.which("tesseract") is not None


def _ocr_linhas_tsv(tsv: str, pagina: int) -> list[Linha]:
    """Converte a saída TSV do Tesseract em linhas posicionadas.

    Manter as coordenadas do OCR é o que permite aplicar a mesma detecção
    de colunas usada no texto nativo.
    """
    agrupadas: dict[tuple[int, int, int], list[tuple[float, float, float, float, str]]] = {}
    linhas_tsv = tsv.splitlines()
    if not linhas_tsv:
        return []
    cabecalho = linhas_tsv[0].split("\t")
    idx = {nome: i for i, nome in enumerate(cabecalho)}
    obrigatorios = ("block_num", "par_num", "line_num", "left", "top", "width", "height", "text")
    if any(c not in idx for c in obrigatorios):
        return []

    for row in linhas_tsv[1:]:
        campos = row.split("\t")
        if len(campos) < len(cabecalho):
            continue
        texto = campos[idx["text"]].strip()
        if not texto:
            continue
        try:
            left = float(campos[idx["left"]])
            top = float(campos[idx["top"]])
            width = float(campos[idx["width"]])
            height = float(campos[idx["height"]])
            bloco = int(campos[idx["block_num"]])
            par = int(campos[idx["par_num"]])
            linha = int(campos[idx["line_num"]])
        except ValueError:
            continue
        agrupadas.setdefault((bloco, par, linha), []).append(
            (left, top, left + width, top + height, texto)
        )

    linhas: list[Linha] = []
    for chave in sorted(agrupadas):
        partes = sorted(agrupadas[chave], key=lambda p: p[0])
        x0 = min(p[0] for p in partes)
        y0 = min(p[1] for p in partes)
        x1 = max(p[2] for p in partes)
        y1 = max(p[3] for p in partes)
        texto = " ".join(p[4] for p in partes).strip()
        if not texto:
            continue
        linhas.append(
            Linha(
                texto=texto,
                x0=x0,
                y0=y0,
                x1=x1,
                y1=y1,
                pagina=pagina,
                metodo="ocr",
            )
        )
    return linhas


def ocr_pagina(doc, pagina: int, largura: float, timeout: int = TIMEOUT_OCR) -> list[Linha]:
    """Executa OCR local numa página e devolve linhas posicionadas."""
    if not tesseract_disponivel():
        return []
    page = doc[pagina - 1]
    with tempfile.TemporaryDirectory() as tmp:
        png = Path(tmp) / f"p{pagina}.png"
        pix = page.get_pixmap(dpi=DPI_OCR)
        pix.save(png)
        try:
            proc = subprocess.run(
                ["tesseract", str(png), "stdout", "-l", IDIOMAS_OCR, "--psm", "3", "tsv"],
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
        except (subprocess.TimeoutExpired, OSError):
            return []
    if proc.returncode != 0:
        return []
    linhas = _ocr_linhas_tsv(proc.stdout, pagina)
    # O Tesseract devolve coordenadas em pixels; converte para pontos PDF.
    escala = 72.0 / DPI_OCR
    for linha in linhas:
        linha.x0 *= escala
        linha.x1 *= escala
        linha.y0 *= escala
        linha.y1 *= escala
        linha.texto = re.sub(r"\s+", " ", linha.texto).strip()
    return linhas


# ---------------------------------------------------------------------------
# Extração híbrida
# ---------------------------------------------------------------------------

def extrair_paginas(
    caminho: str | Path,
    usar_ocr: bool = True,
    limiar: float = LIMIAR_QUALIDADE_PADRAO,
    paginas_ocr: set[int] | None = None,
    verbose: bool = False,
) -> list[Pagina]:
    """Extrai todas as páginas avaliando a qualidade por página.

    ``paginas_ocr`` força OCR em páginas específicas (usado nos testes e
    no laboratório para reproduzir cenários sem depender de sorte).
    """
    caminho = Path(caminho)
    doc = pymupdf.open(caminho)
    paginas: list[Pagina] = []
    for numero in range(1, doc.page_count + 1):
        page = doc[numero - 1]
        largura = float(page.rect.width)
        altura = float(page.rect.height)

        linhas, imagens = linhas_nativas(page, numero)
        texto = texto_nativo(page)
        qualidade = avaliar_qualidade(texto, imagens=len(imagens))
        metodo = "nativo"

        precisa_ocr = qualidade["score"] < limiar or numero in (paginas_ocr or set())
        if usar_ocr and precisa_ocr:
            ocr = ocr_pagina(doc, numero, largura)
            if ocr:
                texto_ocr = "\n".join(l.texto for l in ocr)
                qualidade_ocr = avaliar_qualidade(texto_ocr, imagens=len(imagens))
                # Só substitui se o OCR realmente trouxer mais conteúdo.
                if qualidade_ocr["chars"] > qualidade["chars"]:
                    linhas, metodo = ocr, "ocr"
                    qualidade = qualidade_ocr
                    qualidade["score_original"] = qualidade.get("score")
                    qualidade["motivo_ocr"] = qualidade.get("motivo")

        paginas.append(
            Pagina(
                numero=numero,
                largura=largura,
                altura=altura,
                linhas=linhas,
                metodo=metodo,
                qualidade=qualidade,
                imagens=imagens,
            )
        )
        if verbose:
            print(
                f"  p{numero:>3} {metodo:<6} score={qualidade['score']:.2f} "
                f"chars={qualidade['chars']:>5} linhas={len(linhas)} "
                f"imgs={len(imagens)}"
            )

    doc.close()
    return paginas
