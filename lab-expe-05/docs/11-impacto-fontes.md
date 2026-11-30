# Números públicos de impacto: fontes, datas e o que não foi encontrado

> **Para que serve.** O cálculo de impacto (S03-C2) traduz o resultado do experimento para o mundo real: "o ZGC custou r× mais CPU; numa frota de N instâncias isso dá X dólares por ano". Esse cálculo só vale se cada número que entra nele vier de uma fonte pública, verificável e datada. Este documento é a lista desses números.
>
> **Regra deste arquivo:** nada entra sem URL, data e publicador. Quando o número não existe, ele vai para a §6 — **o que não foi encontrado** — e o cálculo tem de viver sem ele.

**Data de acesso de tudo abaixo: 30/11/2026.**

---

## 1. Como ler a coluna "confiança"

| Nível | Critério |
| :--- | :--- |
| **Alta** | Preço de tabela ou medição publicada pelo próprio operador do serviço, com data de publicação legível por máquina |
| **Média** | Telemetria de um fornecedor sobre a sua própria base de clientes: é medição real, mas de uma amostra que não representa o mundo |
| **Baixa** | Survey, principalmente quando patrocinado por quem vende o produto pesquisado, ou índice que mede outra coisa (popularidade, não uso) |

A coluna **"tipo"** importa tanto quanto o valor. `43% dos clientes do New Relic` não é `43% das aplicações Java do mundo`, e um índice de popularidade não é medida de uso. O cálculo de impacto precisa dessa distinção para não exagerar.

---

## 2. Preços de computação (entram direto na conta)

Todos da **API pública de preços da AWS**, que é a fonte que a própria calculadora da AWS consome. Tem data de publicação no próprio arquivo, o que resolve o problema de citar preço.

### 2.1 Preço por vCPU-hora e por GB-hora — AWS Fargate, us-east-1

Esta é a unidade que o cálculo quer: a AWS cobra o Fargate **separando CPU de memória**, que é exatamente a separação que o nosso experimento mede (`cpu_s` e `rss_peak_mb`).

