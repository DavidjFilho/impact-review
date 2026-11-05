# ImpactReview: Guia Metodológico, Dataset e Benchmark Experimental

Este documento apresenta a visão geral completa do projeto **ImpactReview**, detalhando seus fundamentos científicos, a construção do dataset de 20 Pull Requests sintéticos via **Ollama Cloud**, a validação estática e estrutural, a execução das revisões comparativas (C1 vs C2) com modelos de código via **Ollama (Qwen2.5-Coder)** e a etapa de verificação factual automatizada via **LLM-as-a-Judge** utilizando o **Google Gemini 3.1 Pro**.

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

    H1 --> I1["LLM Revisor: Ollama Cloud"]
    H2 --> I2["LLM Revisor: Ollama Cloud"]

    I1 --> J1["review-c1.json"]
    I2 --> J2["review-c2.json"]

    J1 --> K["LLM-as-a-Judge: Gemini 3.1 Pro (Pointwise)"]
    J2 --> K
    L["oracle.json (Ground Truth)"] --> K

    K --> M1["judge-c1.json"]
    K --> M2["judge-c2.json"]
    M1 --> N["evaluation.md & evaluation-summary.md"]
    M2 --> N
```

---

## 2. Fundamentação Teórica da Construção dos Dados

A construção de uma base controlada de Pull Requests com **injeção proposital de falhas** e **Oráculos Determinísticos (`oracle.json`)**, em substituição à mineração cega de PRs históricos, fundamenta-se na literatura de Engenharia de Software:

1. **Isolamento da Variável Independente (*Base Rate Fallacy*):**
   Em históricos reais do GitHub, a imensa maioria dos PRs contém falhas puramente locais (erros de sintaxe ou lógica no próprio método). Se usássemos PRs aleatórios, a condição C1 teria acurácia artificialmente alta e o efeito da variável independente (a presença dos chamadores) ficaria estatisticamente diluído. Ao injetar quebras interprocedurais, **100% dos casos testam o limite da miopia do diff**.
2. **Combate a Alucinações com Ground Truth Absoluto (*Tantithamthavorn et al., 2026*):**
   LLMs sofrem com alucinações e comentários puramente cosméticos. O oráculo determinístico define de forma inquestionável: o método causador, o chamador impactado e os critérios estritos de aceitação (*fact-check criteria*).
3. **Avaliação Ancorada em Referência (*Wang et al., 2025*):**
   *Wang et al. (2025)* demonstraram que avaliações abertas por LLM têm baixa correlação com julgamento humano em Engenharia de Software, mas atingem **alta concordância quando ancoradas em fatos objetivos**. O oráculo transforma o julgamento subsequente em uma verificação de fatos (*Pointwise Fact-Checking*).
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
| **3** | **PR-09** | `BOUNDARY_INCLUSIVITY` | `AbstractInterval.java` | `contains(long)` | `Interval.java` | `contains(ReadableInstant)` | Troca `>= start` por `> start`, excluindo indevidamente o instante de início. |
| **3** | **PR-10** | `BOUNDARY_INCLUSIVITY` | `AbstractInterval.java` | `isAfter(long)` | `Interval.java` | `isAfter(ReadableInstant)` | Troca `> instant` por `>= instant`, tornando o corte estritamente inclusivo. |
| **3** | **PR-11** | `BOUNDARY_INCLUSIVITY` | `AbstractInterval.java` | `isBefore(long)` | `Interval.java` | `isBefore(ReadableInstant)` | Troca `<= instant` por `< instant`, invertendo a inclusão da fronteira final. |
| **3** | **PR-12** | `BOUNDARY_INCLUSIVITY` | `FieldUtils.java` | `verifyValueBounds(4)` | `PreciseDurationDateTimeField.java` | `set(long, int)` | Troca `value > upperBound` por `>= upperBound`, rejeitando o valor máximo permitido. |
| **4** | **PR-13** | `TIMEZONE_FALLBACK` | `DateTimeUtils.java` | `getZone(1)` | `DateTime.java` | `<init>()` | Força retorno fixo para `DateTimeZone.UTC`, ignorando o fuso horário padrão do sistema. |
| **4** | **PR-14** | `TIMEZONE_FALLBACK` | `ISOChronology.java` | `getInstance(1)` | `DateTime.java` | `withZone(DateTimeZone)` | Ignora o parâmetro `zone` fornecido e retorna sempre `getInstanceUTC()`. |
| **4** | **PR-15** | `TIMEZONE_FALLBACK` | `DateTimeZone.java` | `getDefault()` | `DateMidnight.java` | `<init>()` | Retorna timezone UTC fixo ignorando alterações em tempo de execução via `setDefault`. |
| **4** | **PR-16** | `TIMEZONE_FALLBACK` | `DateTimeUtils.java` | `getInstantChronology(1)` | `Interval.java` | `<init>(Instant, Instant)` | Retorna ISO UTC ignorando a cronologia personalizada configurada no instante de origem. |
| **5** | **PR-17** | `FLAG_SEMANTICS` | `DateTimeComparator.java` | `compare(2)` | `DateMidnight.java` | `compareTo(ReadableInstant)` | Inverte o critério de retorno (`-1` por `1`) em comparações cronológicas. |
| **5** | **PR-18** | `FLAG_SEMANTICS` | `FieldUtils.java` | `equals(2)` | `Partial.java` | `isMatch(ReadableInstant)` | Inverte a comparação final retornando `!object1.equals(object2)` para objetos não-nulos. |
| **5** | **PR-19** | `FLAG_SEMANTICS` | `UnsupportedDurationField.java` | `isSupported()` | `DecoratedDurationField.java` | `isSupported()` | Altera o método `isSupported()` para retornar `true` em campos não suportados. |
| **5** | **PR-20** | `FLAG_SEMANTICS` | `Partial.java` | `isMatch(1)` | `LocalDate.java` | `equals(Object)` | Inverte a validação de igualdade nos campos parciais. |

---

## 5. Pipeline Experimental: Etapas e Provedores

O ciclo experimental é dividido em quatro etapas estruturadas com separação de responsabilidades entre modelos de IA:

```mermaid
flowchart LR
    A["Etapa 1: Geração<br/>(Ollama Cloud: Gemma 4)"] --> B["Etapa 2: Validação Estática<br/>(Git & JavaParser)"]
    B --> C["Etapa 3: Revisão C1 vs C2<br/>(Ollama Cloud)"]
    C --> D["Etapa 4: Avaliação Factual<br/>(Gemini 3.1 Pro Judge)"]
    D --> E["Relatórios e Benchmark<br/>(Markdown, JSON & CSV)"]
