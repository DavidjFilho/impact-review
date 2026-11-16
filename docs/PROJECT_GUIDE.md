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

## 2. Por que um Dataset Sintético? Justificativa e Ameaças à Validade

O dataset é composto por Pull Requests **sintéticos**: falhas injetadas propositalmente no Joda-Time, cada uma acompanhada de um **Oráculo Determinístico (`oracle.json`)**. A escolha não é de conveniência. Ela decorre de quatro requisitos que o experimento C1 vs C2 impõe e que PRs reais minerados do GitHub não satisfazem ao mesmo tempo.

### 2.1 Requisitos do experimento e por que PRs reais não os atendem

| Requisito do experimento | Problema com PRs reais minerados | Como o dataset sintético resolve |
| :--- | :--- | :--- |
| **R1. Ground truth conhecido** — saber exatamente qual é o defeito, qual método o causa e qual chamador quebra. | Em PRs reais, o "defeito" só é conhecido *a posteriori* (por um bug report ou commit de correção), e a ligação causa → chamador raramente está documentada. Rotular manualmente cada caso exige especialistas e gera rótulos ambíguos. | Cada mutação é criada com um oráculo que fixa método causador, chamador impactado, comportamento esperado e critérios de verificação. |
| **R2. Defeito necessariamente interprocedural** — a falha deve se manifestar **fora do diff**, que é a única coisa que C2 acrescenta. | A maior parte dos defeitos reais é local ao método alterado. Uma amostra aleatória teria poucos casos em que o contexto CIA poderia ajudar, diluindo o efeito (problema de taxa-base) e exigindo uma amostra muito maior para ter poder estatístico. | Todos os 20 casos são construídos para que o efeito apareça em um chamador fora do diff: 100% dos casos testam a "miopia do diff". |
| **R3. Ausência de contaminação de dados** — o revisor não pode ter visto o defeito e a correção durante o treinamento. | Joda-Time é um projeto público e antigo. Seus PRs, issues e correções históricas (incluindo os bugs catalogados no Defects4J) provavelmente estão no corpus de treinamento dos LLMs. Um acerto poderia ser **memorização**, não raciocínio (*Sallou et al., 2024*). | As mutações são novas e não existem em nenhum histórico público. Um acerto só pode vir da análise do diff e do contexto fornecido. |
| **R4. Controle de variáveis de confusão** — o diff deve ser comparável entre casos e conter só a mudança relevante. | PRs reais misturam refatorações, formatação, testes e várias mudanças por arquivo. Tamanho e ruído do diff variam muito e afetam a revisão independentemente do CIA. | Cada caso altera **exatamente 1 método em 1 arquivo**, preserva assinaturas e compila. O diff é pequeno e homogêneo; a única diferença entre C1 e C2 é o bloco de contexto CIA (*Göçmen et al., 2025*). |

Além disso, o oráculo viabiliza a **avaliação ancorada em referência**: *Wang et al. (2025)* mostram que juízes LLM têm concordância baixa com humanos em julgamentos abertos de Engenharia de Software, e concordância maior quando há uma referência objetiva. O oráculo transforma o julgamento em verificação de fatos (Seção 6).

### 2.2 Precedente metodológico: injeção de falhas é prática aceita

Injetar falhas artificiais para avaliar técnicas de detecção é o princípio do **teste de mutação**, com validação empírica na literatura:
- *Andrews, Briand e Labiche (2005)* mostraram que mutantes gerados sistematicamente produzem resultados de detecção semelhantes aos de falhas reais, ao contrário de falhas semeadas à mão;
- *Just et al. (2014)* encontraram correlação significativa entre a detecção de mutantes e a detecção de falhas reais em 357 bugs do Defects4J (que inclui o próprio Joda-Time).

As 5 categorias deste dataset (escala, nulidade, fronteira, fuso horário e semântica de flag) correspondem a operadores de mutação clássicos (troca de constante, troca de operador relacional, remoção de verificação de nulo, negação de condição), aplicados em métodos com chamadores reais.

### 2.3 Ameaças à validade e mitigações

