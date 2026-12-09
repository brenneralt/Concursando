"""Máquina de estados explícita de estrutura de questões (ETAPA 2.3).

Diferença central em relação ao parser antigo: em vez de aplicar regex sobre
um texto corrido e reconstruir a questão depois, o texto é percorrido uma
vez com estados explícitos, e cada transição é justificada por uma regra
observável na linha atual.

Estados:

    BUSCANDO_INICIO  aguardando o número de uma questão
    EM_ENUNCIADO     coletando o comando/enunciado
    EM_ALTERNATIVAS  coletando alternativas A–E
    EM_APOIO         coletando texto de apoio que antecede a próxima questão

Regras reaproveitadas do parser antigo (sem modificá-lo): `Q_RE`,
`OPT_RE`, `OPT_PAREN_RE`, `BARE_Q_RE`, `SUPPORT_START_RE`, `SEC_RE`,
`PAGE_ARTIFACT_PATTERNS` e `canonical_discipline`, carregados via
`parser_lab.legado`.

A numeração é decidida em duas fases (como faz o parser antigo em
`keep_question_numbers`): primeiro todos os inícios candidatos são
coletados, depois escolhe-se a **maior cadeia numericamente coerente**.
Assim, número de página, número de figura e listas de exercício não viram
questão — e uma numeração perdida no meio não derruba as seguintes.
"""

from __future__ import annotations

import re
from dataclasses import replace
from typing import Any

from . import legado, normalizacao
from .blocos import ordenar_linhas
from .modelo import Alternativa, BlocoTexto, QuestaoNova, Secao
from .pdf_texto import Linha, Pagina

BUSCANDO_INICIO = "BUSCANDO_INICIO"
EM_ENUNCIADO = "EM_ENUNCIADO"
EM_ALTERNATIVAS = "EM_ALTERNATIVAS"
EM_APOIO = "EM_APOIO"

# Janela máxima usada para validar uma numeração candidata: a questão precisa
# ter alternativas logo abaixo. O parser antigo usa 160 linhas quando não
# encontra o próximo número — provas com tabela/figura entre o número e as
# alternativas exigem isso.
JANELA_MAX_LINHAS = 160
MINIMO_ALTERNATIVAS = 3

# Intervalo aceito entre a última questão vista e a próxima numeração.
TOLERANCIA_SEQUENCIA = 3

# Cadeia precisa ter pelo menos isto para filtrar os candidatos.
CADEIA_MINIMA = 3

# Bônus relativo de uma transição que viola a ordem visual (coluna trocada).
PENALIDADE_ORDEM = 0.5

# Altura máxima típica de uma questão (pontos PDF, ~72pt = 1 polegada).
# Questões em provas Cesgranrio raramente ultrapassam 300pt verticalmente.
# Evita que o intervalo da última questão da coluna/página vaze para o rodapé/gabarito.
MAX_ALTURA_QUESTAO = 350

# Texto de apoio acumulado antes da primeira questão: mínimo para ser
# considerado conteúdo e não cabeçalho/ruído.
APOIO_MIN_LINHAS = 3
APOIO_MIN_CHARS = 200
APOIO_MEDIA_CHARS = 35

# Inline alternative: letra seguida de ) ou . no início de trecho ou após espaço
# Evita falsos positivos como "(l. 48-49)" onde "l." não é alternativa
# Padrão: (A) (B) A) B) A. B. ou precedido por espaço
_RE_INLINE_ALT = re.compile(r"(?:^|\s)([A-Ea-e])[.)](?:\s|$)")
_RE_FAIXA = re.compile(r"\(?\s*(\d{1,2})\s*(?:A|ATÉ|–|—|-)\s*(\d{1,2})\s*\)?")
_RE_INICIO_FAIXA = re.compile(r"\(?\s*(\d{1,2})\s*(?:A|ATÉ|–|—|-)\s*$")
_RE_TUDO_CAIXA_ALTA = re.compile(r"^[^a-zà-ú]{3,}$")


# ---------------------------------------------------------------------------
# Funções de decisão (puras, testáveis isoladamente)
# ---------------------------------------------------------------------------

def eh_artefato(texto: str, artefatos: list[re.Pattern]) -> bool:
    return any(p.match(texto) for p in artefatos)


def _e_marcador_alternativa(texto: str, mod) -> bool:
    return bool(mod.OPT_RE.match(texto) or mod.OPT_PAREN_RE.match(texto))


def _numeracao(texto: str, mod) -> tuple[int, str] | None:
    """Retorna `(numero, resto)` se a linha parece numerar um bloco."""
    if _e_marcador_alternativa(texto, mod):
        return None
    m = mod.Q_RE.match(texto)
    if m:
        return int(m.group(1)), m.group(2).strip()
    m2 = mod.BARE_Q_RE.match(texto)
    if m2:
        return int(m2.group(1)), ""
    return None


