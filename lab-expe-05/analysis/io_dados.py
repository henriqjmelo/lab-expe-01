"""Leitura, validacao e regra de exclusao.

O pipeline nunca inventa nome de coluna: tudo vem do contrato, atraves do
validador que o papel A escreveu (scripts/validate_schema.py). Se o arquivo
nao bate com o contrato, a analise para aqui em vez de produzir numero errado.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))

import validate_schema as contrato  # noqa: E402

import re  # noqa: E402

NUMERICAS = ["exec_ms", "lat_p99_ms", "gc_pause_max_ms", "cpu_s", "rss_peak_mb"]
INTEIRAS = ["rep", "cpus", "heap_mb", "iterations", "failed", "seed"]
METRICAS_CONFIRMATORIAS = ["exec_ms", "lat_p99_ms"]
METRICAS_EXPLORATORIAS = ["gc_pause_max_ms", "cpu_s", "rss_peak_mb"]
# Categorias de falha do plano de analise (secao 10).
#
# O contrato nao fixa um vocabulario para `failure_reason`, e o coletor do papel
# B escreve prosa livre, com varios motivos juntos separados por "; " (por
# exemplo "contêiner terminou com código 137; possível OOM, confirmar no
# daemon"). Exigir quatro palavras exatas quebraria no primeiro CSV real e
# jogaria fora informacao que o coletor registra de proposito. Entao a analise
# CLASSIFICA o texto nas categorias do plano, na ordem abaixo, e o que nao se
# encaixa vira "outro" - contado e reportado, nunca descartado em silencio.
CATEGORIAS_DE_FALHA = ("oom", "validacao_benchmark", "erro_container", "interrupcao_so", "outro")
REGRAS_DE_FALHA = (
    ("oom", re.compile(r"outofmemory|\boom\b|\b137\b|mem[oó]ria", re.I)),
    ("interrupcao_so", re.compile(r"interromp|interrup|sigterm|sigkill|sinal\b|timeout|tempo limite", re.I)),
    ("validacao_benchmark", re.compile(r"valida|passed|aquecimento|itera[çc]|p99|benchmark|workload", re.I)),
    ("erro_container", re.compile(
        r"cont[eê]iner|container|docker|imagem|digest|java -version|openjdk|jdk|"
        r"log de gc|vmhwm|user\+sys|c[oó]digo \d+", re.I)),
)


def categoria_de_falha(motivo: str) -> str:
    """Classifica o texto livre de `failure_reason` numa categoria do plano."""
    texto = (motivo or "").strip()
    if not texto:
        return "outro"
    for nome, regra in REGRAS_DE_FALHA:
        if regra.search(texto):
            return nome
    return "outro"


class DadosInvalidos(RuntimeError):
    """O CSV nao cumpre o contrato."""


def carregar(caminho: Path, n: int | None = None) -> pd.DataFrame:
    """Le o CSV, valida contra o contrato e converte os tipos."""
    bruto = contrato.ler_csv(Path(caminho))
    problemas = contrato.validar(bruto, n=n)
    erros = [p for p in problemas if p.gravidade == "erro"]
    if erros:
        detalhe = "\n".join(str(p) for p in erros[:20])
        raise DadosInvalidos(f"{len(erros)} erro(s) de contrato em {caminho}:\n{detalhe}")

    df = bruto.copy()
    for c in NUMERICAS:
        df[c] = pd.to_numeric(df[c].replace("", pd.NA), errors="coerce")
    for c in INTEIRAS:
        df[c] = pd.to_numeric(df[c], errors="coerce").astype("Int64")
    df["heap_mult"] = pd.to_numeric(df["heap_mult"], errors="coerce")
    return df


def aplicar_exclusao(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Separa o que entra na analise do que foi excluido.

    A regra esta escrita no plano antes dos dados: exclui-se se e somente se
    `failed` = 1. Nunca por valor extremo - o outlier de latencia e justamente
    o que este experimento quer medir.

    A falha excluida ganha uma `categoria_falha`, para a descritiva poder dizer
    QUE TIPO de falha dominou. Se um coletor estourar memoria so no heap menor,
    isso e um resultado do experimento, nao um detalhe de operacao.
    """
    falhas = df[df["failed"] == 1].copy()
    if not falhas.empty:
        sem_motivo = falhas["failure_reason"].fillna("").str.strip() == ""
        if sem_motivo.any():
            raise DadosInvalidos(
                f"{int(sem_motivo.sum())} run(s) com failed = 1 e failure_reason vazio; "
                "o contrato (secao 3) exige o motivo"
            )
        falhas["categoria_falha"] = falhas["failure_reason"].map(categoria_de_falha)
    else:
        falhas["categoria_falha"] = pd.Series(dtype=str)
    return df[df["failed"] == 0].copy(), falhas


def metricas_presentes(df: pd.DataFrame, metricas: list[str]) -> list[str]:
    """Metricas que de fato tem valor neste arquivo (p99 so existe em alguns benchmarks)."""
    return [m for m in metricas if df[m].notna().any()]


def benchmarks_com_latencia(df: pd.DataFrame) -> list[str]:
    com = df.groupby("benchmark")["lat_p99_ms"].apply(lambda s: s.notna().any())
    return sorted(com[com].index)


def pares(df: pd.DataFrame, metrica: str) -> list[tuple[str, float]]:
    """Pares (benchmark, heap_mult) em que a metrica existe. Cada par = 1 teste."""
    com_valor = df[df[metrica].notna()]
    chaves = com_valor[["benchmark", "heap_mult"]].drop_duplicates()
    return sorted((str(r.benchmark), float(r.heap_mult)) for r in chaves.itertuples())
