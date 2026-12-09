"""Modelo de dados da nova arquitetura (ETAPA 3).

Diferenças em relação ao modelo legado:

* o enunciado deixa de ser uma string com `\n\n` como separador mágico e
  passa a ser uma lista de blocos estruturados (parágrafos, listas, tabelas,
  fórmulas, imagens, textos de apoio);
* toda questão carrega rastreabilidade: `source_pdf`, `pagina` e `bbox`;
* toda questão carrega `alertas` de qualidade em vez de falhar silenciosamente;
* o campo legado continua disponível via ``para_legado()``, para o frontend
  atual funcionar sem nenhuma mudança.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

# Tipos de bloco reconhecidos pelo novo modelo.
TIPOS_BLOCO = (
    "paragrafo",
    "lista",
    "tabela",
    "formula",
    "imagem",
    "apoio",
    "cabecalho",
)

STATUS = ("APROVADA", "REVISAR", "INCOMPLETA")


@dataclass
class BlocoTexto:
    """Bloco estruturado de conteúdo de uma questão."""

    tipo: str = "paragrafo"
    texto: str = ""
    pagina: int = 0
    bbox: list[float] | None = None
    # Somente para tipo == "imagem": recorte exportado e legenda.
    imagem_id: str | None = None
    legenda: str | None = None
    # Somente para tipo == "lista": itens na ordem original.
    itens: list[str] = field(default_factory=list)

    def para_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {"tipo": self.tipo, "texto": self.texto, "pagina": self.pagina}
        if self.bbox:
            d["bbox"] = [round(v, 2) for v in self.bbox]
        if self.imagem_id:
            d["imagem_id"] = self.imagem_id
        if self.legenda:
            d["legenda"] = self.legenda
        if self.itens:
            d["itens"] = list(self.itens)
        return d


@dataclass
class Alternativa:
    """Alternativa A–E com rastreabilidade da origem."""

    letra: str
    texto: str = ""
    pagina: int = 0
    bbox: list[float] | None = None
    # Quando a alternativa é gráfica e não existe texto, registra a imagem.
    imagem_id: str | None = None
    alertas: list[str] = field(default_factory=list)

    def para_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {"letra": self.letra, "texto": self.texto, "pagina": self.pagina}
        if self.bbox:
            d["bbox"] = [round(v, 2) for v in self.bbox]
        if self.imagem_id:
            d["imagem_id"] = self.imagem_id
        if self.alertas:
            d["alertas"] = list(self.alertas)
        return d


@dataclass
class Secao:
    """Seção de disciplina detectada na prova (ex.: LÍNGUA PORTUGUESA)."""

    nome: str
    pagina: int = 0
    faixa: tuple[int, int] | None = None
    bbox: list[float] | None = None

    def para_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {"nome": self.nome, "pagina": self.pagina}
        if self.faixa:
            d["faixa"] = list(self.faixa)
        if self.bbox:
            d["bbox"] = [round(v, 2) for v in self.bbox]
        return d


@dataclass
class QuestaoNova:
    """Questão no novo formato, com estrutura e rastreabilidade."""

    id: str = ""
    numero: int = 0
    source_pdf: str = ""
    pagina: int = 0
    bbox: list[float] | None = None

    # Estrutura explícita (ETAPA 3).
    enunciado: list[BlocoTexto] = field(default_factory=list)
    comando: str = ""
    alternativas: list[Alternativa] = field(default_factory=list)
    textos_apoio: list[BlocoTexto] = field(default_factory=list)
    formulas: list[BlocoTexto] = field(default_factory=list)
    imagens: list[BlocoTexto] = field(default_factory=list)
    tabelas: list[BlocoTexto] = field(default_factory=list)
    listas: list[BlocoTexto] = field(default_factory=list)

    # Metadados de prova (mesmos campos que o banco legado espera).
    metadados: dict[str, Any] = field(default_factory=dict)
    secao: str = ""

    # Qualidade.
    alertas: list[str] = field(default_factory=list)
    status: str = "REVISAR"
    metodo_extracao: str = "nativo"
    qualidade_pagina: float | None = None

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @property
    def texto_enunciado(self) -> str:
        return "\n\n".join(b.texto for b in self.enunciado if b.texto)

    @property
    def mapa_alternativas(self) -> dict[str, str]:
        return {a.letra: a.texto for a in self.alternativas}

    def tem_estrutura_completa(self) -> bool:
        letras = {a.letra for a in self.alternativas}
        return all(l in letras for l in "ABCDE")

    def alertar(self, codigo: str) -> None:
        if codigo not in self.alertas:
            self.alertas.append(codigo)

    # ------------------------------------------------------------------
    # Compatibilidade (ETAPA 3.3)
    # ------------------------------------------------------------------
    def para_legado(self) -> dict[str, Any]:
        """Converte para o formato de `data/questoes.json`.

        O frontend atual (`enunciado.js`, `CardQuestao.jsx`) continua
        funcionando sem nenhuma mudança: o separador de parágrafo legado
        (`\\n\\n`) é reconstruído a partir dos blocos estruturados e os
        textos de apoio são anexados no início, como fazia o script
        `anexar_textos_apoio.py`.
        """
        partes: list[str] = []
        for bloco in self.textos_apoio:
            if bloco.texto:
                partes.append(bloco.texto)
        for bloco in self.enunciado:
            if bloco.texto:
                partes.append(bloco.texto)
        enunciado = "\n\n".join(partes)

        d: dict[str, Any] = {
            "id": self.id,
            "enunciado": enunciado,
            "alternativas": {a.letra: a.texto for a in self.alternativas},
            "gabarito": None,
            "anulada": False,
        }
        d.update(self.metadados)
        if self.alertas:
            d["alertas"] = list(self.alertas)
        return d

    def para_dict(self) -> dict[str, Any]:
        """Representação completa e rastreável, usada no laboratório."""
        d: dict[str, Any] = {
            "id": self.id,
            "numero": self.numero,
            "source_pdf": self.source_pdf,
            "pagina": self.pagina,
            "status": self.status,
            "metodo_extracao": self.metodo_extracao,
            "enunciado": [b.para_dict() for b in self.enunciado],
            "comando": self.comando,
            "alternativas": [a.para_dict() for a in self.alternativas],
            "textos_apoio": [b.para_dict() for b in self.textos_apoio],
            "formulas": [b.para_dict() for b in self.formulas],
            "imagens": [b.para_dict() for b in self.imagens],
            "tabelas": [b.para_dict() for b in self.tabelas],
            "listas": [b.para_dict() for b in self.listas],
            "secao": self.secao,
            "metadados": self.metadados,
            "alertas": list(self.alertas),
        }
        if self.bbox:
            d["bbox"] = [round(v, 2) for v in self.bbox]
        if self.qualidade_pagina is not None:
            d["qualidade_pagina"] = self.qualidade_pagina
        return d
