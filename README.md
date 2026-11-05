# ImpactReview

Protótipo acadêmico em Java 17 que avalia o impacto de **Change Impact Analysis (CIA)** em revisões automatizadas de código com Large Language Models (LLMs), comparando a condição **Diff-Only (C1)** com a condição **Diff + CIA (C2)**.

> 📖 **Para a fundamentação teórica completa, metodologia experimental, estudo de caso real e catálogo dos 20 Pull Requests sintéticos no Joda-Time, consulte o [PROJECT_GUIDE.md](docs/PROJECT_GUIDE.md).**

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
# 1. Provedor Ollama Cloud (Geração de Dados e Revisão de Código)
LLM_BASE_URL=https://ollama.com/v1
LLM_API_KEY=seu_token_ollama_cloud_aqui

# Modelo Gerador (Mutações e Oráculos)
GENERATOR_MODEL=gemma4:31b-cloud

# Modelo Revisor (Revisão de Código C1 vs C2)
REVIEWER_MODEL=qwen2.5-coder:32b

# 2. Avaliação Estruturada: LLM-as-a-Judge (Google AI Studio)
GEMINI_API_KEY=seu_token_gemini_aqui
JUDGE_MODEL=gemini-3.1-pro-preview
```

---

## 4. Guia Rápido de Execução

### 4.1 Executar Revisões de Código (Benchmark Joda-Time)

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

### 4.2 Avaliação Automatizada via LLM-as-a-Judge (Google Gemini 3.1 Pro)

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

### 4.2 Validar Integridade dos Patches e Oráculos

Para verificar a existência dos arquivos, validar esquemas JSON e checar a aplicação dos patches com `git apply --check` no Joda-Time:

```powershell
# Windows:
powershell -ExecutionPolicy Bypass -File scripts/validate-patches.ps1
```
```bash
# Linux / macOS:
./scripts/validate-patches.sh
```

### 4.3 Teste Estrutural sem Chamada a LLM (Dry-Run)

Para validar a extração do AST, identificação dos métodos modificados e cálculo dos chamadores no Call Graph sem consumir tokens de API:

```powershell
# Windows:
powershell -ExecutionPolicy Bypass -File scripts/run-review.ps1 -Id PR-01 -DryRun
```
```bash
# Linux / macOS:
./scripts/run-review.sh -i PR-01 --dry-run
```

### 4.4 Demonstração em Repositório Didático (Demo Repo)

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
├── pom.xml                       # Configuração Maven e dependências (JavaParser, Jackson)
├── .env                          # Variáveis de ambiente e chaves de API (ignorado pelo git)
├── .env.example                  # Template com as variáveis necessárias
├── data/
│   ├── joda-time/                # Repositório alvo do benchmark
│   ├── patches/                  # 20 Patches git unificados (PR-01 a PR-20)
│   └── oracles/                  # 20 Oráculos determinísticos em JSON
├── prompts/
│   ├── mutation_prompt.md        # Diretriz e princípios metodológicos de mutação
│   └── mutation_batches/         # Especificações dos 5 lotes de mutação (batch_1 a batch_5)
├── scripts/
│   ├── run-review.ps1 / .sh      # Executor de revisões de código (Ollama / Qwen2.5-Coder)
│   ├── evaluate-reviews.py       # Motor central do LLM-as-a-Judge (Pointwise com Gemini 3.1 Pro)
│   ├── evaluate-reviews.ps1 / .sh# Wrappers de execução da avaliação
│   ├── validate-patches.ps1 / .sh# Validador de patches e oráculos com git apply
│   ├── generate-patches.ps1 / .sh# Gerador automatizado de patches via Ollama Cloud
│   └── create-demo-repo.ps1 / .sh# Utilitário para criação do repositório demo
├── output/
│   └── benchmark/                # Saídas e relatórios (PR-01 a PR-20 + evaluation-summary.md)
└── docs/
    └── PROJECT_GUIDE.md          # Guia Metodológico Completo e Catálogo do Benchmark
```

---

## 7. Mais Informações

- 🔬 **Metodologia Científica, Teoria e Catálogo de Casos:** [docs/PROJECT_GUIDE.md](docs/PROJECT_GUIDE.md)
- 📋 **Acompanhamento de Implementação Técnica:** [IMPLEMENTATION_CHECKLIST.md](IMPLEMENTATION_CHECKLIST.md)
