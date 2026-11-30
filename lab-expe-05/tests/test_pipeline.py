"""Pipeline de ponta a ponta sobre dados sinteticos de efeito conhecido.

A pergunta que estes testes respondem e: "se a resposta certa fosse X, a
analise diria X?". Com dado real nunca se sabe; com dado sintetico, sim.
"""
import json

import numpy as np
import pandas as pd
import pytest

from analysis import io_dados, run, testes
from scripts import gerar_sintetico as gs

# Colunas que o plano de analise (secao 11) promete em results/tabelas/testes.csv.
COLUNAS_TESTES = {
    "metrica", "benchmark", "heap_mult", "n_g1", "n_zgc", "teste", "estatistica", "p",
    "p_corrigido", "efeito", "efeito_valor", "razao", "razao_ic_baixo", "razao_ic_alto",
    "papel", "shapiro_g1", "shapiro_zgc", "levene_p", "teste_sensibilidade",
    "p_sensibilidade", "concordam", "desempate_aplicado", "normalidade_ok",
    "correcao", "k_familia", "significativo", "motivo",
}


@pytest.fixture(scope="module")
def entrada(tmp_path_factory):
    caminho = tmp_path_factory.mktemp("dados") / "sintetico.csv"
    gs.gerar(blocos=30, semente=42).to_csv(caminho, index=False)
    return caminho


@pytest.fixture(scope="module")
def resultado(entrada, tmp_path_factory):
    saida = tmp_path_factory.mktemp("saida")
    return run.executar(entrada, saida / "tabelas", saida / "figuras",
                        n=30, com_poder=False), saida


def test_escreve_os_arquivos_dos_caminhos_do_contrato(resultado):
    _, saida = resultado
    esperados = {"descritiva.csv", "testes.csv", "exploratorias.csv", "interacao.csv"}
    assert esperados <= {p.name for p in (saida / "tabelas").iterdir()}
    assert {p.suffix for p in (saida / "figuras").iterdir()} == {".png"}


def test_a_tabela_de_testes_tem_as_colunas_prometidas(resultado):
    r, _ = resultado
    assert COLUNAS_TESTES <= set(r["testes"].columns)


def test_sao_12_testes_confirmatorios(resultado):
    """8 pares de tempo + 4 de p99, exatamente o que o contrato conta."""
    r, _ = resultado
    t = r["testes"]
    assert len(t) == 12
    assert (t["metrica"] == "exec_ms").sum() == 8
    assert (t["metrica"] == "lat_p99_ms").sum() == 4
    assert t["k_familia"].unique().tolist() == [12]
    assert t["correcao"].unique().tolist() == ["holm"]


def test_recupera_todas_as_razoes_injetadas(resultado):
    """O IC de cada par tem de conter o efeito que foi plantado."""
    r, _ = resultado
    t = r["testes"]
    esperado = {("exec_ms", b, h): v for (b, h), v in gs.EFEITO_EXEC.items()}
    esperado |= {("lat_p99_ms", b, h): v for (b, h), v in gs.EFEITO_P99.items()}
    assert len(esperado) == 12

    for linha in t.itertuples():
        alvo = esperado[(linha.metrica, linha.benchmark, linha.heap_mult)]
        assert linha.razao_ic_baixo <= alvo <= linha.razao_ic_alto, (
            f"{linha.metrica} {linha.benchmark} h={linha.heap_mult}: "
            f"injetado {alvo}, IC [{linha.razao_ic_baixo:.3f}; {linha.razao_ic_alto:.3f}]"
        )


def test_detecta_os_efeitos_grandes_depois_do_holm(resultado):
    """Os 4 pares de p99 (reducao de 25% a 35%) nao podem passar batido."""
    r, _ = resultado
    p99 = r["testes"][r["testes"]["metrica"] == "lat_p99_ms"]
    assert p99["significativo"].all()
    assert (p99["razao"] < 1).all()   # o ZGC reduz a cauda, como foi plantado