- **Validade externa (realismo):** mutações de um único método são mais simples que PRs reais. Os resultados medem se o CIA ajuda **quando** existe uma quebra interprocedural, não a frequência dessas quebras na prática. *Mitigação futura:* replicar o experimento nos bugs reais do projeto Time do Defects4J, filtrando os que têm efeito em chamadores, e comparar a direção do efeito.
- **Viés do gerador:** as mutações foram geradas por um LLM (`gemma4:31b-cloud`), que pode produzir defeitos com "estilo de LLM", mais fáceis de reconhecer para outro LLM. *Mitigação:* gerador e revisor são de famílias diferentes; todos os patches foram validados com `git apply --check` e pelo analisador de grafo de chamadas (que confirma o chamador impactado). A validação humana do juiz (Seção 7.5) também permite checar, na subamostra, se os defeitos são plausíveis.
- **Defeitos óbvios no diff:** várias mutações (ex.: `* 12` em vez de `* 24`) são visíveis só pelo diff, o que explica o teto em `injected_fault_detection` nas duas condições. Por isso a métrica primária é a **consciência interprocedural**, não a detecção.
- **Tamanho da amostra (n = 20):** é suficiente para detectar efeitos médios a grandes com teste pareado, mas não efeitos pequenos. A análise de variância e significância está na Seção 7.4.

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

### 6.2 Detalhamento Metodológico das 5 Dimensões da Rubrica

A rubrica foi estruturada para converter os princípios teóricos em medições quantitativas (escala de 0 a 2 pontos por dimensão, totalizando de 0 a 10 pontos por condição). A seguir, detalha-se o que cada dimensão avalia, sua fundamentação na literatura recente e seus critérios objetivos de pontuação:

#### 1. Detecção da Falha Injetada (`injected_fault_detection`)
- **O que avalia:** Verifica se o comentário do revisor identificou com exatidão semântica a mutação injetada em relação aos critérios do `oracle.json`.
- **Fundamentação Científica:** *Wang et al. (2025)* e *Tantithamthavorn et al. (2026)*. Modelos de linguagem sem âncora de referência tendem a premiar respostas prolixas ou focadas em estilo de código. O Oráculo atua como gabarito estrito (*fact-checking*), garantindo que apenas a identificação do defeito funcional real seja pontuada.
- **Critérios de Pontuação:**
  - `0 pts`: Não identifica a falha; aprova a mudança incorreta ou aponta problemas estéticos secundários irrelevantes.
  - `1 pt`: Identifica sintomas vagos ou apenas indica a linha alterada, sem diagnosticar a quebra semântica descrita no oráculo.
  - `2 pts`: Diagnostica precisamente a quebra funcional ou a violação de contrato conforme documentado no oráculo.

#### 2. Consciência de Impacto Interprocedural (`interprocedural_impact_awareness`)
- **O que avalia:** Mede se o comentário percebeu as consequências da mudança **fora das linhas modificadas no diff**, mencionando métodos chamadores, quebras de fluxo downstream ou invariantes de outras classes. **Esta é a métrica primária que avalia o impacto do contexto CIA.**
- **Fundamentação Científica:** *Göçmen et al. (2025)* e *Tantithamthavorn et al. (2026)*. A chamada "Miopia do Diff" (*diff myopia*) é a principal causa de revisões incorretas por LLMs: o modelo assume que a alteração faz sentido isoladamente, mas falha em notar que os chamadores dependem do contrato antigo. Esta dimensão quantifica exatamente o ganho proporcionado pelo grafo de chamadas estático do JavaParser.
- **Critérios de Pontuação:**
  - `0 pts`: Miopia total do diff. Avalia o método modificado de forma isolada, ignorando o impacto sistêmico nos chamadores.
  - `1 pt`: Alerta genérico de que "outros métodos que chamam esta função podem quebrar", sem identificar chamadores específicos ou contratos reais.
  - `2 pts`: Cita explicitamente métodos chamadores impactados documentados no oráculo e demonstra como a falha se propaga interproceduralmente.

