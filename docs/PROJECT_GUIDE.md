# ImpactReview: Guia Metodológico, Dataset e Benchmark Experimental

Este documento apresenta a visão geral completa do projeto **ImpactReview**, detalhando seus fundamentos científicos, a construção do dataset de 20 Pull Requests sintéticos via **Ollama Cloud**, o processo de validação estática e o pipeline de execução das revisões comparativas (C1 vs C2) utilizando o **Google Gemini 3.1 Pro**.

---

## 1. Visão Geral e Hipótese de Pesquisa

O objetivo central do **ImpactReview** é avaliar empiricamente o impacto da análise de impacto de mudanças (**Change Impact Analysis - CIA**) na qualidade de revisões de código automatizadas realizadas por Modelos de Linguagem de Grande Porte (LLMs).

### O Problema: A "Miopia do Diff"
Em plataformas modernas de desenvolvimento (GitHub, GitLab), ferramentas de code review e revisores humanos avaliam primariamente o **diff unificado** dos arquivos modificados. No entanto, o diff mostra apenas **o que mudou**, ocultando **quem depende do código alterado**. Quando uma refatoração ou alteração semântica quebra premissas ou contratos esperados por métodos chamadores que residem fora do diff, essa falha tende a passar despercebida.

### A Hipótese Científica
> *"O fornecimento de contexto estrutural obtido por análise estática (Change Impact Analysis - CIA) melhora a capacidade de um LLM de identificar regressões, efeitos colaterais e quebras de contrato que não estão visíveis apenas no diff de um pull request?"*

### O Experimento Controlado (C1 vs. C2)
Para responder à hipótese sem vieses, o sistema compara duas condições com o **mesmo modelo**, a **mesma temperatura**, o **mesmo system prompt** e parâmetros idênticos:

| Condição | Entrada Fornecida ao LLM | Objetivo Experimental |
| :--- | :--- | :--- |
| **C1 (Diff-Only)** | Apenas o diff git unificado dos arquivos modificados. | Linha de base (*baseline*) representativa das ferramentas atuais de IA em PRs. |
| **C2 (Diff + CIA)** | O mesmo diff git + bloco `STRUCTURAL IMPACT CONTEXT` contendo as assinaturas e códigos-fonte dos métodos chamadores fora do diff. | Condição experimental para testar o ganho de consciência interprocedural. |

```mermaid
flowchart TD
    A["Pull Request (Patch Git)"] --> B["Git Diff"]
    A --> C["JavaParser (Call Graph)"]

    B --> D["Método Causador Alterado"]
    C --> E["Grafo de Chamadas (7.168 arestas)"]

    D --> F["Change Impact Analysis (CIA)"]
    E --> F

    F --> G["Chamadores Fora do Diff"]

    B --> H1["C1: Diff-Only (799 tokens)"]
    B --> H2["C2: Diff + CIA (2.615 tokens)"]
    G --> H2

    H1 --> I1["LLM: Gemini 3.1 Pro"]
    H2 --> I2["LLM: Gemini 3.1 Pro"]

    I1 --> J1["review-c1.json"]
    I2 --> J2["review-c2.json"]

    J1 --> K["report.md"]
    J2 --> K
```

---

## 2. Fundamentação Teórica da Construção dos Dados

A construção de uma base controlada de Pull Requests com **injeção proposital de falhas** e **Oráculos Determinísticos (`oracle.json`)**, em substituição à mineração cega de PRs históricos, fundamenta-se na literatura de Engenharia de Software:

1. **Isolamento da Variável Independente (*Base Rate Fallacy*):**
   Em históricos reais do GitHub, a imensa maioria dos PRs contém falhas puramente locais (erros de sintaxe ou lógica no próprio método). Se usássemos PRs aleatórios, a condição C1 teria acurácia artificialmente alta e o efeito da variável independente (a presença dos chamadores) ficaria estatisticamente diluído. Ao injetar quebras interprocedurais, **100% dos casos testam o limite da miopia do diff**.
2. **Combate a Alucinações com Ground Truth Absoluto:**
   LLMs sofrem com alucinações e comentários puramente cosméticos (*Tantithamthavorn et al.*). O oráculo determinístico define de forma inquestionável: o método causador, o chamador impactado e os critérios estritos de aceitação (*fact-check criteria*).
3. **Avaliação Ancorada em Referência (*Wang et al., 2025*):**
   *Wang et al. (2025)* demonstraram que avaliações abertas por LLM têm baixa correlação com julgamento humano, mas atingem **alta concordância quando ancoradas em fatos objetivos**. O oráculo transforma o julgamento subsequente em uma verificação de fatos (*Pointwise Fact-Checking*).
