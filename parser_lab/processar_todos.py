#!/usr/bin/env python3
"""Processa os PDFs de prova de data/raw_pdfs/ com parser_lab.rodar.

Inclui *_prova.pdf e *_prova_2/_3.pdf (cadernos complementares).
Arquivos _prova_N vão para laboratorio/<slug>_prova_N (o slug padrão de
rodar.py é o mesmo da base e sobrescreveria a saída principal).
Pula quem já tem novo.json no diretório correto.
Arquivos com o mesmo SHA-256 de um PDF já processado são pulados e
listados ao final (conteúdo repetido não gera saída nova).
"""
import glob
import hashlib
import os
import re
import subprocess
import sys
import time


def destino(pdf: str) -> str:
    nome = os.path.basename(pdf)
    m = re.match(r"(.+?)_prova(_\d+)?\.pdf$", nome)
    slug = re.sub(r"[^A-Za-z0-9]+", "_", m.group(1)).strip("_").lower()
    sufixo = f"_prova{m.group(2)}" if m.group(2) else ""
    return f"laboratorio/{slug}{sufixo}"


def sha256(path: str) -> str:
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def main() -> int:
    pdfs = sorted(
        glob.glob("data/raw_pdfs/*_prova.pdf")
        + glob.glob("data/raw_pdfs/*_prova_[0-9].pdf")
    )
    print(f"Total PDFs de prova: {len(pdfs)}", flush=True)
    hashes_vistos: dict[str, str] = {}
    repetidos: list[tuple[str, str]] = []

    for i, pdf in enumerate(pdfs, 1):
        lab_dir = destino(pdf)
        rotulo = os.path.basename(pdf)
        h = sha256(pdf)
        if h in hashes_vistos:
            repetidos.append((hashes_vistos[h], rotulo))
            print(f"[{i}/{len(pdfs)}] {rotulo} — conteúdo repetido de "
                  f"{hashes_vistos[h]}, pulando", flush=True)
            continue
        hashes_vistos[h] = rotulo
        if os.path.exists(os.path.join(lab_dir, "novo.json")):
            print(f"[{i}/{len(pdfs)}] {rotulo} — já existe em {lab_dir}, pulando",
                  flush=True)
            continue
        print(f"[{i}/{len(pdfs)}] Processando {rotulo} -> {lab_dir}...", flush=True)
        try:
            result = subprocess.run(
                [sys.executable, "-m", "parser_lab.rodar", "--pdf", pdf,
                 "--out", lab_dir],
                capture_output=True, text=True, timeout=300,
            )
            saida = (result.stdout or "") + (result.stderr or "")
            if result.returncode == 0 and os.path.exists(
                os.path.join(lab_dir, "novo.json")
            ):
                for line in saida.strip().split("\n")[-5:]:
                    if "enunciado:" in line:
                        print(f"  → {line.strip()}", flush=True)
                        break
                else:
                    print("  → concluído (sem linha de métricas)", flush=True)
            else:
                print(f"  ✗ ERRO (code {result.returncode}): {saida[-300:]}",
                      flush=True)
        except subprocess.TimeoutExpired:
            print("  ✗ TIMEOUT (>5min)", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"  ✗ EXCEÇÃO: {e}", flush=True)
        time.sleep(0.5)

    print("Concluído.")
    if repetidos:
        print(f"PDFs repetidos por conteúdo (pulados): {len(repetidos)}")
        for original, repetido in repetidos:
            print(f"  {repetido} == {original}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
