# ImpactReview

Protótipo acadêmico em Java 17 que investiga **o impacto do contexto estrutural na revisão de código por LLMs**, integrando **Change Impact Analysis (CIA)** à revisão automatizada para comparar a condição **C1 (Diff-Only)** com a condição **C2 (Diff + CIA)**.

> **Pergunta de pesquisa (RQ1):** *Como a inclusão de contexto estrutural influencia a qualidade das revisões de código realizadas por LLMs?*  
> **Hipótese:** *O contexto estrutural favorece especialmente a compreensão de impactos interprocedurais.*

> 📖 **Documentação técnica, resultados e estudos de caso em `docs/`:**
> - **Metodologia, Protocolo Avaliacional e Ameaças à Validade:** [docs/PROJECT_GUIDE.md](docs/PROJECT_GUIDE.md)
> - **Resultados Detalhados do Experimento Defects4J (`n = 50`):** [docs/DEFECTS4J_RESULTS.md](docs/DEFECTS4J_RESULTS.md)
> - **12 Estudos de Caso Completos (3 por projeto, com diffs, CIA, prompts e julgamentos):** [docs/examples/README.md](docs/examples/README.md)
> - **Setup e Pipeline do Dataset Defects4J:** [docs/DEFECTS4J_SETUP_AND_PIPELINE.md](docs/DEFECTS4J_SETUP_AND_PIPELINE.md)
> - **Análise Estática de Impacto (CIA) Explicada:** [docs/CIA_STATIC_ANALYSIS.md](docs/CIA_STATIC_ANALYSIS.md)

---

## 1. Pré-requisitos

- **Java JDK 17** ou superior;
- **Apache Maven 3.9** ou superior;
- **Git** configurado no PATH do sistema;
- **PowerShell** (Windows) ou Bash (Linux/macOS).

---

## 2. Instalação e Compilação

Clone o repositório e compile o projeto com o Maven:

```bash
mvn clean package
```

O artefato executável autônomo será gerado em `target/impact-review.jar`.

Para rodar a suíte de testes unitários:

```bash
mvn test
```

---

## 3. Configuração de Ambiente (`.env`)

Copie o arquivo de exemplo `.env.example` para `.env` na raiz do projeto:

```bash
cp .env.example .env
```

Configure as variáveis no arquivo `.env`:

```env
# 1. Provedor Ollama Cloud (Revisão de Código C1 vs C2)
LLM_BASE_URL=https://ollama.com/v1
LLM_API_KEY=seu_token_ollama_cloud_aqui

# Modelo Revisor (Revisão de Código C1 vs C2 — usado no experimento: gpt-oss:120b)
REVIEWER_MODEL=gpt-oss:120b

# 2. Avaliação Estruturada: LLM-as-a-Judge (Google AI Studio)
GEMINI_API_KEY=seu_token_gemini_aqui
JUDGE_MODEL=gemini-3.1-pro-preview
```

---

## 4. Guia Rápido de Execução

### 4.1 Experimento Principal com Defects4J (`n = 50`, Fluxo Atual)

O experimento principal utiliza **50 defeitos reais** catalogados no **Defects4J**, distribuídos em quatro projetos Java (`JacksonCore`: 19, `Time`: 14, `Csv`: 10, `Gson`: 7), selecionados segundo critérios *a priori* de elegibilidade (≥ 1 método alterado identificado e ≥ 1 chamador recuperado pelo CIA em `depth = 1`, até 10 métodos).

```bash
# 1. Clonar o fork do Defects4J (ignorado pelo Git)
git clone https://github.com/Brunonaive03/defects4j.git data/defects4j

# 2. Preparar e validar estruturalmente os casos (exemplo para Time; usar --project para Csv, Gson e JacksonCore)
python3 scripts/prepare-defects4j.py --all
python3 scripts/validate-defects4j.py --all

# 3. Fixar amostra oficial de 50 casos (seed=42) estratificados por densidade de chamadores e gerar oráculos
python3 scripts/build-defects4j-dataset.py --sample-size 50 --seed 42

# 4. Executar as revisões C1 (Diff-Only) vs C2 (Diff + CIA) com gpt-oss:120b (T = 0.1)
python3 scripts/run-defects4j-review.py

# 5. Avaliar individualmente (pointwise) com LLM-as-a-Judge (Gemini 3.1 Pro, T = 0.0)
python3 scripts/evaluate-reviews.py --benchmark-dir output/defects4j-experiment/runs/run-1
```

Os resultados consolidados (50 casos × 2 condições = 100 revisões, uma execução por caso e condição) estão documentados em [docs/DEFECTS4J_RESULTS.md](docs/DEFECTS4J_RESULTS.md), e o passo a passo completo de setup está em [docs/DEFECTS4J_SETUP_AND_PIPELINE.md](docs/DEFECTS4J_SETUP_AND_PIPELINE.md).

### 4.2 Executar Revisões de Código — Estudo Piloto Sintético (Fase 1 / Legado)

