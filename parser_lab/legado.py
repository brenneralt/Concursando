"""Acesso ao parser antigo, sem alterá-lo (ETAPA 1 / 6).

O parser oficial fica em `parser/extrair_questoes.py`, que não é um pacote
(pasta sem `__init__.py`). Carregá-lo por `importlib` permite reaproveitar
seus padrões e sua função de extração na comparação antigo × novo sem
mover, copiar ou modificar nenhum arquivo do sistema atual.

O módulo tem guarda `if __name__ == "__main__"`, então importá-lo não
executa o CLI nem escreve em `data/`.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

_MODULO: ModuleType | None = None
_NOME = "parser_antigo_extrair_questoes"


def caminho_modulo() -> Path:
    return Path(__file__).resolve().parent.parent / "parser" / "extrair_questoes.py"


def carregar() -> ModuleType:
    """Importa o parser antigo uma única vez."""
    global _MODULO
    if _MODULO is not None:
        return _MODULO
    caminho = caminho_modulo()
    if not caminho.exists():
        raise FileNotFoundError(f"parser antigo não encontrado: {caminho}")
    spec = importlib.util.spec_from_file_location(_NOME, caminho)
    if spec is None or spec.loader is None:
        raise ImportError(f"não foi possível carregar {caminho}")
    modulo = importlib.util.module_from_spec(spec)
    # O módulo precisa estar em sys.modules antes do exec_module: senão os
    # @dataclass do parser antigo não conseguem resolver o próprio módulo.
    sys.modules[_NOME] = modulo
    spec.loader.exec_module(modulo)
    _MODULO = modulo
    return modulo