def candidatos_inicio(linhas: list[Linha], mod) -> list[tuple[int, int, str, dict]]:
    """Todos os inícios candidatos, com janela e metadados de qualidade.

    Retorna tuplas: (indice_linha, numero, resto, info_qualidade)
    info_qualidade contém: letras_distintas, coluna, pagina, linhas_janela,
    resto_limpo (sem indicadores de gabarito/lista).
    """
    candidatos: list[tuple[int, int, str, dict]] = []
    for i, linha in enumerate(linhas):
        texto = linha.texto.strip()
        if not texto:
            continue
        num_info = _numeracao(texto, mod)
        if num_info is None:
            continue
        numero, resto = num_info
        if not (1 <= numero <= 200):
            continue

        # Rejeita números que NÃO estão no início da linha (ex: "Questão 5")
        # O regex Q_RE/BARE_Q_RE já exige início de linha, mas conferimos.
        if not (mod.Q_RE.match(texto) or mod.BARE_Q_RE.match(texto)):
            continue

        # Rejeita se o resto indica gabarito/lista de exercícios
        resto_lower = resto.lower().strip()
        if any(palavra in resto_lower for palavra in ("pontos", "questão", "valor", "peso", "nota")):
            continue

        j = i + 1
        while j < len(linhas) and (j - i) <= JANELA_MAX_LINHAS:
            prox = _numeracao(linhas[j].texto.strip(), mod)
            if prox is not None and numero < prox[0] <= numero + TOLERANCIA_SEQUENCIA:
                break
            j += 1

        # Janela por distância vertical para bloco coeso single-coluna: max 600pts ~21cm
        # NÃO para no próximo número visual, pois alternativas split podem vir depois.
        MAX_DIST_Y = 600
        janela_linhas = []
        for l in linhas[i + 1 :]:
            if l.pagina != linha.pagina:
                break
            if l.y0 - linha.y0 > MAX_DIST_Y:
                break
            janela_linhas.append(l)

        # Para detecção de split-coluna, usa janela MAIS ESTREITA (200pts ~7cm)
        # para não capturar alternativas de outras questões.
        SPLIT_MAX_DIST_Y = 200
        janela_split = [l for l in janela_linhas if l.y0 - linha.y0 <= SPLIT_MAX_DIST_Y]

        # Agrupa alternativas por (pagina, coluna) - usa janela completa para single-coluna
        from collections import defaultdict
        alt_por_grupo = defaultdict(list)  # (pag, col) -> [(letra, y0, idx_linha)]
        for idx_rel, l in enumerate(janela_linhas):
            m_alt = mod.OPT_RE.match(l.texto.strip()) or mod.OPT_PAREN_RE.match(l.texto.strip())
            if m_alt:
                letra = m_alt.group(1).lower()
                alt_por_grupo[(l.pagina, l.coluna)].append((letra, l.y0, idx_rel))

        # Agrupa para split - usa janela estreita
        alt_por_grupo_split = defaultdict(list)
        for idx_rel, l in enumerate(janela_split):
            m_alt = mod.OPT_RE.match(l.texto.strip()) or mod.OPT_PAREN_RE.match(l.texto.strip())
            if m_alt:
                letra = m_alt.group(1).lower()
                alt_por_grupo_split[(l.pagina, l.coluna)].append((letra, l.y0, idx_rel))

        # Verifica se existe grupo coeso
        bloco_coeso = False
        melhor_grupo = None
        split_coluna = False
        
        # 1. PRIMEIRO: verifica split-coluna (mais específico) - janela estreita
        colunas_por_pag = defaultdict(set)
        for (pag_g, col_g) in alt_por_grupo_split:
            colunas_por_pag[pag_g].add(col_g)
        for pag_g, cols in colunas_por_pag.items():
            cols_ordenadas = sorted(cols)
            # Caso 1: alternativas distribuídas em DUAS colunas adjacentes (split padrão)
            for c1, c2 in zip(cols_ordenadas, cols_ordenadas[1:]):
                if c2 - c1 == 1:  # colunas adjacentes
                    alts1 = alt_por_grupo_split.get((pag_g, c1), [])
                    alts2 = alt_por_grupo_split.get((pag_g, c2), [])
                    todas = alts1 + alts2
                    if len(todas) >= 5:
                        letras_todas = set(a[0] for a in todas)
                        if letras_todas == {'a', 'b', 'c', 'd', 'e'}:
                            todas.sort(key=lambda x: x[1])
                            grupos_y = defaultdict(list)
                            for letra, y0, idx_r in todas:
                                key = round(y0 / 10) * 10
                                grupos_y[key].append(letra)
                            match_count = sum(1 for v in grupos_y.values() if len(v) == 2)
                            if match_count >= 2:
                                bloco_coeso = True
                                melhor_grupo = (pag_g, c1)
                                split_coluna = True
                                break
            if bloco_coeso:
                break
            
            # Caso 2: "full split" - questão numa coluna, TODAS alternativas na coluna adjacente
            # Isso acontece quando o enunciado está numa coluna e as alternativas na outra
            if not bloco_coeso:
                coluna_questao = linha.coluna
                for col_alt in cols_ordenadas:
                    if abs(col_alt - coluna_questao) == 1:  # coluna adjacente à da questão
                        alts = alt_por_grupo_split.get((pag_g, col_alt), [])
                        if len(alts) >= 5:
                            letras_alt = set(a[0] for a in alts)
                            if letras_alt == {'a', 'b', 'c', 'd', 'e'}:
                                # Verifica se estão próximas verticalmente (dy pequeno)
                                alts.sort(key=lambda x: x[1])
                                dys = [alts[i+1][1] - alts[i][1] for i in range(len(alts)-1)]
                                if all(dy < 100 for dy in dys):
                                    bloco_coeso = True
                                    melhor_grupo = (pag_g, col_alt)
                                    split_coluna = True
                                    break
            if bloco_coeso:
                break
        
        # 2. Se não achou split, verifica coluna única: 3+ letras consecutivas
        #    SÓ na coluna da questão (linha.coluna), não em qualquer coluna
        if not bloco_coeso:
            col_g = linha.coluna
            pag_g = linha.pagina
            alts = alt_por_grupo.get((pag_g, col_g), [])
            if len(alts) >= 3:
                alts.sort(key=lambda x: x[1])
                letras_ordenadas = [a[0] for a in alts]
                for k in range(len(letras_ordenadas) - 2):
                    seq = letras_ordenadas[k:k+3]
                    if (ord(seq[1]) - ord(seq[0]) == 1 and ord(seq[2]) - ord(seq[1]) == 1):
                        dy1 = alts[k+1][1] - alts[k][1]
                        dy2 = alts[k+2][1] - alts[k+1][1]
                        if dy1 < 100 and dy2 < 100:
                            bloco_coeso = True
                            melhor_grupo = (pag_g, col_g)
                            break

        if not bloco_coeso:
            continue

        # Grupo coeso encontrado: valida coluna/página
        pag_g, col_g = melhor_grupo
        coluna_ok = abs(col_g - linha.coluna) <= 1 and pag_g == linha.pagina
        if not coluna_ok:
            continue

        # Coleta todas as letras distintas do grupo coeso
        # Usa alt_por_grupo_split se for split, senão alt_por_grupo
        letras_grupo = set()
        fonte_alts = alt_por_grupo_split if split_coluna else alt_por_grupo
        if split_coluna:
            for letra, _, _ in fonte_alts.get((pag_g, col_g), []):
                letras_grupo.add(letra)
            for letra, _, _ in fonte_alts.get((pag_g, col_g + 1), []):
                letras_grupo.add(letra)
        else:
            for (pag_g2, col_g2), alts in fonte_alts.items():
                if pag_g2 == pag_g and col_g2 == col_g:
                    for letra, _, _ in alts:
                        letras_grupo.add(letra)
        info = {
            "letras_distintas": len(letras_grupo),
            "coluna": linha.coluna,
            "pagina": linha.pagina,
            "linhas_janela": len(janela_linhas),
            "resto_limpo": resto,
            "split_coluna": split_coluna,
        }
        candidatos.append((i, numero, resto, info))
    return candidatos


