"""Gera dados sinteticos no esquema do contrato, com efeitos conhecidos.

O pipeline de analise e construido e testado antes de existir dado real. Este
script produz um CSV identico em forma ao que a coleta vai produzir, mas com os
efeitos *injetados por nos*, de modo que os testes possam conferir se a analise
recupera o que foi plantado (e se respeita o alfa quando nao ha efeito nenhum).

Uso:
    python scripts/gerar_sintetico.py                      # 30 blocos em data/sintetico.csv
    python scripts/gerar_sintetico.py --blocos 5 --saida data/sintetico-piloto.csv
    python scripts/gerar_sintetico.py --sem-efeito         # tudo com razao 1,0 (checa o alfa)

Os nomes dos benchmarks e os niveis de heap sao PROVISORIOS: quem decide e a
issue S01-B2. O pipeline nao depende deles (le o que vier no CSV), entao trocar
aqui nao quebra nada a jusante.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
SEMENTE_PADRAO = 42
BLOCOS_PADRAO = 30

# --- a ESTRUTURA vem do contrato ----------------------------------------------
# A selecao dos 4 benchmarks e dos 2 niveis de heap e decisao da S01-B2, e mora
# em env/benchmarks.json. Este script le aquele arquivo quando ele existe, para
# que o sintetico acompanhe a escolha do papel B sem ninguem lembrar de editar
# os dois lugares. Se o arquivo nao estiver no checkout, usa o espelho abaixo.
ARQUIVO_SELECAO = RAIZ / "env" / "benchmarks.json"
SELECAO_ESPELHO = {
    "benchmarks": [
        {"name": "cassandra", "role": "latency", "reference_min_heap_mb": 174},
        {"name": "spring", "role": "latency", "reference_min_heap_mb": 55},
        {"name": "biojava", "role": "batch_candidate", "reference_min_heap_mb": 93},
        {"name": "pmd", "role": "batch_candidate", "reference_min_heap_mb": 191},
    ],
    "heap_multipliers": [2.0, 4.0],
    "suite": {"iterations": 5},
    "container": {"cpus": 4},
}

# --- as MAGNITUDES sao invencao nossa -----------------------------------------
# O benchmarks.json nao traz tempo nem latencia (nada foi executado ainda), so
# a estrutura. Estes numeros sao o mundo que a simulacao finge; nao sao
# estimativa de nada e nao devem ser citados como se fossem.
MAGNITUDES = {
    "cassandra": {"exec_g1_ms": 2600.0, "p99_g1_ms": 11.0},
    "spring": {"exec_g1_ms": 1400.0, "p99_g1_ms": 6.5},
    "biojava": {"exec_g1_ms": 3100.0, "p99_g1_ms": None},
    "pmd": {"exec_g1_ms": 1100.0, "p99_g1_ms": None},
}
MAGNITUDE_PADRAO = {"exec_g1_ms": 2000.0, "p99_g1_ms": 10.0}

# Razao ZGC/G1 por benchmark, uma entrada por nivel de heap (na ordem dos
# niveis). Repare que ela MUDA com o heap em tres dos quatro: e isso que o
# modelo de interacao do RQ2 tem de enxergar. O pmd e plano de proposito, para
# o teste nao passar por acidente. O p99 fica abaixo de 1 porque o ZGC corta a
# cauda - e a troca que a pergunta de pesquisa descreve.
EFEITO_POR_BENCHMARK = {
    "cassandra": {"exec": (1.03, 1.01), "p99": (0.70, 0.75)},
    "spring": {"exec": (1.04, 1.02), "p99": (0.65, 0.72)},
    "biojava": {"exec": (1.10, 1.06), "p99": None},
    "pmd": {"exec": (1.08, 1.08), "p99": None},
}
EFEITO_PADRAO = {"exec": (1.05, 1.03), "p99": (0.80, 0.85)}

EFEITO_PAUSA = 0.05   # pausa maxima do ZGC e uma fracao da do G1
EFEITO_CPU = 1.12     # coleta concorrente custa CPU
EFEITO_RSS = 1.15     # e memoria


def _carregar_selecao(caminho: Path = ARQUIVO_SELECAO) -> dict:
    if caminho.is_file():
        try:
            return json.loads(caminho.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return SELECAO_ESPELHO


def _montar(selecao: dict):
    heaps = tuple(float(h) for h in selecao.get("heap_multipliers", SELECAO_ESPELHO["heap_multipliers"]))
    benchmarks, efeito_exec, efeito_p99 = {}, {}, {}
    for item in selecao.get("benchmarks", SELECAO_ESPELHO["benchmarks"]):
        nome = item["name"]
        de_latencia = "latency" in str(item.get("role", ""))
        mag = MAGNITUDES.get(nome, MAGNITUDE_PADRAO)
        efeitos = EFEITO_POR_BENCHMARK.get(nome, EFEITO_PADRAO)
        benchmarks[nome] = {
            "exec_g1_ms": mag["exec_g1_ms"],
            # So os de latencia reportam p99; nos outros a coluna fica vazia, e
            # isso e dado, nao erro (contrato, secao 3).
            "p99_g1_ms": mag["p99_g1_ms"] if de_latencia else None,
            # min_heap_mb ainda e null no benchmarks.json (nada foi medido no
            # alvo); o sintetico usa a referencia historica so para ter um numero.
            "heap_min_mb": int(item.get("min_heap_mb") or item.get("reference_min_heap_mb") or 256),
            "tipo": "latencia" if de_latencia else "vazao",
        }
        for i, heap in enumerate(heaps):
            efeito_exec[(nome, heap)] = efeitos["exec"][min(i, len(efeitos["exec"]) - 1)]
            if de_latencia and efeitos.get("p99"):
                efeito_p99[(nome, heap)] = efeitos["p99"][min(i, len(efeitos["p99"]) - 1)]
    cpus = int(selecao.get("container", {}).get("cpus", 4))
    iteracoes = int(selecao.get("suite", {}).get("iterations", 5))
    return benchmarks, heaps, efeito_exec, efeito_p99, cpus, iteracoes


SELECAO = _carregar_selecao()
BENCHMARKS, HEAPS, EFEITO_EXEC, EFEITO_P99, CPUS, ITERACOES = _montar(SELECAO)

CV = {
    "exec_ms": 0.04,
    "lat_p99_ms": 0.12,       # a cauda e mais barulhenta que o tempo total
    "gc_pause_max_ms": 0.20,
    "cpu_s": 0.05,
    "rss_peak_mb": 0.03,
}
BASE_G1 = {"gc_pause_max_ms": 180.0, "cpu_s": 14.0, "rss_peak_mb": 900.0}

DERIVA_POR_BLOCO = 0.001   # 0,1% por bloco: a maquina esquenta ao longo da coleta
TAXA_FALHA = 0.01          # OOM ocasional do ZGC no heap menor

JDK = "openjdk 25.0.1 2025-10-21 LTS"
IMAGEM = "sha256:0000000000000000000000000000000000000000000000000000000000000000"
HOST = "sintetico"


def _lognormal(rng: np.random.Generator, media: float, cv: float, tamanho=None) -> np.ndarray | float:
    """Sorteia lognormal com a MEDIA pedida e o CV pedido.

    A correcao -sigma^2/2 existe para que a media da lognormal seja exatamente
    `media`. Sem ela, a media sairia inflada e a razao recuperada pelos testes
    nao bateria com a razao injetada.
    """
    sigma = np.sqrt(np.log(1 + cv**2))
    return rng.lognormal(np.log(media) - sigma**2 / 2, sigma, size=tamanho)


def gerar(blocos: int = BLOCOS_PADRAO, semente: int = SEMENTE_PADRAO, sem_efeito: bool = False) -> pd.DataFrame:
    """Devolve um DataFrame no esquema do contrato, com 16 celulas x `blocos` linhas."""
    rng = np.random.default_rng(semente)
    celulas = [(gc, heap, bench) for bench in BENCHMARKS for heap in HEAPS for gc in ("G1", "ZGC")]
    t0 = datetime(2026, 11, 20, 12, 0, 0, tzinfo=timezone.utc)
    linhas = []

    for rep in range(1, blocos + 1):
        semente_bloco = int(rng.integers(0, 2**31 - 1))
        ordem = np.random.default_rng(semente_bloco).permutation(len(celulas))
        deriva = 1 + DERIVA_POR_BLOCO * (rep - 1)

        for passo, idx in enumerate(ordem):
            gc, heap, bench = celulas[idx]
            info = BENCHMARKS[bench]
            zgc = gc == "ZGC"
            um = 1.0

            r_exec = um if (sem_efeito or not zgc) else EFEITO_EXEC[(bench, heap)]
            exec_ms = float(_lognormal(rng, info["exec_g1_ms"] * r_exec * deriva, CV["exec_ms"]))

            if info["p99_g1_ms"] is None:
                p99 = ""
            else:
                r_p99 = um if (sem_efeito or not zgc) else EFEITO_P99[(bench, heap)]
                p99 = round(float(_lognormal(rng, info["p99_g1_ms"] * r_p99, CV["lat_p99_ms"])), 3)

            r_pausa = um if (sem_efeito or not zgc) else EFEITO_PAUSA
            r_cpu = um if (sem_efeito or not zgc) else EFEITO_CPU
            r_rss = um if (sem_efeito or not zgc) else EFEITO_RSS
            pausa = float(_lognormal(rng, BASE_G1["gc_pause_max_ms"] * r_pausa, CV["gc_pause_max_ms"]))
            cpu = float(_lognormal(rng, BASE_G1["cpu_s"] * r_cpu * deriva, CV["cpu_s"]))
            rss = float(_lognormal(rng, BASE_G1["rss_peak_mb"] * r_rss, CV["rss_peak_mb"]))

            # Falha so no ZGC com heap menor: e o cenario plausivel (coleta
            # concorrente precisa de folga). Serve para exercitar a regra de
            # exclusao do plano de analise, que so exclui por falha registrada.
            falhou = bool(zgc and heap == min(HEAPS) and not sem_efeito and rng.random() < TAXA_FALHA)

            i_heap = HEAPS.index(heap) + 1
            run_id = f"{gc}-h{i_heap}-r{rep:02d}-{bench}"
            linhas.append({
                "run_id": run_id,
                "rep": rep,
                "timestamp": (t0 + timedelta(minutes=len(celulas) * (rep - 1) + passo)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "host": HOST,
                "jdk_version": JDK,
                "image_digest": IMAGEM,
                "gc": gc,
                "cpus": CPUS,
                "heap_mult": heap,
                "heap_mb": int(info["heap_min_mb"] * heap),
                "benchmark": bench,
                "iterations": ITERACOES,
                "exec_ms": "" if falhou else round(exec_ms, 3),
                "lat_p99_ms": "" if falhou else p99,
                "gc_pause_max_ms": "" if falhou else round(pausa, 3),
                "cpu_s": "" if falhou else round(cpu, 3),
                "rss_peak_mb": "" if falhou else round(rss, 3),
                "failed": int(falhou),
                "failure_reason": "oom" if falhou else "",
                "seed": semente_bloco,
                "raw_file": f"raw/sintetico/{run_id}.txt",
                "gc_log_file": f"raw/sintetico/{run_id}.gc.log",
            })

    return pd.DataFrame(linhas)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Gera dados sinteticos no esquema do contrato do Lab05.")
    ap.add_argument("--blocos", type=int, default=BLOCOS_PADRAO, help="repeticoes por celula (padrao 30)")
    ap.add_argument("--semente", type=int, default=SEMENTE_PADRAO)
    ap.add_argument("--saida", type=Path, default=RAIZ / "data" / "sintetico.csv")
    ap.add_argument("--sem-efeito", action="store_true",
                    help="todas as razoes ZGC/G1 iguais a 1,0 (para conferir o erro tipo I)")
    a = ap.parse_args(argv)

    df = gerar(a.blocos, a.semente, a.sem_efeito)
    a.saida.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(a.saida, index=False)
    print(f"{len(df)} linhas ({len(df) // a.blocos} celulas x {a.blocos} blocos) -> {a.saida}")
    if not a.sem_efeito:
        print(f"falhas injetadas: {int(df['failed'].sum())}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