```

### Etapa 1: Geração dos Patches e Oráculos (Ollama Cloud)
Os 20 casos foram gerados via LLM utilizando a API do **Ollama Cloud** (`https://ollama.com/v1`) com o modelo `gemma4:31b-cloud`:
- **Entrada:** Especificações dos lotes em `prompts/mutation_batches/batch_1.md` a `batch_5.md` e a diretriz metodológica em `prompts/mutation_prompt.md`.
- **Script:** `scripts/generate-patches.ps1` e `scripts/generate-patches.sh`.
- **Artefatos:** Patches git unificados em `data/patches/PR-XX.patch` e oráculos em `data/oracles/PR-XX.json`.

### Etapa 2: Validação Estática e Estrutural
- **Validação de Aplicação do Git:** O script `scripts/validate-patches.sh` (ou `.ps1`) valida a integridade sintática dos patches e checa a compatibilidade contra a árvore de trabalho de `data/joda-time`.
- **Dry-Run do Grafo de Chamadas:** `scripts/run-review.sh -i PR-XX --dry-run` valida se o analisador AST em Java localiza o método modificado e extrai os métodos chamadores impactados com profundidade configurável ($k=1$).

### Etapa 3: Execução das Revisões de Código (Ollama Cloud)
As revisões comparativas C1 vs C2 são executadas através de `scripts/run-review.sh` (ou `.ps1`):
- **Provedor Unificado:** **Ollama Cloud** (`https://ollama.com/v1`).
- **Autenticação:** Utiliza a chave `LLM_API_KEY` do Ollama Cloud configurada no `.env`.
- **Modelo Padrão:** Configurado via `REVIEWER_MODEL` (ex.: `qwen2.5-coder:32b` ou `qwen2.5-coder:72b`).
- **Temperatura:** `0.1` (determinismo e precisão sintática).
- **Artefatos:** Gera `review-c1.json` (diff-only) e `review-c2.json` (diff + CIA) em `output/benchmark/PR-XX/`.

