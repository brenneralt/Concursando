"""Parser experimental do Concursando.

Este pacote implementa a nova arquitetura de extração descrita na
ETAPA 2 do projeto de reconstrução. Ele é **independente** do parser
oficial (`parser/`), não escreve em `data/` e mantém o sistema antigo
disponível para comparação.

Fluxo:

    pdf -> pdf_texto.extrair_paginas()      # texto nativo + OCR opcional
        -> blocos.ordenar_linhas()          # colunas e ordem de leitura
        -> estrutura.analisar()             # máquina de estados explícita
        -> modelo.QuestaoNova              # estrutura + rastreabilidade
        -> validacao.classificar()         # APROVADA | REVISAR | INCOMPLETA
"""

from .modelo import Alternativa, BlocoTexto, QuestaoNova, Secao
from .validacao import classificar, verificar

__all__ = [
    "Alternativa",
    "BlocoTexto",
    "QuestaoNova",
    "Secao",
    "classificar",
    "verificar",
]
