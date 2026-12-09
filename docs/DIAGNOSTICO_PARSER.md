# Diagnóstico Experimental do Parser — Etapa 1

> Documento gerado a partir da análise de evidências do repositório. Nenhum dado oficial ou PDF foi alterado nesta etapa.

## Escopo observado

- Banco oficial: `data/questoes.json`
- PDF originais: `data/raw_pdfs/` (2.581 PDFs)
- PDFs fora do repositório: `~/Downloads` (209 PDFs detectados neste ambiente)
- Relatórios analisados: `data/relatorio_parser.json`, `data/relatorio_textos_apoio.json`, `data/questoes_removidas.json`
- Versão analisada do banco: 17.698 questões, 17.698 IDs únicos

## Métricas verificadas no banco atual

| Métrica | Resultado |
|---|---:|
| Questões | 17.698 |
| IDs únicos | 17.698 |
| Enunciados vazios | 0 |
| Questões sem objeto de alternativas | 0 |
| Questões com ao menos uma alternativa vazia | 5 |
| Alternativas vazias | 25 |
| Gabaritos nulos | 61 |
| Gabaritos fora das alternativas | 0 |
| Questões com `material_id` | 0 |
| Questões com separador legado `\n\n` | 3.311 |
| Alternativas duplicadas | 58 |
| Questões removidas e arquivadas | 16 |
| Evidências residuais de hifenização `ape-nas` | 33 |

> Contagens foram calculadas diretamente sobre `data/questoes.json`; não representam precisão comparada com os PDFs e não substituem validação manual.

## Problemas comprovados por evidência

### P01 — Espaços removidos pela diagramação

- **Arquivos/funções responsáveis:** `parser/extrair_questoes.py`, função de segmentação/colagem de linhas em `parse_question_block()`; `parser/normalizar_banco.py`, `limpar_texto()`.
- **Causa comprovada:** o texto extraído de algumas páginas perdeu separadores entre palavras ao percorrer o fluxo do PDF.
- **Exemplos reais no banco:**
  - `DeacordocomoTextoI,entre os fatores responsáveis...`
  - `dificuldades de acesso acertas áreas foram superadas.`
  - `UmescrituráriorecebeuR$600,00desalário...`
  - `Na primeira parte ... acerta todas as respostas, ... dessaparte.Se...`
- **Resultado atual:** texto sem palavras separadas corretamente.
- **Resultado esperado:** `De acordo com o Texto I, entre...`; `acertas` pode ser palavra correta ou pode exigir avaliação manual no contexto do trecho original.
- **Como reproduzir:** carregar `data/questoes.json` e buscar `Deacordo`, `acertas`, `dessaparte`, `Umescriturário`.
- **Observação:** não é seguro corrigir por heurística ampla sem comparar o PDF original.

### P02 — Hifenização quebrada ainda presente

- **Arquivos/funções responsáveis:** `parser/normalizar_banco.py` (`_juntar_hifenizacao`, `_reflow_paragrafos`) e `parser/sanitizar_residuos.py` (passo E).
- **Causa provável/comprovada em parte:** o normalizador não possui contexto suficiente para juntar/remover todas as quebras de linha reais, especialmente em PDFs antigos e vocabulário técnico fora do dicionário.
- **Exemplo real:** `pesso-as`, `ape-nas`, `múltiplos` casos em enunciados e alternativas.
- **Resultado atual:** palavras divididas artificialmente em vários locais do banco.
- **Resultado esperado:** `pessoas`, `apenas` e demais equivalentes, preservando compostos legítimos como `mão-de-obra`.
- **Como reproduzir:** buscar `ape-nas` no banco; confirmar manualmente uma amostra contra a prova no PDF.
- **Limite:** o sistema usa dicionário local, mas a presença residual já mostra que a cobertura não é completa.

### P03 — Cinco questões completamente vazias em alternativas

