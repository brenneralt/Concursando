"""Pytest configuration and shared fixtures for parser_lab tests."""
import json
import pytest
from pathlib import Path

# Root paths
ROOT = Path(__file__).parent.parent.parent
LAB_DIR = ROOT / "laboratorio"
RAW_PDFS = ROOT / "data" / "raw_pdfs"
FIXTURES = Path(__file__).parent / "fixtures"


def load_fixture(name: str) -> dict:
    """Load a JSON fixture from testes/fixtures/."""
    path = FIXTURES / f"{name}.json"
    if not path.exists():
        pytest.skip(f"Fixture not found: {path}")
    return json.loads(path.read_text())


def get_lab_output(pdf_slug: str) -> dict | None:
    """Load novo.json from laboratorio/<slug>/ if it exists."""
    path = LAB_DIR / pdf_slug / "novo.json"
    if not path.exists():
        return None
    return json.loads(path.read_text())


# Known test PDFs with expected question counts (for regression)
REGRESSION_PDFS = {
    "agente_administrativo_tce_ro_cesgranrio_2007": {
        "pdf": "agente-administrativo-tce-ro-cesgranrio-2007_prova.pdf",
        "expected_total": 50,
        "expected_incompleta": 0,
        "split_column_questions": [27, 28],
    },
    "administracao_bndes_cesgranrio_2008": {
        "pdf": "administracao-bndes-cesgranrio-2008_prova.pdf",
        "expected_total": 70,
        "expected_incompleta": 0,
    },
    "administracao_bndes_cesgranrio_2013": {
        "pdf": "administracao-bndes-cesgranrio-2013_prova.pdf",
        "expected_total": 70,
        "expected_incompleta": 0,
    },
    "administracao_chesf_cesgranrio_2012": {
        "pdf": "administracao-chesf-cesgranrio-2012_prova.pdf",
        "expected_total": 33,  # New parser finds both columns
        "expected_incompleta": 0,
    },
    "administracao_escolar_ibge_cesgranrio_2013": {
        "pdf": "administracao-escolar-ibge-cesgranrio-2013_prova.pdf",
        "expected_total": 70,
        "expected_incompleta": 0,  # Q68 now detected as split-column
    },
    "administracao_geral_epe_cesgranrio_2006": {
        "pdf": "administracao-geral-epe-cesgranrio-2006_prova.pdf",
        "expected_total": 50,
        "expected_incompleta": 0,
        "deferred_enunciado_questions": [43],
    },
    "administracao_junior_petrobras_distribuidora_cesgranrio_2011": {
        "pdf": "administracao-junior-petrobras-distribuidora-cesgranrio-2011_prova.pdf",
        "expected_total": 70,
        "expected_incompleta": 1,  # Q55 - alternatives on next page
    },
    "agente_administrativo_funasa_cesgranrio_2009": {
        "pdf": "agente-administrativo-funasa-cesgranrio-2009_prova.pdf",
        "expected_total": 40,
        "expected_incompleta": 1,  # Q18 - alternatives on next page
    },
    "agente_censitario_administrativo_ibge_cesgranrio_2009": {
        "pdf": "agente-censitario-administrativo-ibge-cesgranrio-2009_prova.pdf",
        "expected_total": 50,
        "expected_incompleta": 0,
    },
    "administracao_transpetro_cesgranrio_2023": {
        "pdf": "administracao-transpetro-cesgranrio-2023_prova.pdf",
        "expected_total": 70,
        "expected_incompleta": 0,
    },
    "advocacia_transpetro_cesgranrio_2023": {
        "pdf": "advocacia-transpetro-cesgranrio-2023_prova.pdf",
        "expected_total": 70,
        "expected_incompleta": 0,
    },
    "agente_censitario_de_informatica_ibge_cesgranrio_2009": {
        "pdf": "agente-censitario-de-informatica-ibge-cesgranrio-2009_prova.pdf",
        "expected_total": 60,
        "expected_incompleta": 1,  # Q44 - graphical alternatives
    },
    "agente_censitario_municipal_e_supervisor_ibge_cesgranrio_2010": {
        "pdf": "agente-censitario-municipal-e-supervisor-ibge-cesgranrio-2010_prova.pdf",
        "expected_total": 60,
        "expected_incompleta": 0,
    },
}


@pytest.fixture
def regression_pdfs():
    """Return the regression test configuration."""
    return REGRESSION_PDFS