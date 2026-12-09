"""Blocos de texto: detecção de colunas e ordem de leitura.

O parser antigo usava `pdftotext -raw`, que devolve as linhas na ordem em
que o PDF as desenhou — em provas de duas colunas isso mistura o rodapé da
coluna esquerda com o topo da direita. Aqui a geometria das linhas decide:

1. linhas "largas" (que atravessam a página) marcam cabeçalhos/rodapés e
   dividem a página em faixas horizontais;
2. dentro de cada faixa, um histograma do `x0` das linhas encontra o
   intervalo entre colunas;
3. a ordem de leitura é: faixa de cima para baixo, coluna esquerda antes da
   direita, linha de cima para baixo dentro da coluna.

Nenhum conteúdo é descartado aqui — só reordenado.
"""

from __future__ import annotations

from .pdf_texto import Linha

# Fração da largura da página a partir da qual uma linha é considerada
# "larga" (cabeçalho, rodapé ou tabela que ocupa as duas colunas).
FRACAO_LARGA = 0.60

# Desvio mínimo, em fração da largura, para existir uma coluna nova.
GAP_MINIMO_COLUNA = 0.08

# Linhas curtas (títulos, números, alternativas isoladas) ficam de fora da
# detecção: cabeçalhos centralizados entre as colunas gerariam falsos cortes.
MIN_CHARS_LINHA_COLUNA = 25

# Cada lado do corte precisa ter pelo menos esta fração das linhas candidatas.
FRACAO_MIN_LADO = 0.10

# Em duas colunas verdadeiras, a coluna direita termina bem mais à direita
# do que a esquerda. Um corte por simples recuo (sangria) não tem essa
# diferença de borda direita.
DIFERENCA_BORDA_COLUNA = 0.15


def _eh_larga(linha: Linha, largura: float) -> bool:
    return linha.largura >= FRACAO_LARGA * largura


def _candidatas(linhas: list[Linha], largura: float) -> list[Linha]:
    return [
        l
        for l in linhas
        if not _eh_larga(l, largura) and len(l.texto) >= MIN_CHARS_LINHA_COLUNA
    ]


def corte_de_colunas(linhas: list[Linha], largura: float) -> float | None:
    """Devolve o `x` que separa as colunas, ou `None` para página de 1 coluna.

    Critérios, todos observáveis na geometria:

    1. só linhas de corpo (>= 25 caracteres) participam — títulos e números
       centralizados não podem inventar uma coluna;
    2. o intervalo vazio precisa ter >= 8% da largura e cair na região
       central da página;
    3. ambos os lados precisam ter massa mínima (>= 10% das candidatas);
    4. a borda direita do lado direito precisa avançar claramente além da
       do lado esquerdo — é o que diferencia duas colunas de um recuo.
    """
    cands = _candidatas(linhas, largura)
    if len(cands) < 8:
        return None

    xs = sorted(l.x0 for l in cands)
    n = len(xs)
    min_lado = max(4, int(FRACAO_MIN_LADO * n))

    melhor: tuple[float, float, float] | None = None  # (score, gap, corte)
    for i in range(n - 1):
        gap = xs[i + 1] - xs[i]
        if gap < GAP_MINIMO_COLUNA * largura:
            continue
        corte = (xs[i] + xs[i + 1]) / 2.0
        if not (0.12 * largura <= corte <= 0.88 * largura):
            continue
        esq, dir_ = i + 1, n - (i + 1)
        if esq < min_lado or dir_ < min_lado:
            continue

        x1_esq = sorted(l.x1 for l in cands if l.x0 < corte)
        x1_dir = sorted(l.x1 for l in cands if l.x0 >= corte)
        if not x1_esq or not x1_dir:
            continue
        med_esq = x1_esq[len(x1_esq) // 2]
        med_dir = x1_dir[len(x1_dir) // 2]
        if med_dir - med_esq < DIFERENCA_BORDA_COLUNA * largura:
            continue

        score = float(min(esq, dir_))
        if melhor is None or score > melhor[0] or (score == melhor[0] and gap > melhor[1]):
            melhor = (score, gap, corte)

    return melhor[2] if melhor else None


def detectar_colunas(linhas: list[Linha], largura: float) -> int:
    """Retorna o número de colunas (1 ou 2) detectado na página."""
    return 1 if corte_de_colunas(linhas, largura) is None else 2


def _coluna_da(linha: Linha, corte: float | None) -> int:
    if corte is None:
        return 0
    return 0 if linha.x0 < corte else 1


def ordenar_linhas(linhas: list[Linha], largura: float) -> list[Linha]:
    """Devolve as linhas na ordem de leitura, com `.coluna` preenchido."""
    if not linhas:
        return []

    corte = corte_de_colunas(linhas, largura)
    largas = sorted([l for l in linhas if _eh_larga(l, largura)], key=lambda l: (l.y0, l.x0))
    estreitas = [l for l in linhas if not _eh_larga(l, largura)]

    # Faixas horizontais delimitadas pelas linhas largas.
    limites = [l.y1 for l in largas]
    ordenadas: list[Linha] = []

    def faixa_de(y0: float) -> int:
        f = 0
        for i, y in enumerate(limites):
            if y0 >= y:
                f = i + 1
            else:
                break
        return f

    faixas: dict[int, list[Linha]] = {}
    for l in largas:
        faixas.setdefault(faixa_de(l.y0), []).append(l)
    for l in estreitas:
        faixas.setdefault(faixa_de(l.y0), []).append(l)

    for faixa in sorted(faixas):
        grupo = faixas[faixa]
        largas_f = sorted([l for l in grupo if _eh_larga(l, largura)], key=lambda l: (l.y0, l.x0))
        estreitas_f = [l for l in grupo if not _eh_larga(l, largura)]

        # Coluna esquerda antes da direita; dentro da coluna, de cima p/ baixo.
        colunas: dict[int, list[Linha]] = {}
        for l in estreitas_f:
            colunas.setdefault(_coluna_da(l, corte), []).append(l)

        for col in sorted(colunas):
            for l in sorted(colunas[col], key=lambda l: (l.y0, l.x0)):
                l.coluna = col
                ordenadas.append(l)
        for l in largas_f:
            l.coluna = 0
            ordenadas.append(l)

    return ordenadas


def agrupar_em_blocos(linhas: list[Linha]) -> list[list[Linha]]:
    """Agrupa linhas de mesma coluna em blocos contíguos verticalmente.

    Um "bloco" termina quando há salto vertical grande (parágrafo novo) ou
    mudança de coluna. Usado pela máquina de estados para decidir onde um
    enunciado termina e as alternativas começam.
    """
    blocos: list[list[Linha]] = []
    atual: list[Linha] = []
    anterior: Linha | None = None
    for l in linhas:
        if anterior is not None:
            salto = l.y0 - anterior.y1
            quebra = (
                l.coluna != anterior.coluna
                or l.pagina != anterior.pagina
                or salto > max(14.0, anterior.altura * 1.9)
            )
            if quebra:
                blocos.append(atual)
                atual = []
        atual.append(l)
        anterior = l
    if atual:
        blocos.append(atual)
    return blocos