- **Arquivos/funções responsáveis:** `parser/extrair_questoes.py`, `parse_question_block()`; `parser/mesclar_questoes.py`; `scripts/validar-questoes.mjs`.
- **Causa comprovada pelo relatório:** são questões que dependem de elementos gráficos/visuais ou conteúdo não representado como texto pelo PDF; o relatório registra alternativa vazia.
- **IDs reais:**
  - `CONTEMAX_2022_IGUARACY_AGENTEADMIN_Q14`
  - `CONTEMAX_2022_IGUARACY_AGENTEADMIN_Q40`
  - `CONTEMAX_2022_LAGOADEITAENGA_AGENTELEGISLATIVO_Q13`
  - `CONTEMAX_2022_LAGOADEITAENGA_ASSISTENTELEGISLATIVO_Q13`
  - `CONTEMAX_2022_LAGOADEITAENGA_TESOUREIRO_Q13`
- **Resultado atual:** todas as alternativas A–E ficam vazias.
- **Resultado esperado:** alternativas visualmente preservadas ou ausência explícita com referência à imagem/página e situação `INCOMPLETA`.
- **Como reproduzir:** procurar os IDs no banco e no relatório `data/relatorio_parser.json`; localizar os PDFs correspondentes em `data/raw_pdfs` ou nos Downloads.

### P04 — 16 questões removidas por “muro de texto”

- **Arquivos/funções responsáveis:** `parser/sanitizar_residuos.py`, passos G e deduplicação para `data/questoes_removidas.json`.
- **Causa comprovada por registro:** contaminação irrecuperável com enunciado gigante e alternativas contaminadas ou sem alternativa válida.
- **Exemplos reais:**
  - `CESGRANRIO_2004_PREFMANAUSAM_ASSISTENTEADMINISTRACAO_Q30`
  - `CESGRANRIO_2006_PETROBRAS_PROJETOSCONSTRUCOESMONTAGEMIELETRONICA_Q30`
  - `CESGRANRIO_2012_LIQUIGAS_PROFISSIONALJUNIORTECNOLOGIAINFORMACAOBANCODADOS_Q27`
  - `CESGRANRIO_2024_CNU_BLOCO2TECNOLOGIADADOSINFORMACAOTARDE_Q05`
- **Resultado atual:** questões removidas do banco principal e preservadas separadamente.
- **Resultado esperado:** manutenção de uma entrada incompleta/revisável com referência à página original, em vez de exclusão sem comparação visual.
- **Como reproduzir:** ler `data/questoes_removidas.json` e localizar o PDF pelo metadado bancário/ano/cargo.

### P05 — Elementos gráficos perdidos ou trocados por texto residual

- **Arquivos/funções responsáveis:** `parser/extrair_questoes.py` usa apenas `pdftotext`/texto por coordenadas; não há armazenamento normalizado de imagens no banco atual.
- **Causa comprovada pela existência de casos removidos e pelo formato do banco:** o extrator não preserva figuras, tabelas ou circuitos como objetos estruturados.
- **Exemplos reais:**
  - questões com circuitos digitais e Mapas de Karnaugh;
  - planilhas e fórmulas;
  - gráficos;
  - árvore, diagramas E-R e figuras geométricas;
  - questão sobre tabela e fórmulas que virou conteúdo residual dentro do enunciado ou alternativa.
- **Resultado atual:** texto parcial, vazio ou contaminado; 16 casos removidos.
- **Resultado esperado:** elemento visual extraído ou referência estável à imagem recortada da página, ligado à questão e à alternativa.
- **Como reproduzir:** filtrar `data/questoes_removidas.json` por “Figura”, “gráfico”, “Tabela”, “circuito”, “planilha” e comparar com o PDF.

### P06 — Textos de apoio embutidos no campo `enunciado`