| Grandeza | Valor (USD) | Unidade | URL | Data | Publicador | Tipo | Confiança |
| :--- | ---: | :--- | :--- | :--- | :--- | :--- | :--- |
| Fargate Linux/x86 — vCPU | **0,04048** | por vCPU-hora | [Price List API, AmazonECS, us-east-1](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonECS/current/us-east-1/index.json) | publicado 25/11/2026 15:02:50 UTC | Amazon Web Services | preço de tabela | Alta |
| Fargate Linux/x86 — memória | **0,004445** | por GB-hora | idem | idem | AWS | preço de tabela | Alta |
| Fargate Linux/**ARM** — vCPU | **0,03238** | por vCPU-hora | idem | idem | AWS | preço de tabela | Alta |
| Fargate Linux/**ARM** — memória | **0,00356** | por GB-hora | idem | idem | AWS | preço de tabela | Alta |
| Fargate — armazenamento efêmero | 0,000111 | por GB-hora | idem | idem | AWS | preço de tabela | Alta |

> **Usar a linha ARM.** O ambiente de coleta da S01-B1 fixa `platform: linux/arm64/v8` (`env/benchmarks.json`). Citar o preço x86 num experimento rodado em ARM seria trocar a base da conta: o vCPU ARM é **20 % mais barato** (0,03238 contra 0,04048), e isso muda o resultado em dólares sem mudar nada no experimento.

### 2.2 Preço por instância — AWS EC2 On-Demand, Linux, us-east-1

Serve para o cenário "frota de VMs" em vez de "contêineres", e para checar se o preço do Fargate é da mesma ordem.

| Instância | USD/hora | vCPU | Memória | USD por vCPU-hora (derivado) |
| :--- | ---: | ---: | :--- | ---: |
| `m7g.xlarge` (Graviton3) | 0,1632 | 4 | 16 GiB | 0,0408 |
| `m7g.2xlarge` (Graviton3) | 0,3264 | 8 | 32 GiB | 0,0408 |
| `m8g.xlarge` (Graviton4) | 0,1795 | 4 | 16 GiB | 0,0449 |
| `c7g.xlarge` (Graviton3) | 0,1450 | 4 | 8 GiB | 0,0363 |
| `m7i.xlarge` (Intel) | 0,2016 | 4 | 16 GiB | 0,0504 |

URL: [mapa de preços on-demand da AWS, us-east-1, Linux](https://b0.p.awsstatic.com/pricing/2.0/meteredUnitMaps/ec2/USD/current/ec2-ondemand-without-sec-sel/US%20East%20(N.%20Virginia)/Linux/index.json) — campo `hawkFilePublicationDate`: **24/11/2026 23:14:17 UTC**. Publicador: AWS. Tipo: preço de tabela. Confiança: alta.

A coluna "USD por vCPU-hora" é **derivada por nós** (preço ÷ vCPU) e atribui todo o custo da instância à CPU, o que ignora a memória. Ela serve para comparação de ordem de grandeza, não para a conta final — a conta final usa o Fargate, que separa as duas coisas na origem.

---

## 3. Quanto Java existe (o multiplicador do impacto)

| Grandeza | Valor | URL | Data | Publicador | Tipo | Confiança |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Java usa `exec_ms` em "centenas de milhares de aplicações" monitoradas | "hundreds of thousands of applications reporting to New Relic" | [New Relic, 2024 State of the Java Ecosystem](https://newrelic.com/resources/report/2024-state-of-the-java-ecosystem) | dados coletados em 2024 | New Relic | telemetria | Média |
| Organizações em que **mais de 50 % das aplicações** são Java ou rodam na JVM | ~70 % dos respondentes | [Azul, 2025 State of Java Survey](https://www.azul.com/blog/2025-state-of-java-survey-confirms-majority-of-enterprise-apps-are-built-on-java-2/) | divulgado em [28/01/2025](https://www.businesswire.com/news/home/20250128807209/en/) | Azul (**fornecedor**) | survey | Baixa |
| Organizações em que cargas Java são **mais de 50 % do custo de computação em nuvem** | ~2 em cada 3 respondentes | [Azul, 2025](https://www.azul.com/blog/2025-state-of-java-survey-confirms-majority-of-enterprise-apps-are-built-on-java/) | 28/01/2025 | Azul (**fornecedor**) | survey | Baixa |
| Capacidade de nuvem ociosa acima de 20 % | 71 % dos respondentes | [Azul, 2025](https://www.azul.com/blog/2025-state-of-java-survey-confirms-majority-of-enterprise-apps-are-built-on-java/) | 28/01/2025 | Azul (**fornecedor**) | survey | Baixa |
| Posição do Java em índice de popularidade | 3º lugar, rating 8,89 % (+0,34 p.p.) | [TIOBE Index](https://www.tiobe.com/tiobe-index/) | índice de novembro de 2026 | TIOBE | índice de popularidade | Baixa |

> **A linha do custo de nuvem é a ponte do cálculo**, e é a de pior procedência: survey, de fornecedor, com amostra de empresas que já usam Java. Ela entra no relatório **rotulada como hipótese**, nunca como fato. Sem ela o cálculo ainda funciona — só não consegue dizer "isso é X % da sua fatura", e fica em "isso é X dólares por instância-ano".

---

## 4. Qual coletor de lixo as aplicações usam

Esta é a seção que mais importa para o nosso experimento, e é a mais pobre.

| Grandeza | Valor | URL | Data | Publicador | Tipo | Confiança |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **G1** | **43 % dos clientes** | [New Relic 2024](https://newrelic.com/resources/report/2024-state-of-the-java-ecosystem) | dados de 2024 | New Relic | telemetria | Média |
| **Serial** | **37 %** ("second most popular GC") | idem | dados de 2024 | New Relic | telemetria | Média |
| G1, entre quem usa Java 11 ou mais novo | 65 % dos clientes | [New Relic 2023](https://newrelic.com/resources/report/2023-state-of-the-java-ecosystem) | dados de janeiro de 2023 | New Relic | telemetria | Média |
| **ZGC** | **não publicado** — ver §6 | — | — | — | — | — |

Trecho literal do relatório de 2024, para não haver dúvida sobre a unidade:

> "Being the default collector might explain why 43% of **customers** are using it" — e, logo depois, "The second most popular GC is Serial (37%)".

Note o `customers`: é **cliente**, não aplicação. No mesmo relatório a metodologia fala em aplicações. A própria New Relic mistura as duas palavras, então o relatório tem de citar como "clientes/aplicações reportando ao New Relic, conforme o texto" e não converter um no outro.

**Serial em 37 % é um achado desconfortável e relevante.** O segundo coletor mais usado não é um coletor de baixa pausa: é o mais simples que existe, típico de contêiner com uma CPU só. Isso enfraquece a premissa de que a escolha entre G1 e ZGC seja uma decisão corrente na maioria do parque, e precisa aparecer nas conclusões (S03-A2).

---

## 5. Versões do Java em produção (contexto do JDK 25)

| Grandeza | Valor | URL | Data | Publicador | Tipo | Confiança |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Java 17 em produção | 35 % das aplicações | [New Relic 2024](https://newrelic.com/resources/report/2024-state-of-the-java-ecosystem) | dados de 2024 | New Relic | telemetria | Média |
| Java 21, seis meses após o lançamento | 1,4 % das aplicações | idem | dados de 2024 | New Relic | telemetria | Média |
| Versões não-LTS | menos de 2 % das aplicações | idem | dados de 2024 | New Relic | telemetria | Média |
| Java 11 em produção | mais de 56 % das aplicações | [New Relic 2023](https://newrelic.com/resources/report/2023-state-of-the-java-ecosystem) | janeiro de 2023 | New Relic | telemetria | Média |
| Java 8 em produção | cerca de 33 % das aplicações | idem | janeiro de 2023 | New Relic | telemetria | Média |
| Fornecedores de JDK (2024) | Oracle 21 %, Amazon 18 %, Eclipse Adoptium 18 % | [New Relic 2024](https://newrelic.com/resources/report/2024-state-of-the-java-ecosystem) | dados de 2024 | New Relic | telemetria | Média |
| Empresas considerando sair do Oracle Java | 88 % dos respondentes | [Azul, 2025](https://www.businesswire.com/news/home/20250128807209/en/) | 28/01/2025 | Azul (**fornecedor**) | survey | Baixa |

Pergunta "Which Java versions do you use regularly?" (múltipla escolha, **respondentes**, não aplicações) — [JetBrains, The State of Java 2025](https://lp.jetbrains.com/the-state-of-java-2025/), mais de 5.000 desenvolvedores:

| Versão | 2023 | 2024 | 2025 |
| :--- | ---: | ---: | ---: |
| Java 24 | – | – | 14 % |
| Java 21 | – | 28 % | **40 %** |
| Java 17 | 45 % | 46 % | **39 %** |
| Java 11 | 38 % | 25 % | 17 % |
| Java 8 | 50 % | 44 % | **31 %** |

Confiança média: a tabela é da própria JetBrains, mas mede desenvolvedores que responderam a um survey de uma fabricante de IDE, e permite marcar várias versões — por isso as colunas somam bem mais que 100 % e **não** são fatia de mercado.

> **O que isso diz do nosso estudo.** Nenhuma fonte mostra o JDK 25 em produção: ele é recente demais. O experimento compara coletores **na versão que vai chegar**, não na que domina hoje. Isso é limitação de validade externa e precisa estar dito assim no relatório — é honesto e é defensável, porque a pergunta é sobre a escolha que um operador vai fazer, não sobre a que ele já fez.

---

## 6. O que NÃO foi possível encontrar

Esta seção existe porque o cálculo de impacto não pode inventar. Cada linha aqui é um número que seria útil e que **não vamos usar**.

| O que falta | Onde procurei | Por que não achei |
| :--- | :--- | :--- |
| **Fatia de aplicações que usam ZGC** | New Relic 2024, New Relic 2023, JetBrains 2025 | O relatório de 2024 **não menciona ZGC nenhuma vez**. O de 2023 diz que ZGC e Shenandoah têm "negligible uptake", sem número. A JetBrains não pergunta sobre coletor. |
| Fatia de aplicações com G1 **no JDK 21 ou mais novo** | New Relic 2024 | O número existe só dentro de uma imagem de gráfico ("Garbage collectors used by Java LTS version"), não no texto. |
| Preço por vCPU-hora e GB-hora no **GCP** | `cloud.google.com/compute/all-pricing`, `cloud.google.com/products/compute/pricing` | As duas páginas montam a tabela por JavaScript; o conteúdo lido não traz nenhum valor. Não usei agregador de terceiros. |
| Preço por hora no **Azure** | `azure.microsoft.com/.../virtual-machines/linux/` | A seção "Pricing table" existe, mas os valores vêm da calculadora, carregada dinamicamente. |
| Distribuição de **fornecedores de JDK** na JetBrains | State of Java 2025 | A página não traz essa pergunta. |
| Número **exato** de aplicações na amostra do New Relic | Metodologia do relatório de 2024 | Diz apenas "hundreds of thousands of applications". |
| **Data de publicação** explícita dos relatórios do New Relic e da JetBrains | as próprias páginas | Nenhuma das três publica a data no conteúdo. O PDF de 2024 tem `2024-05-29` no nome do arquivo, o que **não** é a mesma coisa; registrei como "dados coletados em 2024". |

### Uma divergência que vale registrar

A fatia do Oracle em 2023 aparece como **28 %** na página do relatório de 2023 e como **29 %** na página de 2024, que retroage o mesmo ano. É pouca coisa, mas é a mesma empresa publicando dois valores para o mesmo ano, e serve de lembrete da precisão real desses números: eles são da ordem certa, não exatos.

### O limite que isso impõe ao cálculo

Sem a fatia de ZGC, **não dá para dizer quantas aplicações no mundo seriam afetadas** por uma troca de coletor. O cálculo de impacto (S03-C2) tem de ser construído **por instância** e depois multiplicado por tamanhos de frota **rotulados como hipótese** — nunca por uma estimativa de parque instalado, porque esse número não existe em fonte pública.

---

## 7. Como estes números entram no cálculo (S03-C2)

| Entrada | De onde vem |
| :--- | :--- |
| Razão de CPU ZGC/G1 e o IC 95 % | `results/tabelas/testes.csv` (S02-C2) — nosso, não público |
| RSS extra em MB | `results/tabelas/exploratorias.csv` (S02-C3) — nosso |
| Preço de vCPU-hora | §2.1, linha **ARM**: 0,03238 USD |
| Preço de GB-hora | §2.1, linha **ARM**: 0,00356 USD |
| Tamanho de frota | **hipótese rotulada**, 3 níveis — não há fonte |
| SLO de latência | **hipótese rotulada** — não há fonte |

Dos seis insumos, **dois são medição nossa, dois são preço de tabela com data, e dois são hipótese declarada**. Nenhum é estimativa disfarçada de fato. É isso que o §5 do enunciado pede quando fala em "deixar claro o que não é possível afirmar".

---

## 8. Perguntas que o professor pode fazer

**"Por que o preço do Fargate e não o do EC2?"**
Porque o Fargate é cobrado separando vCPU-hora de GB-hora, e o experimento mede CPU e memória separadamente (`cpu_s` e `rss_peak_mb`). No EC2 o preço vem casado numa instância, e dividir pelo número de vCPUs atribuiria à CPU um custo que é, em parte, da memória. O EC2 está na §2.2 só como conferência de ordem de grandeza.

**"Vocês usaram o preço de ARM ou de x86?"**
ARM, porque o ambiente de coleta é `linux/arm64/v8`. A diferença não é cosmética: o vCPU ARM custa 20 % menos, então usar o preço x86 inflaria o impacto em dólares sem nenhuma mudança no experimento.

**"Quantas aplicações no mundo usam ZGC?"**
Não sabemos, e nenhuma fonte pública que encontramos publica isso — o relatório do New Relic de 2024 não menciona ZGC uma vez sequer. Por isso o cálculo de impacto é por instância, e a frota entra como hipótese rotulada, não como estimativa de parque instalado.

**"A Azul não é parte interessada?"**
É, e está marcado como fornecedor em todas as linhas. Os números dela entram só como contexto rotulado como hipótese; nenhuma conclusão do trabalho depende deles. A alternativa seria não ter nenhuma noção de quanto do custo de nuvem é Java, e achamos melhor ter o número com a ressalva do que não ter número.

**"O TIOBE prova que Java é muito usado?"**
Não. O TIOBE mede popularidade a partir de buscas, cursos e fornecedores, não uso em produção — a própria página diz isso. Ele entra como contexto, e a evidência de uso vem da telemetria do New Relic, que também não é o mundo inteiro: é a base de clientes de uma empresa de observabilidade.

---

## 9. Reprodutibilidade dos preços

Os dois arquivos de preço são JSON público e podem ser rebaixados a qualquer momento:

```bash
# vCPU-hora e GB-hora do Fargate (campo publicationDate no topo)
curl -s "https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonECS/current/us-east-1/index.json" \
  | python3 -c "import json,sys; d=json.load(sys.stdin); print(d['publicationDate'])"
```

```bash
# preço por instância do EC2 (vem comprimido com gzip; campo hawkFilePublicationDate)
curl -s "https://b0.p.awsstatic.com/pricing/2.0/meteredUnitMaps/ec2/USD/current/ec2-ondemand-without-sec-sel/US%20East%20(N.%20Virginia)/Linux/index.json" \
  | gunzip | python3 -c "import json,sys; print(json.load(sys.stdin)['manifest']['hawkFilePublicationDate'])"
```

Se o preço tiver mudado quando o relatório for escrito, o número deste documento é atualizado por PR e a data de acesso muda junto. **Preço sem data não vale.**