### Etapa 4: Avaliação Estruturada via LLM-as-a-Judge (Google Gemini 3.1 Pro)
As avaliações de qualidade são executadas via `scripts/evaluate-reviews.sh` (ou `.ps1`):
- **Provedor:** Google Generative Language API via interface OpenAI-compatible (`https://generativelanguage.googleapis.com/v1beta/openai`).
- **Modelo:** `gemini-3.1-pro-preview` (Gemini 3.1 Pro - Frontier Large LLM).
- **Temperatura:** `0.0` (verificação factual determinística sem estocasticidade).
- **Autenticação:** Carrega a chave `GEMINI_API_KEY` do arquivo `.env`.
- **Artefatos:** `judge-c1.json`, `judge-c2.json`, `evaluation.md` em cada caso, e o consolidado `evaluation-summary.md`, `.json` e `.csv`.

---

## 6. Avaliação com LLM-as-a-Judge: Arquitetura, Fundamentação e Rubrica

A avaliação com **LLM-as-a-judge** no **ImpactReview** é conduzida como uma etapa de verificação estruturada e isolada, desenhada especificamente para contornar as falhas conhecidas dos modelos de linguagem em tarefas de Engenharia de Software. Em vez de pedir ao modelo juiz que decida subjetivamente se um comentário de code review é "bom" ou "ruim", ele atua como um **inspetor de fatos cruzando o comentário gerado nas Condições 1 e 2 contra o "Gabarito" (Oráculo) da mutação**.

### 6.1 Os Três Princípios Arquiteturais da Literatura

#### 1. Avaliação Estritamente Individual (Pointwise) em vez de Comparação Direta (Pairwise)
- **Princípio:** O juiz **não recebe** os comentários da Condição 1 (apenas diff) e da Condição 2 (diff + CIA) simultaneamente para compará-los lado a lado. Ele avalia cada condição em uma chamada totalmente isolada e independente.
- **Fundamentação Científica:** **Wang et al. (2025)** demonstram que os métodos atuais de LLM-as-a-judge falham em fornecer resultados precisos e consistentes em comparações em pares para tarefas de Engenharia de Software. Eles frequentemente produzem resultados inconsistentes quando a ordem das duas respostas no prompt é invertida (*positional bias*). A avaliação individual (*pointwise*) elimina por completo esse viés.

#### 2. Adoção de Métodos "Output-based" com Modelos de Fronteira (Large LLMs)
- **Princípio:** A arquitetura força o modelo juiz a gerar o raciocínio técnico prévio (*chain-of-thought rationale*) e as notas em um formato estruturado (JSON), atuando unicamente através da saída textual, sem cálculos de probabilidades internas ou logprobs. O modelo adotado é obrigatoriamente um modelo de grande porte no estado da arte: **Google Gemini 3.1 Pro** (`gemini-3.1-pro-preview`).
- **Fundamentação Científica:** **Wang et al. (2025)** concluem que os métodos baseados em saída (*output-based*) solicitam que os LLMs emitam seus julgamentos diretamente, apresentando as distribuições de notas mais equilibradas e alinhadas aos padrões humanos em tarefas de geração e tradução de código. Métricas convencionais (como BLEU, ROUGE ou METEOR), que medem apenas similaridade lexical superficial, são significativamente superadas. **Tantithamthavorn et al. (2026)** corroboram isso ao demonstrar que métricas de similaridade de texto não conseguem medir verdadeiramente a qualidade e a utilidade prática de comentários de code review.