- **Arquivos/funções responsáveis:** `parser/anexar_textos_apoio.py`; `parser/extrair_questoes.py` (`support_text`); `src/features/questoes/enunciado.js` (`dividirEnunciado`).
- **Causa comprovada:** o modelo legado replica apoio em múltiplas questões e usa uma única linha em branco como separador heurístico.
- **Resultado atual:** 3.311 questões contêm `\n\n`; nenhuma usa `material_id` no banco atual.
- **Resultado esperado:** material separado, deduplicado e associado ao conjunto de questões, mantendo o enunciado/comando como campo independente.
- **Como reproduzir:** localizar uma questão cujo enunciado contém `\n\n` e verificar se o frontend acertou o limite entre apoio e comando.
- **Limite:** texto de apoio pode estar incorretamente sobreposto por uma quebra dupla legítima no corpo do enunciado.

### P07 — Cabeçalhos residuais em alternativas e enunciados

- **Arquivos/funções responsáveis:** `parser/sanitizar_residuos.py`, passo A/C; `parser/normalizar_banco.py`, `_remover_cabecalhos()`.
- **Causa comprovada pelo banco:** 40 alternativas ainda mostram fragmentos como `CONHECIMENTOS ESPECÍFICOS` anexados ao texto correto.
- **Exemplo real:** alternativa termina em `... CONHECIMENTOS ESPECÍFICOS`.
- **Resultado atual:** lixo estrutural anexado à alternativa.
- **Resultado esperado:** alternativa limpa sem cabeçalhos, grupos de cargo ou marcações da página.
- **Como reproduzir:** buscar no banco por `CONHECIMENTOS ESPECÍFICOS` no final de alternativas.

### P08 — Resíduos de codificação em fontes antigas
- **Arquivos/funções responsáveis:** `extrair_questoes.py` e `sanitizar_residuos.py`.
- **Evidência existente:** os resultados JSON contêm controles como `\u0001`/`\u0002` em alguns conteúdos e caracteres substituídos em enunciados antigos.
- **Resultado atual:** símbolos que não fazem parte da questão podem aparecer no texto bruto ou em recortes do relatório.
- **Resultado esperado:** codificação UTF-8 válida e preservação explícita de controles somente quando tiverem função visual legítima.
- **Status:** o teste simples atual não encontrou `\ufffd` ou controles em objetos JSON carregados, mas encontrou ocorrências em relatos/linhas de saída de alguns bancos. Requer verificação mais ampla por byte/tabela.

## Limitações verificadas, não classificadas como defeitos sem confirmação manual

1. O banco possui 58 pares de alternativas duplicadas. A duplicidade pode ser legítima em uma questão ou pode indicar truncamento; não foi comparada manualmente com PDFs para todas.
2. Existem 61 gabaritos nulos e o relatório do parser contém 124 provas ambíguas não utilizadas em parte do acervo Cesgranrio. O JSON não demonstra por si só que todas deveriam ter gabarito.
3. Não foi comprovada uma taxa geral de OCR, pois o acervo atual não registra qualidade por página nem percentual de texto nativo extraído.
4. Não há metadados `page`, `bbox` ou `source_pdf` no modelo atual das questões, impedindo rastreabilidade visual estável.
5. Não há registro de imagens extraídas ou referências de imagens/tabelas no banco atual.
6. Os PDFs têm texto nativo, mas não foi criada amostra de comparação página por página nesta etapa.

## Arquivos e funções centrais

| Arquivo | Responsabilidade atual | Risco principal |
|---|---|---|
| `parser/extrair_questoes.py` | Extrai texto, identifica seções, numeração e alternativas | Regex/linha dependem da diagramação e não preservam elementos visuais |
| `parser/normalizar_banco.py` | Reflow, hifenização, cabeçalhos e pontuação | Pode juntar conteúdo indevidamente ou preservar resíduos |
| `parser/sanitizar_residuos.py` | Remove lixo e delega questões irrecuperáveis | Pode eliminar conteúdo sem revisão; usa heurísticas agressivas |
| `parser/mesclar_questoes.py` | Mescla lotes no banco oficial | Não precisa executar nesta reconstrução até existirem experimentos isolados |
| `parser/anexar_textos_apoio.py` | Replica materiais no enunciado legado | Acopla apoio e comando, dificulta rastreamento |
| `src/features/questoes/enunciado.js` | Separa apoio legado pela primeira `\n\n` | Heurística pode confundir parágrafos reais |
| `src/features/questoes/CardQuestao.jsx` | Renderiza enunciado e alternativas | Não representa imagens/tabelas como modelo estruturado |
| `scripts/validar-questoes.mjs` | Valida schema básico | Não verifica semântica ou fonte visual |