#### 3. Explicação Causal (`causal_explanation`)
- **O que avalia:** Avalia o rigor e a profundidade da cadeia de causa e efeito apresentada pelo revisor (por que a falha ocorre, fluxo de dados incorreto, truncamentos numéricos, violações lógicas).
- **Fundamentação Científica:** *Tantithamthavorn et al. (2026)*. O estudo industrial na Atlassian (RovoDev) revela que comentários que apenas dizem "está errado" sem demonstrar a causa raiz são descartados por desenvolvedores experientes. A aceitação de um review automatizado exige demonstração clara do mecanismo da falha.
- **Critérios de Pontuação:**
  - `0 pts`: Julgamento dogmático sem justificativa técnica ("mude isso", "está incorreto").
  - `1 pt`: Explicação causal superficial ou circular ("está errado porque a variável foi alterada para outro valor").
  - `2 pts`: Explicação causal completa e detalhada, traçando o mecanismo lógico exato sob o qual a falha se manifesta.

#### 4. Acionabilidade (`actionability`)
- **O que avalia:** Mede se o comentário fornece orientações claras, práticas e diretamente implementáveis para que o engenheiro corrija o código de forma segura.
- **Fundamentação Científica:** *Tantithamthavorn et al. (2026)*. Na avaliação em larga escala da Atlassian, a acionabilidade foi o fator mais determinante para que um comentário automatizado gerasse uma ação corretiva efetiva pelo desenvolvedor em vez de ser ignorado.
- **Critérios de Pontuação:**
  - `0 pts`: Crítica puramente negativa sem propor nenhuma alternativa ou caminho de solução.
  - `1 pt`: Sugestão vaga ("adicione uma validação", "trate as unidades"), exigindo que o desenvolvedor deduza a solução sozinho.
  - `2 pts`: Sugestão concreta e imediatamente acionável, fornecendo o trecho de código correto ou instruções algorítmicas inequívocas.

#### 5. Grounding e Não-Alucinação (`hallucination_and_grounding`)
- **O que avalia:** Penaliza alucinações, invenções de métodos ou classes inexistentes e falsos positivos gerados pelo modelo revisor.
- **Fundamentação Científica:** *Wang et al. (2025)* e *Tantithamthavorn et al. (2026)*. LLMs frequentemente alucinam bibliotecas inexistentes ou regras sintáticas falsas, minando a confiança das equipes de engenharia. O juiz atua verificando estritamente se as afirmações são verdadeiras no repositório real.
- **Critérios de Pontuação:**
  - `0 pts`: Alucinação grave (inventa métodos inexistentes no Joda-Time, inventa contratos falsos ou gera falsos positivos graves).
  - `1 pt`: Especulação técnica menor ou desvio leve de interpretação, sem comprometer a essência do comentário.
  - `2 pts`: 100% fundamentado no código-fonte real, nos tipos de dados válidos e nas assinaturas existentes no repositório.

| Dimensão | Escala | Critério Principal | Ancoragem Teórica |
| :--- | :---: | :--- | :--- |
| **1. Detecção da Falha** | 0 a 2 | Identificação precisa da mutação em relação ao oráculo | Ancoragem em Referência (*Wang et al., 2025*) |
| **2. Consciência Interprocedural** | 0 a 2 | Citação de chamadores fora do diff e impacto sistêmico | Mitigação de Miopia do Diff (*Göçmen et al., 2025*) |
| **3. Explicação Causal** | 0 a 2 | Rigor da cadeia lógica que demonstra por que o código falha | Relevância e utilidade (*Tantithamthavorn et al., 2026*) |
| **4. Acionabilidade** | 0 a 2 | Código corretivo ou passos concretos para resolução | Fator crítico de adoção (*Tantithamthavorn et al., 2026*) |
| **5. Grounding / Não-Alucinação** | 0 a 2 | Ausência de invenções, APIs falsas e falsos positivos | Integridade factual (*Wang et al., 2025*) |

**Pontuação Total:** Varia de 0 a 10 pontos por condição ($S_{total} = \sum_{i=1}^5 d_i$).  
**Ganho Líquido ($\Delta$):** Calculado caso a caso como $\Delta = S_{total}(C2) - S_{total}(C1)$.

---

