#!/usr/bin/env python3
"""Processa todos os PDFs de data/raw_pdfs/ com parser_lab.rodar."""
import subprocess, glob, os, sys, time

pdfs = sorted(glob.glob('data/raw_pdfs/*_prova.pdf'))
print(f"Total PDFs: {len(pdfs)}")

for i, pdf in enumerate(pdfs, 1):
    slug = os.path.basename(pdf).replace('_prova.pdf', '')
    lab_dir = f'laboratorio/{slug}'
    if os.path.exists(lab_dir):
        print(f"[{i}/{len(pdfs)}] {slug} — já existe, pulando")
        continue
    print(f"[{i}/{len(pdfs)}] Processando {slug}...", flush=True)
    try:
        result = subprocess.run(
            [sys.executable, '-m', 'parser_lab.rodar', '--pdf', pdf],
            capture_output=True, text=True, timeout=300
        )
        if result.returncode == 0:
            # Extrai última linha com métricas
            for line in result.stdout.strip().split('\n')[-5:]:
                if 'enunciado:' in line or 'comuns=' in line:
                    print(f"  → {line.strip()}")
                    break
        else:
            print(f"  ✗ ERRO (code {result.returncode}): {result.stderr[:200]}")
    except subprocess.TimeoutExpired:
        print(f"  ✗ TIMEOUT (>5min)")
    except Exception as e:
        print(f"  ✗ EXCEÇÃO: {e}")
    time.sleep(0.5)  # evita sobrecarga

print("Concluído.")