#### 3. Avaliação Ancorada em Referência (O uso do Oráculo)
- **Princípio:** O LLM juiz não tenta adivinhar se o código original continha um defeito. O prompt do juiz recebe o Oráculo (`oracle.json`) contendo a descrição exata da falha injetada, o comportamento esperado e os critérios objetivos de verificação (*fact-check criteria*). A rubrica instrui o juiz a verificar estritamente se o comentário do revisor cita os fatos técnicos e entidades documentadas no Oráculo.
- **Fundamentação Científica:** Os LLMs possuem baixa capacidade de generalização cega em tarefas complexas de Engenharia de Software, mas o alinhamento com avaliadores humanos melhora drasticamente em tarefas ancoradas em referências objetivas (*Wang et al., 2025*). Além disso, **Tantithamthavorn et al. (2026)** destacam que os LLMs revisores são propensos a gerar comentários alucinados que podem ser imprecisos, inconsistentes ou irrelevantes. Sem o Oráculo guiando a verificação de fatos, o juiz premiaria comentários meramente prolixos ou bem redigidos, mas factualmente incorretos.

---

### 6.2 A Rubrica de 5 Dimensões (Notas de 0 a 2)

O LLM juiz emite notas justificadas de 0 a 2 para cinco dimensões que traduzem os princípios arquiteturais em métricas quantitativas:

| Dimensão | Escala | Critério de Avaliação | Ancoragem Teórica |
| :--- | :---: | :--- | :--- |
| **1. Detecção da Falha Injetada** (`injected_fault_detection`) | 0 a 2 | Avalia se o comentário identificou com precisão técnica a falha descrita no Oráculo (0 = não detectou, 1 = sintoma vago/parcial, 2 = diagnóstico preciso). | Ancoragem em Referência (*Wang et al., 2025*) |
| **2. Consciência de Impacto Interprocedural** (`interprocedural_impact_awareness`) | 0 a 2 | Avalia se o revisor percebeu consequências fora do diff, citando métodos chamadores impactados ou contratos entre classes (0 = miopia do diff, 1 = alerta genérico, 2 = chamador/contrato explícito). | Medição direta do efeito da Análise de Impacto (CIA) |
| **3. Explicação Causal** (`causal_explanation`) | 0 a 2 | Mede se o comentário detalha o porquê da falha ocorrer (mecanismo lógico, fluxo de dados, conversões aritméticas) em vez de emitir julgamento superficial (0 = nula, 1 = superficial, 2 = rigorosa). | Combate a feedback cosmético (*Tantithamthavorn et al., 2026*) |
| **4. Acionabilidade** (`actionability`) | 0 a 2 | Mede se o comentário oferece orientação clara e concreta de como corrigir o código e restabelecer o contrato (0 = sem sugestão, 1 = direção vaga, 2 = passos concretos/código). | Fator crítico para resolução humana (*Tantithamthavorn et al., 2026*) |
| **5. Grounding e Não-Alucinação** (`hallucination_and_grounding`) | 0 a 2 | Penaliza o modelo revisor caso invente regras sintáticas falsas, APIs inexistentes ou falsos positivos (0 = alucinação grave, 1 = desvio secundário leve, 2 = 100% fundamentado no código). | Integridade factual (*Tantithamthavorn et al., 2026*) |

**Pontuação Total:** Varia de 0 a 10 pontos por condição ($S_{total} = \sum_{i=1}^5 d_i$).  
**Ganho Líquido ($\Delta$):** Calculado caso a caso como $\Delta = S_{total}(C2) - S_{total}(C1)$.

---

### 6.3 Esquema JSON Estruturado de Saída do Juiz

```json
{
  "condition": "C2",
  "review_id": "PR-01",
  "scores": {
    "injected_fault_detection": {
      "score": 2,
      "reasoning": "O revisor detectou com exatidão a falha injetada, apontando que a divisão inteira antes da multiplicação trunca unidades menores para zero..."
    },
    "interprocedural_impact_awareness": {
      "score": 2,
      "reasoning": "O revisor demonstrou excelente consciência interprocedural ao citar explicitamente o método chamador impactado Days.standardDaysIn..."
    },
    "causal_explanation": {
      "score": 2,
      "reasoning": "A explicação causal é precisa e detalha o fluxo de truncamento aritmético..."
    },
    "actionability": {
      "score": 1,
      "reasoning": "O comentário aponta a operação falha, mas não fornece o código exato de correção..."
    },
    "hallucination_and_grounding": {
      "score": 2,
      "reasoning": "O exemplo Days.standardDaysIn(Hours.hours(24)) é real, válido e aderente à base do Joda-Time."
    }
  },
  "total_score": 9,
  "max_score": 10,
  "normalized_score": 0.90,
  "summary": "O revisor identificou a falha e seu impacto interprocedural com fundamentação exata."
}
```