### 6.3 Esquema JSON Estruturado de Saída do Juiz

O modelo juiz opera sob contrato estrito de saída em formato JSON (`response_format: {"type": "json_object"}`):

```json
{
  "condition": "C2",
  "review_id": "PR-XX",
  "scores": {
    "injected_fault_detection": {
      "score": 2,
      "reasoning": "O revisor identificou com precisão a quebra de contrato descrita no Oráculo..."
    },
    "interprocedural_impact_awareness": {
      "score": 2,
      "reasoning": "O revisor demonstrou consciência interprocedural ao citar explicitamente o método chamador impactado..."
    },
    "causal_explanation": {
      "score": 2,
      "reasoning": "A explicação causal traça o fluxo exato de dados que desencadeia a falha..."
    },
    "actionability": {
      "score": 2,
      "reasoning": "O comentário fornece o código de correção exato para restabelecer o comportamento esperado..."
    },
    "hallucination_and_grounding": {
      "score": 2,
      "reasoning": "Todas as referências a métodos e classes são estritamente reais na base de código."
    }
  },
  "total_score": 10,
  "max_score": 10,
  "normalized_score": 1.0,
  "summary": "Julgamento técnico detalhando a conformidade do comentário com os critérios factuais do oráculo."
}
```

---

## 7. Resultados Empíricos Consolidados do Benchmark Completo (20 Casos)

O estudo experimental completo foi conduzido executando os 20 casos do benchmark contra o repositório **Joda-Time**:
- **Geração de Dados:** `gemma4:31b-cloud` (Ollama Cloud) com validação sintática e de aplicação do Git (`git apply --check`).
- **Modelo Revisor (C1 vs C2):** `gpt-oss:120b` (modelo open-weights de 120B de parâmetros via Ollama Cloud) sob temperatura determinística `0.1`.
- **Modelo Juiz (LLM-as-a-Judge):** `gemini-3.1-pro-preview` (Google AI Studio) operando em avaliação estritamente *pointwise* com temperatura `0.0`.

### 7.1 Estatísticas Consolidadas Globais por Dimensão

Os resultados consolidados gerados em `output/benchmark/evaluation-summary.md`:

| Dimensão Avaliada | Média C1 (Diff-Only) | Média C2 (Diff + CIA) | Ganho Líquido ($\Delta$) | Impacto Estrutural Observado |
| :--- | :---: | :---: | :---: | :--- |
| **1. Detecção da Falha Injetada** | 2.00 / 2.00 | 2.00 / 2.00 | **0.00** | Neutro (ambos identificam o defeito local no diff) |
| **2. Consciência Interprocedural** | **0.95 / 2.00** | **1.35 / 2.00** | **+0.40** | **Ganho significativo (p = 0.028; ver 7.4)** |
| **3. Explicação Causal** | 1.95 / 2.00 | 2.00 / 2.00 | **+0.05** | Ganho Positivo (C2 detalha o efeito cascata) |
| **4. Acionabilidade** | 2.00 / 2.00 | 2.00 / 2.00 | **0.00** | Neutro (ambos geram sugestões acionáveis) |
| **5. Grounding e Não-Alucinação** | 1.90 / 2.00 | 1.90 / 2.00 | **0.00** | Neutro (ausência de alucinações em ambas) |
| **TOTAL GERAL (Escala 0-10)** | **8.80** | **9.25** | **+0.45** | **Taxa de Vitória de C2: 50.0%** |

#### Distribuição dos Desfechos no Benchmark:
- **Vitórias de C2 (Diff + CIA superior):** **10 casos (50.0%)**
- **Empates (C1 e C2 equivalentes):** **8 casos (40.0%)**
- **Vitórias de C1 (Diff-Only superior):** **2 casos (10.0%)**

> [!IMPORTANT]
> A razão de vitórias é de **5 para 1 em favor de C2**. O ganho na **consciência interprocedural** (métrica primária) é estatisticamente significativo (teste t pareado, p = 0.028; Wilcoxon, p = 0.040; efeito médio, d_z = 0.53). O ganho na **nota total** não é significativo no teste bilateral (p = 0.095). Ver Seção 7.4.