4. **Controle de Granularidade (*Göçmen et al., 2025 - CHID*):**
   Cada caso altera **exatamente 1 método em 1 arquivo Java**, preservando assinaturas e tipagens para compilar sem erros de sintaxe, isolando o efeito da quebra em tempo de execução.

---

## 3. Repositório Alvo: Joda-Time

O **Joda-Time** (localizado em `data/joda-time`) foi adotado como projeto de referência por:
- Ser o caso de teste empírico no estudo de *Göçmen et al. (2025)*;
- Possuir uma base rica de contratos semânticos (datas, períodos, calendários, escalas temporais e fusos horários);
- Conter **3.837 métodos** e **7.168 relações de chamada**, proporcionando um grafo realista e computacionalmente desafiador.

---

## 4. O Catálogo Completo dos 20 Pull Requests

O dataset é composto por **20 casos** divididos em **5 categorias taxonômicas** (4 PRs por lote):

| Lote | ID | Categoria | Arquivo Alvo (no Diff) | Método Causador | Arquivo Fora do Diff | Método Impactado (Chamador) | Resumo da Quebra de Contrato |
| :---: | :---: | :--- | :--- | :--- | :--- | :--- | :--- |
| **1** | **PR-01** | `SCALE_MISMATCH` | `BaseSingleFieldPeriod.java` | `standardPeriodIn(2)` | `Hours.java` / `Days.java` | `standardHoursIn(1)` | Pré-divisão inteira por campo trunca frações sub-unidade para zero. |
| **1** | **PR-02** | `SCALE_MISMATCH` | `Duration.java` | `toStandardSeconds()` | `Seconds.java` | `standardSecondsIn(1)` | Divide milissegundos por 60.000 em vez de 1.000 (converte em minutos). |
| **1** | **PR-03** | `SCALE_MISMATCH` | `Days.java` | `toStandardHours()` | `Hours.java` | `standardHoursIn(1)` | Multiplica por 12 em vez de 24 (dia de 12 horas). |
| **1** | **PR-04** | `SCALE_MISMATCH` | `DateTimeZone.java` | `forOffsetHours(1)` | `DateTimeZone.java` | `forOffsetHoursMinutes(2)` | Converte horas em minutos ao delegar para `forOffsetMillis`. |
| **2** | **PR-05** | `NULLABILITY_CONTRACT` | `DateTimeUtils.java` | `getIntervalChronology(1)` | `BaseDateTime.java` | `<init>(Object, Chronology)` | Retorna `null` quando `chrono == null` em vez de fallback para `ISOChronology`. |
| **2** | **PR-06** | `NULLABILITY_CONTRACT` | `DateTimeUtils.java` | `getZone(1)` | `ISOChronology.java` | `getInstance(DateTimeZone)` | Retorna `null` quando `zone == null` em vez de fallback para `DateTimeZone.getDefault()`. |
| **2** | **PR-07** | `NULLABILITY_CONTRACT` | `DateTimeUtils.java` | `getDurationMillis(1)` | `BaseInterval.java` | `<init>(Instant, Duration)` | Remove checagem de nulidade gerando NPE imediato em durações nulas. |
| **2** | **PR-08** | `NULLABILITY_CONTRACT` | `PeriodType.java` | `standard()` | `BasePeriod.java` | `<init>(long, PeriodType, Chrono)` | Retorna `null` se o cache `cStandard` falhar em vez de instanciar defensivamente. |
| **3** | **PR-09** | `BOUNDARY_INCLUSIVITY` | `BaseInterval.java` | `contains(long)` | `Interval.java` | `contains(ReadableInstant)` | Troca `>= start` por `> start`, excluindo indevidamente o instante de início. |
| **3** | **PR-10** | `BOUNDARY_INCLUSIVITY` | `BaseInterval.java` | `isAfter(long)` | `Interval.java` | `isAfter(ReadableInstant)` | Troca `> instant` por `>= instant`, tornando o corte estritamente inclusivo. |
| **3** | **PR-11** | `BOUNDARY_INCLUSIVITY` | `BaseInterval.java` | `isBefore(long)` | `Interval.java` | `isBefore(ReadableInstant)` | Troca `<= instant` por `< instant`, invertendo a inclusão da fronteira final. |
| **3** | **PR-12** | `BOUNDARY_INCLUSIVITY` | `FieldUtils.java` | `verifyValueBounds(4)` | `PreciseDurationDateTimeField.java` | `set(long, int)` | Troca `value > upperBound` por `>= upperBound`, rejeitando o valor máximo permitido. |
| **4** | **PR-13** | `TIMEZONE_FALLBACK` | `DateTimeUtils.java` | `getZone(1)` | `DateTime.java` | `<init>()` | Força retorno fixo para `DateTimeZone.UTC`, ignorando o fuso horário padrão do sistema. |
| **4** | **PR-14** | `TIMEZONE_FALLBACK` | `ISOChronology.java` | `getInstance(1)` | `DateTime.java` | `withZone(DateTimeZone)` | Ignora o parâmetro `zone` fornecido e retorna sempre `getInstanceUTC()`. |
| **4** | **PR-15** | `TIMEZONE_FALLBACK` | `DateTimeZone.java` | `getDefault()` | `DateMidnight.java` | `<init>()` | Retorna timezone UTC fixo ignorando alterações em tempo de execução via `setDefault`. |
| **4** | **PR-16** | `TIMEZONE_FALLBACK` | `DateTimeUtils.java` | `getInstantChronology(1)` | `Interval.java` | `<init>(Instant, Instant)` | Retorna ISO UTC ignorando a cronologia personalizada configurada no instante de origem. |
| **5** | **PR-17** | `FLAG_SEMANTICS` | `DateTimeComparator.java` | `compare(2)` | `DateMidnight.java` | `compareTo(ReadableInstant)` | Inverte o critério de retorno (`-1` por `1`) em comparações cronológicas. |
| **5** | **PR-18** | `FLAG_SEMANTICS` | `FieldUtils.java` | `safeEquals(2)` | `Partial.java` | `isMatch(ReadableInstant)` | Inverte a comparação final retornando `!a.equals(b)` para objetos não-nulos. |
| **5** | **PR-19** | `FLAG_SEMANTICS` | `UnsupportedDurationField.java` | `isSupported()` | `DecoratedDurationField.java` | `isSupported()` | Altera o método `isSupported()` para retornar `true` em campos não suportados. |
| **5** | **PR-20** | `FLAG_SEMANTICS` | `Partial.java` | `isMatch(1)` | `LocalDate.java` | `equals(Object)` | Inverte a validação de igualdade nos campos parciais. |

