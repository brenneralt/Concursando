#!/usr/bin/env python3
"""
Parsing posicional de PDFs de gabarito (*_gabarito.pdf).

Os gabaritos CESGRANRIO seguem o padrão "NUMERO - LETRA", mas o layout varia:

- Vertical (por especialidade/cargo): colunas lado a lado, números descendo
  (ex.: 31-50 numa banda X, 51-70 na banda vizinha, 7 especialidades = 7 pares).
- Horizontal (seções compartilhadas): números correndo pela linha
  (1-10 na 1ª linha, 11-20 na 2ª).
- Alternativas duplicadas: Inglês e Espanhol repetem 21-30 (só uma vale,
  conforme a língua da prova).

Estratégia:
1. Extrai células (número, letra) com coordenadas (pymupdf get_text("words")).
2. Segmenta a página em blocos por gap vertical grande (cada seção).
3. Em cada segmento, detecta leitura column-major (vertical) ou row-major
   (horizontal) testando a sequência de números.
4. Monta "pseudo-colunas" (mapas {num: letra}) e as encadeia por CONTIGUIDADE
   de numeração (1-20 + 21-30 + 31-70). Cadeias com números sobrepostos são
   ALTERNATIVAS (Inglês vs Espanhol, especialidade A vs B).
5. Cada cadeia completa é um gabarito CANDIDATO. A escolha da cadeia correta
   para uma prova é por VALIDAÇÃO contra o banco legado (taxa de acerto),
   não por heurística de cabeçalho.

Uso (CLI):
    python3 -m parser_lab.gabarito data/raw_pdfs/xxx_gabarito.pdf
    python3 -m parser_lab.gabarito --scan   # censo de todos os gabaritos
"""

import re
import sys
import glob
import collections

import pymupdf

# ---------------------------------------------------------------- tokens
RE_NUM_E_LETRA = re.compile(r"^(\d{1,3})[-–—.]\s*([A-Ea-e])[-–—.?:]?$")
RE_NUM = re.compile(r"^(\d{1,3})[-–—]?$")
RE_LETRA = re.compile(r"^[-–—]?([A-Ea-e])[-–—.?:]?$")
NUM_MAX = 200

GAP_SEGMENTO_Y = 16.0   # gap vertical que separa seções/blocos
TOL_LINHA_Y = 2.5       # tolerância de Y para mesma linha


class Pseudo(dict):
    """Mapa {num: letra} com metadados posicionais (página/bbox/cabeçalho).

    O cabeçalho textual acima da coluna é o que identifica cargo/
    especialidade daquela alternativa de gabarito."""
    pass


class Celula:
    __slots__ = ("pagina", "y", "x", "numero", "letra")

    def __init__(self, pagina, y, x, numero, letra):
        self.pagina = pagina
        self.y = y
        self.x = x
        self.numero = numero
        self.letra = letra

    def __repr__(self):
        return f"Celula(p{self.pagina} y={self.y:.0f} x={self.x:.0f} {self.numero}-{self.letra})"


# ---------------------------------------------------------------- extração
def _linhas(words):
    """Agrupa palavras em linhas por proximidade de Y; retorna listas
    de palavras (x0, y0, x1, y1, texto) ordenadas por X."""
    ordenadas = sorted(words, key=lambda w: (round(w[1], 1), w[0]))
    linhas, atual, y_ref = [], [], None
    for w in ordenadas:
        if y_ref is None or abs(w[1] - y_ref) <= TOL_LINHA_Y:
            atual.append(w)
            y_ref = w[1] if y_ref is None else min(y_ref, w[1])
        else:
            linhas.append(sorted(atual, key=lambda t: t[0]))
            atual, y_ref = [w], w[1]
    if atual:
        linhas.append(sorted(atual, key=lambda t: t[0]))
    return linhas