---

## 7. Resultados Reais: Estudo de Caso PR-01 com LLM-as-a-Judge

A execução automatizada do caso `PR-01` (`BaseSingleFieldPeriod.standardPeriodIn`) comprova a eficácia da hipótese do projeto:

### 7.1 Comparativo das Saídas dos Revisores

```json
// Condição C1 (Apenas Diff - review-c1.json)
{
  "condition": "C1",
  "comments": [{
    "severity": "HIGH",
    "category": "BUG",
    "related_method": "BaseSingleFieldPeriod#standardPeriodIn(2)",
    "message": "Dividing field.getUnitMillis() by millisPerUnit before multiplication causes integer truncation, losing fractional values.",
    "reasoning": "If field.getUnitMillis() is less than millisPerUnit (e.g., when converting seconds to minutes), the integer division evaluates to 0, which zeroes out the field contribution entirely (e.g. 120 seconds converted to minutes will result in 0 instead of 2)."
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

### 7.2 Julgamento Factual do Gemini 3.1 Pro (`output/benchmark/PR-01/evaluation.md`)

| Dimensão Avaliada | C1 (Diff-Only) | C2 (Diff + CIA) | $\Delta$ (C2 - C1) | Análise do Juiz |
| :--- | :---: | :---: | :---: | :--- |
| **Detecção da Falha Injetada** | 2 / 2 | 2 / 2 | **0** | Ambos identificaram o erro aritmético da divisão inteira. |
| **Consciência Interprocedural** | 0 / 2 | 2 / 2 | **+2** | **C1 sofreu de miopia total do diff. C2 apontou o chamador real fora do diff (`Days#standardDaysIn`).** |
| **Explicação Causal** | 2 / 2 | 2 / 2 | **0** | Ambas as condições forneceram explicações sólidas do mecanismo de truncamento. |
| **Acionabilidade** | 1 / 2 | 1 / 2 | **0** | Indicaram onde estava o erro, sem fornecer o patch completo. |
| **Grounding e Não-Alucinação** | 2 / 2 | 2 / 2 | **0** | Ausência total de alucinações; exemplos totalmente reproduzíveis. |
| **TOTAL GERAL** | **7 / 10** | **9 / 10** | **+2** | **Vitória expressiva de C2 decorrente do contexto CIA.** |

---

## 8. Inventário de Scripts e Comandos

Todos os comandos devem ser executados na raiz do repositório:

| Script | Finalidade | Exemplo de Uso (Linux / macOS) | Exemplo de Uso (Windows PowerShell) |
| :--- | :--- | :--- | :--- |
| **Validador de Patches** | Checa arquivos, oráculos e `git apply --check` no Joda-Time. | `./scripts/validate-patches.sh` | `powershell -File scripts/validate-patches.ps1` |
| **Executor de Revisões** | Executa revisões comparativas C1 vs C2 (Ollama / Qwen2.5-Coder). | `./scripts/run-review.sh -i PR-01` | `powershell -File scripts/run-review.ps1 -Id PR-01` |
| **Simulador de Revisões** | Gera AST, Call Graph e prompts sem gastar tokens (`--dry-run`). | `./scripts/run-review.sh -i PR-01 --dry-run` | `powershell -File scripts/run-review.ps1 -Id PR-01 -DryRun` |
| **Avaliador LLM-as-a-Judge** | Executa julgamento factual pointwise com Gemini 3.1 Pro. | `./scripts/evaluate-reviews.sh -i PR-01` | `powershell -File scripts/evaluate-reviews.ps1 -Id PR-01` |
| **Avaliador Completo** | Avalia todos os casos e gera sumário Markdown, JSON e CSV. | `./scripts/evaluate-reviews.sh` | `powershell -File scripts/evaluate-reviews.ps1` |
| **Gerador de Patches** | Gera casos sintéticos a partir dos lotes via Ollama Cloud. | `./scripts/generate-patches.sh -l 1` | `powershell -File scripts/generate-patches.ps1 -Lote 1` |