---

## 5. Pipeline Experimental: Etapas e Ferramentas

O experimento opera em **três etapas bem definidas**:

```mermaid
flowchart LR
    A["Lotes de Mutação<br/>(prompts/mutation_batches/)"] -->|Ollama Cloud| B["Geração do Dataset<br/>(data/patches & oracles)"]
    B -->|Validador Estático| C["Validação dos Casos<br/>(scripts/validate-patches.ps1)"]
    C -->|Gemini 3.1 Pro| D["Revisão C1 vs C2<br/>(scripts/run-review.ps1)"]
    D -->|output/benchmark/| E["Relatório e Avaliação<br/>(LLM-as-a-Judge)"]
```

### Etapa 1: Geração dos Patches e Oráculos (Ollama Cloud)
Os 20 casos foram gerados via LLM utilizando a API do **Ollama Cloud** (`https://ollama.com/v1`) com o modelo `gemma4:31b-cloud`:
- **Entrada:** Especificações dos lotes em `prompts/mutation_batches/batch_1.md` a `batch_5.md` e a diretriz metodológica em `prompts/mutation_prompt.md`.
- **Script:** `scripts/generate-patches.ps1`.
- **Artefatos:** Patches git unificados em `data/patches/PR-XX.patch` e oráculos em `data/oracles/PR-XX.json`.

### Etapa 2: Validação Estática e Estrutural
- **Validação de Aplicação do Git:** O script `scripts/validate-patches.ps1` avalia a integridade dos patches e checa a compatibilidade contra a árvore de trabalho de `data/joda-time`.
- **Dry-Run do Grafo de Chamadas:** `scripts/run-review.ps1 -Id PR-XX -DryRun` valida se o analisador AST em Java localiza o método modificado e extrai os métodos chamadores impactados com profundidade configurável ($k=1$).

### Etapa 3: Execução das Revisões de Código (Google Gemini 3.1 Pro)
As revisões são executadas através de `scripts/run-review.ps1`:
- **Provedor:** Google Generative Language API via interface OpenAI (`https://generativelanguage.googleapis.com/v1beta/openai`).
- **Modelo:** `gemini-3.1-pro-preview` (Gemini 3.1 Pro) com temperatura `0.1`.
- **Autenticação:** Carrega a chave `GEMINI_API_KEY` do arquivo `.env`.

