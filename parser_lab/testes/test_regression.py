"""Regression tests against real PDFs with known expected results."""
import pytest
from pathlib import Path

from parser_lab.pdf_texto import extrair_paginas
from parser_lab.estrutura import analisar
from parser_lab import legado
from parser_lab import validacao


def test_regression_pdfs(regression_pdfs):
    """Test each known PDF against expected question counts and quality."""
    mod = legado.carregar()
    
    for slug, config in regression_pdfs.items():
        pdf_path = Path(__file__).parent.parent.parent / "data" / "raw_pdfs" / config["pdf"]
        if not pdf_path.exists():
            pytest.skip(f"PDF not found: {pdf_path}")
        
        # Run extraction
        paginas = extrair_paginas(str(pdf_path), usar_ocr=False)
        questoes, info = analisar(paginas, source_pdf=config["pdf"], metadados={})
        # Classify each question (like rodar.py does)
        for q in questoes:
            validacao.classificar(q)
        
        # Check total count
        assert len(questoes) == config["expected_total"], \
            f"{slug}: expected {config['expected_total']} questions, got {len(questoes)}"
        
        # Check INCOMPLETA count
        incompletas = [q for q in questoes if q.status == "INCOMPLETA"]
        assert len(incompletas) == config["expected_incompleta"], \
            f"{slug}: expected {config['expected_incompleta']} INCOMPLETA, got {len(incompletas)}: {[q.numero for q in incompletas]}"
        
        # Check split-column questions have all 5 alternatives
        for q_num in config.get("split_column_questions", []):
            q = next((q for q in questoes if q.numero == q_num), None)
            assert q is not None, f"{slug}: Q{q_num} not found"
            assert len(q.alternativas) == 5, \
                f"{slug} Q{q_num}: expected 5 alternatives, got {len(q.alternativas)}"
            letras = {a.letra for a in q.alternativas}
            assert letras == {"A", "B", "C", "D", "E"}, \
                f"{slug} Q{q_num}: missing letters {letras}"
        
        # Check deferred enunciado questions (first alt not A)
        for q_num in config.get("deferred_enunciado_questions", []):
            q = next((q for q in questoes if q.numero == q_num), None)
            assert q is not None, f"{slug}: Q{q_num} not found"
            assert q.status == "APROVADA", f"{slug} Q{q_num}: expected APROVADA, got {q.status}"
            assert len(q.alternativas) == 5, \
                f"{slug} Q{q_num}: expected 5 alternatives, got {len(q.alternativas)}"
            # First alternative should be D or E (not A)
            first_alt = q.alternativas[0].letra
            assert first_alt in {"D", "E"}, f"{slug} Q{q_num}: first alt should be D/E, got {first_alt}"


def test_no_duplicate_alternatives(regression_pdfs):
    """Ensure no question has duplicate alternative letters."""
    mod = legado.carregar()
    
    for slug, config in regression_pdfs.items():
        pdf_path = Path(__file__).parent.parent.parent / "data" / "raw_pdfs" / config["pdf"]
        if not pdf_path.exists():
            continue
        
        paginas = extrair_paginas(str(pdf_path), usar_ocr=False)
        questoes, _ = analisar(paginas, source_pdf=config["pdf"], metadados={})
        for q in questoes:
            validacao.classificar(q)
        
        for q in questoes:
            letras = [a.letra for a in q.alternativas]
            assert len(letras) == len(set(letras)), \
                f"{slug} Q{q.numero}: duplicate alternatives {letras}"
            # Max 5 alternatives (A-E)
            assert len(q.alternativas) <= 5, \
                f"{slug} Q{q.numero}: too many alternatives ({len(q.alternativas)})"


def test_all_questions_have_enunciado(regression_pdfs):
    """All questions should have at least some enunciado content."""
    mod = legado.carregar()
    
    for slug, config in regression_pdfs.items():
        pdf_path = Path(__file__).parent.parent.parent / "data" / "raw_pdfs" / config["pdf"]
        if not pdf_path.exists():
            continue
        
        paginas = extrair_paginas(str(pdf_path), usar_ocr=False)
        questoes, _ = analisar(paginas, source_pdf=config["pdf"], metadados={})
        for q in questoes:
            validacao.classificar(q)
        
        for q in questoes:
            # INCOMPLETA questions may have empty enunciado (expected)
            if q.status != "INCOMPLETA":
                assert q.enunciado, f"{slug} Q{q.numero}: empty enunciado"
                # At least one paragraph with text
                has_text = any(b.texto.strip() for b in q.enunciado)
                assert has_text, f"{slug} Q{q.numero}: enunciado has no text"


def test_alternativas_have_text_or_flagged(regression_pdfs):
    """Alternatives should have text or be flagged as graphical."""
    mod = legado.carregar()
    
    for slug, config in regression_pdfs.items():
        pdf_path = Path(__file__).parent.parent.parent / "data" / "raw_pdfs" / config["pdf"]
        if not pdf_path.exists():
            continue
        
        paginas = extrair_paginas(str(pdf_path), usar_ocr=False)
        questoes, _ = analisar(paginas, source_pdf=config["pdf"], metadados={})
        for q in questoes:
            validacao.classificar(q)
        
        for q in questoes:
            for alt in q.alternativas:
                if not alt.texto.strip():
                    # Should be flagged
                    assert "alternativa_sem_texto" in alt.alertas or q.status == "REVISAR", \
                        f"{slug} Q{q.numero} alt {alt.letra}: empty text without flag"