def test_a_regra_de_exclusao_tira_so_o_que_falhou(resultado):
    r, _ = resultado
    assert r["validos"] + r["falhas"] == r["linhas"]
    assert r["falhas"] >= 1
    assert set(r["descritiva"]["falhas_categorias"]) - {""} == {"oom:1"}
    assert r["descritiva"]["n_falhas"].sum() > 0   # a falha e contada, nao some


# Os motivos que o coletor do papel B realmente escreve (scripts/run_dacapo.py
# na branch lab05-henrique-b-issues): prosa livre, as vezes varios juntos.
MOTIVOS_DO_COLETOR = [
    ("OutOfMemoryError", "oom"),
    ("Java terminou com código 137; possível OOM, confirmar no daemon", "oom"),
    ("contêiner terminou com código 137; possível OOM, confirmar no daemon", "oom"),
    ("docker compose terminou com código 2", "erro_container"),
    ("java -version ausente na saída", "erro_container"),
    ("esperado OpenJDK 25, versão principal encontrada: 21", "erro_container"),
    ("log de GC indica G1, esperado ZGC", "erro_container"),
    ("esperados 4 aquecimentos numerados, encontrados [1, 2]", "validacao_benchmark"),
    ("linha DaCapo PASSED da iteração cronometrada ausente ou ambígua", "validacao_benchmark"),
    ("p99 simple ausente para workload de latência", "validacao_benchmark"),
]


@pytest.mark.parametrize("motivo,categoria", MOTIVOS_DO_COLETOR)
def test_classifica_os_motivos_que_o_coletor_do_b_escreve(motivo, categoria):
    """O contrato nao fixa vocabulario, e o coletor escreve texto livre.

    Se a analise exigisse quatro palavras exatas, ela quebraria no primeiro CSV
    real. Classificar mantem a regra do plano (exclui so por falha registrada)
    sem obrigar o papel B a empobrecer o que ele registra.
    """
    assert io_dados.categoria_de_falha(motivo) == categoria


def test_motivo_desconhecido_vira_outro_em_vez_de_quebrar(entrada):
    df = io_dados.carregar(entrada)
    df.loc[df.index[0], ["failed", "failure_reason"]] = [1, "aconteceu algo inedito"]
    validos, falhas = io_dados.aplicar_exclusao(df)
    assert "outro" in set(falhas["categoria_falha"])
    assert len(validos) + len(falhas) == len(df)


def test_falha_sem_motivo_e_recusada(entrada):
    """O contrato (secao 3) exige o motivo quando failed = 1."""
    df = io_dados.carregar(entrada)
    df.loc[df.index[0], ["failed", "failure_reason"]] = [1, ""]
    with pytest.raises(io_dados.DadosInvalidos, match="failure_reason vazio"):
        io_dados.aplicar_exclusao(df)


def test_csv_fora_do_contrato_para_a_analise(tmp_path):
    ruim = tmp_path / "ruim.csv"
    pd.DataFrame({"tempo": [1, 2], "coletor": ["G1", "ZGC"]}).to_csv(ruim, index=False)
    with pytest.raises(io_dados.DadosInvalidos):
        io_dados.carregar(ruim)


def test_rq2_enxerga_a_interacao_plantada(resultado):
    """Em 3 dos 4 benchmarks a razao muda com o heap; o modelo tem de ver isso."""
    from analysis import interacao
    r, _ = resultado
    rq2 = interacao.resumo_rq2(r["interacao"])
    assert rq2["ha_interacao"]
    assert rq2["razao_de_razoes"] < 1    # a vantagem do G1 encolhe no heap maior


def test_sem_efeito_nenhum_par_sobrevive_ao_holm(tmp_path):
    """Com razao 1,0 em tudo, 12 testes nao deveriam acusar nada."""
    caminho = tmp_path / "nulo.csv"
    gs.gerar(blocos=30, semente=42, sem_efeito=True).to_csv(caminho, index=False)
    df, _ = io_dados.aplicar_exclusao(io_dados.carregar(caminho, n=30))
    t = testes.confirmatorios(df, bootstrap=False)
    assert len(t) == 12
    assert not t["significativo"].any()