Os scripts [`scripts/run-review.ps1`](scripts/run-review.ps1) (Windows) e [`scripts/run-review.sh`](scripts/run-review.sh) (Linux/macOS) executam as revisões comparativas C1 vs C2 com o modelo revisor configurado (Ollama Qwen2.5-Coder por padrão):

```powershell
# Windows (PowerShell):
powershell -ExecutionPolicy Bypass -File scripts/run-review.ps1 -Id PR-01
powershell -ExecutionPolicy Bypass -File scripts/run-review.ps1 # Todos os 20 casos
```

```bash
# Linux / macOS (Bash):
./scripts/run-review.sh -i PR-01
./scripts/run-review.sh # Todos os 20 casos
```

Os resultados de cada caso são salvos em `output/benchmark/PR-XX/`:
- `review-c1.json`: Comentários estruturados gerados na condição Diff-Only;
- `review-c2.json`: Comentários estruturados gerados na condição Diff + CIA;
- `report.md`: Relatório comparativo com estatísticas de execução, latência e consumo de tokens.

### 4.3 Avaliação Automatizada via LLM-as-a-Judge (Google Gemini 3.1 Pro)

Os scripts [`scripts/evaluate-reviews.sh`](scripts/evaluate-reviews.sh) (Linux/macOS) e [`scripts/evaluate-reviews.ps1`](scripts/evaluate-reviews.ps1) (Windows) executam o julgamento factual estritamente individual (*pointwise*) contra o Oráculo (`oracle.json`), gerando a rubrica de 5 dimensões e relatórios consolidados:

```bash
# Linux / macOS (Bash):
./scripts/evaluate-reviews.sh -i PR-01           # Avalia apenas o caso PR-01
./scripts/evaluate-reviews.sh                   # Avalia todos os casos do benchmark
./scripts/evaluate-reviews.sh --dry-run         # Simulação local sem chamar a API
```

```powershell
# Windows (PowerShell):
powershell -ExecutionPolicy Bypass -File scripts/evaluate-reviews.ps1 -Id PR-01
powershell -ExecutionPolicy Bypass -File scripts/evaluate-reviews.ps1 # Todos os casos
powershell -ExecutionPolicy Bypass -File scripts/evaluate-reviews.ps1 -DryRun
```

Artefatos de avaliação gerados:
- `output/benchmark/PR-XX/judge-c1.json`: Notas e justificativas técnicas de C1 (Diff-Only);
- `output/benchmark/PR-XX/judge-c2.json`: Notas e justificativas técnicas de C2 (Diff + CIA);
- `output/benchmark/PR-XX/evaluation.md`: Quadro comparativo e análise do ganho líquido $\Delta(C2 - C1)$;
- `output/benchmark/evaluation-summary.md`: Relatório consolidado com médias por dimensão e taxa de vitórias;
- `output/benchmark/evaluation-summary.json` & `.csv`: Matrizes de dados para análise quantitativa em R/Pandas.

### 4.4 Validar Integridade dos Patches e Oráculos (Piloto Sintético)

Para verificar a existência dos arquivos, validar esquemas JSON e checar a aplicação dos patches com `git apply --check` no Joda-Time:

```powershell
# Windows:
powershell -ExecutionPolicy Bypass -File scripts/validate-patches.ps1
```
```bash
# Linux / macOS:
./scripts/validate-patches.sh
```

### 4.5 Teste Estrutural sem Chamada a LLM (Dry-Run)

Para validar a extração do AST, identificação dos métodos modificados e cálculo dos chamadores no Call Graph sem consumir tokens de API:

```powershell
# Windows:
powershell -ExecutionPolicy Bypass -File scripts/run-review.ps1 -Id PR-01 -DryRun
```
```bash
# Linux / macOS:
./scripts/run-review.sh -i PR-01 --dry-run
```

### 4.6 Demonstração em Repositório Didático (Demo Repo)

O projeto inclui um cenário didático de e-commerce (`samples/ecommerce-template`) para testes locais rápidos:

```powershell
# Windows:
powershell -ExecutionPolicy Bypass -File scripts/create-demo-repo.ps1
```
```bash
# Linux / macOS:
./scripts/create-demo-repo.sh
```

Execução manual via CLI Java:
```bash
java -jar target/impact-review.jar review \
  --repo demo-repo \
  --base HEAD~1 \
  --head HEAD \
  --mode both \
  --depth 1
```

---

## 5. Referência de Comandos da CLI Java

A CLI `target/impact-review.jar` aceita as seguintes opções no comando `review`:

