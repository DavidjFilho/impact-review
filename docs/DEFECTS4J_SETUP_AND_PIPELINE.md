# ImpactReview: Guia de Setup e Pipeline do Dataset Defects4J

Este documento descreve o procedimento completo e reproduzível para configurar o **Defects4J** em qualquer computador e executar a preparação automatizada e a validação estrutural (*dry-run*) dos casos reais utilizados no **ImpactReview**.

> [!NOTE]
> Este guia complementa o [PROJECT_GUIDE.md](PROJECT_GUIDE.md) (visão geral do experimento C1 vs. C2) e o [CIA_STATIC_ANALYSIS.md](CIA_STATIC_ANALYSIS.md) (funcionamento interno da análise estática de impacto).

---

## Sumário

1. [Por que Defects4J e qual escopo é coberto aqui](#1-por-que-defects4j-e-qual-escopo-é-coberto-aqui)
2. [Artefatos estáticos vs. instalação completa do Defects4J](#2-artefatos-estáticos-vs-instalação-completa-do-defects4j)
3. [Pré-requisitos do ambiente](#3-pré-requisitos-do-ambiente)
4. [Passo a passo: baixar repositórios e preparar o ambiente](#4-passo-a-passo-baixar-repositórios-e-preparar-o-ambiente)
5. [Como o Defects4J funciona neste projeto](#5-como-o-defects4j-funciona-neste-projeto)
6. [Uso dos scripts automatizados](#6-uso-dos-scripts-automatizados)
7. [Artefatos e manifestos gerados](#7-artefatos-e-manifestos-gerados)
8. [Resultados Consolidados nos 4 Projetos e Dataset Oficial (50 Casos)](#8-resultados-consolidados-nos-4-projetos-e-dataset-oficial-50-casos)
9. [Expandindo para outros projetos do Defects4J](#9-expandindo-para-outros-projetos-do-defects4j)
10. [Cuidados metodológicos](#10-cuidados-metodológicos)

---

## 1. Por que Defects4J e qual escopo é coberto aqui

Na fase inicial do ImpactReview, utilizou-se um conjunto de 20 patches sintéticos gerados por LLM sobre o Joda-Time. Essa estratégia apresentou limitações (falhas simples demais, frequentemente identificáveis apenas pelo diff, com efeito teto e oráculos artificiais).

Para elevar o realismo do experimento, o dataset passou a ser fundamentado em **falhas reais catalogadas no Defects4J**:

- **Repositório upstream:** `https://github.com/rjust/defects4j`
- **Fork utilizado neste projeto:** `https://github.com/Brunonaive03/defects4j`
- **Revisão Git de referência registrada:** `8c16da8230843cdc918eaf4ddb449637f02b83c6`

O experimento principal cobre **4 projetos Java** (`JacksonCore`, `Time`, `Csv` e `Gson`), partindo de **86 bugs ativos** até a amostra oficial fixada de **50 defeitos reais elegíveis** (`JacksonCore`: 19, `Time`: 14, `Csv`: 10, `Gson`: 7; `seed = 42`), conforme detalhado na Seção 8. Os resultados das revisões (`gpt-oss:120b`) e da avaliação (`Gemini 3.1 Pro`) estão consolidados em [DEFECTS4J_RESULTS.md](DEFECTS4J_RESULTS.md).

---

## 2. Artefatos estáticos vs. instalação completa do Defects4J

É essencial distinguir dois modos de uso do Defects4J:

| Aspecto | Uso dos artefatos do repositório *(este guia)* | Instalação completa do benchmark (`./init.sh`) |
|---|---|---|
| **Objetivo** | Preparar commits `fixed -> buggy`, rodar o ImpactReview (CIA) e inspecionar metadados/testes de referência | Compilar versões históricas dos projetos-alvo e executar funcionalmente os `trigger_tests` |
| **Precisa rodar `./init.sh`?** | **Não** | Sim (baixa repositórios bare, bibliotecas externas e ferramentas) |
| **Versão do Java exigida** | **Java 17+** (requisito do ImpactReview) | **Java 11** (requisito oficial do Defects4J) |
| **Artefatos utilizados** | `active-bugs.csv`, `patches/<id>.src.patch`, `trigger_tests/` | Todo o framework Perl/Ant do Defects4J |

> [!IMPORTANT]
> Um *dry-run* bem-sucedido comprova que o pipeline estrutural do ImpactReview conseguiu processar o caso, mas **não comprova** que o defeito foi reproduzido funcionalmente via execução de testes. A reprodução funcional exige a instalação completa do Defects4J em ambiente compatível com Java 11.

---

## 3. Pré-requisitos do ambiente

Para reproduzir este pipeline em um computador novo:

- **Git** (`>= 2.30`)
- **Java JDK 17 ou superior** (validado também com OpenJDK 21, pois o `pom.xml` fixa `<maven.compiler.release>17</maven.compiler.release>`)
- **Apache Maven 3.9+**
- **Python 3.10+** (os scripts utilizam apenas a biblioteca padrão do Python — não requer `pip install`)

Verificação rápida no terminal:

```bash
git --version
java -version
mvn -version
python3 --version
```

---

## 4. Passo a passo: baixar repositórios e preparar o ambiente

Os diretórios `data/` e `output/` são ignorados pelo Git (`.gitignore`), portanto precisam ser populados localmente em cada nova máquina.

### 4.1. Clonar o ImpactReview e compilar o JAR

```bash
git clone <url-do-repositorio-impact-review> impact-review
cd impact-review
git checkout bruno/data-review
mvn clean package
```

Esse comando:
1. Executa a suíte de testes unitários (que é autocontida graças às fixtures em `src/test/resources/defects4j/Time/patches/`).
2. Gera o executável atualizado em `target/impact-review.jar`.

### 4.2. Clonar o fork do Defects4J em `data/defects4j`

```bash
git clone https://github.com/Brunonaive03/defects4j.git data/defects4j
```

Registre (ou confirme) a revisão utilizada para fins de reprodutibilidade:

```bash
git -C data/defects4j rev-parse HEAD
# Referência atual do projeto: 8c16da8230843cdc918eaf4ddb449637f02b83c6
```

*(Não é necessário executar `data/defects4j/init.sh` nesta etapa.)*

### 4.3. (Recomendado) Manter um clone local do Joda-Time em `data/joda-time`

Para evitar baixar o repositório do GitHub 26 vezes, clone o Joda-Time uma única vez em `data/joda-time`:

```bash
git clone https://github.com/JodaOrg/joda-time.git data/joda-time
```

O script `scripts/prepare-defects4j.py` detecta `data/joda-time` automaticamente e cria clones locais independentes (`git clone --local --no-checkout`), que são quase instantâneos e usam *hardlinks* nos packfiles em Linux. Se `data/joda-time` não existir, o script recorre automaticamente à URL do GitHub (`https://github.com/JodaOrg/joda-time.git`).

---

## 5. Como o Defects4J funciona neste projeto

### 5.1. Direção dos patches (`fixed -> buggy`)

Conforme confirmado no código-fonte oficial em `data/defects4j/framework/core/Project.pm` (sub-rotina `checkout_vid`), o Defects4J:
1. Faz checkout da revisão **corrigida (`revision.id.fixed`)**.
2. Aplica `framework/projects/<Projeto>/patches/<id>.src.patch` sobre essa revisão para obter a versão **defeituosa (`buggy`)**.

Portanto:

```text
Versão fixed (HEAD~1) + <id>.src.patch original = Versão buggy (HEAD)
```

No ImpactReview, isso modela um pull request que **introduz** o defeito (`--base HEAD~1 --head HEAD`), permitindo avaliar se o revisor (C1 ou C2) detecta a regressão introduzida. **Os patches originais nunca devem ser invertidos nem editados.**

### 5.2. Estruturas históricas de diretórios no `Time`

No Joda-Time, revisões mais antigas mantinham o código-fonte dentro de um subdiretório `JodaTime/`:

- **`Time-1` a `Time-20` (20 casos):** arquivos em `src/main/java/...` (coincide diretamente com o patch).
- **`Time-22` a `Time-27` (6 casos):** arquivos em `JodaTime/src/main/java/...` (além do módulo irmão `JodaTimeContrib/`), enquanto os patches continuam referenciando `src/main/java/...`.

No Defects4J (`framework/core/Project/Time.pm`, `_post_checkout`), isso é tratado movendo `JodaTime/*` para a raiz. No ImpactReview, para preservar o histórico Git intacto e os patches sem edição, o script `prepare-defects4j.py` detecta automaticamente o prefixo necessário via `git ls-files` + `git apply --directory=<prefix> --check`, aplicando `--directory=JodaTime` nos casos legados e registrando o prefixo no manifesto.

### 5.3. Por que clones locais independentes em vez de `git worktree`

O ImpactReview abre os repositórios via `Git.open(path.toFile())` (JGit `6.9.0`, em `GitRepository.java`), que possui limitações conhecidas com `git worktree`. Clones locais independentes (`git clone --local --no-checkout`) criam um diretório `.git/` padrão 100% compatível com o JGit, com custo mínimo de tempo e disco.

Além disso, nenhum arquivo extra (como manifestos) é gravado dentro de `data/defects4j-cases/Time-<id>/`, garantindo que `git status --porcelain` permaneça limpo (`git.isClean() == true`) durante a análise do ImpactReview.

---

## 6. Uso dos scripts automatizados

A automação é dividida em dois scripts independentes para facilitar execução, depuração e retomada:

```mermaid
flowchart LR
    A["data/defects4j<br/>(active-bugs.csv + patches)"] --> B["scripts/prepare-defects4j.py"]
    B --> C["data/defects4j-cases/Time-&lt;id&gt;<br/>+ manifest.json"]
    C --> D["scripts/validate-defects4j.py"]
    E["target/impact-review.jar"] --> D
    D --> F["output/defects4j/Time-&lt;id&gt;<br/>+ manifest.json + summary.md"]
```

### 6.1. Preparação dos casos (`scripts/prepare-defects4j.py`)

```bash
# Preparar um caso individual
python3 scripts/prepare-defects4j.py --bug 10

# Preparar vários casos específicos (aceita "10" ou "Time-10")
python3 scripts/prepare-defects4j.py --bug Time-10 --bug Time-24

# Preparar todos os 26 bugs ativos de active-bugs.csv
python3 scripts/prepare-defects4j.py --all

# Recriar explicitamente um caso já existente
python3 scripts/prepare-defects4j.py --bug 10 --force
```

**Comportamento seguro:** se um caso já existir e `--force` não for informado, o script valida que a árvore está limpa, que `HEAD~1` coincide com `revision.id.fixed` e que `HEAD` possui o commit de reintrodução; se válido, registra `already_prepared` sem modificar o diretório. Se houver inconsistência, reporta falha explícita sem sobrescrever nada.

### 6.2. Validação estrutural via dry-run (`scripts/validate-defects4j.py`)

```bash
# Validar casos específicos
python3 scripts/validate-defects4j.py --bug 10 --bug 24

# Validar todos os casos presentes no manifesto de preparação
python3 scripts/validate-defects4j.py --all
```

O script executa o ImpactReview com `--mode both --depth 1 --dry-run` (sem chamadas a LLMs), verifica a existência e integridade dos 8 artefatos esperados, captura todos os warnings do log e atualiza o manifesto consolidado e o resumo em Markdown.

---

## 7. Artefatos e manifestos gerados

```text
data/
├── defects4j/                        # Clone do fork Defects4J (ignorado pelo Git)
├── joda-time/                        # Clone base local do Joda-Time (opcional, acelerador)
└── defects4j-cases/
    ├── manifest.json                 # Manifesto de preparação (revisões, prefixos, status)
    ├── Time-1/                       # Repositório Git preparado (HEAD~1=fixed, HEAD=buggy)
    └── ...

output/
└── defects4j/
    ├── manifest.json                 # Manifesto consolidado estrutural (JSON)
    ├── summary.md                    # Tabela consolidada legível em Markdown
    └── Time-<id>/
        ├── diff.patch
        ├── changed-methods.json
        ├── call-graph.json
        ├── impacted-methods.json
        ├── impact-context.txt
        ├── prompt-c1.txt
        ├── prompt-c2.txt
        ├── report.md
        └── dry-run.log               # Log completo (stdout + stderr) com warnings
```

Cada entrada de `output/defects4j/manifest.json` registra:
- Identificador do caso, revisões (`revision_fixed`, `revision_buggy_upstream`, `base_commit`, `head_commit`), `report_id` e `report_url`.
- Caminho do patch original e `patch_directory_prefix` aplicado (`null` ou `"JodaTime"`).
- `source_roots` (`src/main/java`) efetivamente analisados pelo `JavaProjectAnalyzer`.
- Quantidade de arquivos Java modificados, métodos modificados (contagem e IDs canônicos), métodos indexados, arestas do call graph e chamadores recuperados (contagem, IDs e flag `impacted_limit_reached`).
- Arestas relevantes aos métodos modificados classificadas em `RESOLVED` vs. `HEURISTIC` (`relevant_edges_resolved`, `relevant_edges_heuristic` e lista detalhada).
- Presença, contagem, categorias e amostras de warnings (`has_warnings`, `warnings_count`, `warning_categories`, `warning_samples`).
- Status de preparação, status de dry-run e motivo de falha (quando houver).

---

## 8. Resultados Consolidados nos 4 Projetos e Dataset Oficial (50 Casos)

Além dos 26 bugs ativos iniciais de `Time`, o mesmo pipeline foi expandido para todos os demais projetos enxutos do Defects4J **100% compatíveis com `src/main/java`** (`Csv`, `Gson` e `JacksonCore`), totalizando **86 bugs reais** sobre a revisão `8c16da8230843cdc918eaf4ddb449637f02b83c6` do Defects4J.

### 8.1. Funil de elegibilidade (*a priori*) nos 4 projetos

| Projeto | Ecossistema / Domínio | Total Ativos | Dry-run OK | `changed = 0` | `changed ≥ 1`, `callers = 0` | Elegíveis (`callers ≥ 1`) | Teto (10) | Rel. `HEURISTIC` |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **`Time`** | Joda-Time (datas/horas) | 26 | 26 | 1 (`Time-11`) | 10 | **15** | 1 | 0 |
| **`Csv`** | Apache Commons (parser CSV) | 16 | 16 | 1 (`Csv-12`) | 4 | **11** | 0 | 0 |
| **`Gson`** | Google (serialização JSON) | 18 | 18 | 0 | 11 | **7** | 2 | 0 |
| **`JacksonCore`** | FasterXML (streaming JSON) | 26 | 26 | 1 (`JacksonCore-13`) | 6 | **19** | 0 | 0 |
| **TOTAL** | **4 projetos Java reais** | **86** | **86** | **3** | **31** | **52** | **3** | **0** |

- **100% das arestas relevantes nos 86 casos foram `RESOLVED`** (`0` arestas heurísticas relevantes).
- Nos 6 casos legados de `Time` (`Time-22` a `Time-27`), a varredura recursiva inclui `JodaTimeContrib/hibernate/src/main/java`, gerando ~86 warnings por caso devido às dependências externas do Hibernate (registrados explicitamente em `source_roots` e `warning_categories`).

### 8.2. Fixação da amostra oficial de 50 casos (`seed = 42`)

Para compor uma amostra final redonda e sem viés de seleção (*cherry-picking*), o script `scripts/build-defects4j-dataset.py` remove **2 casos aleatoriamente** dentre os 52 elegíveis utilizando semente fixa (`random.Random(42)`):

```bash
python3 scripts/build-defects4j-dataset.py --sample-size 50 --seed 42
```

- **Casos excluídos aleatoriamente (`seed = 42`):** `Csv-11` e `Time-8`.
- **Amostra oficial fixada (`n = 50`):** `JacksonCore` (19), `Time` (14), `Csv` (10), `Gson` (7).
- **Artefatos gerados em `output/defects4j-experiment/`:**
  - `dataset-50.json` e `dataset-50.md`: manifesto oficial com o funil completo e a tabela agrupada por estrato.
  - `oracles/<case_id>.json`: **50 oráculos objetivos** contendo apenas evidências verificáveis do Defects4J (`trigger_tests` com exceção/mensagem/stack trace, mensagem do commit `fixed`, `report_url`, patch original e métodos modificados/chamadores), sem geração sintética por LLM.

### 8.3. Estratificação principal: Densidade de Chamadores (`caller_density`)

Diferentemente do piloto sintético (que usava categorias artificiais específicas do Joda-Time, como `TIMEZONE_FALLBACK`), o dataset real de 50 casos adota como **estratificação principal** uma métrica estrutural **100% objetiva, independente de domínio e diretamente ligada à variável independente do experimento (o CIA)**: a **Densidade de Chamadores (*fan-in* estrutural recuperado em profundidade 1)**.

| Estrato (`caller_density`) | Faixa de Chamadores | Casos (`n = 50`) | % | Distribuição (`Time` / `Csv` / `Gson` / `JacksonCore`) | Papel na análise experimental |
|---|---|---:|---:|---|---|
| **`low` (Baixa)** | `1` chamador | **18** | 36,0% | `5 / 6 / 2 / 5` | **Contexto focalizado:** C2 recebe exatamente 1 chamador direto; testa se um único ponto de uso concreto já reduz a miopia do diff sem risco de ruído. |
| **`medium` (Média)** | `2` a `5` chamadores | **21** | 42,0% | `5 / 4 / 3 / 9` | **Contexto moderado:** múltiplos consumidores reais exibem o contrato esperado sob diferentes usos, mantendo o prompt enxuto. |
| **`high` (Alta)** | `6` a `10` chamadores *(teto global)* | **11** | 22,0% | `4 / 0 / 2 / 5` | **Alto *fan-in* / possível saturação:** testa se grande volume de chamadores amplia a detecção de impactos ou introduz ruído/diluição de atenção no prompt de C2. |

**Por que essa estratificação é cientificamente forte:**
1. **Zero subjetividade:** cada caso é classificado automaticamente pelo número exato de chamadores em `impacted-methods.json` antes de qualquer chamada a LLM.
2. **Testa uma hipótese secundária diretamente relevante para CIA + LLM:** permite verificar se o ganho $\Delta = C2 - C1$ é constante entre estratos ou se existe um "ponto ótimo" de densidade de contexto (por exemplo, ganho maior em `low`/`medium` vs. saturação ou dispersão em `high`).
3. **Estratificações secundárias complementares** também ficam registradas em cada oráculo para análises exploratórias: projeto/domínio (`Time`, `Csv`, `Gson`, `JacksonCore`), tipo de alteração no diff (`mixed`: 33 vs. `deletion_only`: 17), escopo de arquivos (`single_file`: 42 vs. `multi_file`: 8) e sintoma no `trigger_test`.

---

## 9. Expandindo para outros projetos do Defects4J

Os dois scripts já aceitam `--project` e `--source-repo`, permitindo preparar outros projetos Java do Defects4J (como `Lang`, `Cli`, `Chart`, `Codec`, etc.) sem alterar o código:

```bash
# Exemplo hipotético para Apache Commons Lang
python3 scripts/prepare-defects4j.py \
  --project Lang \
  --source-repo https://github.com/apache/commons-lang.git \
  --cases-dir data/defects4j-cases-lang \
  --all

python3 scripts/validate-defects4j.py \
  --project Lang \
  --prep-manifest data/defects4j-cases-lang/manifest.json \
  --output-dir output/defects4j-lang \
  --all
```

*(Antes de expandir para outro projeto, inspecione sempre `data/defects4j/framework/core/Project/<Projeto>.pm` para verificar eventuais particularidades de layout histórico ou patches auxiliares.)*

---

## 10. Cuidados metodológicos

- **Sem contaminação experimental:** não modifique patches originais, não selecione casos com base no desempenho observado de C1 ou C2 e não ajuste `--depth` por caso individual.
- **Transparência de falhas e limitações:** casos com `0` métodos mapeados (`Time-11`, `Csv-12`, `JacksonCore-13`) ou `0` chamadores permanecem registrados nos manifestos e documentados, nunca descartados silenciosamente.
- **Dependência parcial dos oráculos atuais em relação ao CIA:** os oráculos gerados em `output/defects4j-experiment/oracles/` combinam evidências do Defects4J (`trigger_tests`, commit `fixed`, `report_url`) com `changed_method_ids` e `impacted_method_ids` extraídos pelo próprio CIA. Como trabalho futuro, recomenda-se construir **oráculos independentes do CIA** e validar os defeitos funcionalmente com a instalação completa do Defects4J em Java 11.
- **Ameaças à validade:** a análise completa das ameaças à validade deste desenho experimental — incluindo juiz não cego e sem validação humana, oráculo parcialmente dependente do CIA, falha documentada do juiz em `Csv-3`, ausência de baseline com contexto alternativo, pull requests reconstruídos experimentalmente e execução única — está documentada na Seção 8 de [PROJECT_GUIDE.md](PROJECT_GUIDE.md#8-ameaças-à-validade-threats-to-validity).