def selecionar_cadeia(candidatos: list[tuple[int, int, str, dict]]) -> dict[int, tuple[int, str]]:
    """Escolhe a maior cadeia numericamente coerente, preferindo candidatos visualmente coesos.

    Estratégia: DP por NÚMERO. Para cada número, escolhe o melhor candidato
    considerando a transição do número anterior. Critérios:
    1. Comprimento da cadeia (mais números = melhor)
    2. Qualidade total (soma de letras_distintas)
    3. Coesão visual: o candidato deve estar visualmente APÓS o anterior
       (permite pequena inversão para layouts 2 colunas, com penalidade)
    """
    if not candidatos:
        return {}

    # Agrupa candidatos por número
    por_numero: dict[int, list[tuple[int, str, dict]]] = {}
    for idx, num, resto, info in candidatos:
        por_numero.setdefault(num, []).append((idx, resto, info))

    # DP por número: melhor[num] = (comp, qual, penalidade, neg_idx, prev_num, idx_escolhido)
    #   - comp: comprimento da cadeia até este número
    #   - qual: soma de letras_distintas
    #   - penalidade: soma de penalidades visuais (idx_atual < idx_anterior)
    #   - neg_idx: -idx do candidato escolhido (para desempate: maior idx = mais visual)
    #   - prev_num: número anterior na cadeia
    #   - idx_escolhido: índice de linha do candidato escolhido para ESTE número
    melhor: dict[int, tuple[int, int, float, int, int | None, int]] = {}
    numeros_ordenados = sorted(por_numero.keys())

    for num in numeros_ordenados:
        melhor_do_num: tuple[int, int, float, int, int | None, int] | None = None
        for idx, resto, info in por_numero[num]:
            # Estado base: começar cadeia aqui
            melhor_valor = (1, info["letras_distintas"], 0.0, -idx, None, idx)
            anterior_num = num - 1
            if anterior_num in melhor:
                comp_ant, qual_ant, pen_ant, neg_idx_ant, _prev_ant, idx_ant = melhor[anterior_num]
                # Penalidade visual: se o índice da questão atual é MENOR que o anterior,
                # significa que ela aparece antes visualmente (inversão 2 colunas).
                # Penalidade proporcional à inversão.
                if idx >= idx_ant:
                    penalidade = 0.0
                else:
                    # Inversão: a questão atual aparece antes visualmente
                    # Penalidade = diferença normalizada (máx ~1000 linhas = 10.0)
                    penalidade = pen_ant + (idx_ant - idx) * 0.01
                cand = (
                    comp_ant + 1,
                    qual_ant + info["letras_distintas"],
                    -penalidade,  # NEGATIVO: menor penalidade = maior valor = melhor
                    -idx,
                    anterior_num,
                    idx,  # índice do candidato ESCOLHIDO para este número
                )
                if cand > melhor_valor:
                    melhor_valor = cand
            if melhor_do_num is None or melhor_valor > melhor_do_num:
                melhor_do_num = melhor_valor
        melhor[num] = melhor_do_num

    # Encontra o melhor fim de cadeia
    if not melhor:
        return {}
    fim_num = max(melhor, key=lambda n: melhor[n])
    comp = melhor[fim_num][0]

    if comp < CADEIA_MINIMA:
        return {idx: (num, resto) for idx, num, resto, _ in candidatos}

    # Reconstrói a cadeia seguindo prev_num
    cadeia_idx: dict[int, tuple[int, str]] = {}
    num_atual: int | None = fim_num
    while num_atual is not None:
        comp, qual, pen, neg_idx, prev_num, idx_fim = melhor[num_atual]
        for idx, resto, info in por_numero[num_atual]:
            if idx == idx_fim:
                cadeia_idx[idx] = (num_atual, resto)
                break
        num_atual = prev_num

    return cadeia_idx


def marcadores_de_alternativas(texto: str, mod) -> list[tuple[str, int, int]]:
    """Localiza as alternativas de uma linha, inclusive as inline.

    Devolve `(letra, inicio, fim)` — mesmo critério de
    `find_option_markers` do parser antigo, mas sem exigir o bloco inteiro.
    """
    ocorrencias: list[tuple[str, int, int]] = []
    m = mod.OPT_RE.match(texto) or mod.OPT_PAREN_RE.match(texto)
    if not m:
        return ocorrencias
    ocorrencias.append((m.group(1).lower(), m.start(), m.end()))
    for mm in _RE_INLINE_ALT.finditer(texto[m.end():]):
        inicio = m.end() + mm.start(1)
        ocorrencias.append((mm.group(1).lower(), inicio, m.end() + mm.end()))
    return ocorrencias


def apoio_qualificado(linhas: list[Linha]) -> tuple[bool, list[Linha]]:
    """Decide se o texto acumulado antes da primeira questão é conteúdo.

    Retorna `(qualificado, linhas_uteis)`. Linhas curtas em caixa alta
    (logotipo, cabeçalho de órgão) são removidas antes da avaliação — elas
    não invalidam o parágrafo de apoio que vem antes delas.
    """
    uteis = [
        l for l in linhas
        if not (len(l.texto) < 45 and _RE_TUDO_CAIXA_ALTA.match(l.texto))
    ]
    if len(uteis) < APOIO_MIN_LINHAS:
        return False, uteis
    total = sum(len(l.texto) for l in uteis)
    if total < APOIO_MIN_CHARS:
        return False, uteis
    if (total / len(uteis)) < APOIO_MEDIA_CHARS:
        return False, uteis
    return True, uteis


# ---------------------------------------------------------------------------
# Máquina de estados
# ---------------------------------------------------------------------------

