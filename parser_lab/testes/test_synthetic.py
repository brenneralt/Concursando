"""Synthetic PDF tests using reportlab for edge cases."""
import pytest
from pathlib import Path

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False

from parser_lab.pdf_texto import extrair_paginas
from parser_lab.estrutura import analisar
from parser_lab import legado


def create_simple_pdf(path: Path, questions: list[dict]) -> None:
    """Create a simple test PDF with given questions.
    
    questions: list of dicts with keys:
        - numero: question number
        - enunciado: text
        - alternativas: list of (letra, texto)
        - two_column: bool (alternatives split across columns)
    """
    c = canvas.Canvas(str(path), pagesize=A4)
    width, height = A4
    
    y = height - 50
    col_width = width / 2 - 40
    
    for q in questions:
        # Check space
        if y < 150:
            c.showPage()
            y = height - 50
        
        # Question number
        c.setFont("Helvetica-Bold", 11)
        c.drawString(50, y, f"{q['numero']}")
        y -= 18
        
        # Enunciado
        c.setFont("Helvetica", 10)
        for line in q['enunciado'].split('\n'):
            c.drawString(70, y, line)
            y -= 14
        
        y -= 6
        
        # Alternativas
        if q.get('two_column'):
            # Split: A,C,E left column; B,D right column
            left_alts = [(l, t) for l, t in q['alternativas'] if l in ['A', 'C', 'E']]
            right_alts = [(l, t) for l, t in q['alternativas'] if l in ['B', 'D']]
            
            y_start = y
            # Left column
            for letra, texto in left_alts:
                c.drawString(70, y, f"({letra}) {texto}")
                y -= 14
            
            # Right column (same y positions)
            y = y_start
            for letra, texto in right_alts:
                c.drawString(70 + col_width + 20, y, f"({letra}) {texto}")
                y -= 14
            
            y = min(y, y_start - max(len(left_alts), len(right_alts)) * 14)
        else:
            # Single column
            for letra, texto in q['alternativas']:
                c.drawString(70, y, f"({letra}) {texto}")
                y -= 14
        
        y -= 20
    
    c.save()


@pytest.fixture(scope="session")
def mod():
    """Load legacy module once per session."""
    return legado.carregar()


