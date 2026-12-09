# Relatório Comparativo do Parser Lab (branch `feat/parser-novo`)

Gerado por `parser_lab/gerar_relatorio.py` a partir dos `relatorio.json` de cada PDF em `laboratorio/<slug>/`.

Métricas observáveis da execução lado a lado (parser novo vs. parser legado na mesma entrada).
Não há alegação de acurácia: os números descrevem o que cada pipeline extraiu, e a conferência
visual caso a caso deve ser feita na UI `/laboratorio-parser` (colunas A: antigo, B: novo, C: PDF).

## Resumo por PDF

| Prova | Novo | Legado | Comuns | Aprovada | Revisar | Incompleta | A–E completas | Similarid. enunciado (mediana) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| BNDES Administração 2008 | 70 | 70 | 70 | 58 | 12 | 0 | 68 | 0.982 |
| BNDES Administração 2013 | 70 | 70 | 70 | 54 | 16 | 0 | 67 | 0.981 |
| CHESF Administração 2012 | 33 | 26 | 9 | 25 | 8 | 0 | 33 | 0.985 |
| IBGE Escolar 2013 | 70 | 70 | 70 | 53 | 17 | 0 | 66 | 0.984 |
| EPE Administração 2006 | 50 | 35 | 35 | 42 | 8 | 0 | 50 | 0.986 |
| Petrobras Distribuidora (Admin. Júnior) 2011 | 70 | 70 | 70 | 53 | 16 | 1 | 67 | 0.983 |
| Transpetro Administração 2023 | 70 | 65 | 65 | 55 | 15 | 0 | 66 | 0.987 |
| Transpetro Advocacia 2023 | 70 | 70 | 70 | 57 | 13 | 0 | 68 | 0.986 |
| Funasa Agente Administrativo 2009 | 40 | 35 | 35 | 29 | 10 | 1 | 39 | 0.980 |
| TCE-RO Agente Administrativo 2007 | 50 | 50 | 50 | 40 | 10 | 0 | 49 | 0.986 |
| IBGE Censitário Administrativo 2009 | 50 | 23 | 23 | 37 | 13 | 0 | 48 | 0.983 |
| IBGE Censitário Informática 2009 | 60 | 23 | 23 | 43 | 16 | 1 | 55 | 0.983 |
| IBGE Municipal e Supervisor 2010 | 60 | 0 | 0 | 47 | 13 | 0 | 58 | — (sem comuns) |
| DETRAN-AC 2009 (digitalizado, sem texto) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — (sem comuns) |

## Leituras dos dados

- **Estabilidade de texto:** nas 12 provas com pares comparáveis, a similaridade mediana de enunciado fica entre 0,980 e 0,987 — o texto dos enunciados comuns permanece estável entre os dois parsers.
- **Cobertura:** o parser novo recupera mais questões nas provas de layout antigo (EPE 2006: 50 vs. 35; IBGE Censitário 2009: 50 vs. 23; IBGE Informática 2009: 60 vs. 23; IBGE Municipal 2010: 60 vs. 0). Parte da diferença vem do parser legado descartar questões sem gabarito em `build_dataset`.
- **CHESF 2012 (33 vs. 26, comuns=9):** os dois pipelines divergem na detecção de início de questão; conferir as 24 exclusivas do novo e as 17 exclusivas do antigo na UI antes de qualquer decisão.
- **Casos INCOMPLETA conhecidos (não são defeitos de extração):**
  - Petrobras 2011 Q55 — alternativas ausentes do PDF (enunciado é continuação de texto de apoio).
  - Funasa 2009 Q18 — alternativas caem na página seguinte, fora do intervalo da questão.
  - IBGE Informática 2009 Q44 — alternativas gráficas (marcadores presentes, texto não extraível).
- **DETRAN-AC 2009:** PDF digitalizado (imagem), 0 questões nos dois parsers; exigiria OCR para qualquer avaliação.
- **Limitações herdadas do legado** (ver Etapa 1 acima): sem `page`/`bbox`/`source_pdf`, 61 gabaritos nulos, 58 pares de alternativas duplicadas no banco oficial.

## Como reproduzir

```bash
# Regenerar um PDF específico (grava em laboratorio/<slug>/):
python3 -m parser_lab.rodar --pdf data/raw_pdfs/<arquivo>.pdf

# Suíte de regressão:
python3 -m pytest parser_lab/testes/test_regression.py -v

# Regenerar este relatório:
python3 parser_lab/gerar_relatorio.py > docs/RELATORIO_LAB.md
```