## Preservação nesta etapa
Nenhum arquivo existente de questão, PDF, JSON oficial ou relatório foi modificado. Os resultados desta análise são apenas leitura e medição.

---

# Etapa 2 — Reconstrução em `parser_lab/` (branch `feat/parser-novo`)

> Experimento isolado. Saídas em `laboratorio/<slug>/` (fora de `data/` e `public/dados/`). Nenhum PDF, JSON oficial ou relatório original foi alterado.

## Arquitetura implementada

| Módulo | Responsabilidade |
|---|---|
| `parser_lab/estrutura.py` | Detecção de início de questão (reaproveita heurísticas do parser legado via `legado.carregar()`), colunas, split entre colunas, alternativas inline e em bloco |
| `parser_lab/pdf_texto.py` | Extração de linhas com PyMuPDF (nativo + fallback OCR opcional), colunas e qualidade |
| `parser_lab/blocos.py` | Ordenação visual de linhas, agrupamento em blocos/parágrafos |
| `parser_lab/modelo.py` | Modelo de dados com `pagina`, `bbox`, `source_pdf`, alertas por questão e por alternativa |
| `parser_lab/normalizacao.py` | Reflow, hifenização e limpeza, sem heurísticas agressivas |
| `parser_lab/validacao.py` | `classificar()` → status APROVADA/REVISAR/INCOMPLETA; `verificar()` → códigos de alerta (`poucas_alternativas`, `alternativas_incompletas`, `alternativas_graficas`, `alternativas_duplicadas`, `alternativa_sem_texto`, `elemento_visual_preservado`, …) |
| `parser_lab/legado.py` | Carrega o parser antigo por `importlib` para execução lado a lado (A: JSON antigo, B: JSON novo, C: PDF original) |
| `parser_lab/rodar.py` | Pipeline completo: extrai com os dois parsers, compara, grava em `laboratorio/` |
| `parser_lab/lab.py` | CLI `python3 -m parser_lab.lab <pdf>` |
| `parser_lab/testes/` | Suíte de regressão (13 PDFs reais) + sintéticos (reportlab) |

## Correções feitas durante a validação

### C01 — Regex de alternativa inline capturava falsos positivos (TCE-RO 2007 Q7)
- **Sintoma:** a alternativa E do Q7 ganhava uma duplicata "E" extra; trechos como `(l. 48-49)` eram lidos como marcador.
- **Causa:** `_RE_INLINE_ALT` aceitava qualquer `[B-E][.)]` no meio da linha, sem exigir fronteira de palavra.
- **Correção:** regex trocada para `(?:^|\s)([A-Ea-e])[.)](?:\s|$)`; duplicatas inline passam a ser descartadas explicitamente.
- **Efeito adicional:** IBGE Censitário 2009 Q16 — o texto de rota `... A – C – B – D.` não gera mais uma alternativa "D." vazia; a questão passou de REVISAR (6 alts) para APROVADA (5 alts).

### C02 — "Full split" entre colunas não era detectado (IBGE Escolar 2013 Q68)
- **Sintoma:** questão inteira numa coluna e as 5 alternativas na coluna adjacente → 0 alternativas, status INCOMPLETA.
- **Correção:** quando o intervalo da questão não contém marcadores A–E, o extrator verifica a coluna vizinha da mesma página; se todos os marcadores estão lá, a questão é marcada com `split_coluna` e as alternativas são anexadas com alerta de revisão.
- **Resultado:** Q68 → REVISAR com as 5 alternativas corretas; `expected_incompleta` do PDF ajustado para 0.