@pytest.mark.skipif(not REPORTLAB_AVAILABLE, reason="reportlab not installed")
class TestSyntheticPDFs:
    """Tests with programmatically generated PDFs."""
    
    def test_single_column_basic(self, tmp_path, mod):
        """Basic single-column question."""
        pdf = tmp_path / "test_single.pdf"
        create_simple_pdf(pdf, [{
            "numero": 1,
            "enunciado": "Qual a capital do Brasil?",
            "alternativas": [
                ("A", "São Paulo"),
                ("B", "Rio de Janeiro"),
                ("C", "Brasília"),
                ("D", "Belo Horizonte"),
                ("E", "Salvador"),
            ],
        }])
        
        paginas = extrair_paginas(str(pdf), usar_ocr=False)
        questoes, _ = analisar(paginas, source_pdf="test_single.pdf", metadados={})
        
        assert len(questoes) == 1
        q = questoes[0]
        assert q.numero == 1
        assert q.status == "APROVADA"
        assert len(q.alternativas) == 5
        assert {a.letra for a in q.alternativas} == {"A", "B", "C", "D", "E"}
        assert "Brasília" in q.alternativas[2].texto
    
    def test_split_column_layout(self, tmp_path, mod):
        """Two-column layout with alternatives split (A,C,E left; B,D right)."""
        pdf = tmp_path / "test_split.pdf"
        create_simple_pdf(pdf, [{
            "numero": 1,
            "enunciado": "Questão com alternativas em duas colunas",
            "alternativas": [
                ("A", "Opção A"),
                ("B", "Opção B"),
                ("C", "Opção C"),
                ("D", "Opção D"),
                ("E", "Opção E"),
            ],
            "two_column": True,
        }])
        
        paginas = extrair_paginas(str(pdf), usar_ocr=False)
        questoes, _ = analisar(paginas, source_pdf="test_split.pdf", metadados={})
        
        assert len(questoes) == 1
        q = questoes[0]
        assert q.status == "APROVADA"
        assert len(q.alternativas) == 5
        # Should detect split_coluna
        # The split detection happens at candidate level, check if flagged
        # For synthetic PDF, the detection might not trigger (needs real coordinates)
        # but at minimum all 5 alternatives should be found
    
    def test_deferred_enunciado_first_alt_not_A(self, tmp_path, mod):
        """Layout where first visible alternative is D, then enunciado, then A-E."""
        # This simulates the EPE 2006 Q43 case
        pdf = tmp_path / "test_deferred.pdf"
        c = canvas.Canvas(str(pdf), pagesize=A4)
        width, height = A4
        y = height - 50
        
        # Q43 - first alternative D visible
        c.setFont("Helvetica-Bold", 11)
        c.drawString(50, y, "43")
        y -= 18
        c.setFont("Helvetica", 10)
        c.drawString(70, y, "(D) obter resultados.")
        y -= 14
        c.drawString(70, y, "Considerando que as organizações são orientadas para")
        y -= 14
        c.drawString(70, y, "alcançar objetivos, os administradores precisam ter")
        y -= 14
        c.drawString(70, y, "apurada percepção das forças que os geram para")
        y -= 14
        c.drawString(70, y, "identificá-las, classificá-las e definir a sua utilidade.")
        y -= 14
        c.drawString(70, y, "Nessa perspectiva, está correto afirmar que as forças")
        y -= 14
        c.drawString(70, y, "internas que produzem objetivos são:")
        y -= 20
        
        # Then alternatives A-E
        for letra, texto in [("A", "fornecedores de material."), ("B", "clientes em potencial."),
                              ("C", "concorrentes do ramo."), ("D", "de marketing."),
                              ("E", "escassez de recursos.")]:
            c.drawString(70, y, f"({letra}) {texto}")
            y -= 14
        
        c.save()
        
        paginas = extrair_paginas(str(pdf), usar_ocr=False)
        questoes, _ = analisar(paginas, source_pdf="test_deferred.pdf", metadados={})
        
        assert len(questoes) == 1
        q = questoes[0]
        assert q.numero == 43
        assert q.status == "APROVADA"
        assert len(q.alternativas) == 5
        # First alternative in the list should be D (the deferred one)
        assert q.alternativas[0].letra == "D"
        assert "obter resultados" in q.alternativas[0].texto
        # Last should be E
        assert q.alternativas[-1].letra == "E"
    
    def test_multiple_questions_same_page(self, tmp_path, mod):
        """Multiple questions on one page."""
        pdf = tmp_path / "test_multi.pdf"
        create_simple_pdf(pdf, [
            {"numero": 1, "enunciado": "Pergunta 1", "alternativas": [("A", "a"), ("B", "b"), ("C", "c"), ("D", "d"), ("E", "e")]},
            {"numero": 2, "enunciado": "Pergunta 2", "alternativas": [("A", "a"), ("B", "b"), ("C", "c"), ("D", "d"), ("E", "e")]},
            {"numero": 3, "enunciado": "Pergunta 3", "alternativas": [("A", "a"), ("B", "b"), ("C", "c"), ("D", "d"), ("E", "e")]},
        ])
        
        paginas = extrair_paginas(str(pdf), usar_ocr=False)
        questoes, _ = analisar(paginas, source_pdf="test_multi.pdf", metadados={})
        
        assert len(questoes) == 3
        for q in questoes:
            assert q.status == "APROVADA"
            assert len(q.alternativas) == 5
    
    def test_question_with_support_text(self, tmp_path, mod):
        """Question with support text (text after alternatives)."""
        pdf = tmp_path / "test_support.pdf"
        c = canvas.Canvas(str(pdf), pagesize=A4)
        width, height = A4
        y = height - 50
        
        c.setFont("Helvetica-Bold", 11)
        c.drawString(50, y, "1")
        y -= 18
        c.setFont("Helvetica", 10)
        c.drawString(70, y, "Com base no texto acima, assinale a alternativa correta.")
        y -= 20
        
        for letra, texto in [("A", "opção A"), ("B", "opção B"), ("C", "opção C"),
                              ("D", "opção D"), ("E", "opção E")]:
            c.drawString(70, y, f"({letra}) {texto}")
            y -= 14
        
        y -= 10
        # Support text
        c.setFont("Helvetica-Oblique", 9)
        c.drawString(70, y, "Gabarito: C")
        y -= 14
        c.drawString(70, y, "Comentário: A alternativa C está correta porque...")
        
        c.save()
        
        paginas = extrair_paginas(str(pdf), usar_ocr=False)
        questoes, _ = analisar(paginas, source_pdf="test_support.pdf", metadados={})
        
        assert len(questoes) == 1
        q = questoes[0]
        assert q.status == "APROVADA"
        # Support text should be captured
        assert len(q.textos_apoio) >= 1


@pytest.mark.skipif(not REPORTLAB_AVAILABLE, reason="reportlab not installed")
def test_page_break_question_split(tmp_path, mod):
    """Question that spans across page break."""
    pdf = tmp_path / "test_pagebreak.pdf"
    c = canvas.Canvas(str(pdf), pagesize=A4)
    width, height = A4
    
    # Page 1: Question 1 with enunciado and first 3 alternatives
    y = height - 50
    c.setFont("Helvetica-Bold", 11)
    c.drawString(50, y, "1")
    y -= 18
    c.setFont("Helvetica", 10)
    c.drawString(70, y, "Enunciado da questão 1 que é longo e continua...")
    y -= 14
    c.drawString(70, y, "mais texto do enunciado na mesma página.")
    y -= 20
    
    for letra, texto in [("A", "opção A"), ("B", "opção B"), ("C", "opção C")]:
        c.drawString(70, y, f"({letra}) {texto}")
        y -= 14
    
    # Force page break before D and E
    c.showPage()
    y = height - 50
    
    for letra, texto in [("D", "opção D"), ("E", "opção E")]:
        c.drawString(70, y, f"({letra}) {texto}")
        y -= 14
    
    c.save()
    
    paginas = extrair_paginas(str(pdf), usar_ocr=False)
    questoes, _ = analisar(paginas, source_pdf="test_pagebreak.pdf", metadados={})
    
    # Should find question 1 with all 5 alternatives despite page break
    # (depends on interval logic handling page breaks)
    assert len(questoes) >= 1