def test_trocar_a_entrada_por_outro_arquivo_funciona(tmp_path):
    """O contrato promete que basta trocar --entrada quando o dado real chegar."""
    outro = tmp_path / "full.csv"
    gs.gerar(blocos=12, semente=11).to_csv(outro, index=False)
    saida = tmp_path / "out"
    r = run.executar(outro, saida / "tabelas", saida / "figuras", n=12,
                     com_poder=False, bootstrap=False)
    assert r["linhas"] == 16 * 12
    assert len(r["testes"]) == 12
    assert r["testes"]["k_familia"].unique().tolist() == [12]
    assert (saida / "tabelas" / "descritiva.csv").is_file()


def test_o_piloto_de_5_blocos_roda_sem_quebrar(tmp_path):
    """O contrato define o piloto como 5 blocos - abaixo do n minimo do teste.

    A S01-C3 vai rodar este mesmo pipeline nesse arquivo. Ele tem de produzir a
    descritiva e o CV (que e o que o piloto serve para decidir) e dizer, na
    tabela, que nenhum par tinha n suficiente - em vez de estourar.
    """
    piloto = tmp_path / "pilot.csv"
    gs.gerar(blocos=5, semente=11).to_csv(piloto, index=False)
    saida = tmp_path / "out"
    r = run.executar(piloto, saida / "tabelas", saida / "figuras", n=5,
                     com_poder=False, bootstrap=False)

    t = r["testes"]
    assert len(t) == 12
    assert (t["teste"] == "sem_poder").all()
    assert t["k_familia"].unique().tolist() == [0]
    assert COLUNAS_TESTES <= set(t.columns)       # o esquema nao muda
    assert not r["descritiva"].empty               # o CV, que e o objetivo do piloto
    assert (saida / "figuras" / "efeitos_ic.png").is_file()


def test_par_com_poucas_observacoes_sai_da_familia_do_holm(entrada):
    """n < 10 num grupo: o par vira 'sem_poder' e o k da familia cai."""
    df = io_dados.carregar(entrada)
    df, _ = io_dados.aplicar_exclusao(df)
    bench, heap = sorted(gs.BENCHMARKS)[0], gs.HEAPS[0]
    corte = (df["benchmark"] == bench) & (df["heap_mult"] == heap) & (df["gc"] == "ZGC")
    magro = pd.concat([df[~corte], df[corte].head(5)])
    t = testes.confirmatorios(magro, bootstrap=False)
    sem_poder = t[t["teste"] == "sem_poder"]
    assert len(sem_poder) == 1
    assert t["k_familia"].unique().tolist() == [11]
    assert sem_poder.iloc[0]["motivo"].startswith("n < 10")


def test_a_descritiva_traz_o_cv_de_cada_celula(resultado):
    r, _ = resultado
    d = r["descritiva"]
    assert {"n", "media", "mediana", "dp", "iqr", "minimo", "maximo", "cv",
            "media_geometrica", "n_falhas", "falhas_categorias"} <= set(d.columns)
    exec_ms = d[d["metrica"] == "exec_ms"]
    assert len(exec_ms) == 16                      # uma linha por celula
    assert exec_ms["cv"].between(0, 0.12).all()    # o gerador usa CV de 4%


# --- a regra de desempate (secao 5 do plano) ----------------------------------

def _par_em_desacordo():
    """Caso FIXO em que o Welch rejeita e o Mann-Whitney nao.

    Os dois grupos passam na tela de Shapiro, entao a arvore escolheria o Welch
    (p = 0,0486, significativo). O plano manda que, em desacordo, valha o
    Mann-Whitney (p = 0,0850, nao significativo). Sem a regra implementada, o
    pipeline declararia uma diferenca que o plano diz nao declarar.
    """
    rng = np.random.default_rng(17)
    g1 = rng.lognormal(0, 0.05, 30)
    zgc = rng.lognormal(np.log(1.03), 0.05, 30)
    return g1, zgc