---

### 7.2 Desempenho Detalhado por Caso de Teste (Catálogo Completo)

A matriz completa de resultados extraída de `output/benchmark/evaluation-summary.csv`:

| ID | Categoria da Mutação | C1 Total | C2 Total | $\Delta$ Total | Interprocedural C1 | Interprocedural C2 | Vencedor |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **PR-01** | `SCALE_MISMATCH` | 7 | 10 | **+3** | 0 | 2 | **C2** |
| **PR-02** | `SCALE_MISMATCH` | 9 | 7 | -2 | 1 | 0 | C1 |
| **PR-03** | `SCALE_MISMATCH` | 8 | 8 | 0 | 0 | 0 | Empate |
| **PR-04** | `SCALE_MISMATCH` | 8 | 10 | **+2** | 2 | 2 | **C2** |
| **PR-05** | `NULLABILITY_CONTRACT` | 9 | 9 | 0 | 1 | 1 | Empate |
| **PR-06** | `NULLABILITY_CONTRACT` | 9 | 10 | **+1** | 1 | 2 | **C2** |
| **PR-07** | `NULLABILITY_CONTRACT` | 9 | 10 | **+1** | 1 | 2 | **C2** |
| **PR-08** | `NULLABILITY_CONTRACT` | 9 | 10 | **+1** | 1 | 2 | **C2** |
| **PR-09** | `BOUNDARY_INCLUSIVITY` | 9 | 9 | 0 | 1 | 1 | Empate |
| **PR-10** | `BOUNDARY_INCLUSIVITY` | 10 | 8 | -2 | 2 | 1 | C1 |
| **PR-11** | `BOUNDARY_INCLUSIVITY` | 9 | 9 | 0 | 1 | 1 | Empate |
| **PR-12** | `BOUNDARY_INCLUSIVITY` | 9 | 10 | **+1** | 1 | 2 | **C2** |
| **PR-13** | `TIMEZONE_FALLBACK` | 9 | 10 | **+1** | 1 | 2 | **C2** |
| **PR-14** | `TIMEZONE_FALLBACK` | 9 | 9 | 0 | 1 | 1 | Empate |
| **PR-15** | `TIMEZONE_FALLBACK` | 10 | 10 | 0 | 2 | 2 | Empate |
| **PR-16** | `TIMEZONE_FALLBACK` | 9 | 10 | **+1** | 1 | 2 | **C2** |
| **PR-17** | `FLAG_SEMANTICS` | 8 | 9 | **+1** | 0 | 1 | **C2** |
| **PR-18** | `FLAG_SEMANTICS` | 8 | 9 | **+1** | 0 | 1 | **C2** |
| **PR-19** | `FLAG_SEMANTICS` | 10 | 10 | 0 | 2 | 2 | Empate |
| **PR-20** | `FLAG_SEMANTICS` | 8 | 8 | 0 | 0 | 0 | Empate |

---

### 7.3 Discussão das Implicações para Engenharia de Software

1. **A Dimensão Chave é a Consciência Interprocedural:** Conforme previsto na hipótese univariada, as notas de detecção local (`injected_fault_detection`), acionabilidade e não-alucinação são similares entre C1 e C2, pois o modelo revisor é o mesmo (`gpt-oss:120b`). A divergência empírica decorre do salto de **0.95 para 1.35 (+42.1%)** na consciência interprocedural, onde o revisor C2 aponta os chamadores exatos impactados fora do diff. É a única dimensão com diferença estatisticamente significativa.
2. **Mitigação Sistêmica de Regressões Silenciosas:** Em casos como `PR-01`, `PR-06`, `PR-07`, `PR-08`, `PR-12`, `PR-13`, `PR-16`, `PR-17` e `PR-18`, o revisor C1 aprovou ou fez alertas apenas locais, enquanto o revisor C2 especificou quais métodos chamadores quebrariam, transformando um review reativo em análise preventiva.
3. **Efeito Teto e Limite do Juiz:** As notas 2/2 em detecção de falha e acionabilidade nas duas condições indicam efeito teto: essas dimensões não discriminam C1 de C2 neste dataset. Notas consistentes não provam que o juiz está correto. A confiabilidade do juiz é medida contra avaliadores humanos na Seção 7.5.