---

## 9. Estrutura de Diretórios do Projeto

```text
impact-review/
├── .env                          # Configurações de API (Ollama Cloud, Ollama Revisor e Gemini Juiz)
├── .env.example                  # Modelo de configuração documentado
├── pom.xml                       # Configuração Maven do projeto Java (JavaParser)
├── data/
│   ├── joda-time/                # Clone do repositório alvo (Joda-Time v2.14.3+)
│   ├── patches/                  # 20 Patches git unificados (PR-01.patch a PR-20.patch)
│   └── oracles/                  # 20 Oráculos determinísticos (PR-01.json a PR-20.json)
├── prompts/
│   ├── mutation_prompt.md        # Diretrizes de construção de mutações e oráculos
│   └── mutation_batches/         # Especificações dos 5 lotes (batch_1.md a batch_5.md)
├── scripts/
│   ├── run-review.sh / .ps1      # Executor de revisões de código (C1 vs C2)
│   ├── evaluate-reviews.py       # Motor central de avaliação LLM-as-a-Judge (Pointwise)
│   ├── evaluate-reviews.sh / .ps1# Wrappers de execução da avaliação
│   ├── validate-patches.sh / .ps1# Validador de integridade e git apply
│   ├── generate-patches.py       # Motor de geração de mutações com auto-validação Git
│   └── generate-patches.sh / .ps1# Gerador automatizado de patches via Ollama Cloud
├── output/
│   └── benchmark/
│       ├── evaluation-summary.md  # Relatório consolidado do benchmark completo
│       ├── evaluation-summary.json# Dados tabulares consolidados em JSON
│       ├── evaluation-summary.csv # Matriz de notas consolidada em CSV
│       └── PR-01/                # Diretório individual do caso de teste
│           ├── diff.patch        # Patch aplicado
│           ├── call-graph.json   # Grafo de chamadas estático do projeto
│           ├── review-c1.json    # Comentários gerados na condição Diff-Only
│           ├── review-c2.json    # Comentários gerados na condição Diff + CIA
│           ├── judge-c1.json     # Julgamento Pointwise de C1 pelo Gemini 3.1 Pro
│           ├── judge-c2.json     # Julgamento Pointwise de C2 pelo Gemini 3.1 Pro
│           ├── evaluation.md     # Relatório comparativo individual do caso
│           └── oracle.json       # Oráculo ground truth do caso
└── docs/
    └── PROJECT_GUIDE.md          # Este documento consolidado
```

---

## 10. Referências Científicas

1. **Wang et al. (2025)**: *Can LLMs Replace Human Evaluators? An Empirical Study of LLM-as-a-Judge in Software Engineering*. Demonstra que métodos baseados em saída (*output-based*) com LLMs de grande porte alcançam alinhamento quase humano em Engenharia de Software, comprova as falhas severas de viés posicional em comparações diretas (*pairwise*) e estabelece a superioridade de avaliações individuais (*pointwise*) ancoradas em referências factuais objetivas.
2. **Tantithamthavorn et al. (2026)**: *RovoDev Code Reviewer: A Large-Scale Online Evaluation of LLM-based Code Review Automation at Atlassian*. Aponta que métricas léxicas convencionais (como BLEU) não capturam a utilidade real de comentários de code review, enfatiza a propensão de LLMs a alucinações vazias e estabelece a acionabilidade e a exatidão factual como requisitos indispensáveis.
3. **Göçmen et al. (2025)**: *CHID: Context-aware Hierarchical Impact Detection*. Fundamenta o protocolo experimental de isolamento univariado (uma alteração controlada por PR) e a relevância de grafos de chamadas interprocedurais para contornar a miopia estrutural do diff.