class MaquinaEstados:
    """Percorre as linhas em ordem de leitura e produz `QuestaoNova`."""

    def __init__(self, source_pdf: str, metadados: dict[str, Any] | None = None):
        self.mod = legado.carregar()
        self.source_pdf = source_pdf
        self.metadados = dict(metadados or {})

        self.estado = BUSCANDO_INICIO
        self.questoes: list[QuestaoNova] = []
        self.secoes: list[Secao] = []

        self.q: QuestaoNova | None = None
        self.linhas_q: list[Linha] = []
        self.buf: list[Linha] = []
        self.alt: Alternativa | None = None
        self.linhas_alt: list[Linha] = []
        self.apoio_pendente: list[BlocoTexto] = []
        self.antes_da_questao: list[Linha] = []

        self.ultimo_numero: int | None = None
        self.secao_atual = ""
        self.eventos: list[dict] = []
        # Ativo quando uma numeração plausível foi descartada: o conteúdo
        # seguinte pertence ao bloco perdido e não deve virar apoio de outro.
        self.descartando_bloco = False
        
        # Para lidar com primeira alternativa não-A (layout split columns)
        self.primeira_alt_pendente: Alternativa | None = None
        self.estado_deferido_enunciado = False

    # ------------------------------------------------------------------
    # Auxiliares de transição
    # ------------------------------------------------------------------
    def _registrar(self, tipo: str, linha: Linha, detalhe: str = "") -> None:
        self.eventos.append(
            {"tipo": tipo, "pagina": linha.pagina, "texto": linha.texto[:120], "detalhe": detalhe}
        )

    def _bloco(self, linhas: list[Linha]) -> BlocoTexto | None:
        if not linhas:
            return None
        texto = normalizacao.normalizar_texto([l.texto for l in linhas])
        for ev in texto.eventos:
            self.eventos.append(
                {
                    "tipo": f"normalizacao:{ev.tipo}",
                    "pagina": linhas[0].pagina,
                    "texto": ev.antes,
                    "detalhe": ev.motivo,
                }
            )
        if not texto.texto:
            return None
        return BlocoTexto(
            tipo="paragrafo",
            texto=texto.texto,
            pagina=linhas[0].pagina,
            bbox=_bbox(linhas),
        )

    def _descarregar_buffer(self) -> None:
        """Roteia o bloco em curso para o destino definido pelo estado."""
        if not self.buf:
            return
        linhas = self.buf
        bloco = self._bloco(linhas)
        self.buf = []
        if bloco is None:
            return
        if self.estado == EM_ENUNCIADO and self.q is not None:
            self.q.enunciado.append(bloco)
        elif self.estado == EM_ALTERNATIVAS and self.alt is not None:
            self.alt.texto = f"{self.alt.texto} {bloco.texto}".strip()
            self.linhas_alt.extend(linhas)
        elif self.estado == EM_APOIO:
            self.apoio_pendente.append(bloco)

    def _fechar_alternativa(self) -> None:
        self._descarregar_buffer()
        if self.alt is not None:
            self.alt.bbox = _bbox(self.linhas_alt) or self.alt.bbox
            if not self.alt.texto:
                self.alt.alertas.append("alternativa_sem_texto")
            if self.q is not None and self.alt not in self.q.alternativas:
                self.q.alternativas.append(self.alt)
        self.alt = None
        self.linhas_alt = []

    def _fechar_questao(self) -> None:
        self._fechar_alternativa()
        self._descarregar_buffer()
        q = self.q
        linhas_q = self.linhas_q
        self.q = None
        self.linhas_q = []
        if q is None:
            return
        q.bbox = _bbox(linhas_q)
        if not q.enunciado:
            q.alertar("enunciado_vazio")
        self.questoes.append(q)

    def _consumir_antes_da_questao(self, q: QuestaoNova) -> None:
        """Anexa como texto de apoio o conteúdo anterior à primeira questão."""
        pendentes = self.antes_da_questao
        self.antes_da_questao = []
        if not pendentes:
            return
        qualificado, uteis = apoio_qualificado(pendentes)
        if not qualificado or not uteis:
            for l in pendentes:
                self._registrar("conteudo_descartado", l, "não qualificado como apoio")
            return
        # Quebra em parágrafos pela distância vertical.
        grupo: list[Linha] = [uteis[0]]
        for l in uteis[1:]:
            if l.pagina != grupo[-1].pagina or (l.y0 - grupo[-1].y1) > 18:
                bloco = self._bloco(grupo)
                if bloco:
                    q.textos_apoio.append(bloco)
                grupo = [l]
            else:
                grupo.append(l)
        bloco = self._bloco(grupo)
        if bloco:
            q.textos_apoio.append(bloco)
        q.alertar("apoio_inferido")
        self._registrar("apoio_inferido", pendentes[0], f"{len(uteis)} linhas")

    # ------------------------------------------------------------------
    # Transições
    # ------------------------------------------------------------------
    def _iniciar_questao(self, numero: int, resto: str, linha: Linha) -> None:
        self._fechar_questao()
        self.estado = EM_ENUNCIADO
        self.alt = None
        self.linhas_alt = []

        q = QuestaoNova(
            id=self._novo_id(numero),
            numero=numero,
            source_pdf=self.source_pdf,
            pagina=linha.pagina,
            metadados=dict(self.metadados),
            secao=self.secao_atual,
        )
        if self.apoio_pendente:
            q.textos_apoio.extend(self.apoio_pendente)
            self.apoio_pendente = []
        self._consumir_antes_da_questao(q)

        self.q = q
        self.linhas_q = [linha]
        if resto:
            self.buf.append(replace(linha, texto=resto))
        self.ultimo_numero = numero
        self.descartando_bloco = False
        self._registrar("inicio_questao", linha, f"questão {numero}")

    def _iniciar_alternativa(self, letra: str, resto: str, linha: Linha) -> None:
        self._descarregar_buffer()
        self._fechar_alternativa()
        if self.q is None:
            # Alternativa sem questão numerada na cadeia escolhida.
            self.q = QuestaoNova(
                id=self._novo_id(0),
                numero=0,
                source_pdf=self.source_pdf,
                pagina=linha.pagina,
                metadados=dict(self.metadados),
                secao=self.secao_atual,
            )
            self.q.alertar("questao_sem_numero")
            self._consumir_antes_da_questao(self.q)
        self.estado = EM_ALTERNATIVAS
        self.alt = Alternativa(
            letra=letra.upper(),
            pagina=linha.pagina,
            bbox=[linha.x0, linha.y0, linha.x1, linha.y1],
        )
        self.linhas_alt = [linha]
        if resto:
            self.buf.append(replace(linha, texto=resto))

    def _iniciar_apoio(self, linha: Linha) -> None:
        self._fechar_alternativa()
        self.estado = EM_APOIO
        self.buf.append(linha)
        self._registrar("inicio_apoio", linha)

    def _nova_secao(self, linha: Linha, cabecalho: str) -> None:
        self._fechar_questao()
        disciplina = self.mod.canonical_discipline(cabecalho)
        faixa = None
        m = _RE_FAIXA.search(cabecalho)
        if m:
            faixa = (int(m.group(1)), int(m.group(2)))
        else:
            m2 = _RE_INICIO_FAIXA.search(cabecalho)
            if m2:
                faixa = (int(m2.group(1)), 0)
        secao = Secao(nome=disciplina, pagina=linha.pagina, faixa=faixa,
                      bbox=[linha.x0, linha.y0, linha.x1, linha.y1])
        self.secoes.append(secao)
        self.secao_atual = disciplina
        self.estado = BUSCANDO_INICIO
        self.antes_da_questao = []
        self.descartando_bloco = False
        self._registrar("secao", linha, disciplina)

    def _novo_id(self, numero: int) -> str:
        base = self.metadados.get("base_id")
        if not base:
            base = re.sub(r"[^A-Za-z0-9]+", "_", self.source_pdf).upper()
            base = re.sub(r"_(PROVA|GABARITO)\.PDF$", "", base, flags=re.I)
        return f"{base}_Q{numero:02d}"

    def _fechar_bloco_forte(self, linha: Linha) -> None:
        """Numeração rejeitada pela cadeia, mas plausível: fecha o bloco.

        Evita contaminar a questão anterior com o conteúdo que vem depois.
        Número de página/figura não é plausível e por isso não fecha nada.
        """
        if self.ultimo_numero is None:
            return
        info = _numeracao(linha.texto.strip(), self.mod)
        if info is None:
            return
        numero = info[0]
        if not (self.ultimo_numero <= numero <= self.ultimo_numero + TOLERANCIA_SEQUENCIA):
            return
        self._fechar_questao()
        self.estado = BUSCANDO_INICIO
        self.antes_da_questao = []
        self.descartando_bloco = True
        self._registrar("numeracao_rejeitada", linha, f"número {numero} fora da cadeia")

    # ------------------------------------------------------------------
    # Processamento
    # ------------------------------------------------------------------
    def alimentar(self, linhas: list[Linha], aceitos: dict[int, tuple[int, str]]) -> None:
        mod = self.mod
        artefatos = mod.PAGE_ARTIFACT_PATTERNS
        pagina_atual: int | None = None
        i = 0
        n = len(linhas)
        while i < n:
            linha = linhas[i]
            texto = linha.texto.strip()
            idx = i
            i += 1
            if not texto:
                continue

            # O conteúdo antes da primeira questão só vale na mesma página.
            if pagina_atual is None:
                pagina_atual = linha.pagina
            elif linha.pagina != pagina_atual:
                pagina_atual = linha.pagina
                for l in self.antes_da_questao:
                    self._registrar("conteudo_descartado", l, "mudou de página")
                self.antes_da_questao = []
                self.descartando_bloco = False

            # 1. cabeçalho de seção (inclusive o quebrado em duas linhas)
            cabecalho = self._cabecalho_de_secao(linhas, idx)
            if cabecalho is not None:
                self._nova_secao(linha, cabecalho)
                if cabecalho != texto:
                    i += 1
                continue

            # 2. início de questão escolhido pela cadeia numérica
            if idx in aceitos:
                numero, resto = aceitos[idx]
                self._iniciar_questao(numero, resto, linha)
                continue

            # 3. numeração plausível que a cadeia rejeitou
            if _numeracao(texto, mod) is not None:
                self._fechar_bloco_forte(linha)

            # 4. artefato de página (número de página, marca d'água, etc.)
            if eh_artefato(texto, artefatos):
                self._registrar("artefato_descartado", linha)
                continue

            # 5. modo "MODELO DE GABARITO" encerra as questões do caderno
            if re.match(r"^MODELO DE GABARITO\b", texto, re.I):
                self._fechar_questao()
                self.estado = BUSCANDO_INICIO
                continue

            # 6. alternativa (antes da primeira questão numerada é só conteúdo)
            marcadores = marcadores_de_alternativas(texto, mod)
            if marcadores and not (self.q is None and self.ultimo_numero is None):
                self._processar_marcadores(marcadores, linha)
                if self.q is not None:
                    self.linhas_q.append(linha)
                continue

            # 7. texto de apoio no meio das alternativas
            if (
                self.estado == EM_ALTERNATIVAS
                and self.q is not None
                and mod.SUPPORT_START_RE.match(texto)
            ):
                self._iniciar_apoio(linha)
                self.linhas_q.append(linha)
                continue

            # 8. conteúdo comum ao estado atual
            if self.estado in (EM_ENUNCIADO, EM_ALTERNATIVAS, EM_APOIO):
                self.buf.append(linha)
                if self.q is not None:
                    self.linhas_q.append(linha)
            elif self.estado == BUSCANDO_INICIO:
                if self.descartando_bloco:
                    # Bloco cuja numeração foi descartada: não reaproveitar.
                    self._registrar("conteudo_descartado", linha, "bloco descartado")
                else:
                    # Conteúdo antes da primeira questão: candidato a apoio.
                    self.antes_da_questao.append(linha)
            else:
                self._registrar("fora_de_questao", linha)

        self._fechar_questao()

    def _cabecalho_de_secao(self, linhas: list[Linha], idx: int) -> str | None:
        """Detecta cabeçalho de disciplina, inclusive quebrado em 2 linhas."""
        mod = self.mod
        atual = linhas[idx].texto.strip()
        if not (mod.SEC_RE.match(atual) and len(atual) < 180 and not re.match(r"^\d", atual)):
            # segunda linha de um cabeçalho quebrado ("ESPECÍFICOS (21 – 40)")
            if re.match(r"^\s*ESPEC[IÍ]FICOS\b", atual, re.I) and idx > 0:
                anterior = linhas[idx - 1].texto.strip()
                if re.search(r"\bCONHECIMENTOS\s*$", anterior, re.I):
                    return f"{anterior} {atual}"
            return None
        # incorpora a linha seguinte quando ela só traz a faixa de questões
        j = idx + 1
        while j < len(linhas) and not linhas[j].texto.strip():
            j += 1
        if j < len(linhas):
            nxt = linhas[j].texto.strip()
            if (
                (_RE_FAIXA.search(nxt) or _RE_INICIO_FAIXA.search(nxt))
                and not mod.SEC_RE.match(nxt)
                and len(nxt) < 100
            ):
                return f"{atual} {nxt}"
        return atual

    def _processar_marcadores(self, marcadores: list[tuple[str, int, int]], linha: Linha) -> None:
        """Divide a linha entre alternativas (inclusive as inline)."""
        if self.estado == EM_APOIO:
            self.buf.append(linha)
            return

        cabecalho = linha.texto[: marcadores[0][1]].strip()
        if self.estado == EM_ENUNCIADO and cabecalho:
            self.buf.append(replace(linha, texto=cabecalho))
            self.linhas_q.append(linha)
            self._descarregar_buffer()

        for k, (letra, inicio, fim) in enumerate(marcadores):
            fim_texto = marcadores[k + 1][1] if k + 1 < len(marcadores) else len(linha.texto)
            conteudo = linha.texto[fim:fim_texto].strip()
            if k == 0:
                self._iniciar_alternativa(letra, conteudo, linha)
            else:
                self._fechar_alternativa()
                self.alt = Alternativa(
                    letra=letra.upper(),
                    texto=conteudo,
                    pagina=linha.pagina,
                    bbox=[linha.x0, linha.y0, linha.x1, linha.y1],
                )
                self.linhas_alt = [linha]
                self.estado = EM_ALTERNATIVAS