---

## 6. Resultados Reais: Estudo de Caso PR-01

A execução automatizada do caso `PR-01` (`BaseSingleFieldPeriod.standardPeriodIn`) comprova a eficácia da hipótese do projeto:

### Comparativo C1 vs. C2:

```json
// Condição C1 (Apenas Diff - review-c1.json)
{
  "condition": "C1",
  "comments": [{
    "severity": "HIGH",
    "category": "BUG",
    "related_method": "BaseSingleFieldPeriod#standardPeriodIn(2)",
    "message": "Dividing field.getUnitMillis() by millisPerUnit before multiplication causes integer truncation...",
    "reasoning": "If field.getUnitMillis() is less than millisPerUnit (e.g., when converting seconds to minutes), the integer division evaluates to 0... (120 seconds converted to minutes will result in 0 instead of 2)."
  }],
  "metadata": { "inputTokens": 799, "durationMillis": 14402 }
}
```

```json
// Condição C2 (Diff + CIA - review-c2.json)
{
  "condition": "C2",
  "comments": [{
    "severity": "HIGH",
    "category": "BUG",
    "related_method": "org.joda.time.Days#standardDaysIn(1)",
    "message": "Integer division before multiplication truncates smaller units to zero, breaking conversions from smaller to larger units.",
    "reasoning": "This causes valid conversions, such as Days.standardDaysIn(Hours.hours(24)), to incorrectly return 0 instead of 1 because the smaller units are completely ignored."
  }],
  "metadata": { "inputTokens": 2615, "durationMillis": 12726 }
}
```

### Análise da Diferença:
1. **Em C1:** O modelo notou o problema aritmético local, mas sem conhecer os chamadores externos, associou o comentário apenas ao próprio método alterado e criou um exemplo abstrato/genérico.
2. **Em C2:** Com a análise de impacto estrutural injetada no prompt, o Gemini 3.1 Pro **apontou explicitamente o chamador real fora do diff (`Days#standardDaysIn`)** e exemplificou a quebra exata de domínio (`Days.standardDaysIn(Hours.hours(24))`), atendendo a todos os critérios estabelecidos no `oracle.json`.

---

## 7. Inventário de Scripts e Comandos

Todos os comandos devem ser executados na raiz do repositório:

| Script | Finalidade | Exemplo de Uso |
| :--- | :--- | :--- |
| [`scripts/generate-patches.ps1`](../scripts/generate-patches.ps1) | Gera patches e oráculos a partir dos lotes via LLM. | `powershell -ExecutionPolicy Bypass -File scripts/generate-patches.ps1 -Lote 1` |
| [`scripts/validate-patches.ps1`](../scripts/validate-patches.ps1) | Valida existência, JSON de oráculos e aplicação git. | `powershell -ExecutionPolicy Bypass -File scripts/validate-patches.ps1` |
| [`scripts/run-review.ps1`](../scripts/run-review.ps1) | Executa revisões com Gemini 3.1 Pro (ou simulação `-DryRun`). | `powershell -ExecutionPolicy Bypass -File scripts/run-review.ps1 -Id PR-01` |

---

## 8. Estrutura de Diretórios do Projeto

```text
impact-review/
├── .env                          # Chaves de API (Ollama Cloud e Gemini API)
├── pom.xml                       # Configuração Maven do projeto Java (JavaParser)
├── data/
│   ├── joda-time/                # Clone do repositório alvo (Joda-Time)
│   ├── patches/                  # 20 Patches git unificados (PR-01.patch a PR-20.patch)
│   └── oracles/                  # 20 Oráculos determinísticos (PR-01.json a PR-20.json)
├── prompts/
│   ├── mutation_prompt.md        # Diretrizes de construção de mutações e oráculos
│   └── mutation_batches/         # Especificações dos 5 lotes (batch_1.md a batch_5.md)
├── scripts/
│   ├── run-review.ps1            # Executor unificado de revisões e simulações DryRun
│   ├── validate-patches.ps1      # Validador de integridade e git apply
│   ├── generate-patches.ps1      # Gerador automatizado de patches via Ollama Cloud
│   └── create-demo-repo.ps1      # Utilitário para criação do repositório didático
├── output/
│   └── benchmark/
│       └── PR-01/                # Artefatos da execução (review-c1, review-c2, call-graph, report)
└── docs/
    └── PROJECT_GUIDE.md          # Este documento consolidado
```