| Parâmetro | Padrão | Descrição |
| :--- | :--- | :--- |
| `--repo <caminho>` | *(Obrigatório)* | Caminho do repositório Git alvo (ex.: `data/joda-time` ou `demo-repo`). |
| `--base <ref>` | `HEAD~1` | Referência Git do commit base (antes da alteração). |
| `--head <ref>` | `HEAD` | Referência Git do commit com as mudanças do PR. |
| `--mode <both\|diff\|cia>` | `both` | `diff` executa apenas C1, `cia` executa apenas C2, `both` executa ambas. |
| `--depth <int>` | `1` | Profundidade máxima de busca reversa de chamadores no Call Graph. |
| `--output <dir>` | `output` | Diretório de destino para os artefatos gerados. |
| `--dry-run` | `false` | Constrói o Call Graph e os prompts sem chamar a API do LLM. |

---

## 6. Estrutura do Repositório

```text
impact-review/
├── pom.xml                           # Configuração Maven e dependências (JavaParser, JGit, Jackson)
├── .env                              # Variáveis de ambiente e chaves de API (ignorado pelo git)
├── .env.example                      # Template com as variáveis necessárias
├── src/
│   ├── main/java/...                 # Núcleo Java (CLI, Git/Diff, AST/CallGraph, CIA, LLM)
│   └── test/resources/defects4j/     # Fixtures versionadas de patches de referência (DiffParserTest)
├── data/                             # Ignorado pelo Git
│   ├── defects4j/                    # Clone do fork Defects4J (metadados, patches, trigger_tests)
│   ├── defects4j-cases/              # Casos preparados (Time-1..Time-27 + manifest.json)
│   ├── joda-time/                    # Clone base local do Joda-Time
│   ├── patches/                      # [Fase 1 - Piloto] 20 Patches sintéticos (PR-01 a PR-20)
│   └── oracles/                      # [Fase 1 - Piloto] 20 Oráculos sintéticos em JSON
├── scripts/
│   ├── prepare-defects4j.py          # Preparação automatizada de casos Defects4J (fixed -> buggy)
│   ├── validate-defects4j.py         # Validação estrutural (dry-run) e manifesto consolidado
│   ├── build-defects4j-dataset.py    # Fixação da amostra (n=50, seed=42), estratos e oráculos
│   ├── run-defects4j-review.py       # Executor de revisões C1 vs C2 sobre o dataset Defects4J (n=50)
│   ├── run-review.ps1 / .sh          # Executor de revisões (Fase 1 - Piloto sintético)
│   ├── evaluate-reviews.py           # Motor LLM-as-a-Judge (Pointwise com Gemini 3.1 Pro)
│   ├── evaluate-reviews.ps1 / .sh    # Wrappers de execução da avaliação
│   ├── statistical-analysis.py       # Testes pareados (t, Wilcoxon, IC 95%, d_z)
│   ├── human-agreement.py            # Protocolo de concordância humana (trabalho futuro)
│   ├── validate-patches.ps1 / .sh    # Validador do piloto sintético
│   ├── generate-patches.ps1 / .sh    # Gerador do piloto sintético (descontinuado na Fase 2)
│   └── create-demo-repo.ps1 / .sh    # Utilitário para criação do repositório demo
├── output/                           # Ignorado pelo Git
│   ├── defects4j/                    # Dry-runs, manifest.json e summary.md dos casos Defects4J
│   ├── defects4j-experiment/         # Amostra oficial (n=50), oráculos e execuções C1/C2
│   └── benchmark/                    # [Fase 1 - Piloto] Saídas e relatórios de PR-01 a PR-20
└── docs/
    ├── PROJECT_GUIDE.md              # Metodologia, protocolo avaliacional e ameaças à validade
    ├── DEFECTS4J_RESULTS.md          # Resultados detalhados do experimento Defects4J (n=50)
    ├── DEFECTS4J_SETUP_AND_PIPELINE.md # Guia de setup e pipeline automatizado Defects4J
    ├── CIA_STATIC_ANALYSIS.md        # Explicação técnica da análise estática de impacto (CIA)
    └── examples/                     # 12 estudos de caso completos (3 por projeto)
```

---

## 7. Mais Informações

- 🔬 **Metodologia, Protocolo Avaliacional e Ameaças à Validade:** [docs/PROJECT_GUIDE.md](docs/PROJECT_GUIDE.md)
- 📊 **Resultados Detalhados do Experimento Defects4J (`n = 50`):** [docs/DEFECTS4J_RESULTS.md](docs/DEFECTS4J_RESULTS.md)
- 📂 **Estudos de Caso Completos (incluindo `Time-23` e `Csv-3`):** [docs/examples/README.md](docs/examples/README.md)
- 🧪 **Setup e Pipeline do Dataset Defects4J:** [docs/DEFECTS4J_SETUP_AND_PIPELINE.md](docs/DEFECTS4J_SETUP_AND_PIPELINE.md)
- 🧠 **Análise Estática de Impacto (CIA):** [docs/CIA_STATIC_ANALYSIS.md](docs/CIA_STATIC_ANALYSIS.md)
- 📋 **Acompanhamento de Implementação Técnica:** [IMPLEMENTATION_CHECKLIST.md](IMPLEMENTATION_CHECKLIST.md)