def _bbox(linhas: list[Linha]) -> list[float] | None:
    if not linhas:
        return None
    return [
        round(min(l.x0 for l in linhas), 2),
        round(min(l.y0 for l in linhas), 2),
        round(max(l.x1 for l in linhas), 2),
        round(max(l.y1 for l in linhas), 2),
    ]


# ---------------------------------------------------------------------------
# Função de alto nível (nova arquitetura: extração por intervalos da cadeia)
# ---------------------------------------------------------------------------

def analisar(
    paginas: list[Pagina],
    source_pdf: str,
    metadados: dict[str, Any] | None = None,
) -> tuple[list[QuestaoNova], dict[str, Any]]:
    """Ordena linhas, seleciona cadeia numérica e extrai cada questão no seu intervalo."""
    linhas: list[Linha] = []
    for pagina in paginas:
        linhas.extend(ordenar_linhas(pagina.linhas, pagina.largura))

    mod = legado.carregar()
    candidatos = candidatos_inicio(linhas, mod)
    aceitos = selecionar_cadeia(candidatos)

    # Ordena os inícios aceitos por índice visual (ordem de leitura),
    # pois o intervalo de cada questão é visual: do seu início até o
    # próximo início aceito em ordem de índice. A associação numérica
    # fica no objeto QuestaoNova (numero) e na cadeia selecionada.
    inícios_ordenados = sorted(aceitos.items(), key=lambda x: x[0])  # por idx visual
    
    questoes: list[QuestaoNova] = []
    eventos: list[dict] = []
    secoes: list[Secao] = []
    secao_atual = ""
    
    # Para layouts de duas colunas com alternativas divididas, o intervalo
    # deve ser baseado em extensão vertical (y0), não só ordem visual.
    # Para cada início aceito, define o fim como a próxima questão aceita
    # na MESMA coluna (ou próxima página), criando uma janela vertical.
    # Só coleta de ambas as colunas se a questão for split_coluna.
    
    # Mapa página -> altura (para limitar janela ao rodapé)
    altura_por_pagina = {p.numero: p.altura for p in paginas}
    
    # Prepara: mapeia idx_inicio -> (numero, resto, linha_inicio, info_candidato)
    inícios_info = []
    for idx_inicio, (numero, resto) in inícios_ordenados:
        linha_inicio = linhas[idx_inicio]
        # Encontra a info do candidato correspondente
        info_cand = None
        for idx_c, num_c, resto_c, info in candidatos:
            if idx_c == idx_inicio:
                info_cand = info
                break
        inícios_info.append((idx_inicio, numero, resto, linha_inicio, info_cand))
    
    # Para cada questão, calcula y0_inicio e y0_fim baseado na próxima
    # questão aceita na mesma coluna/página
    intervalos = []  # (numero, resto, y0_ini, y0_fim, pagina, coluna, idx_inicio, split_coluna)
    for k, (idx_inicio, numero, resto, linha_inicio, info_cand) in enumerate(inícios_info):
        pagina = linha_inicio.pagina
        coluna = linha_inicio.coluna
        y0_ini = linha_inicio.y0
        split_coluna = info_cand.get("split_coluna", False) if info_cand else False
        
        # Procura próxima questão aceita na mesma coluna e página
        y0_fim = None
        for j in range(k + 1, len(inícios_info)):
            _, _, _, prox_linha, _ = inícios_info[j]
            if prox_linha.pagina == pagina and prox_linha.coluna == coluna:
                y0_fim = prox_linha.y0
                break
        # Se não achou na mesma coluna/página, limita ao rodapé da página atual
        if y0_fim is None:
            y0_fim = altura_por_pagina.get(pagina, float('inf'))
        
        # Limita altura máxima da questão para evitar vazamento para rodapé/gabarito
        # (não aplica se split_coluna, pois layout dividido pode ser mais alto)
        if not split_coluna:
            max_fim = y0_ini + MAX_ALTURA_QUESTAO
            if y0_fim > max_fim:
                y0_fim = max_fim
        
        intervalos.append((numero, resto, y0_ini, y0_fim, pagina, coluna, idx_inicio, split_coluna))
    
    # Agora processa cada questão coletando linhas na janela vertical
    # Se split_coluna: coleta de ambas as colunas; senão: só da coluna da questão
    for numero, resto, y0_ini, y0_fim, pagina, coluna, idx_inicio, split_coluna in intervalos:
        linhas_q = []
        for l in linhas:
            if l.pagina != pagina:
                continue
            if split_coluna:
                # Split: coleta de ambas colunas na janela vertical
                if y0_ini <= l.y0 < y0_fim:
                    linhas_q.append(l)
            else:
                # Normal: só coleta da coluna da questão
                if l.coluna == coluna and y0_ini <= l.y0 < y0_fim:
                    linhas_q.append(l)
        if not linhas_q:
            continue
        # Ordena as linhas do intervalo por ordem visual (para processamento correto)
        linhas_q.sort(key=lambda l: (l.pagina, l.coluna, l.y0))
        
        # Processa este bloco com máquina de estados simples (sem decisões de numeração)
        q, ev, sec = _processar_bloco_questao(
            linhas_q, numero, resto, source_pdf, metadados, secao_atual, mod
        )
        questoes.append(q)
        eventos.extend(ev)
        if sec:
            secoes.append(sec)
            secao_atual = sec.nome

    _anexar_imagens(questoes, paginas)

    info: dict[str, Any] = {
        "source_pdf": source_pdf,
        "paginas": len(paginas),
        "linhas_lidas": len(linhas),
        "candidatos": len(candidatos),
        "candidatos_descartados": len(candidatos) - len(aceitos),
        "questoes": len(questoes),
        "secoes": [s.para_dict() for s in secoes],
        "eventos": eventos,
        "metodos_por_pagina": {str(p.numero): p.metodo for p in paginas},
        "qualidade_por_pagina": {str(p.numero): p.qualidade for p in paginas},
    }
    return questoes, info


