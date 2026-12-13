# Auditoria de duplicatas (parser_lab)

- PDFs em data/raw_pdfs/: 2581 (2548 hashes únicos; 33 grupos repetidos por conteúdo)
- Laboratório: 1340 provas (1194 base + 146 _prova_N), 58946 questões
- IDs duplicados no laboratório: 1653
- Banco oficial: 31817 questões, IDs duplicados: 0
- Fingerprints repetidos DENTRO do oficial (legado, cargos com questões comuns): 1857 grupos / 7524 questões

## Laboratório vs. oficial (por fingerprint de conteúdo)

- APROVADA:conteudo_ja_no_oficial: 28124
- APROVADA:conteudo_novo_unico: 12460
- APROVADA:conteudo_repetido_no_laboratorio: 4285
- INCOMPLETA:conteudo_novo_unico: 777
- INCOMPLETA:conteudo_repetido_no_laboratorio: 289
- INCOMPLETA:enunciado_vazio: 56
- REVISAR:conteudo_ja_no_oficial: 530
- REVISAR:conteudo_novo_unico: 10424
- REVISAR:conteudo_repetido_no_laboratorio: 2001

Regra para publicação: questão só entra se ID **e** fingerprint forem novos. Repetição de conteúdo entre cargos do mesmo concurso é esperada (questões comuns); na publicação ela conta uma única vez.