def test_o_desempate_troca_o_teste_principal_pelo_mann_whitney():
    g1, zgc = _par_em_desacordo()
    linha = testes.comparar_par(g1, zgc, metrica="exec_ms", benchmark="cassandra",
                                heap=2.0, papel="confirmatoria", bootstrap=False)

    assert linha["normalidade_ok"] is True       # a tela escolheria o Welch
    assert linha["concordam"] is False
    assert linha["desempate_aplicado"] is True
    assert linha["teste"] == "mann_whitney"      # mas o desempate manda no MW
    assert linha["teste_sensibilidade"] == "welch"
    assert linha["p"] == pytest.approx(0.0850, abs=5e-4)
    assert linha["p_sensibilidade"] == pytest.approx(0.0486, abs=5e-4)
    assert linha["p"] > testes.ALFA              # o veredito muda de lado
    assert linha["efeito"] == "cliff_delta"      # e o efeito acompanha o teste
    assert linha["motivo"].startswith("desempate")


def test_sem_desacordo_o_desempate_nao_dispara():
    rng = np.random.default_rng(42)
    g1 = rng.lognormal(0, 0.04, 30)
    zgc = rng.lognormal(np.log(1.12), 0.04, 30)   # efeito grande: os dois rejeitam
    linha = testes.comparar_par(g1, zgc, metrica="exec_ms", benchmark="cassandra",
                                heap=2.0, papel="confirmatoria", bootstrap=False)
    assert linha["concordam"] is True
    assert linha["desempate_aplicado"] is False
    assert linha["teste"] == "welch"
    assert linha["efeito"] == "hedges_g"


def test_quando_a_normalidade_falha_nao_ha_o_que_desempatar():
    """Se a arvore ja escolheu o Mann-Whitney, o desempate e inofensivo."""
    rng = np.random.default_rng(3)
    g1 = np.concatenate([rng.lognormal(0, 0.03, 27), [3.0, 3.4, 4.1]])   # cauda forte
    zgc = rng.lognormal(np.log(1.05), 0.03, 30)
    linha = testes.comparar_par(g1, zgc, metrica="exec_ms", benchmark="cassandra",
                                heap=2.0, papel="confirmatoria", bootstrap=False)
    assert linha["normalidade_ok"] is False
    assert linha["teste"] == "mann_whitney"
    assert linha["desempate_aplicado"] is False


# --- a selecao da S01-B2 ------------------------------------------------------

def test_o_gerador_segue_a_selecao_do_benchmarks_json(tmp_path):
    """env/benchmarks.json e a decisao do papel B; o sintetico acompanha."""
    arquivo = tmp_path / "benchmarks.json"
    arquivo.write_text(json.dumps({
        "benchmarks": [
            {"name": "alfa", "role": "latency", "reference_min_heap_mb": 100},
            {"name": "beta", "role": "batch_candidate", "reference_min_heap_mb": 200},
        ],
        "heap_multipliers": [1.0, 8.0],
        "suite": {"iterations": 7},
        "container": {"cpus": 2},
    }), encoding="utf-8")

    benchmarks, heaps, ef_exec, ef_p99, cpus, iteracoes = gs._montar(gs._carregar_selecao(arquivo))
    assert sorted(benchmarks) == ["alfa", "beta"]
    assert benchmarks["alfa"]["tipo"] == "latencia" and benchmarks["beta"]["tipo"] == "vazao"
    assert benchmarks["beta"]["p99_g1_ms"] is None
    assert heaps == (1.0, 8.0) and cpus == 2 and iteracoes == 7
    assert len(ef_exec) == 4 and len(ef_p99) == 2


def test_a_selecao_da_s01_b2_mantem_os_12_testes_confirmatorios():
    """A contagem do contrato tinha de ser reconferida depois da S01-B2."""
    de_latencia = [b for b, i in gs.BENCHMARKS.items() if i["tipo"] == "latencia"]
    assert len(gs.BENCHMARKS) == 4
    assert len(de_latencia) == 2
    assert len(gs.HEAPS) == 2
    assert len(gs.EFEITO_EXEC) + len(gs.EFEITO_P99) == 12