def _processar_bloco_questao(
    linhas: list[Linha],
    numero: int,
    resto: str,
    source_pdf: str,
    metadados: dict[str, Any] | None,
    secao_atual: str,
    mod,
) -> tuple[QuestaoNova, list[dict], Secao | None]:
    """Processa as linhas de UMA questão (já delimitada pelo intervalo da cadeia).

    Máquina de estados simples: ENUNCIADO -> ALTERNATIVAS -> APOIO
    Não decide numeração; apenas estrutura o conteúdo já delimitado.
    """
    import re
    from .modelo import QuestaoNova, Alternativa, BlocoTexto, Secao
    
    # ID e metadados base
    base_id = (metadados or {}).get("base_id")
    if not base_id:
        import re
        base_id = re.sub(r"[^A-Za-z0-9]+", "_", source_pdf).upper()
        base_id = re.sub(r"_(PROVA|GABARITO)\.PDF$", "", base_id, flags=re.I)
    qid = f"{base_id}_Q{numero:02d}"
    
    q = QuestaoNova(
        id=qid,
        numero=numero,
        source_pdf=source_pdf,
        pagina=linhas[0].pagina,
        metadados=dict(metadados or {}),
        secao=secao_atual,
    )
    
    estado = "ENUNCIADO"  # ENUNCIADO, ALTERNATIVAS, APOIO
    buf: list[Linha] = []
    alt_atual: Alternativa | None = None
    linhas_alt: list[Linha] = []
    linhas_q_total: list[Linha] = []
    apoio_pendente: list[BlocoTexto] = []
    eventos_locais: list[dict] = []
    secao_nova: Secao | None = None
    # Para lidar com primeira alternativa não-A (layout split columns)
    primeira_alt_pendente: Alternativa | None = None
    estado_deferido_enunciado = False
    # Rastreamento de letras de alternativas já vistas (para evitar duplicatas e parar após A-E)
    letras_alts_vistas: set[str] = set()
    
    def _registrar(tipo: str, linha: Linha, detalhe: str = "") -> None:
        eventos_locais.append(
            {"tipo": tipo, "pagina": linha.pagina, "texto": linha.texto[:120], "detalhe": detalhe}
        )
    
    def _bloco(lns: list[Linha]) -> BlocoTexto | None:
        if not lns:
            return None
        from . import normalizacao
        texto = normalizacao.normalizar_texto([l.texto for l in lns])
        for ev in texto.eventos:
            eventos_locais.append(
                {"tipo": f"normalizacao:{ev.tipo}", "pagina": lns[0].pagina, "texto": ev.antes, "detalhe": ev.motivo}
            )
        if not texto.texto:
            return None
        return BlocoTexto(
            tipo="paragrafo", texto=texto.texto, pagina=lns[0].pagina, bbox=_bbox(lns)
        )
    
    def _descarregar():
        nonlocal buf, alt_atual, linhas_alt, estado, q, apoio_pendente
        if not buf:
            return
        b = _bloco(buf)
        buf = []
        if b is None:
            return
        if estado == "ENUNCIADO":
            q.enunciado.append(b)
        elif estado == "ALTERNATIVAS" and alt_atual:
            alt_atual.texto = f"{alt_atual.texto} {b.texto}".strip()
            linhas_alt.extend(buf)
        elif estado == "APOIO":
            apoio_pendente.append(b)
    
    def _fechar_alt():
        nonlocal alt_atual, linhas_alt, q, letras_alts_vistas
        _descarregar()
        if alt_atual:
            alt_atual.bbox = _bbox(linhas_alt) or alt_atual.bbox
            if not alt_atual.texto:
                alt_atual.alertas.append("alternativa_sem_texto")
            q.alternativas.append(alt_atual)
            letras_alts_vistas.add(alt_atual.letra.lower())
        alt_atual = None
        linhas_alt = []
    
    def _iniciar_alt(letra: str, conteudo: str, linha: Linha, deferir_enunciado: bool = False):
        nonlocal estado, alt_atual, linhas_alt, primeira_alt_pendente, estado_deferido_enunciado
        _fechar_alt()
        if deferir_enunciado:
            # Não finaliza enunciado, não muda estado para ALTERNATIVAS
            # Guarda a alternativa pendente para processar depois
            primeira_alt_pendente = Alternativa(
                letra=letra.upper(), texto=conteudo, pagina=linha.pagina,
                bbox=[linha.x0, linha.y0, linha.x1, linha.y1]
            )
            estado_deferido_enunciado = True
            linhas_alt = [linha]
        else:
            _descarregar()
            estado = "ALTERNATIVAS"
            alt_atual = Alternativa(
                letra=letra.upper(), texto=conteudo, pagina=linha.pagina,
                bbox=[linha.x0, linha.y0, linha.x1, linha.y1]
            )
            linhas_alt = [linha]
    
    # Processa cada linha do bloco
    for linha in linhas:
        texto = linha.texto.strip()
        if not texto:
            continue
        linhas_q_total.append(linha)
        
        # 1. Cabeçalho de seção?
        cabecalho = None
        # (simplificado: verifica se linha atual é seção)
        if mod.SEC_RE.match(texto) and len(texto) < 180 and not re.match(r"^\d", texto):
            cabecalho = texto
            # verifica próxima linha para faixa
            idx_rel = linhas.index(linha) if linha in linhas else -1
            if idx_rel + 1 < len(linhas):
                nxt = linhas[idx_rel + 1].texto.strip()
                if (_RE_FAIXA.search(nxt) or _RE_INICIO_FAIXA.search(nxt)) and not mod.SEC_RE.match(nxt) and len(nxt) < 100:
                    cabecalho = f"{texto} {nxt}"
        
        if cabecalho:
            _fechar_alt()
            _descarregar()
            disciplina = mod.canonical_discipline(cabecalho)
            faixa = None
            m = _RE_FAIXA.search(cabecalho)
            if m:
                faixa = (int(m.group(1)), int(m.group(2)))
            secao_nova = Secao(nome=disciplina, pagina=linha.pagina, faixa=faixa,
                              bbox=[linha.x0, linha.y0, linha.x1, linha.y1])
            secao_atual = disciplina
            q.secao = disciplina
            _registrar("secao", linha, disciplina)
            estado = "ENUNCIADO"
            continue
        
        # 2. Número da questão (primeira linha do bloco) - já sabemos que é, pula
        if linha is linhas[0]:
            if resto:
                buf.append(linha.__class__(**{**linha.__dict__, "texto": resto}))  # replace texto
            continue
        
        # 3. Artefato de página
        if any(p.match(texto) for p in mod.PAGE_ARTIFACT_PATTERNS):
            _registrar("artefato_descartado", linha)
            continue
        
        # 4. Alternativa
        m_opt = mod.OPT_RE.match(texto) or mod.OPT_PAREN_RE.match(texto)
        if m_opt:
            letra = m_opt.group(1).lower()
            
            # Se já temos as 5 alternativas (A-E), ignora marcadores espúrios
            # (rodapé, gabarito, ruído) que coincidem com padrão de alternativa
            if len(letras_alts_vistas) >= 5:
                _registrar("alternativa_excedente", linha, f"letra={letra} ignorada (A-E completas)")
                continue
            # Também ignora duplicatas de letras já vistas OU em processamento atual
            letras_em_uso = set(letras_alts_vistas)
            if alt_atual:
                letras_em_uso.add(alt_atual.letra.lower())
            if letra in letras_em_uso:
                _registrar("alternativa_duplicada", linha, f"letra={letra} já existente/em uso")
                continue
            
            # Se estamos em estado deferido (primeira alt não-A processada) e vemos alternativa A,
            # finaliza enunciado e processa a alternativa pendente
            if estado_deferido_enunciado and letra == 'a':
                _descarregar()  # finaliza enunciado (agora buf tem o enunciado)
                # Processa a alternativa pendente (D, E, etc.)
                if primeira_alt_pendente:
                    primeira_alt_pendente.bbox = _bbox(linhas_alt) or primeira_alt_pendente.bbox
                    if not primeira_alt_pendente.texto:
                        primeira_alt_pendente.alertas.append("alternativa_sem_texto")
                    q.alternativas.append(primeira_alt_pendente)
                    letras_alts_vistas.add(primeira_alt_pendente.letra.lower())
                    primeira_alt_pendente = None
                estado_deferido_enunciado = False
                estado = "ALTERNATIVAS"
                # Continua para processar a alternativa A normalmente abaixo
            
            # Heurística: se primeira alternativa não é 'a' e buffer de enunciado vazio,
            # não finaliza enunciado ainda - pode ser que o enunciado venha depois
            # (layout de colunas divididas onde a primeira alternativa visível é D, E, etc.)
            if estado == "ENUNCIADO":
                if not buf and letra != 'a':
                    _iniciar_alt(letra, texto[m_opt.end():].strip(), linha, deferir_enunciado=True)
                    # Procura inline na mesma linha
                    for mm in _RE_INLINE_ALT.finditer(texto[m_opt.end():]):
                        # Inline alternatives in deferred mode - just note them
                        pass
                    continue
                else:
                    _descarregar()  # finaliza enunciado
            
            _iniciar_alt(letra, texto[m_opt.end():].strip(), linha)
            # Procura inline
            for mm in _RE_INLINE_ALT.finditer(texto[m_opt.end():]):
                letra_inline = mm.group(1).lower()
                # Ignora matches inline duplicados (ex: "D." no fim de uma
                # descrição de rota "...B – D.") — a letra já está em uso
                em_uso = set(letras_alts_vistas)
                if alt_atual:
                    em_uso.add(alt_atual.letra.lower())
                if letra_inline in em_uso:
                    _registrar("alternativa_inline_duplicada", linha, f"letra={letra_inline} já em uso")
                    continue
                _fechar_alt()
                _iniciar_alt(letra_inline, texto[m_opt.end() + mm.end():].strip(), linha)
            continue
        
        # 5. Texto de apoio (após alternativas)
        if estado == "ALTERNATIVAS" and mod.SUPPORT_START_RE.match(texto):
            _fechar_alt()
            estado = "APOIO"
            buf.append(linha)
            continue
        
        # 6. Conteúdo comum
        if estado in ("ENUNCIADO", "ALTERNATIVAS", "APOIO"):
            buf.append(linha)
        else:
            _registrar("fora_de_questao", linha)
    
    _fechar_alt()
    _descarregar()
    
    # Processa alternativa pendente se estado deferido não foi resolvido
    if estado_deferido_enunciado and primeira_alt_pendente:
        primeira_alt_pendente.bbox = _bbox(linhas_alt) or primeira_alt_pendente.bbox
        if not primeira_alt_pendente.texto:
            primeira_alt_pendente.alertas.append("alternativa_sem_texto")
        q.alternativas.append(primeira_alt_pendente)
        q.alertar("primeira_alternativa_nao_A")
    
    # Anexa apoio pendente
    q.textos_apoio.extend(apoio_pendente)
    if apoio_pendente:
        q.alertar("apoio_inferido")
    
    q.bbox = _bbox(linhas_q_total)
    if not q.enunciado:
        q.alertar("enunciado_vazio")
    
    return q, eventos_locais, secao_nova


