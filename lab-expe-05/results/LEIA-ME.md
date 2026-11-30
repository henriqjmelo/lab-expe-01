# ⚠️ O que está nesta pasta **não é resultado de coleta real**

Tudo em `results/tabelas/` e `results/figures/` foi gerado a partir de
`data/sintetico.csv`, que é um arquivo **inventado** por `scripts/gerar_sintetico.py`.

Os efeitos que aparecem aqui — "o ZGC levou 1,09× o tempo", "o p99 caiu 30 %" —
são os efeitos que **nós plantamos** no gerador para testar se a análise
consegue recuperá-los. Não são medição de nada.

**Nada daqui pode ser citado no relatório, nos slides ou no dashboard como
resultado do experimento.**

## Por que então está versionado

Porque o contrato (`docs/00-contrato.md`, §7) diz que ninguém trava ninguém: o
dashboard (S03-A1) e o `make all` (S03-B1) precisam de arquivos com os nomes e
as colunas certos para serem construídos, e esses arquivos só existiriam depois
da coleta. Com o sintético, A e B começam hoje.

## Quando isso deixa de ser sintético

Quando `data/pilot.csv` (S01-B3) e depois `data/processed/clean.csv` com a tag
`data-v1` (S02-B2) existirem, basta rodar:

```bash
./.venv/bin/python analysis/run.py --entrada data/processed/clean.csv --n 30
```

O pipeline **sobrescreve** todos os arquivos desta pasta, e este aviso sai junto
com o commit que trouxer o dado real.

## Como saber, olhando um arquivo, se ele é sintético

A coluna `host` de `data/sintetico.csv` é literalmente `sintetico`, e o
`image_digest` é `sha256:000…0`. Dado real traz o hostname da máquina de coleta
e o digest de verdade da imagem Temurin.