def extrair_celulas(pdf_path):
    """Extrai células (numero, letra) com posição de todas as páginas."""
    doc = pymupdf.open(pdf_path)
    celulas = []
    for pno, page in enumerate(doc, 1):
        words = page.get_text("words")
        for linha in _linhas(words):
            i = 0
            while i < len(linha):
                x0, y0, _x1, _y1, texto = linha[i][:5]
                m = RE_NUM_E_LETRA.match(texto)
                if m:
                    num = int(m.group(1))
                    if 1 <= num <= NUM_MAX:
                        celulas.append(Celula(pno, y0, x0, num, m.group(2).upper()))
                    i += 1
                    continue
                m = RE_NUM.match(texto)
                if m:
                    num = int(m.group(1))
                    if 1 <= num <= NUM_MAX:
                        j = i + 1
                        if j < len(linha) and linha[j][4] in "-–—":
                            j += 1
                        if j < len(linha):
                            ml = RE_LETRA.match(linha[j][4])
                            if ml:
                                celulas.append(
                                    Celula(pno, y0, x0, num, ml.group(1).upper())
                                )
                                i = j + 1
                                continue
                            if re.fullmatch(r"[Aa]nul\w*\.?", linha[j][4]):
                                celulas.append(Celula(pno, y0, x0, num, "ANUL"))
                                i = j + 1
                                continue
                i += 1
    doc.close()
    return celulas