def _anexar_imagens(questoes: list[QuestaoNova], paginas: list[Pagina]) -> None:
    """Liga as imagens da página à questão que as contém.

    É o passo que preserva elementos visuais: a imagem não é convertida em
    texto nem descartada — ela vira um bloco com `imagem_id` e bbox.
    """
    por_pagina = {p.numero: p for p in paginas}
    for q in questoes:
        pagina = por_pagina.get(q.pagina)
        if pagina is None or not pagina.imagens or not q.bbox:
            continue
        qy0, qy1 = q.bbox[1], q.bbox[3]
        for idx, img in enumerate(pagina.imagens, start=1):
            cy = (img["y0"] + img["y1"]) / 2
            cx = (img["x0"] + img["x1"]) / 2
            if not (qy0 - 6 <= cy <= qy1 + 6):
                continue
            if q.bbox[0] - 6 > cx or q.bbox[2] + 6 < cx:
                continue
            bloco = BlocoTexto(
                tipo="imagem",
                texto="",
                pagina=q.pagina,
                bbox=[img["x0"], img["y0"], img["x1"], img["y1"]],
                imagem_id=f"p{q.pagina}-img{idx}",
            )
            q.imagens.append(bloco)
            q.alertar("elemento_visual_preservado")
            # alternativa vazia que na verdade é gráfica
            for alt in q.alternativas:
                if alt.texto:
                    continue
                if alt.bbox and alt.bbox[1] - 6 <= cy <= alt.bbox[3] + 6:
                    alt.imagem_id = bloco.imagem_id
                    if "alternativa_grafica" not in alt.alertas:
                        alt.alertas.append("alternativa_grafica")