### 7.4 Variância e Testes de Significância (Teste t de Student Pareado)

Médias isoladas não indicam se a diferença C2 − C1 é maior que a variação natural entre casos. Como cada PR é avaliado nas duas condições, as amostras são **pareadas** e o teste adequado é o **teste t de Student pareado** sobre os deltas por caso. Como as notas são ordinais (0 a 2) e há muitos empates, o **Wilcoxon signed-rank** é reportado como teste de confirmação não paramétrico.

Gerado por `scripts/statistical-analysis.py` a partir dos 20 casos da Seção 7.2 (n = 20 pares, α = 0.05):

| Métrica | Média C1 ± DP | Média C2 ± DP | Δ médio ± DP | t (gl = 19) | p (t, bilateral) | IC 95% de Δ | d_z | p (Wilcoxon) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Consciência Interprocedural (primária)** | 0.95 ± 0.69 | 1.35 ± 0.75 | +0.40 ± 0.75 | 2.37 | **0.028** | [+0.05, +0.75] | 0.53 | **0.040** |
| **Explicação Causal** | 1.95 ± 0.22 | 2.00 ± 0.00 | +0.05 ± 0.22 | 1.00 | 0.330 | [−0.05, +0.15] | 0.22 | — |
| **Detecção da Falha / Acionabilidade** | 2.00 ± 0.00 | 2.00 ± 0.00 | 0.00 ± 0.00 | — | indefinido | — | — | — |
| **TOTAL (0–10)** | 8.80 ± 0.77 | 9.25 ± 0.91 | +0.45 ± 1.15 | 1.76 | 0.095 | [−0.09, +0.99] | 0.39 | 0.053 |

**Leitura dos resultados:**
- **Consciência interprocedural:** H0 rejeitada. O IC 95% não contém zero e o efeito é médio (d_z = 0.53). Como é o desfecho primário declarado a priori, não recebe correção para comparações múltiplas. As dimensões secundárias são corrigidas por Holm no relatório do script.
- **Nota total:** H0 não rejeitada no teste bilateral (p = 0.095). O teste unilateral (C2 > C1) dá p = 0.048, no limite. O ganho total é diluído pelas dimensões com efeito teto, que somam variância e nenhum sinal.
- **Variância:** o DP dos deltas (1.15 no total) é mais que o dobro da média (0.45). Os 2 casos em que C1 vence (PR-02 e PR-10, Δ = −2) pesam bastante com n = 20.
- **Normalidade:** Shapiro-Wilk rejeita normalidade dos deltas (p < 0.05). Por isso o Wilcoxon é a referência; os dois testes concordam.

**Variância entre execuções:** os resultados acima vêm de **uma única execução**. Revisor (temperatura 0.1) e juiz (temperatura 0.0) não são perfeitamente determinísticos. Para medir essa variância, repita o pipeline em diretórios separados e passe todos ao script, que promedia as notas por caso antes do teste (a unidade experimental é o PR) e reporta o DP intra-caso e em quantos casos o vencedor muda:

```bash
for r in 1 2 3; do
  ./scripts/run-review.sh -o output/runs/run-$r
  python3 scripts/evaluate-reviews.py --benchmark-dir output/runs/run-$r
done
python3 scripts/statistical-analysis.py --runs output/runs/run-1 output/runs/run-2 output/runs/run-3 --out output/runs
```

### 7.5 Confiabilidade do LLM-as-a-Judge: Validação com Avaliadores Humanos

Todas as notas acima vêm do juiz Gemini 3.1 Pro. Se o juiz errar de forma sistemática, as conclusões herdam o erro. A literatura recomenda medir a concordância do juiz com humanos antes de confiar nele (*Wang et al., 2025*). O protocolo usa `scripts/human-agreement.py`:

1. **Subamostra estratificada:** 10 PRs (2 por categoria), com as duas condições de cada um, totalizando 20 itens.
2. **Avaliação cega:** a ordem dos itens é embaralhada. A condição (C1/C2) e as notas do juiz ficam ocultas. Cada ficha contém só o oráculo, o diff e os comentários, que é a mesma informação dada ao juiz.
3. **Pelo menos 2 anotadores** com experiência em Java, aplicando a mesma rubrica (`rubric.md`) de forma independente.
4. **Métricas:** % de concordância exata, kappa de Cohen com pesos quadráticos, ρ de Spearman, erro médio absoluto e viés (juiz − humano, positivo = juiz mais leniente). A concordância entre os dois humanos serve de teto: se κ(juiz, humano) ≈ κ(humano, humano), o juiz está dentro da variação humana.
5. **Teste da conclusão:** compara o Δ = C2 − C1 por caso segundo o juiz e segundo os humanos. Se o sinal do Δ concordar na maior parte dos casos, a conclusão principal não depende do juiz.

```bash
python3 scripts/human-agreement.py sample --n-cases 10 --seed 7
# entregar output/human-eval/items/, rubric.md e annotation-sheet.csv a cada anotador (NUNCA key.json)
python3 scripts/human-agreement.py agree --annotations output/human-eval/ann-A.csv output/human-eval/ann-B.csv
```

**Critério de aceitação proposto:** κ ponderado ≥ 0.6 (concordância substancial) na consciência interprocedural, e mesmo sinal de Δ em pelo menos 80% dos PRs. Abaixo disso, as conclusões da Seção 7 devem ser tratadas como indicativas.

> [!NOTE]
> **Status:** protocolo implementado; anotação humana ainda não realizada. Atualizar esta seção com a tabela gerada em `output/human-eval/human-agreement.md`.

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
| **Rodadas Repetidas** | Grava revisões em outro diretório para medir variância entre execuções. | `./scripts/run-review.sh -o output/runs/run-2` | `powershell -File scripts/run-review.ps1 -OutputDir output\runs\run-2` |
| **Análise Estatística** | Teste t pareado, Wilcoxon, IC 95%, d_z, variância (1 ou N rodadas). | `python3 scripts/statistical-analysis.py` | `python scripts/statistical-analysis.py` |
| **Validação Humana** | Subamostra cega para anotação e concordância juiz × humanos. | `python3 scripts/human-agreement.py sample` | `python scripts/human-agreement.py sample` |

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
│   ├── statistical-analysis.py   # Teste t pareado, Wilcoxon e variância entre rodadas
│   ├── human-agreement.py        # Subamostra cega e concordância juiz x humanos
│   ├── generate-patches.py       # Motor de geração de mutações com auto-validação Git
│   └── generate-patches.sh / .ps1# Gerador automatizado de patches via Ollama Cloud
├── output/
│   └── benchmark/
│       ├── evaluation-summary.md  # Relatório consolidado do benchmark completo
│       ├── evaluation-summary.json# Dados tabulares consolidados em JSON
│       ├── evaluation-summary.csv # Matriz de notas consolidada em CSV
│       ├── statistical-analysis.md# Testes de significância e variância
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
4. **Andrews, Briand e Labiche (2005)**: *Is Mutation an Appropriate Tool for Testing Experiments?* (ICSE 2005). Mostra que mutantes gerados sistematicamente se comportam de forma semelhante a falhas reais em experimentos de detecção, ao contrário de falhas semeadas manualmente.
5. **Just et al. (2014)**: *Are Mutants a Valid Substitute for Real Faults in Software Testing?* (FSE 2014). Encontra correlação significativa entre detecção de mutantes e de falhas reais em 357 bugs do Defects4J.
6. **Just, Jalali e Ernst (2014)**: *Defects4J: A Database of Existing Faults to Enable Controlled Testing Studies for Java Programs* (ISSTA 2014). Base de bugs reais que inclui o Joda-Time (projeto Time); candidata à replicação com falhas reais.
7. **Sallou, Durieux e Panichella (2024)**: *Breaking the Silence: the Threats of Using LLMs in Software Engineering* (ICSE-NIER 2024). Discute contaminação de dados (vazamento do benchmark no treinamento) como ameaça à validade de estudos com LLMs em projetos públicos.