# ---------------------------------------------------------------- segmentos
def _segmentar_por_y(celulas, words=None):
    """Divide células de uma página em segmentos por gap vertical ADAPTATIVO
    e por títulos de seção (linhas de texto entre linhas de células).

    O espaçamento entre linhas varia por PDF (Transpetro 2023 tem linhas
    espaçadas >16pt, o que com limiar fixo criava 1 pseudo por célula).
    Limiar = 2,2x o gap mediano entre linhas da página (14..45pt).
    Títulos de seção/cargo entre linhas de células também são fronteira
    (REFAP 2007: seções com gap pequeno demais para o limiar adaptativo)."""
    if not celulas:
        return []
    ordenadas = sorted(celulas, key=lambda c: (c.y, c.x))
    # agrupa em linhas por tolerância de Y
    linhas, atual, y_ref = [], [], None
    for c in ordenadas:
        if y_ref is None or abs(c.y - y_ref) <= TOL_LINHA_Y:
            atual.append(c)
            y_ref = c.y if y_ref is None else min(y_ref, c.y)
        else:
            linhas.append(atual)
            atual, y_ref = [c], c.y
    if atual:
        linhas.append(atual)

    centros = [sum(c.y for c in linha) / len(linha) for linha in linhas]
    gaps = [b - a for a, b in zip(centros, centros[1:])]
    if gaps:
        ordenados = sorted(gaps)
        mediana = ordenados[len(ordenados) // 2]
    else:
        mediana = GAP_SEGMENTO_Y
    limiar = min(45.0, max(14.0, 2.2 * mediana))

    # títulos de seção: linhas de palavras (não-célula) entre linhas de células
    titulos_y = []
    if words:
        por_linha_w = collections.defaultdict(list)
        for w in words:
            por_linha_w[round(w[1], 1)].append(w[4])
        for y, toks in por_linha_w.items():
            cel_like = sum(
                1 for t in toks if re.fullmatch(r"(\d{1,3}[-–—]?|[A-Ea-e]|[-–—])", t)
            )
            tem_alpha = any(len(t) >= 3 and any(ch.isalpha() for ch in t) for t in toks)
            if tem_alpha and cel_like < 0.6 * len(toks):
                titulos_y.append(y)

    segmentos, atual = [], []
    for i, linha in enumerate(linhas):
        if i > 0:
            gap_titulo = any(centros[i - 1] < ty < centros[i] for ty in titulos_y)
            if centros[i] - centros[i - 1] > limiar or gap_titulo:
                segmentos.append(atual)
                atual = []
        atual.extend(linha)
    if atual:
        segmentos.append(atual)
    return segmentos


def _montar_mapa(celulas):
    """Mapa {num: letra} + lista de números em conflito."""
    res, conflitos = {}, []
    for c in celulas:
        if c.numero in res and res[c.numero] != c.letra:
            conflitos.append(c.numero)
        res.setdefault(c.numero, c.letra)
    return res, sorted(set(conflitos))


def _pseudo_colunas_segmento(segmento):
    """Detecta o layout do segmento e retorna pseudo-colunas.

    Cada pseudo-coluna é um dict {num: letra} representando uma faixa
    autocontida de respostas (seção horizontal OU coluna vertical).
    """
    # teste vertical: por banda X, números descendo em sequência
    por_x = collections.defaultdict(list)
    for c in segmento:
        por_x[round(c.x)].append(c)
    bandas = [por_x[x] for x in sorted(por_x)]
    vertical = True
    for banda in bandas:
        nums = [c.numero for c in sorted(banda, key=lambda c: c.y)]
        if nums != sorted(nums) or len(set(nums)) != len(nums):
            vertical = False
            break
    # vertical exige que DENTRO de cada banda os números sejam distintos e
    # ordenados; a validação real de continuidade vem no encadeamento
    if vertical and len(bandas) > 0:
        # Horizontal = fluxo único: na ordem de leitura (y, x) os números
        # são estritamente crescentes. (Usar set por linha mascarava o
        # caso multi-coluna com numeração reiniciando por cargo — REFAP
        # 2007 — que parecia horizontal e era descartado por conflito.)
        seq = [c.numero for c in sorted(segmento, key=lambda c: (c.y, c.x))]
        if all(a < b for a, b in zip(seq, seq[1:])):
            vertical = False

    if not vertical:
        # Fallback multi-coluna (REFAP 2007): só quando o mapa horizontal
        # conflita (mesmo número com letras distintas = vários cargos).
        # Agrupa células em colunas largas por gap de X e testa cada coluna.
        _res_h, conf_h = _montar_mapa(segmento)
        if conf_h:
            ordenadas_x = sorted(segmento, key=lambda c: c.x)
            bandas_largas, atual = [], []
            x_antigo = None
            for c in ordenadas_x:
                if x_antigo is None or c.x - x_antigo <= 50:
                    atual.append(c)
                else:
                    bandas_largas.append(atual)
                    atual = [c]
                x_antigo = c.x
            if atual:
                bandas_largas.append(atual)
            if len(bandas_largas) > 1 and all(
                [c.numero for c in sorted(b, key=lambda c: (c.y, c.x))]
                == sorted(c.numero for c in b)
                and len({c.numero for c in b}) == len(b)
                for b in bandas_largas
            ):
                vertical = True
                bandas = bandas_largas

    def _pseudo(celulas_pseudo, res):
        p = Pseudo(res)
        p.x0 = min(c.x for c in celulas_pseudo)
        p.x1 = max(c.x for c in celulas_pseudo)
        p.y0 = min(c.y for c in celulas_pseudo)
        p.pagina = celulas_pseudo[0].pagina
        p.cabecalho = ""
        return p

    if not vertical:
        res, conflitos = _montar_mapa(segmento)
        return [_pseudo(segmento, res)] if res and not conflitos else []

    # vertical: encadeia bandas contíguas (31-50 + 51-70) e separa
    # bandas com faixas sobrepostas (especialidades distintas)
    infos = []
    for banda in bandas:
        res, conflitos = _montar_mapa(banda)
        if conflitos:
            return []  # banda ambígua: descarta o segmento inteiro
        infos.append((min(res), max(res), res, banda))
    infos.sort(key=lambda t: (t[0], t[1]))

    cadeias = []
    for amin, amax, res, banda in infos:
        adicionada = False
        for cadeia in cadeias:
            if cadeia["max"] + 1 == amin:
                cadeia["res"].update(res)
                cadeia["celulas"].extend(banda)
                cadeia["max"] = amax
                adicionada = True
                break
        if not adicionada:
            cadeias.append({"min": amin, "max": amax, "res": dict(res), "celulas": list(banda)})
    return [_pseudo(c["celulas"], c["res"]) for c in cadeias]


def parsear_gabarito(pdf_path):
    """Parseia um PDF de gabarito e encadeia pseudo-colunas por contiguidade.

    Retorna dict:
        candidatos: lista de {num: letra} (cada um um gabarito plausível)
        n_celulas:  total de células extraídas
        segmentos:  nº de pseudo-colunas brutas (diagnóstico)
    """
    celulas = extrair_celulas(pdf_path)
    por_pagina = collections.defaultdict(list)
    for c in celulas:
        por_pagina[c.pagina].append(c)

    # Cadeias POR PÁGINA: um PDF pode trazer um cargo por página (ex.: IBGE
    # Censitário 2009, 4 páginas/cargos) ou um único cargo em várias páginas
    # (continuação). Fundir páginas sobrepostas apaga cargos; por isso cada
    # página gera seu esqueleto e páginas contíguas (sem sobreposição) são
    # mescladas em uma cadeia só.
    #
    # Dentro de uma cadeia, enumerar combinações explode (5 alternativas x
    # 16 faixas no Banrisul = 5^16): DP escolhe o esqueleto de faixas,
    # candidatos enumerados são LIMITADOS e a escolha fina por legado é
    # faixa a faixa (escolher_por_legado, problema separável).
    palavras = _palavras_por_pagina(pdf_path)
    pseudo_todas = []
    cadeias_por_pagina = []
    for pno in sorted(por_pagina):
        pseudo = []
        for seg in _segmentar_por_y(por_pagina[pno], palavras.get(pno, [])):
            pseudo.extend(_pseudo_colunas_segmento(seg))
        _anexar_cabecalhos(pseudo, palavras.get(pno, []))
        pseudo_todas.extend(pseudo)
        if not pseudo:
            continue
        grupos_p = collections.defaultdict(list)
        for p in pseudo:
            grupos_p[(min(p), max(p))].append(p)
        cadeia_p = _esqueleto_cadeia(grupos_p)
        cobertura = sum(b - a + 1 for a, b in cadeia_p)
        if cadeia_p and cobertura >= 5:  # ignora páginas degeneradas (1 célula)
            cadeias_por_pagina.append(
                {"faixas": cadeia_p, "grupos": dict(grupos_p), "pagina": pno}
            )

    # mescla cadeias de páginas contíguas (continuação do mesmo cargo)
    cadeias_por_pagina.sort(key=lambda c: c["faixas"][0][0])
    cadeias = []
    for cad in cadeias_por_pagina:
        if cadeias and cad["faixas"][0][0] == cadeias[-1]["faixas"][-1][1] + 1:
            cadeias[-1]["faixas"] = cadeias[-1]["faixas"] + cad["faixas"]
            for faixa, opts in cad["grupos"].items():
                cadeias[-1]["grupos"].setdefault(faixa, []).extend(opts)
        else:
            cadeias.append(cad)

    # Cadeia GLOBAL: páginas parciais complementares (ex.: Transpetro 2023,
    # página básica 1-20 compartilhada + páginas específicas 21-70 por prova)
    # só formam a prova completa combinando páginas. O esqueleto DP sobre
    # todas as pseudo-colunas captura esse caso; por-faixa, cabeçalho/legado
    # escolhem a alternativa certa.
    grupos_global = collections.defaultdict(list)
    for p in pseudo_todas:
        grupos_global[(min(p), max(p))].append(p)
    cadeia_global = _esqueleto_cadeia(grupos_global)
    if cadeia_global and all(cad["faixas"] != cadeia_global for cad in cadeias):
        cadeias.append(
            {"faixas": cadeia_global, "grupos": dict(grupos_global), "pagina": 0}
        )

    candidatos = []
    vistos = set()
    for cad in cadeias:
        novos = _montar_candidatos(cad["faixas"], cad["grupos"])
        for cand in novos:
            chave = frozenset(cand.items())
            if chave not in vistos:
                vistos.add(chave)
                candidatos.append(cand)
        if len(candidatos) >= MAX_CANDIDATOS_TOTAL:
            break
    candidatos = candidatos[:MAX_CANDIDATOS_TOTAL]
    # candidatos mais completos primeiro (o "primeiro candidato" validado
    # não pode ser um fragmento de página)
    candidatos = [
        c for _, c in sorted(enumerate(candidatos), key=lambda t: (-len(t[1]), t[0]))
    ]

    principal = max(cadeias, key=lambda c: c["faixas"][-1][1]) if cadeias else None
    return {
        "candidatos": candidatos,
        "cadeias": cadeias,
        "cadeia": principal["faixas"] if principal else [],
        "grupos": principal["grupos"] if principal else {},
        "n_celulas": len(celulas),
        "n_pseudo": len(pseudo_todas),
    }


MAX_CANDIDATOS = 64
MAX_CANDIDATOS_TOTAL = 128
MAX_EXPANSOES = 20000


def _montar_candidatos(faixas, grupos, limite=MAX_CANDIDATOS):
    """Combinações (limitadas) das alternativas de cada faixa do esqueleto."""
    candidatos = []
    expansoes = [0]

    def montar(idx, atual):
        if len(candidatos) >= limite or expansoes[0] > MAX_EXPANSOES:
            return
        expansoes[0] += 1
        if idx == len(faixas):
            candidatos.append(dict(atual))
            return
        for p in grupos.get(faixas[idx], []):
            inseridos = []
            for n, l in p.items():
                if n not in atual:
                    atual[n] = l
                    inseridos.append(n)
            montar(idx + 1, atual)
            for n in inseridos:
                atual.pop(n, None)
            if len(candidatos) >= limite:
                return

    if faixas:
        montar(0, {})
    return candidatos


def _palavras_por_pagina(pdf_path):
    doc = pymupdf.open(pdf_path)
    saida = {}
    for pno, page in enumerate(doc, 1):
        saida[pno] = page.get_text("words")
    doc.close()
    return saida


def _anexar_cabecalhos(pseudos, words):
    """Para cada pseudo, usa as 2 linhas mais próximas acima dele (dentro
    da vizinhança horizontal) — é onde fica o título do cargo/especialidade
    da coluna. Linhas mais distantes incluem legendas com todos os cargos
    e poluem o casamento."""
    if not words:
        return
    por_linha = collections.defaultdict(list)
    for w in words:
        por_linha[round(w[1], 1)].append(w)
    linhas = [(y, sorted(ws, key=lambda t: t[0])) for y, ws in sorted(por_linha.items())]
    for p in pseudos:
        y0 = getattr(p, "y0", None)
        if y0 is None:
            continue
        x0 = getattr(p, "x0", 0)
        x1 = getattr(p, "x1", x0)
        partes = []
        partes_xy = []
        usadas = 0
        for y, ws in reversed(linhas):
            if y >= y0 - 1 or y < y0 - 220:
                continue
            na_linha = [(w[4], w[0]) for w in ws if x0 - 15 <= w[0] <= x1 + 15]
            if not na_linha:
                continue
            # pula linhas de células (tokens "31", "-", "B"...): o título
            # do cargo está acima delas
            celulas = sum(
                1 for t, _x in na_linha if re.fullmatch(r"(\d{1,3}[-–—]?|[A-Ea-e]|[-–—])", t)
            )
            if celulas >= 0.6 * len(na_linha):
                continue
            partes.extend(t for t, _x in na_linha)
            partes_xy.extend(na_linha)
            usadas += 1
            if usadas >= 3:
                break
        partes.reverse()
        p.cabecalho = " ".join(partes)[:300]
        p.cabecalho_xy = partes_xy


def tokens_normalizados(texto):
    """Tokens minúsculos sem acentos, sem stopwords (para casar cabeçalhos)."""
    import unicodedata
    if not texto:
        return set()
    t = unicodedata.normalize("NFKD", texto.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    stop = {"de", "da", "do", "das", "dos", "em", "e", "o", "a", "para", "com", "cargo", "cesgranrio"}
    return {tok for tok in re.findall(r"[a-z0-9]+", t) if tok not in stop and len(tok) > 1}


def escolher_por_cabecalho(gab_info, tokens_alvo):
    """Escolhe alternativas pelo cabeçalho posicional (cargo/especialidade).

    Faixas com opção única são sempre aceitas; faixas com várias opções só
    entram no mapa se o cabeçalho desempatar (vencedor único com placar>0).
    Retorna (respostas, placar_total): mapa possivelmente parcial — quem
    chama decide se a cobertura é aceitável. (None, 0) se nada foi resolvido
    por cabeçalho em nenhuma cadeia."""
    if not tokens_alvo:
        return None, 0
    melhor, chave_m = None, None
    fallback = []  # (tokens distintos do cargo, mapa) p/ cadeias de opção única
    for cad in gab_info.get("cadeias", []):
        escolhido = {}
        resolvidas = 0
        total = 0
        for faixa in cad["faixas"]:
            opcoes = cad["grupos"].get(faixa, [])
            if not opcoes:
                continue
            def placar_pseudo(p):
                """Soma ponderada por proximidade: token-alvo perto da
                borda esquerda da coluna vale mais (o título do cargo
                vizinho pode aparecer na janela, mas longe)."""
                xy = getattr(p, "cabecalho_xy", None)
                if not xy:
                    return float(
                        len(tokens_normalizados(getattr(p, "cabecalho", "")) & tokens_alvo)
                    )
                x0p = getattr(p, "x0", 0)
                melhor = {}
                for texto, wx in xy:
                    for tok in tokens_normalizados(texto) & tokens_alvo:
                        dist = abs(wx - x0p)
                        melhor[tok] = max(melhor.get(tok, 0.0), max(0.0, 1.0 - dist / 60.0))
                return sum(melhor.values())

            placares = [placar_pseudo(p) for p in opcoes]
            if len(opcoes) == 1:
                total += placares[0]
                for n, l in opcoes[0].items():
                    escolhido.setdefault(n, l)
                continue
            topo = max(placares)
            if topo <= 0.05 or sum(1 for s in placares if abs(s - topo) <= 0.05) > 1:
                continue  # faixa ambígua: fica fora do mapa
            resolvidas += 1
            total += topo
            for n, l in opcoes[placares.index(topo)].items():
                escolhido.setdefault(n, l)
        chave = (resolvidas, total)
        if resolvidas > 0 and (chave_m is None or chave > chave_m):
            melhor, chave_m = escolhido, chave
        # fallback página-única: cadeia sem faixas multi-opção, identificada
        # pelos tokens do cargo nos cabeçalhos das suas pseudo-colunas
        if all(len(cad["grupos"].get(f, [])) == 1 for f in cad["faixas"]):
            toks = set()
            for faixa in cad["faixas"]:
                for p in cad["grupos"].get(faixa, []):
                    toks |= tokens_normalizados(getattr(p, "cabecalho", "")) & tokens_alvo
            if toks:
                fallback.append((len(toks), dict(escolhido)))
    if melhor is None and fallback:
        topo = max(n for n, _ in fallback)
        vencedores = [m for n, m in fallback if n == topo]
        if len(vencedores) == 1:
            return vencedores[0], float(topo)
        return None, 0
    if melhor is None:
        return None, 0
    return melhor, chave_m[1]


def cabecalho_por_numero(gab_info, mapa):
    """Para cada número do mapa escolhido, o cabeçalho da pseudo-coluna
    que contém aquela resposta (tipicamente o título da seção/cargo).
    Usado para inferir disciplina de questões sem legado correspondente."""
    saida = {}
    for cad in gab_info.get("cadeias", []):
        for faixa in cad["faixas"]:
            for p in cad["grupos"].get(faixa, []):
                cab = getattr(p, "cabecalho", "")
                for n, l in p.items():
                    if mapa.get(n) == l and n not in saida:
                        saida[n] = cab
    return saida


def _esqueleto_cadeia(grupos):
    """DP: sequência de faixas (min,max) contíguas do menor min ao maior
    max alcançável. Transição: max_anterior + 1 == min_próximo."""
    if not grupos:
        return []
    por_min = collections.defaultdict(list)
    for faixa in grupos:
        por_min[faixa[0]].append(faixa)

    # melhor caminho (em nº de faixas) terminando em cada faixa
    melhor = {}
    for faixa in sorted(grupos, key=lambda f: (f[0], f[1])):
        amin, amax = faixa
        if amin == min(por_min):
            melhor[faixa] = (0, [faixa])
            continue
        prevs = [f for f in grupos if f[1] + 1 == amin and f in melhor]
        if prevs:
            prev = max(prevs, key=lambda f: melhor[f][0])
            n, caminho = melhor[prev]
            melhor[faixa] = (n + 1, caminho + [faixa])

    if not melhor:
        return []
    # prioriza maior max final; desempata por nº de faixas, depois menor min
    fim = max(melhor, key=lambda f: (f[1], melhor[f][0], -f[0]))
    return melhor[fim][1]


def _escolher_numa_cadeia(faixas, grupos, legado):
    escolhido = {}
    for faixa in faixas:
        opcoes = grupos.get(faixa, [])
        if not opcoes:
            continue

        def placar(p):
            ac = sum(1 for n, g in legado.items() if p.get(n) == g and n in p)
            comp = sum(1 for n in legado if n in p)
            return (ac, comp)

        melhor_p = max(opcoes, key=placar)
        for n, l in melhor_p.items():
            escolhido.setdefault(n, l)
    acertos = sum(1 for n, g in legado.items() if escolhido.get(n) == g)
    comparados = sum(1 for n in legado if n in escolhido)
    return escolhido, acertos, comparados


def escolher_por_legado(gab_info, legado):
    """Escolhe, faixa a faixa, a pseudo-coluna de maior acerto contra o
    legado — avaliando cada cadeia (página/cargo) e ficando com a melhor.

    Retorna (respostas, acertos, comparados)."""
    if not legado:
        return None, 0, 0
    cadeias = gab_info.get("cadeias") or []
    if not cadeias and gab_info.get("cadeia"):
        cadeias = [{"faixas": gab_info["cadeia"], "grupos": gab_info.get("grupos", {})}]
    melhor, placar_m = None, (-1, -1)
    for cad in cadeias:
        res, ac, comp = _escolher_numa_cadeia(cad["faixas"], cad["grupos"], legado)
        if (ac, comp) > placar_m:
            melhor, placar_m = (res, ac, comp), (ac, comp)
    if melhor is None:
        return None, 0, 0
    return melhor


# ---------------------------------------------------------------- validação
def _slug_para_legado(slug):
    """slug do PDF (hífen) -> prefixo de id no banco legado (underline)."""
    return slug.upper().replace("-", "_")


def carregar_legado_prova(prefixo_id, caminho="data/questoes.json"):
    """Mapa numero -> gabarito das questões legadas de uma prova."""
    import json
    try:
        with open(caminho, encoding="utf-8") as f:
            dados = json.load(f)
    except FileNotFoundError:
        return {}
    saida = {}
    for q in dados:
        qid = q.get("id") or ""
        if qid.startswith(prefixo_id + "_Q"):
            suf = qid[len(prefixo_id) + 2:]
            if suf.isdigit():
                gab = (q.get("gabarito") or "").strip().upper()
                if gab:
                    saida[int(suf)] = gab
    return saida


def melhor_candidato(gab_info, legado):
    """Escolhe o gabarito com maior acerto/cobertura contra o legado.

    Tenta primeiro a escolha faixa a faixa (escolher_por_legado), que não
    sofre explosão combinatória; compara com os candidatos enumerados
    (limitados) e retorna o melhor. (respostas, acertos, comparados)."""
    melhor, acertos_m, comps_m = None, 0, 0

    res_escolhido, ac, comp = escolher_por_legado(gab_info, legado)
    if res_escolhido:
        melhor, acertos_m, comps_m = res_escolhido, ac, comp

    for res in gab_info["candidatos"]:
        acertos = sum(1 for n, g in legado.items() if res.get(n) == g)
        comparados = sum(1 for n in legado if n in res)
        if (acertos, comparados) > (acertos_m, comps_m):
            melhor, acertos_m, comps_m = res, acertos, comparados
    return melhor, acertos_m, comps_m


def _cmd_um(pdf, legado_data="data/questoes.json"):
    info = parsear_gabarito(pdf)
    slug = pdf.split("/")[-1].replace("_gabarito.pdf", "")
    print(
        f"{slug}: {info['n_celulas']} células, {info['n_pseudo']} pseudo-colunas,"
        f" {len(info['candidatos'])} candidatos"
    )
    legado = carregar_legado_prova(_slug_para_legado(slug), legado_data)
    if legado:
        res, ac, comps = melhor_candidato(info, legado)
        if res and comps:
            taxa = ac / comps * 100
            print(f"  legado: {len(legado)} respostas | melhor candidato:"
                  f" {ac}/{comps} acertos ({taxa:.0f}%)")
    for cand in info["candidatos"][:8]:
        print(f"  nums {min(cand)}–{max(cand)} ({len(cand)} respostas)")


def _cmd_scan():
    pdfs = sorted(glob.glob("data/raw_pdfs/*gabarito*.pdf"))
    stats = collections.Counter()
    for i, pdf in enumerate(pdfs, 1):
        try:
            info = parsear_gabarito(pdf)
            if info["n_celulas"] == 0:
                stats["sem_celulas"] += 1
            elif not info["candidatos"]:
                stats["sem_candidatos"] += 1
            elif len(info["candidatos"]) == 1:
                stats["candidato_unico"] += 1
            else:
                stats["multiplos_candidatos"] += 1
        except Exception as e:
            stats["erro"] += 1
            print(f"  ERRO {pdf}: {e}", file=sys.stderr)
        if i % 200 == 0:
            print(f"  ...{i}/{len(pdfs)}", file=sys.stderr)
    print(dict(stats))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--scan":
        _cmd_scan()
    elif len(sys.argv) > 1:
        _cmd_um(sys.argv[1])
    else:
        print(__doc__)