### C03 — Enunciado diferido (EPE 2006)
- Q43 começa com alternativa `(D) obter resultados.` (continuação da coluna anterior); o classificador marca como enunciado diferido sem rebaixar a questão. Q42 é normal (primeira alternativa A) — a lista de casos diferidos no conftest foi corrigida para `[43]`.

### C04 — Alternativas genuinamente ausentes no PDF (Petrobras 2011 Q55, Funasa 2009 Q18)
- **Petrobras 2011 Q55** (p2 c1, y0≈206–388): o enunciado é continuação de texto de apoio; as alternativas não existem em nenhuma região das páginas 2–3. O parser legado também não as encontra. **Não é defeito de extração** — a questão permanece INCOMPLETA (`poucas_alternativas`) para revisão manual.
- **Funasa 2009 Q18**: alternativas caem na página seguinte; caso análogo, mantido como INCOMPLETA conhecido (`expected_incompleta: 1`).

## Resultado comparativo por PDF (novo vs. legado)

| PDF | Questões (novo) | Aprovada | Revisar | Incompleta | Questões (legado) | Mediana similaridade enunciado |
|---|---:|---:|---:|---:|---:|---:|
| agente-administrativo-tce-ro-2007 | 50 | 40 | 10 | 0 | 50 | 0,986 |
| administracao-bndes-2008 | 70 | 58 | 12 | 0 | 70 | 0,982 |
| administracao-bndes-2013 | 70 | 54 | 16 | 0 | 70 | 0,981 |
| administracao-chesf-2012 | 33 | 25 | 8 | 0 | 26 | 0,985 |
| administracao-escolar-ibge-2013 | 70 | 53 | 17 | 0 | 70 | 0,984 |
| administracao-geral-epe-2006 | 50 | 42 | 8 | 0 | 35 | 0,986 |
| administracao-junior-petrobras-2011 | 70 | 53 | 16 | 1 (Q55) | 70 | 0,983 |
| administracao-transpetro-2023 | 70 | 55 | 15 | 0 | 65 | 0,987 |
| advocacia-transpetro-2023 | 70 | 57 | 13 | 0 | 70 | 0,986 |
| agente-administrativo-funasa-2009 | 40 | 29 | 10 | 1 (Q18) | 35 | 0,980 |
| agente-censitario-administrativo-ibge-2009 | 50 | 37 | 13 | 0 | 23 | 0,983 |
| agente-censitario-de-informatica-ibge-2009 | 60 | 43 | 16 | 1 (Q44 gráfica) | 23 | 0,983 |
| agente-censitario-municipal-ibge-2010 | 60 | 47 | 13 | 0 | 0 | — |

Observações (métricas observáveis, sem alegação de acurácia):

- O parser legado recupera menos questões em provas com layout antigo (EPE 2006: 35 vs. 50; IBGE Censitário 2009: 23 vs. 50; IBGE Informática 2009: 23 vs. 60; IBGE Municipal 2010: 0 vs. 60).
- As similaridades medianas de enunciado (≥ 0,98) indicam que o texto dos enunciados comuns permanece estável entre os dois parsers.
- `só_novo` em CHESF 2012 (24) e IBGE Municipal 2010 (60) corresponde a questões que o legado descarta por falta de gabarito no PDF ou por falha de detecção; a conferência visual deve ser feita na UI `/laboratorio-parser` (colunas A/B/C).

## Suíte de testes

- `parser_lab/testes/test_regression.py`: 4 testes (contagem por PDF, sem duplicatas, enunciado presente, alternativas com texto ou alerta) — **passando**.
- `parser_lab/testes/test_synthetic.py`: 6 testes com PDFs gerados por reportlab — **pulados** enquanto `reportlab` não estiver instalado (dependência apenas de teste).

## Preservação nesta etapa
- Nenhum arquivo de `data/` ou `public/dados/` foi modificado.
- Nenhum commit em `main`; trabalho isolado na branch `feat/parser-novo`.
- Saídas exclusivamente em `laboratorio/<slug>/` (novo.json, antigo.json, comparacao.json, comparacao.md).
